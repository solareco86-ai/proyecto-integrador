"""Preprocesamiento reproducible de imágenes de horarios.

Este adaptador prepara la imagen para una etapa posterior de detección de
líneas y celdas. No intenta interpretar texto ni contiene reglas del dominio.
"""

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps


@dataclass(frozen=True)
class ImagePreprocessConfig:
    """Parámetros explícitos para limpiar y binarizar una imagen."""

    threshold: int = 180
    median_filter_size: int = 3


@dataclass(frozen=True)
class PreprocessedScheduleImage:
    """Resultados intermedios que se pueden inspeccionar o guardar."""

    original_size: tuple[int, int]
    grayscale: Image.Image
    binary: Image.Image

    def save(self, output_dir: Path) -> tuple[Path, Path]:
        """Guarda las imágenes intermedias y devuelve sus rutas."""
        output_dir.mkdir(parents=True, exist_ok=True)
        grayscale_path = output_dir / "horario_grises.png"
        binary_path = output_dir / "horario_binario.png"
        self.grayscale.save(grayscale_path)
        self.binary.save(binary_path)
        return grayscale_path, binary_path


def preprocess_schedule_image(
    image_path: Path,
    config: ImagePreprocessConfig = ImagePreprocessConfig(),
) -> PreprocessedScheduleImage:
    """Convierte una imagen de horario a escala de grises y blanco/negro."""
    _validate_config(config)
    with Image.open(image_path) as source:
        original = source.convert("RGB")

    grayscale = ImageOps.grayscale(original)
    denoised = grayscale.filter(ImageFilter.MedianFilter(size=config.median_filter_size))
    contrasted = ImageOps.autocontrast(denoised)
    binary = contrasted.point(_threshold_table(config.threshold), mode="1")
    return PreprocessedScheduleImage(original.size, contrasted, binary)


def _validate_config(config: ImagePreprocessConfig) -> None:
    if not 0 <= config.threshold <= 255:
        raise ValueError("threshold debe estar entre 0 y 255.")
    if config.median_filter_size < 3 or config.median_filter_size % 2 == 0:
        raise ValueError("median_filter_size debe ser impar y mayor o igual que 3.")


def _threshold_table(threshold: int) -> tuple[int, ...]:
    return tuple(255 if pixel >= threshold else 0 for pixel in range(256))
