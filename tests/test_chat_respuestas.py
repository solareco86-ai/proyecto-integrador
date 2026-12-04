from pathlib import Path
from typing import Any

import pytest
import yaml
from httpx import ASGITransport, AsyncClient

from src.application.dtos.chat_dto import ChatTextRequest
from src.application.services.respuestas_chat_service import RespuestasChatService
from src.application.use_cases.chat.process_chat_text_use_case import ProcessChatTextUseCase
from src.domain.conversacion.interpretacion import INTENCION_FUERA_DE_DOMINIO, Entidades, Interpretacion
from src.infrastructure.fastapi.app import app
from src.infrastructure.gateways.nltk_nlp_gateway import NltkNLPGateway


def aceptada(intencion: str, confianza: float = 0.9, **entidades: Any) -> Interpretacion:
    return Interpretacion(intencion=intencion, entidades=Entidades(**entidades), confianza=confianza, aceptada=True)


@pytest.fixture(scope="module")
def servicio() -> RespuestasChatService:
    return RespuestasChatService(data_dir="data")


# --- Servicio de respuestas ----------------------------------------------------


def test_respuesta_de_carrera_usa_datos_de_carreras_yaml(servicio: RespuestasChatService) -> None:
    respuesta = servicio.responder(aceptada("duracion", carrera="hoteleria"))
    assert respuesta.texto == "La Tecnicatura Superior en Hotelería dura 3 años."
    assert respuesta.fuentes == ["/carreras/hoteleria"]
    assert respuesta.confianza == 0.9


def test_respuesta_general_lista_las_seis_carreras(servicio: RespuestasChatService) -> None:
    respuesta = servicio.responder(aceptada("info_carrera"))
    assert respuesta.texto.count("Tecnicatura Superior en") == 6
    assert respuesta.fuentes == ["/carreras"]


def test_dato_general_aplica_aunque_se_mencione_una_carrera(servicio: RespuestasChatService) -> None:
    respuesta = servicio.responder(aceptada("sedes", carrera="logistica"))
    assert "Celina Voena 1750" in respuesta.texto


@pytest.mark.parametrize(
    "interpretacion",
    [
        aceptada("becas"),
        aceptada("mesas_examen", carrera="turismo"),
        aceptada("correlatividades"),
        aceptada("plan_estudios", carrera="turismo", anio=1),
        aceptada("intencion_sin_configurar"),
        aceptada("horarios", confianza=0.3),
    ],
)
def test_sin_dato_o_baja_confianza_deriva_a_secretaria(
    interpretacion: Interpretacion, servicio: RespuestasChatService
) -> None:
    respuesta = servicio.responder(interpretacion)
    assert "Secretaría" in respuesta.texto
    assert "isft199@abc.gob.ar" in respuesta.texto
    assert respuesta.fuentes == ["/contact"]
    assert respuesta.intencion == interpretacion.intencion


def test_consulta_rechazada_responde_fuera_de_dominio(servicio: RespuestasChatService) -> None:
    rechazo = Interpretacion(intencion=INTENCION_FUERA_DE_DOMINIO, entidades=Entidades(), confianza=0.0, aceptada=False)
    respuesta = servicio.responder(rechazo)
    assert respuesta.intencion == INTENCION_FUERA_DE_DOMINIO
    assert respuesta.confianza == 0.0
    assert respuesta.fuentes == ["/carreras"]


def test_sin_archivos_de_datos_igual_deriva_sin_inventar(tmp_path: Path) -> None:
    vacio = RespuestasChatService(data_dir=str(tmp_path))
    assert vacio.umbral == 0.6
    rechazo = Interpretacion(intencion=INTENCION_FUERA_DE_DOMINIO, entidades=Entidades(), confianza=0.0, aceptada=False)
    assert vacio.responder(rechazo).fuentes == []
    assert vacio.responder(aceptada("horarios")).texto == ""


def test_plantilla_con_variable_sin_dato_no_se_usa(tmp_path: Path) -> None:
    (tmp_path / "chat").mkdir()
    (tmp_path / "chat" / "intenciones.yaml").write_text(
        "derivacion:\n  reply: 'Consultá en Secretaría'\nintenciones:\n  saludo:\n    reply: 'Hola {desconocido}'\n",
        encoding="utf-8",
    )
    assert RespuestasChatService(data_dir=str(tmp_path)).responder(aceptada("saludo")).texto == "Consultá en Secretaría"


def test_caso_de_uso_sin_servicios_semanticos_usa_respuesta_simulada() -> None:
    request = ChatTextRequest(session_id="eje13", message="kiero anotarme en logistica")
    respuesta = ProcessChatTextUseCase(data_dir="data", nlp_gateway=NltkNLPGateway()).execute(request)
    assert respuesta.intent == "informacion_general"


# --- Endpoint integrado --------------------------------------------------------


async def consultar(mensaje: str) -> dict[str, Any]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as cliente:
        response = await cliente.post("/api/v1/chat/text", json={"session_id": "eje13", "message": mensaje})
    assert response.status_code == 200
    data: dict[str, Any] = response.json()
    return data


@pytest.mark.asyncio
async def test_endpoint_devuelve_intencion_real_y_no_el_mock() -> None:
    data = await consultar("kiero anotarme en logistica")
    assert data["intent"] == "inscripcion"
    assert "Tecnicatura Superior en Logística" in data["reply"]
    assert data["sources"] == ["/carreras/logistica", "https://preinscripciones.guarani.abc.gob.ar/"]


@pytest.mark.asyncio
async def test_endpoint_deriva_becas_a_secretaria() -> None:
    data = await consultar("hay becas?")
    assert data["intent"] == "becas"
    assert "Secretaría" in data["reply"]


@pytest.mark.asyncio
async def test_endpoint_consulta_fuera_de_dominio() -> None:
    data = await consultar("me gusta el futbol")
    assert data["intent"] == INTENCION_FUERA_DE_DOMINIO
    assert data["confidence"] == 0.0


@pytest.mark.asyncio
async def test_health_informa_clasificacion_de_intenciones_activa() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as cliente:
        response = await cliente.get("/api/v1/chat/health")
    assert response.json()["modules"]["intent_classification"] is True


# --- Aclaración ante conflicto de entidades -----------------------------------


def conflicto(rasgo: str, *opciones: str) -> Interpretacion:
    return Interpretacion(
        intencion=INTENCION_FUERA_DE_DOMINIO,
        entidades=Entidades(),
        confianza=0.0,
        aceptada=False,
        rasgo_conflicto=rasgo,
        opciones=opciones,
    )


@pytest.mark.parametrize(
    ("interpretacion", "esperado"),
    [
        (conflicto("carrera", "hoteleria", "turismo"), "¿Sobre cuál querés saber: Hotelería o Turismo?"),
        (conflicto("tramite", "inscripcion", "becas"), "¿Por cuál querés empezar: la inscripción o las becas?"),
        (conflicto("tramite", "inscripcion", "otro_tema"), "la inscripción o otro tema?"),
        (conflicto("anio", "1", "2"), "¿Sobre qué año de cursada querés saber: 1.° año o 2.° año?"),
    ],
)
def test_conflicto_pide_aclaracion_con_las_opciones(
    interpretacion: Interpretacion, esperado: str, servicio: RespuestasChatService
) -> None:
    respuesta = servicio.responder(interpretacion)
    assert respuesta.intencion == "aclaracion"
    assert respuesta.texto.endswith(esperado)


def test_conflicto_sin_plantilla_cae_en_fuera_de_dominio(servicio: RespuestasChatService) -> None:
    assert servicio.responder(conflicto("rasgo_desconocido", "a", "b")).intencion == INTENCION_FUERA_DE_DOMINIO


@pytest.mark.asyncio
async def test_endpoint_dos_carreras_pregunta_cual() -> None:
    data = await consultar("quiero info de hotelería y turismo")
    assert data["intent"] == "aclaracion"
    assert "Hotelería o Turismo" in data["reply"]


# --- Consistencia con la home --------------------------------------------------
# Las respuestas generales replican datos de las preguntas frecuentes de la home.
# Si Secretaría cambia un dato en home_sections.yaml, este test falla y obliga a
# actualizar también intenciones.yaml.

DATOS_DE_LA_HOME: list[tuple[str, str]] = [
    ("horarios", "de lunes a viernes de 18:00 a 22:30 hs"),
    ("sedes", "Maestra Celina Voena 1750, El Talar, Tigre"),
    ("inscripcion", "constancia de título en trámite"),
    ("inscripcion", "fotocopia de DNI vigente"),
    ("costos", "100% gratuitas"),
]


@pytest.mark.parametrize(("intencion", "dato"), DATOS_DE_LA_HOME)
def test_respuestas_coinciden_con_las_preguntas_frecuentes_de_la_home(
    intencion: str, dato: str, servicio: RespuestasChatService
) -> None:
    with open("data/content/home_sections.yaml", encoding="utf-8") as f:
        respuestas_faq = [q["answer"] for q in yaml.safe_load(f)["faq"]["questions"]]
    assert any(dato in respuesta for respuesta in respuestas_faq), f"La home ya no publica: {dato}"
    assert dato in servicio.responder(aceptada(intencion)).texto


# --- Requisitos de inscripción (AGENTS.md §7.4 y "admision" de la home) --------

REQUISITOS_DE_INSCRIPCION: list[str] = [
    "título secundario completo o constancia de título en trámite",
    "fotocopia de DNI vigente",
    "analítico del secundario",
    "partida de nacimiento",
    "2 fotos 4x4",
    "certificado de aptitud psicofísica",
    "pendiente de publicación",
]


@pytest.mark.parametrize("requisito", REQUISITOS_DE_INSCRIPCION)
@pytest.mark.parametrize("carrera", [None, "logistica"])
def test_inscripcion_nombra_cada_requisito(
    requisito: str, carrera: str | None, servicio: RespuestasChatService
) -> None:
    assert requisito in servicio.responder(aceptada("inscripcion", carrera=carrera)).texto


def test_planilla_figura_como_pendiente_en_la_home() -> None:
    with open("data/content/home_sections.yaml", encoding="utf-8") as f:
        requisitos = [r["text"] for r in yaml.safe_load(f)["admision"]["requisitos"]]
    assert "Planilla de inscripción (archivo pendiente de publicación)" in requisitos


# --- Casos de la revisión de #164 ------------------------------------------------


@pytest.mark.asyncio
async def test_endpoint_cuanto_cuesta_estudiar_ahi_es_costos() -> None:
    data = await consultar("cuánto cuesta estudiar ahí")
    assert data["intent"] == "costos"
    assert "100% gratuitas" in data["reply"]


@pytest.mark.asyncio
async def test_endpoint_diferencia_entre_dos_carreras_pide_aclaracion() -> None:
    data = await consultar("diferencia entre turismo y hotelería")
    assert data["intent"] == "aclaracion"
    assert "Turismo o Hotelería" in data["reply"]


# --- Errores conocidos de la aprobación de #164 ---------------------------------


@pytest.mark.parametrize(
    ("interpretacion", "fragmento"),
    [
        (aceptada("inscripcion", anio=1), "título secundario completo"),
        (aceptada("horarios", carrera="logistica", anio=1), "Logística se cursa en turno vespertino"),
        (aceptada("costos", anio=2), "100% gratuitas"),
    ],
)
def test_mencionar_un_anio_no_anula_la_respuesta(
    interpretacion: Interpretacion, fragmento: str, servicio: RespuestasChatService
) -> None:
    assert fragmento in servicio.responder(interpretacion).texto


def test_plan_por_anio_sigue_derivando(servicio: RespuestasChatService) -> None:
    respuesta = servicio.responder(aceptada("plan_estudios", carrera="turismo", anio=1))
    assert "Secretaría" in respuesta.texto


@pytest.mark.parametrize(
    ("interpretacion", "esperado"),
    [
        (aceptada("modalidad"), "se cursan en modalidad presencial"),
        (
            aceptada("modalidad", carrera="logistica"),
            "La Tecnicatura Superior en Logística es de modalidad presencial.",
        ),
        (aceptada("contacto"), "isft199@abc.gob.ar"),
        (aceptada("contacto"), "WhatsApp de Secretaría todavía no están publicados"),
    ],
)
def test_modalidad_y_contacto_responden_con_datos(
    interpretacion: Interpretacion, esperado: str, servicio: RespuestasChatService
) -> None:
    assert esperado in servicio.responder(interpretacion).texto


def test_modalidad_comun_falta_si_las_carreras_difieren(tmp_path: Path) -> None:
    (tmp_path / "chat").mkdir()
    (tmp_path / "content").mkdir()
    (tmp_path / "chat" / "intenciones.yaml").write_text(
        "derivacion:\n  reply: 'Consultá en Secretaría'\n"
        "intenciones:\n  modalidad:\n    reply: 'Todas en {modalidad_comun}'\n",
        encoding="utf-8",
    )
    (tmp_path / "content" / "carreras.yaml").write_text(
        "carreras:\n- {slug: a, modalidad: Presencial}\n- {slug: b, modalidad: Virtual}\n", encoding="utf-8"
    )
    assert (
        RespuestasChatService(data_dir=str(tmp_path)).responder(aceptada("modalidad")).texto == "Consultá en Secretaría"
    )


def test_inscripcion_menciona_la_preinscripcion_en_siu_guarani(servicio: RespuestasChatService) -> None:
    with open("data/content/home_sections.yaml", encoding="utf-8") as f:
        preinscripcion = yaml.safe_load(f)["admision"]["preinscripcion"]
    texto = servicio.responder(aceptada("inscripcion")).texto
    assert "SIU-Guaraní" in texto
    assert preinscripcion["link"] in texto
    assert preinscripcion["aviso"] in texto


def test_inscripcion_por_carrera_usa_su_fecha_de_preinscripcion(servicio: RespuestasChatService) -> None:
    texto = servicio.responder(aceptada("inscripcion", carrera="hoteleria")).texto
    assert "para esta carrera es el 3/12 a las 9 hs" in texto


def test_carrera_sin_fecha_publicada_usa_la_respuesta_general(tmp_path: Path) -> None:
    (tmp_path / "chat").mkdir()
    (tmp_path / "content").mkdir()
    (tmp_path / "chat" / "intenciones.yaml").write_text(
        "intenciones:\n  inscripcion:\n    reply: 'General {preinscripcion_link}'\n"
        "    reply_carrera: 'El {preinscripcion_fecha}'\n",
        encoding="utf-8",
    )
    (tmp_path / "content" / "carreras.yaml").write_text("carreras:\n- {slug: a, title: A}\n", encoding="utf-8")
    (tmp_path / "content" / "home_sections.yaml").write_text(
        "admision:\n  preinscripcion:\n    link: https://siu\n    fechas: []\n", encoding="utf-8"
    )
    servicio = RespuestasChatService(data_dir=str(tmp_path))
    assert servicio.responder(aceptada("inscripcion", carrera="a")).texto == "General https://siu"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("consulta", "intencion"),
    [
        ("quiero inscribirme a primer año", "inscripcion"),
        ("precio del dolar", INTENCION_FUERA_DE_DOMINIO),
        ("ingresos brutos", INTENCION_FUERA_DE_DOMINIO),
        ("mis datos personales", INTENCION_FUERA_DE_DOMINIO),
        ("¿es virtual?", "modalidad"),
        ("cual es el telefono", "contacto"),
        ("tienen mail?", "contacto"),
    ],
)
async def test_endpoint_errores_conocidos_de_la_aprobacion(consulta: str, intencion: str) -> None:
    data = await consultar(consulta)
    assert data["intent"] == intencion
    assert "No tengo ese dato confirmado" not in data["reply"]
