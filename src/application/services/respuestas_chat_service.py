import os
from typing import cast

from src.application.services.datos_yaml import como_dict, como_lista, leer_yaml
from src.domain.conversacion.interpretacion import INTENCION_FUERA_DE_DOMINIO, Interpretacion
from src.domain.conversacion.respuesta import Respuesta

_UMBRAL_POR_DEFECTO = 0.6
INTENCION_ACLARACION = "aclaracion"


def _enumerar(items: list[str], conjuncion: str = "y") -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + f" {conjuncion} " + items[-1]


def _minuscula_inicial(texto: str) -> str:
    return texto[:1].lower() + texto[1:]


class _Variables(dict[str, str]):
    """Deja intacto un marcador desconocido en lugar de fallar."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


class RespuestasChatService:
    """Construye la respuesta al usuario solo con datos oficiales de data/."""

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir: str = data_dir or os.getenv("DATA_DIR", "data")
        config = leer_yaml(os.path.join(self.data_dir, "chat", "intenciones.yaml"))
        brand = leer_yaml(os.path.join(self.data_dir, "config", "brand.yaml"))
        carreras_data = leer_yaml(os.path.join(self.data_dir, "content", "carreras.yaml"))

        self.umbral: float = float(config.get("umbral_confianza", _UMBRAL_POR_DEFECTO))
        self.intenciones: dict[str, object] = como_dict(config.get("intenciones"))
        self.derivacion: dict[str, object] = como_dict(config.get("derivacion"))
        self.fuera_de_dominio: dict[str, object] = como_dict(config.get("fuera_de_dominio"))
        self.aclaracion: dict[str, object] = como_dict(config.get("aclaracion"))
        self.email: str = str(brand.get("contactEmail", ""))
        self.carreras: dict[str, dict[str, object]] = {}
        for carrera_obj in cast(list[object], carreras_data.get("carreras", [])):
            carrera = como_dict(carrera_obj)
            if carrera.get("slug"):
                self.carreras[str(carrera["slug"])] = carrera

    def _variables(self, carrera: dict[str, object] | None) -> _Variables:
        variables = _Variables(
            email=self.email,
            lista_carreras=_enumerar([str(c.get("title", "")) for c in self.carreras.values()]),
        )
        if carrera is not None:
            for campo in ("title", "slug", "duracion", "titulo_otorgado", "resolucion"):
                variables[campo] = str(carrera.get(campo, ""))
            variables["modalidad"] = _minuscula_inicial(str(carrera.get("modalidad", "")))
            variables["turno"] = _minuscula_inicial(str(carrera.get("turno", "")))
            variables["materias_destacadas"] = _enumerar(como_lista(carrera.get("materias_destacadas")))
        return variables

    def _armar(
        self, plantilla: dict[str, object], sufijo: str, intencion: str, confianza: float, variables: _Variables
    ) -> Respuesta | None:
        texto = plantilla.get(f"reply{sufijo}")
        if texto is None:
            return None
        fuentes = como_lista(plantilla.get(f"sources{sufijo}", plantilla.get("sources")))
        return Respuesta(
            texto=str(texto).format_map(variables),
            intencion=intencion,
            fuentes=[fuente.format_map(variables) for fuente in fuentes],
            confianza=confianza,
        )

    def _nombre_corto(self, slug: str) -> str:
        """Título sin el prefijo común a todas las carreras ("Tecnicatura Superior en ")."""
        titulos = [str(c.get("title", "")) for c in self.carreras.values()]
        prefijo = os.path.commonprefix(titulos)
        prefijo = prefijo[: prefijo.rfind(" ") + 1]
        return str(self.carreras.get(slug, {}).get("title", slug)).removeprefix(prefijo)

    def _opcion(self, rasgo: str, valor: str) -> str:
        if rasgo == "carrera":
            return self._nombre_corto(valor)
        if rasgo == "anio":
            return f"{valor}.° año"
        return str(como_dict(self.intenciones.get(valor)).get("etiqueta", valor.replace("_", " ")))

    def _aclarar(self, interpretacion: Interpretacion) -> Respuesta | None:
        """Ante un conflicto de entidades, pregunta cuál de los valores quiso decir."""
        rasgo = interpretacion.rasgo_conflicto
        if rasgo is None or not interpretacion.opciones:
            return None
        variables = self._variables(None)
        variables["opciones"] = _enumerar([self._opcion(rasgo, v) for v in interpretacion.opciones], "o")
        return self._armar(como_dict(self.aclaracion.get(rasgo)), "", INTENCION_ACLARACION, 0.0, variables)

    def _derivar(self, intencion: str, confianza: float) -> Respuesta:
        respuesta = self._armar(self.derivacion, "", intencion, confianza, self._variables(None))
        return respuesta or Respuesta(texto=self.email, intencion=intencion, fuentes=[], confianza=confianza)

    @staticmethod
    def _sufijo(interpretacion: Interpretacion, carrera: dict[str, object] | None) -> str:
        """Elige la plantilla según la entidad más específica detectada."""
        if interpretacion.entidades.anio is not None:
            return "_anio"
        if carrera is not None:
            return "_carrera"
        return ""

    def responder(self, interpretacion: Interpretacion) -> Respuesta:
        if not interpretacion.aceptada:
            respuesta = self._aclarar(interpretacion) or self._armar(
                self.fuera_de_dominio, "", INTENCION_FUERA_DE_DOMINIO, 0.0, self._variables(None)
            )
            return respuesta or self._derivar(INTENCION_FUERA_DE_DOMINIO, 0.0)

        intencion, confianza = interpretacion.intencion, interpretacion.confianza
        if confianza < self.umbral or intencion not in self.intenciones:
            return self._derivar(intencion, confianza)

        carrera = self.carreras.get(interpretacion.entidades.carrera or "")
        sufijo = self._sufijo(interpretacion, carrera)
        plantilla = como_dict(self.intenciones[intencion])
        variables = self._variables(carrera)
        respuesta = self._armar(plantilla, sufijo, intencion, confianza, variables)
        if respuesta is None and sufijo == "_carrera":
            # El dato general vale para todas las carreras (p. ej. la sede).
            respuesta = self._armar(plantilla, "", intencion, confianza, variables)
        # Sin plantilla para el año pedido: el sitio no publica ese dato -> se deriva.
        return respuesta or self._derivar(intencion, confianza)
