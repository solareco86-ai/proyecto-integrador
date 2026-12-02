"""Procesa un horario sintético y valida el CSV resultante.

Uso:
    python scripts/process_synthetic_schedule.py
    python scripts/process_synthetic_schedule.py --output-dir tmp/horario-imagen
"""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.adapters.classroom_assignment.csv_reader import read_csv_rows
from src.adapters.image_schedule.grid_detector import (
    GridDetectionResult,
    detect_grid,
    save_annotated_grid,
)
from src.adapters.image_schedule.image_preprocessor import preprocess_schedule_image
from src.adapters.image_schedule.template_transcription import (
    read_template_transcription,
    write_comisiones_csv,
)
from src.application.use_cases.classroom_assignment.validate_input_data import ValidateInputDataUseCase


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--image",
        type=Path,
        default=Path("data/image_schedule/horario_sintetico.png"),
        help="Imagen de entrada del horario.",
    )
    parser.add_argument(
        "--transcription",
        type=Path,
        default=Path("data/image_schedule/horario_sintetico_transcripcion.csv"),
        help="Transcripción controlada de referencia para el prototipo.",
    )
    parser.add_argument(
        "--rooms",
        type=Path,
        default=Path("data/asignacion_aulas/aulas.csv"),
        help="CSV de aulas usado para validar las comisiones generadas.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("tmp/horario-imagen"),
        help="Directorio de resultados intermedios y finales.",
    )
    args = parser.parse_args()

    preprocessed = preprocess_schedule_image(args.image)
    grayscale_path, binary_path = preprocessed.save(args.output_dir)
    detection = detect_grid(preprocessed.binary)
    annotated_path = args.output_dir / "horario_anotado.png"
    save_annotated_grid(preprocessed.grayscale, detection, annotated_path)

    records = read_template_transcription(args.transcription)
    detected_positions = {(cell.row, cell.column) for cell in detection.cells}
    missing_positions = [
        (record.row, record.column)
        for record in records
        if (record.row, record.column) not in detected_positions
    ]
    if missing_positions:
        print(f"Celdas sin detectar: {missing_positions}")
        return 1

    csv_path = args.output_dir / "comisiones_detectadas.csv"
    write_comisiones_csv(records, csv_path)
    validation = ValidateInputDataUseCase().execute(
        read_csv_rows(args.rooms),
        read_csv_rows(csv_path),
    )
    report_path = args.output_dir / "resultado.md"
    report_path.write_text(
        _build_report(
            image_path=args.image,
            grayscale_path=grayscale_path,
            binary_path=binary_path,
            annotated_path=annotated_path,
            csv_path=csv_path,
            rows_detected=len(records),
            detection=detection,
            validation_is_valid=validation.is_valid,
            validation_issue_count=len(validation.issues),
        ),
        encoding="utf-8",
    )
    if not validation.is_valid:
        for issue in validation.issues:
            print(f"Fila {issue.row_number}, {issue.field}: {issue.message}")
        return 1

    print(f"Celdas detectadas: {len(detection.cells)}")
    print(f"Registros exportados: {len(records)}")
    print(f"CSV validado: {csv_path}")
    print(f"Informe: {report_path}")
    return 0


def _build_report(
    image_path: Path,
    grayscale_path: Path,
    binary_path: Path,
    annotated_path: Path,
    csv_path: Path,
    rows_detected: int,
    detection: GridDetectionResult,
    validation_is_valid: bool,
    validation_issue_count: int,
) -> str:
    return "\n".join(
        (
            "# Resultado del procesamiento de horario",
            "",
            f"- Imagen de entrada: `{image_path}`",
            f"- Imagen en grises: `{grayscale_path}`",
            f"- Imagen binaria: `{binary_path}`",
            f"- Imagen anotada: `{annotated_path}`",
            f"- Líneas horizontales: **{len(detection.horizontal_lines)}**",
            f"- Líneas verticales: **{len(detection.vertical_lines)}**",
            f"- Celdas detectadas: **{len(detection.cells)}**",
            f"- Registros transcritos: **{rows_detected}**",
            f"- CSV generado: `{csv_path}`",
            f"- CSV válido para asignación: **{'sí' if validation_is_valid else 'no'}**",
            f"- Problemas de validación: **{validation_issue_count}**",
            "",
            "> La transcripción utilizada en este prototipo es controlada; todavía no reemplaza un OCR.",
            "",
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
