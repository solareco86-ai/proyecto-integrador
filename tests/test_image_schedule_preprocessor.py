"""Pruebas del primer paso de procesamiento de imágenes."""

from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from src.adapters.image_schedule.image_preprocessor import (
    ImagePreprocessConfig,
    preprocess_schedule_image,
)

DATA_PATH = Path(__file__).parents[1] / "data" / "image_schedule" / "horario_sintetico.png"


def test_preprocesa_la_imagen_sintetica() -> None:
    result = preprocess_schedule_image(DATA_PATH)

    assert result.original_size == (1000, 600)
    assert result.grayscale.mode == "L"
    assert result.binary.mode == "1"
    assert result.binary.getbbox() is not None


def test_guarda_las_imagenes_intermedias(tmp_path: Path) -> None:
    result = preprocess_schedule_image(DATA_PATH)

    grayscale_path, binary_path = result.save(tmp_path)

    assert grayscale_path.exists()
    assert binary_path.exists()
    assert Image.open(grayscale_path).size == (1000, 600)
    assert Image.open(binary_path).mode == "1"


def test_reduce_ruido_y_binariza_una_imagen(tmp_path: Path) -> None:
    image = Image.new("RGB", (120, 80), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 10, 110, 70), outline="black", width=3)
    draw.point((50, 40), fill="gray")
    source_path = tmp_path / "horario.png"
    image.save(source_path)

    result = preprocess_schedule_image(source_path, ImagePreprocessConfig(threshold=180))

    assert result.binary.getpixel((11, 20)) == 0
    assert result.binary.getpixel((60, 40)) == 255


@pytest.mark.parametrize("threshold", [-1, 256])
def test_rechaza_un_umbral_fuera_de_rango(threshold: int) -> None:
    with pytest.raises(ValueError, match="threshold"):
        preprocess_schedule_image(DATA_PATH, ImagePreprocessConfig(threshold=threshold))


def test_rechaza_filtro_par_o_menor_que_tres() -> None:
    with pytest.raises(ValueError, match="median_filter_size"):
        preprocess_schedule_image(DATA_PATH, ImagePreprocessConfig(median_filter_size=2))
