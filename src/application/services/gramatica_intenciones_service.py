"""Gramática de consultas institucionales con atributos (estilo DCG).

La gramática se aplica sobre la secuencia de símbolos que produce el léxico
controlado. En notación DCG (ver docs/eje1-gramatica-intenciones.md):

    consulta(I, E)  --> cuerpo(E0), { resolver(E0, I, E) }.
    cuerpo(E)       --> [] | elemento(E1), cuerpo(E2), { unificar(E1, E2, E) }.
    elemento(t(T))  --> [tramite(T)].
    elemento(c(C))  --> [carrera(C)].
    elemento(a(N))  --> anio(N).
    elemento(n)     --> [nucleo].
    elemento(s)     --> [saludo].
    elemento(vacio) --> [pedido] | [ruido] | [ord(_)] | [marca_anio].
    anio(N)         --> [ord(N)], [marca_anio].
    anio(N)         --> [marca_anio], [ord(N)].

La unificación falla (consulta rechazada) si aparecen dos carreras, dos años
o dos trámites distintos en la misma consulta. También se rechaza la consulta
cuyas únicas pistas son formas débiles ("precio", "datos") y que además trae
palabras sin reconocer: "precio del dólar" no es una consulta de costos.
"""

from dataclasses import dataclass

from src.domain.conversacion.interpretacion import (
    CATEGORIA_CARRERA,
    CATEGORIA_MARCA_ANIO,
    CATEGORIA_NUCLEO,
    CATEGORIA_ORDINAL,
    CATEGORIA_RUIDO,
    CATEGORIA_SALUDO,
    CATEGORIA_TRAMITE,
    INTENCION_FUERA_DE_DOMINIO,
    Entidades,
    Interpretacion,
    Simbolo,
)

REGLA_TRAMITE = "consulta_tramite"
REGLA_CARRERA = "consulta_carrera"
REGLA_SALUDO = "saludo"
REGLA_CONFLICTO = "conflicto_entidades"
REGLA_SIN_NUCLEO = "sin_nucleo"
REGLA_SIN_CONTEXTO = "sin_contexto"

_CATEGORIAS_NUCLEARES = (CATEGORIA_TRAMITE, CATEGORIA_CARRERA, CATEGORIA_NUCLEO)

INTENCION_INFO_CARRERA = "info_carrera"
INTENCION_SALUDO = "saludo"

_CONFIANZA_BASE: dict[str, float] = {
    REGLA_TRAMITE: 0.9,
    REGLA_CARRERA: 0.85,
    REGLA_SALUDO: 0.95,
}


class ConflictoDeUnificacionError(Exception):
    """Dos atributos incompatibles para la misma entidad (p. ej. dos carreras)."""

    def __init__(self, rasgo: str) -> None:
        super().__init__(rasgo)
        self.rasgo: str = rasgo


@dataclass(frozen=True)
class _Rasgos:
    """Estructura de rasgos acumulada mientras se recorre la consulta."""

    tramite: str | None = None
    carrera: str | None = None
    anio: int | None = None
    nucleo: bool = False
    saludo: bool = False

    def unificar(self, otro: "_Rasgos") -> "_Rasgos":
        return _Rasgos(
            tramite=_unificar_valor("tramite", self.tramite, otro.tramite),
            carrera=_unificar_valor("carrera", self.carrera, otro.carrera),
            anio=_unificar_valor("anio", self.anio, otro.anio),
            nucleo=self.nucleo or otro.nucleo,
            saludo=self.saludo or otro.saludo,
        )


def _unificar_valor[T](rasgo: str, a: T | None, b: T | None) -> T | None:
    if a is not None and b is not None and a != b:
        raise ConflictoDeUnificacionError(rasgo)
    return a if a is not None else b


class GramaticaIntencionesService:
    """Analizador descendente recursivo que implementa la gramática del módulo."""

    def _anio(self, simbolos: list[Simbolo], i: int) -> tuple[int, int] | None:
        """anio(N) --> [ord(N)], [marca_anio] | [marca_anio], [ord(N)]."""
        if i + 1 >= len(simbolos):
            return None
        a, b = simbolos[i], simbolos[i + 1]
        if a.categoria == CATEGORIA_ORDINAL and b.categoria == CATEGORIA_MARCA_ANIO:
            return int(a.valor), i + 2
        if a.categoria == CATEGORIA_MARCA_ANIO and b.categoria == CATEGORIA_ORDINAL:
            return int(b.valor), i + 2
        return None

    def _elemento(self, simbolos: list[Simbolo], i: int) -> tuple[_Rasgos, int]:
        anio = self._anio(simbolos, i)
        if anio is not None:
            return _Rasgos(anio=anio[0]), anio[1]
        simbolo = simbolos[i]
        if simbolo.categoria == CATEGORIA_TRAMITE:
            return _Rasgos(tramite=simbolo.valor), i + 1
        if simbolo.categoria == CATEGORIA_CARRERA:
            return _Rasgos(carrera=simbolo.valor), i + 1
        if simbolo.categoria == CATEGORIA_NUCLEO:
            return _Rasgos(nucleo=True), i + 1
        if simbolo.categoria == CATEGORIA_SALUDO:
            return _Rasgos(saludo=True), i + 1
        return _Rasgos(), i + 1

    def _cuerpo(self, simbolos: list[Simbolo], i: int) -> _Rasgos:
        """cuerpo(E) --> [] | elemento(E1), cuerpo(E2), {unificar(E1, E2, E)}."""
        if i >= len(simbolos):
            return _Rasgos()
        rasgos, siguiente = self._elemento(simbolos, i)
        return rasgos.unificar(self._cuerpo(simbolos, siguiente))

    def _valores(self, simbolos: list[Simbolo], rasgo: str) -> tuple[str, ...]:
        """Valores distintos de un rasgo, en el orden en que aparecen en la consulta."""
        valores: list[str] = []
        i = 0
        while i < len(simbolos):
            rasgos, i = self._elemento(simbolos, i)
            valor = getattr(rasgos, rasgo)
            if valor is not None and str(valor) not in valores:
                valores.append(str(valor))
        return tuple(valores)

    def interpretar(self, simbolos: list[Simbolo]) -> Interpretacion:
        try:
            rasgos = self._cuerpo(simbolos, 0)
        except ConflictoDeUnificacionError as conflicto:
            return self._rechazo(REGLA_CONFLICTO, conflicto.rasgo, self._valores(simbolos, conflicto.rasgo))

        if self._solo_pistas_debiles(simbolos):
            return self._rechazo(REGLA_SIN_CONTEXTO)

        entidades = Entidades(carrera=rasgos.carrera, anio=rasgos.anio, tramite=rasgos.tramite)
        if rasgos.tramite is not None:
            intencion, regla = rasgos.tramite, REGLA_TRAMITE
        elif rasgos.carrera is not None or rasgos.nucleo:
            intencion, regla = INTENCION_INFO_CARRERA, REGLA_CARRERA
        elif rasgos.saludo and rasgos.anio is None:
            intencion, regla = INTENCION_SALUDO, REGLA_SALUDO
        else:
            return self._rechazo(REGLA_SIN_NUCLEO)

        return Interpretacion(
            intencion=intencion,
            entidades=entidades,
            confianza=round(_CONFIANZA_BASE[regla] * self._factor_cobertura(simbolos), 2),
            aceptada=True,
            regla=regla,
        )

    @staticmethod
    def _solo_pistas_debiles(simbolos: list[Simbolo]) -> bool:
        """Todas las pistas de intención son débiles y hay palabras sin reconocer."""
        pistas = [s for s in simbolos if s.categoria in _CATEGORIAS_NUCLEARES]
        hay_ruido = any(s.categoria == CATEGORIA_RUIDO for s in simbolos)
        return bool(pistas) and hay_ruido and all(s.debil for s in pistas)

    @staticmethod
    def _factor_cobertura(simbolos: list[Simbolo]) -> float:
        """Penaliza la confianza según la proporción de palabras no reconocidas."""
        ruido = sum(1 for s in simbolos if s.categoria == CATEGORIA_RUIDO)
        cobertura = (len(simbolos) - ruido) / len(simbolos) if simbolos else 0.0
        return 0.5 + 0.5 * cobertura

    @staticmethod
    def _rechazo(regla: str, rasgo: str | None = None, opciones: tuple[str, ...] = ()) -> Interpretacion:
        return Interpretacion(
            intencion=INTENCION_FUERA_DE_DOMINIO,
            entidades=Entidades(),
            confianza=0.0,
            aceptada=False,
            regla=regla,
            rasgo_conflicto=rasgo,
            opciones=opciones,
        )
