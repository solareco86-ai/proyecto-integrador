"""Pruebas de exportación y validación del CSV derivado de la imagen."""

import csv
from pathlib import Path

from src.adapters.classroom_assignment.csv_reader import read_csv_rows
from src.adapters.image_schedule.template_transcription import (
    read_template_transcription,
    write_comisiones_csv,
)
from src.application.use_cases.classroom_assignment.validate_input_data import ValidateInputDataUseCase

DATA_DIR = Path(__file__).parents[1] / "data"
IMAGE_DIR = DATA_DIR / "image_schedule"


def test_exporta_transcripcion_al_formato_de_comisiones(tmp_path: Path) -> None:
    records = read_template_transcription(IMAGE_DIR / "horario_sintetico_transcripcion.csv")
    output_path = tmp_path / "comisiones_detectadas.csv"

    write_comisiones_csv(records, output_path)

    with output_path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 16
    assert rows[0]["dia"] == "Lunes"
    assert rows[0]["hora_inicio"] == "18:00"


def test_csv_generado_se_valida_con_el_sistema() -> None:
    records = read_template_transcription(IMAGE_DIR / "horario_sintetico_transcripcion.csv")
    aulas_rows = read_csv_rows(DATA_DIR / "asignacion_aulas" / "aulas.csv")
    comisiones_rows = [record.as_csv_row() for record in records]

    result = ValidateInputDataUseCase().execute(aulas_rows, comisiones_rows)

    assert result.is_valid
    assert len(result.comisiones) == 16


def test_rechaza_transcripcion_sin_campo_obligatorio(tmp_path: Path) -> None:
    source = tmp_path / "transcripcion.csv"
    source.write_text("fila,columna,materia\n1,1,Datos\n", encoding="utf-8")

    try:
        read_template_transcription(source)
    except ValueError as error:
        assert "Faltan columnas" in str(error)
    else:
        raise AssertionError("Se esperaba rechazar columnas faltantes")
