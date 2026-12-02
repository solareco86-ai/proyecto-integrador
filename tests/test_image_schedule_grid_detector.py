"""Pruebas de detección de líneas y celdas del horario sintético."""

from pathlib import Path

import pytest
from PIL import Image

from src.adapters.image_schedule.grid_detector import (
    GridDetectionConfig,
    detect_grid,
    save_annotated_grid,
)
from src.adapters.image_schedule.image_preprocessor import preprocess_schedule_image

DATA_PATH = Path(__file__).parents[1] / "data" / "image_schedule" / "horario_sintetico.png"


def test_detecta_lineas_y_celdas_de_la_grilla_sintetica() -> None:
    preprocessed = preprocess_schedule_image(DATA_PATH)

    result = detect_grid(preprocessed.binary)

    assert len(result.horizontal_lines) == 6
    assert len(result.vertical_lines) == 6
    assert result.row_count == 5
    assert result.column_count == 5
    assert len(result.cells) == 25
    assert result.cells[0].box == (42, 42, 224, 144)


def test_guarda_una_imagen_anotada(tmp_path: Path) -> None:
    preprocessed = preprocess_schedule_image(DATA_PATH)
    detection = detect_grid(preprocessed.binary)
    output_path = tmp_path / "horario_anotado.png"

    save_annotated_grid(preprocessed.grayscale, detection, output_path)

    assert output_path.exists()
    assert Image.open(output_path).size == (1000, 600)


def test_rechaza_una_imagen_sin_grilla() -> None:
    image = Image.new("1", (100, 100), 1)

    with pytest.raises(ValueError, match="grilla"):
        detect_grid(image)


def test_rechaza_cobertura_invalida() -> None:
    with pytest.raises(ValueError, match="line_coverage"):
        detect_grid(Image.new("1", (100, 100), 1), GridDetectionConfig(line_coverage=0))
