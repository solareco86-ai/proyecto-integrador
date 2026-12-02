"""Lectura de una transcripción controlada y exportación a comisiones CSV.

La transcripción acompaña a la imagen sintética como verdad de referencia. No
es OCR: permite probar la integración de celdas detectadas con el validador
del sistema mientras el OCR queda como una etapa posterior.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

COMISION_FIELDS: tuple[str, ...] = (
    "id_comision",
    "id_sesion",
    "materia",
    "carrera",
    "cantidad_estudiantes",
    "dia",
    "hora_inicio",
    "hora_fin",
    "requerimientos",
)


@dataclass(frozen=True)
class ScheduleRecord:
    """Texto transcripto de una celda y su ubicación en la grilla."""

    row: int
    column: int
    id_comision: str
    id_sesion: str
    materia: str
    carrera: str
    cantidad_estudiantes: int
    dia: str
    hora_inicio: str
    hora_fin: str
    requerimientos: str = ""

    def as_csv_row(self) -> dict[str, str]:
        """Convierte el registro al contrato de comisiones."""
        return {
            "id_comision": self.id_comision,
            "id_sesion": self.id_sesion,
            "materia": self.materia,
            "carrera": self.carrera,
            "cantidad_estudiantes": str(self.cantidad_estudiantes),
            "dia": self.dia,
            "hora_inicio": self.hora_inicio,
            "hora_fin": self.hora_fin,
            "requerimientos": self.requerimientos,
        }


def read_template_transcription(path: Path) -> tuple[ScheduleRecord, ...]:
    """Lee la transcripción de referencia asociada a una imagen sintética."""
    with path.open(mode="r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        rows = tuple(reader)
    required = (*COMISION_FIELDS, "fila", "columna")
    missing = [field for field in required if field not in (reader.fieldnames or ())]
    if missing:
        raise ValueError(f"Faltan columnas en la transcripción: {', '.join(missing)}")
    return tuple(_record_from_row(row, index + 2) for index, row in enumerate(rows))


def write_comisiones_csv(records: tuple[ScheduleRecord, ...], path: Path) -> None:
    """Exporta registros transcritos al formato de entrada del sistema."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open(mode="w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=COMISION_FIELDS)
        writer.writeheader()
        writer.writerows(record.as_csv_row() for record in records)


def _record_from_row(row: dict[str, str | None], row_number: int) -> ScheduleRecord:
    try:
        return ScheduleRecord(
            row=_positive_int(row, "fila", row_number),
            column=_positive_int(row, "columna", row_number),
            id_comision=_required(row, "id_comision", row_number),
            id_sesion=_required(row, "id_sesion", row_number),
            materia=_required(row, "materia", row_number),
            carrera=_required(row, "carrera", row_number),
            cantidad_estudiantes=int(_required(row, "cantidad_estudiantes", row_number)),
            dia=_required(row, "dia", row_number),
            hora_inicio=_required(row, "hora_inicio", row_number),
            hora_fin=_required(row, "hora_fin", row_number),
            requerimientos=(row.get("requerimientos") or "").strip(),
        )
    except ValueError as error:
        raise ValueError(f"Fila {row_number} inválida en la transcripción: {error}") from error


def _required(row: dict[str, str | None], field: str, row_number: int) -> str:
    value = (row.get(field) or "").strip()
    if not value:
        raise ValueError(f"'{field}' es obligatorio")
    return value


def _positive_int(row: dict[str, str | None], field: str, row_number: int) -> int:
    value = int(_required(row, field, row_number))
    if value <= 0:
        raise ValueError(f"'{field}' debe ser positivo")
    return value
