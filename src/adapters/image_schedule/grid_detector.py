"""Detección de líneas y celdas en una grilla de horario binarizada."""

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw


@dataclass(frozen=True)
class GridDetectionConfig:
    """Parámetros para distinguir líneas de texto y ruido."""

    line_coverage: float = 0.6


@dataclass(frozen=True)
class GridCell:
    """Celda detectada dentro de una grilla."""

    row: int
    column: int
    left: int
    top: int
    right: int
    bottom: int

    @property
    def box(self) -> tuple[int, int, int, int]:
        """Devuelve la caja compatible con Pillow."""
        return self.left, self.top, self.right, self.bottom


@dataclass(frozen=True)
class GridDetectionResult:
    """Líneas y celdas encontradas en una imagen."""

    horizontal_lines: tuple[int, ...]
    vertical_lines: tuple[int, ...]
    cells: tuple[GridCell, ...]

    @property
    def row_count(self) -> int:
        return len(self.horizontal_lines) - 1

    @property
    def column_count(self) -> int:
        return len(self.vertical_lines) - 1


def detect_grid(
    binary_image: Image.Image,
    config: GridDetectionConfig = GridDetectionConfig(),
) -> GridDetectionResult:
    """Detecta líneas largas y construye las celdas comprendidas entre ellas."""
    _validate_config(config)
    image = binary_image.convert("L")
    horizontal = _detect_lines(image, axis="horizontal", coverage=config.line_coverage)
    vertical = _detect_lines(image, axis="vertical", coverage=config.line_coverage)
    if len(horizontal) < 2 or len(vertical) < 2:
        raise ValueError("No se pudo detectar una grilla con al menos una celda.")
    cells = tuple(
        GridCell(row, column, left + 1, top + 1, right - 1, bottom - 1)
        for row, (top, bottom) in enumerate(zip(horizontal, horizontal[1:]))
        for column, (left, right) in enumerate(zip(vertical, vertical[1:]))
        if right - left > 2 and bottom - top > 2
    )
    return GridDetectionResult(tuple(horizontal), tuple(vertical), cells)


def save_annotated_grid(
    image: Image.Image,
    detection: GridDetectionResult,
    output_path: Path,
) -> None:
    """Guarda una copia con líneas y celdas resaltadas para la presentación."""
    annotated = image.convert("RGB")
    draw = ImageDraw.Draw(annotated)
    for y in detection.horizontal_lines:
        draw.line((0, y, annotated.width, y), fill="#dc2626", width=2)
    for x in detection.vertical_lines:
        draw.line((x, 0, x, annotated.height), fill="#2563eb", width=2)
    for cell in detection.cells:
        draw.rectangle(cell.box, outline="#16a34a", width=1)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    annotated.save(output_path)


def _detect_lines(image: Image.Image, axis: str, coverage: float) -> tuple[int, ...]:
    limit = image.height if axis == "horizontal" else image.width
    pixels = image.tobytes()
    counts = tuple(_dark_pixel_count(pixels, image.size, index, axis) for index in range(limit))
    minimum = (image.width if axis == "horizontal" else image.height) * coverage
    candidates = tuple(index for index, count in enumerate(counts) if count >= minimum)
    return _group_centers(candidates)


def _dark_pixel_count(pixels: bytes, size: tuple[int, int], index: int, axis: str) -> int:
    width, height = size
    if axis == "horizontal":
        start = index * width
        return sum(pixel < 128 for pixel in pixels[start : start + width])
    return sum(pixels[row * width + index] < 128 for row in range(height))


def _group_centers(indices: tuple[int, ...]) -> tuple[int, ...]:
    if not indices:
        return ()
    groups: list[list[int]] = [[indices[0]]]
    for index in indices[1:]:
        if index == groups[-1][-1] + 1:
            groups[-1].append(index)
        else:
            groups.append([index])
    return tuple(group[len(group) // 2] for group in groups)


def _validate_config(config: GridDetectionConfig) -> None:
    if not 0 < config.line_coverage <= 1:
        raise ValueError("line_coverage debe ser mayor que 0 y menor o igual que 1.")
