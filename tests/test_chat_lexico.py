from pathlib import Path

import pytest
import yaml

from src.application.services.lexico_institucional_service import LexicoInstitucionalService
from src.application.services.text_morphology_service import TextMorphologyService
from src.domain.conversacion.interpretacion import (
    CATEGORIA_CARRERA,
    CATEGORIA_NUCLEO,
    CATEGORIA_PEDIDO,
    CATEGORIA_RUIDO,
    CATEGORIA_TRAMITE,
    Simbolo,
)
from src.infrastructure.gateways.nltk_nlp_gateway import NltkNLPGateway


@pytest.fixture(scope="module")
def morphology() -> TextMorphologyService:
    return TextMorphologyService(nlp_gateway=NltkNLPGateway(), data_dir="data")


@pytest.fixture(scope="module")
def lexico(morphology: TextMorphologyService) -> LexicoInstitucionalService:
    return LexicoInstitucionalService(morphology_service=morphology)


# --- Léxico controlado -------------------------------------------------------


def test_alias_del_lexico_apuntan_a_slugs_de_carreras_yaml(lexico: LexicoInstitucionalService) -> None:
    with open("data/chat/lexico.yaml", encoding="utf-8") as f:
        alias: dict[str, list[str]] = yaml.safe_load(f)["carreras"]
    assert set(alias) <= lexico.carreras_validas
    assert len(lexico.carreras_validas) == 6


def test_titulo_oficial_se_reconoce_desde_carreras_yaml(
    morphology: TextMorphologyService, lexico: LexicoInstitucionalService
) -> None:
    tokens = morphology.analyze("Tecnicatura Superior en Hotelería").tokens
    assert lexico.etiquetar(tokens) == [
        Simbolo(categoria=CATEGORIA_CARRERA, valor="hoteleria", texto="tecnicatura superior en hoteleria")
    ]


def test_variante_morfologica_se_reconoce_por_raiz(
    morphology: TextMorphologyService, lexico: LexicoInstitucionalService
) -> None:
    simbolos = lexico.etiquetar(morphology.analyze("inscribimos").tokens)
    assert simbolos[0].categoria == CATEGORIA_TRAMITE
    assert simbolos[0].valor == "inscripcion"


def test_palabra_desconocida_es_ruido_y_stopword_se_descarta(
    morphology: TextMorphologyService, lexico: LexicoInstitucionalService
) -> None:
    simbolos = lexico.etiquetar(morphology.analyze("de la futbol").tokens)
    assert [s.categoria for s in simbolos] == [CATEGORIA_RUIDO]


def test_lexico_sin_archivos_queda_vacio(morphology: TextMorphologyService, tmp_path: Path) -> None:
    vacio = LexicoInstitucionalService(morphology_service=morphology, data_dir=str(tmp_path))
    assert vacio.frases == {}
    assert vacio.longitud_maxima == 1
    (tmp_path / "chat").mkdir()
    (tmp_path / "chat" / "lexico.yaml").write_text("- no es un mapa\n", encoding="utf-8")
    assert LexicoInstitucionalService(morphology_service=morphology, data_dir=str(tmp_path)).frases == {}


# --- Corpus de consultas reales -----------------------------------------------
# Formas reales de preguntar: una forma nueva se agrega acá antes que al léxico.

CORPUS: list[tuple[str, set[str], str | None]] = [
    ("cuánto sale la carrera de turismo", {"costos"}, "turismo"),
    ("¿Cuál es el plan de estudios de IA?", {"plan_estudios"}, "ciencia-de-datos-ia"),
    ("cuanto cuesta rrhh?", {"costos"}, "recursos-humanos"),
    ("hay que pagar algo?", {"costos"}, None),
    ("es gratis?", {"costos"}, None),
    ("a que hora se cursa logistica", {"horarios"}, "logistica"),
    ("que necesito para anotarme", {"inscripcion"}, None),
    ("me puedo anotar si debo materias del secundario", {"inscripcion"}, None),
    ("como me inscribo en datos", {"inscripcion"}, "ciencia-de-datos-ia"),
    ("la carrera de ia es a distancia?", {"modalidad"}, "ciencia-de-datos-ia"),
    ("que titulo me dan en higiene y seguridad", set(), "higiene-y-seguridad"),
    ("cuando empiezan las clases", {"inicio_clases"}, None),
    ("hay cupo para turismo?", {"cupos"}, "turismo"),
    ("cuantos años dura recursos humanos", {"duracion"}, "recursos-humanos"),
    ("cuales son las materias de segundo año de logistica", {"plan_estudios"}, "logistica"),
    ("donde estan ubicados", {"sedes"}, None),
    ("se puede cursar trabajando?", {"horarios"}, None),
    ("hay becas para hotelería?", {"becas"}, "hoteleria"),
    ("cuándo son los finales de RRHH", {"mesas_examen"}, "recursos-humanos"),
    ("correlativas de higiene", {"correlatividades"}, "higiene-y-seguridad"),
    ("cuánto cuesta estudiar ahí", {"costos"}, None),
]


@pytest.mark.parametrize(("consulta", "tramites", "carrera"), CORPUS)
def test_corpus_de_consultas_reales(
    consulta: str,
    tramites: set[str],
    carrera: str | None,
    morphology: TextMorphologyService,
    lexico: LexicoInstitucionalService,
) -> None:
    simbolos = lexico.etiquetar(morphology.analyze(consulta).tokens)
    assert {s.valor for s in simbolos if s.categoria == CATEGORIA_TRAMITE} == tramites
    carreras = {s.valor for s in simbolos if s.categoria == CATEGORIA_CARRERA}
    assert carreras == ({carrera} if carrera else set())


# Cada consulta tiene UNA sola pista para su categoría: si se borra esa forma
# del léxico (o de abreviaturas.yaml, que convierte costo/precio en arancel),
# el test falla. Revisión de #164: sin estos casos se podía borrar "cuesta"
# y la suite seguía en verde.
FORMAS_UNICAS: list[tuple[str, str, str]] = [
    ("la carrera cuesta algo?", CATEGORIA_TRAMITE, "costos"),
    ("tiene costo turismo?", CATEGORIA_TRAMITE, "costos"),
    ("precio de hotelería", CATEGORIA_TRAMITE, "costos"),
    ("es gratis?", CATEGORIA_TRAMITE, "costos"),
    ("hay que pagar algo?", CATEGORIA_TRAMITE, "costos"),
    ("info de logística", CATEGORIA_PEDIDO, "pedido"),
    ("título de turismo", CATEGORIA_NUCLEO, "carrera"),
    ("modalidad de rrhh", CATEGORIA_TRAMITE, "modalidad"),
    ("cual es el telefono", CATEGORIA_TRAMITE, "contacto"),
    ("anotar en hotelería", CATEGORIA_TRAMITE, "inscripcion"),
    ("hasta qué hora es?", CATEGORIA_TRAMITE, "horarios"),
]


@pytest.mark.parametrize(("consulta", "categoria", "valor"), FORMAS_UNICAS)
def test_forma_unica_se_reconoce(
    consulta: str,
    categoria: str,
    valor: str,
    morphology: TextMorphologyService,
    lexico: LexicoInstitucionalService,
) -> None:
    simbolos = lexico.etiquetar(morphology.analyze(consulta).tokens)
    assert (categoria, valor) in {(s.categoria, s.valor) for s in simbolos}


@pytest.mark.parametrize(
    ("consulta", "texto", "debil"),
    [
        ("precio del dolar", "arancel", True),
        ("ingresos brutos", "ingresos", True),
        ("mis datos personales", "datos", True),
        ("ciencia de datos", "ciencia de datos", False),
        ("quiero inscribirme", "inscribirme", False),
    ],
)
def test_formas_debiles_se_marcan(
    consulta: str, texto: str, debil: bool, morphology: TextMorphologyService, lexico: LexicoInstitucionalService
) -> None:
    simbolo = next(s for s in lexico.etiquetar(morphology.analyze(consulta).tokens) if s.texto == texto)
    assert simbolo.debil is debil
