"""Lectura tipada de los archivos YAML de data/ compartida por los servicios del chat."""

import os
from typing import Any, cast

import yaml


def leer_yaml(path: str) -> dict[str, Any]:
    """Devuelve el contenido del YAML como mapa, o un mapa vacío si no existe o no es un mapa."""
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        loaded: Any = yaml.safe_load(f)
    if isinstance(loaded, dict):
        return cast(dict[str, Any], loaded)
    return {}


def como_dict(valor: object) -> dict[str, object]:
    """Normaliza un valor leído de YAML a un mapa con claves de texto."""
    if isinstance(valor, dict):
        return {str(k): v for k, v in cast(dict[object, object], valor).items()}
    return {}


def como_lista(valor: object) -> list[str]:
    """Normaliza un valor leído de YAML a una lista de textos."""
    if isinstance(valor, list):
        return [str(item) for item in cast(list[object], valor)]
    return []
