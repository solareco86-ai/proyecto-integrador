"""Script reproducible de evaluación del pipeline NLP (Eje 1.4 - #133).

Lee data/chat/evaluacion/eje1_frases.yaml, ejecuta el pipeline real de develop:
  TextMorphologyService -> LexicoInstitucionalService -> GramaticaIntencionesService
y calcula:
- Accuracy global y por intención.
- Precisión y Recall de entidades (carrera, tramite, anio).
- Matriz de confusión.
- Listado de errores (falsos positivos / falsos negativos).
"""

from __future__ import annotations

import os
import sys
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, cast

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from src.application.services.gramatica_intenciones_service import GramaticaIntencionesService
from src.application.services.lexico_institucional_service import LexicoInstitucionalService
from src.application.services.text_morphology_service import TextMorphologyService
from src.domain.conversacion.interpretacion import INTENCION_FUERA_DE_DOMINIO, Interpretacion
from src.infrastructure.gateways.nltk_nlp_gateway import NltkNLPGateway


@dataclass(frozen=True)
class FraseEvaluacion:
    id: int
    frase: str
    intencion_esperada: str
    entidades_esperadas: list[str]
    carrera_esperada: str | None
    tipo: str


@dataclass(frozen=True)
class ResultadoFrase:
    item: FraseEvaluacion
    intencion_predicha: str
    entidades_predichas: list[str]
    carrera_predicha: str | None
    acierto_intencion: bool


def load_dataset(path: str) -> list[FraseEvaluacion]:
    """Carga el set de evaluación desde YAML."""
    with open(path, encoding="utf-8") as f:
        raw: Any = yaml.safe_load(f)
    if not isinstance(raw, dict):
        return []
    data_dict: dict[object, object] = cast(dict[object, object], raw)
    raw_frases: Any = data_dict.get("frases", [])
    if not isinstance(raw_frases, list):
        return []

    frases: list[FraseEvaluacion] = []
    for entry_obj in cast(list[object], raw_frases):
        if not isinstance(entry_obj, dict):
            continue
        entry: dict[object, object] = cast(dict[object, object], entry_obj)
        raw_ents: Any = entry.get("entidades_esperadas", [])
        ents: list[str] = (
            [str(e) for e in cast(list[object], raw_ents)]
            if isinstance(raw_ents, list)
            else []
        )
        raw_carrera: Any = entry.get("carrera_esperada")
        carrera = str(raw_carrera) if raw_carrera is not None else None
        raw_id: Any = entry.get("id", 0)
        frases.append(
            FraseEvaluacion(
                id=int(str(raw_id)),
                frase=str(entry.get("frase", "")),
                intencion_esperada=str(entry.get("intencion_esperada", "")),
                entidades_esperadas=ents,
                carrera_esperada=carrera,
                tipo=str(entry.get("tipo", "estandar")),
            )
        )
    return frases


def _normalizar_intencion_esperada(intencion: str) -> str:
    """Mapea etiquetas equivalentes del dataset al vocabulario del motor."""
    if intencion == "fallback":
        return INTENCION_FUERA_DE_DOMINIO
    if intencion == "gratuidad":
        return "costos"
    return intencion


def _extraer_entidades_predichas(interpretacion: Interpretacion) -> list[str]:
    """Convierte Entidades(carrera, anio, tramite) a lista de etiquetas."""
    ents: list[str] = []
    if interpretacion.entidades.carrera is not None:
        ents.append("carrera")
    if interpretacion.entidades.tramite is not None:
        ents.append(interpretacion.entidades.tramite)
    if interpretacion.entidades.anio is not None:
        ents.append(f"anio_{interpretacion.entidades.anio}")
    return ents


def run_evaluation(data_dir: str = "data") -> tuple[list[ResultadoFrase], dict[str, Any]]:
    """Ejecuta el pipeline completo de develop y devuelve resultados y métricas."""
    dataset_path = os.path.join(data_dir, "chat", "evaluacion", "eje1_frases.yaml")
    frases = load_dataset(dataset_path)

    morph = TextMorphologyService(nlp_gateway=NltkNLPGateway(), data_dir=data_dir)
    lexico = LexicoInstitucionalService(morphology_service=morph, data_dir=data_dir)
    gramatica = GramaticaIntencionesService()

    resultados: list[ResultadoFrase] = []
    confusion: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    intent_totals: dict[str, int] = defaultdict(int)
    intent_hits: dict[str, int] = defaultdict(int)

    tp_entities = 0
    fp_entities = 0
    fn_entities = 0

    for item in frases:
        analisis = morph.analyze(item.frase)
        simbolos = lexico.etiquetar(analisis.tokens)
        interp = gramatica.interpretar(simbolos)

        esperada = _normalizar_intencion_esperada(item.intencion_esperada)
        predicha = interp.intencion
        acierto = predicha == esperada

        ents_pred = _extraer_entidades_predichas(interp)
        resultados.append(
            ResultadoFrase(
                item=item,
                intencion_predicha=predicha,
                entidades_predichas=ents_pred,
                carrera_predicha=interp.entidades.carrera,
                acierto_intencion=acierto,
            )
        )

        confusion[esperada][predicha] += 1
        intent_totals[esperada] += 1
        if acierto:
            intent_hits[esperada] += 1

        exp_set = set(item.entidades_esperadas)
        pred_set = set(ents_pred)
        tp_entities += len(exp_set & pred_set)
        fp_entities += len(pred_set - exp_set)
        fn_entities += len(exp_set - pred_set)

    total = len(resultados)
    hits = sum(1 for r in resultados if r.acierto_intencion)
    accuracy_global = (hits / total) if total > 0 else 0.0

    precision_ent = (
        (tp_entities / (tp_entities + fp_entities))
        if (tp_entities + fp_entities) > 0
        else 0.0
    )
    recall_ent = (
        (tp_entities / (tp_entities + fn_entities))
        if (tp_entities + fn_entities) > 0
        else 0.0
    )

    accuracy_por_intencion: dict[str, float] = {
        intent: (intent_hits[intent] / count) if count > 0 else 0.0
        for intent, count in sorted(intent_totals.items())
    }

    metrics: dict[str, Any] = {
        "total_frases": total,
        "aciertos_intencion": hits,
        "accuracy_global": accuracy_global,
        "accuracy_por_intencion": accuracy_por_intencion,
        "entidades_tp": tp_entities,
        "entidades_fp": fp_entities,
        "entidades_fn": fn_entities,
        "entidades_precision": precision_ent,
        "entidades_recall": recall_ent,
        "matriz_confusion": {k: dict(v) for k, v in sorted(confusion.items())},
    }
    return resultados, metrics


def main() -> None:
    resultados, metrics = run_evaluation(os.path.join(ROOT_DIR, "data"))

    print("=== EVALUACIÓN NLP — EJE 1.4 (#133) ===")
    print(f"Total frases: {metrics['total_frases']}")
    print(f"Aciertos intención: {metrics['aciertos_intencion']}/{metrics['total_frases']}")
    print(f"Accuracy global: {metrics['accuracy_global']:.2%}")
    print(
        f"Entidades -> Precision: {metrics['entidades_precision']:.2%} | "
        f"Recall: {metrics['entidades_recall']:.2%}"
    )
    print(
        f"  (TP={metrics['entidades_tp']}, FP={metrics['entidades_fp']}, "
        f"FN={metrics['entidades_fn']})"
    )

    print("\n--- Accuracy por intención ---")
    acc_map: dict[str, float] = cast(dict[str, float], metrics["accuracy_por_intencion"])
    for intent, acc in acc_map.items():
        print(f"  {intent:22s}: {acc:.2%}")

    print("\n--- Errores detectados ---")
    for r in resultados:
        ent_diff = set(r.item.entidades_esperadas) != set(r.entidades_predichas)
        if not r.acierto_intencion or ent_diff:
            print(
                f"  [ID {r.item.id}] '{r.item.frase}' | "
                f"Esp: {r.item.intencion_esperada} (ents={r.item.entidades_esperadas}) | "
                f"Pred: {r.intencion_predicha} (ents={r.entidades_predichas})"
            )

    print("\n--- Matriz de confusión (Esperada -> Predicha: N) ---")
    conf_map: dict[str, dict[str, int]] = cast(dict[str, dict[str, int]], metrics["matriz_confusion"])
    for esp, preds in conf_map.items():
        print(f"  {esp:22s} -> {preds}")


if __name__ == "__main__":
    main()
