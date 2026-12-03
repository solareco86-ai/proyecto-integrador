"""Pruebas automatizadas para el Eje 1.4 — Evaluación reproducible del pipeline NLP."""

from __future__ import annotations

import os
from typing import Any, cast

from scripts.evaluar_eje1 import load_dataset, run_evaluation

DATA_DIR = os.path.join(os.path.dirname(__file__), os.pardir, "data")


def test_dataset_tiene_al_menos_12_frases() -> None:
    dataset_path = os.path.join(DATA_DIR, "chat", "evaluacion", "eje1_frases.yaml")
    frases = load_dataset(dataset_path)
    assert len(frases) >= 12
    tipos = {f.tipo for f in frases}
    assert "fuera_de_dominio" in tipos
    assert "abreviatura" in tipos


def test_evaluacion_reproducible_y_metricas_validas() -> None:
    resultados, metrics = run_evaluation(DATA_DIR)
    assert len(resultados) >= 12
    acc = float(cast(float, metrics["accuracy_global"]))
    prec = float(cast(float, metrics["entidades_precision"]))
    rec = float(cast(float, metrics["entidades_recall"]))
    assert 0.0 <= acc <= 1.0
    assert 0.0 <= prec <= 1.0
    assert 0.0 <= rec <= 1.0
    conf: dict[str, Any] = cast(dict[str, Any], metrics["matriz_confusion"])
    assert "fuera_de_dominio" in conf
