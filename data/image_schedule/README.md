# Imagen sintética de horario

Esta carpeta contiene la imagen controlada utilizada para probar el primer
paso de procesamiento digital de imágenes.

## Archivos

- `horario_sintetico.png`: grilla de 1000 × 600 píxeles con fondo claro,
  líneas horizontales y verticales y texto de ejemplo.

## Flujo actual

`image_preprocessor.py` genera dos resultados intermedios:

1. `horario_grises.png`: escala de grises, filtro de mediana y autocontraste.
2. `horario_binario.png`: imagen binaria para facilitar la detección posterior
   de líneas y celdas.

Todavía no se interpreta el texto ni se genera el CSV. Esos pasos pertenecen a
las próximas etapas del prototipo.

El segundo paso agrega la detección de líneas largas y construye las celdas
comprendidas entre ellas. `save_annotated_grid` produce una imagen con las
líneas y regiones detectadas para documentar visualmente el resultado.

`horario_sintetico_transcripcion.csv` es la transcripción controlada de la
imagen sintética. Se usa como verdad de referencia para probar la exportación
al contrato `comisiones.csv` y su validación. No es OCR todavía; el OCR queda
documentado como evolución posterior para fotografías reales.
