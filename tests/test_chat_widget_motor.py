"""El motor real del widget se activa por entorno, sin cambiar los datos."""

from collections.abc import Callable
from typing import cast

import pytest

from src.application.dtos import ChatWidgetModel
from src.infrastructure.fastapi.dependencies import templates
from src.infrastructure.settings import config


@pytest.mark.parametrize(("motor_real", "mock_esperado"), [(False, True), (True, False)])
def test_variable_de_entorno_controla_el_modo_mock(
    monkeypatch: pytest.MonkeyPatch, motor_real: bool, mock_esperado: bool
) -> None:
    monkeypatch.setattr(config, "CHAT_WIDGET_MOTOR_REAL", motor_real)
    funcion = cast(Callable[[], ChatWidgetModel], templates.env.globals["chat_widget_textos"])
    textos = funcion()
    assert textos.api.mock is mock_esperado
    assert textos.api.vozDisponible is False
