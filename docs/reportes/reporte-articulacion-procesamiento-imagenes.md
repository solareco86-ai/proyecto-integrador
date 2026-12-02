# Reporte de articulación — Procesamiento Digital de Imágenes

## Propuesta de contribución vinculada al sistema de asignación de aulas

**Estudiante:** Verónica Juárez
**Carrera:** Tecnicatura Superior en Ciencia de Datos e Inteligencia Artificial
**Fecha:** 19 de noviembre de 2026
**Proyecto relacionado:** Sistema de asignación de aulas

## 1. Introducción

El sistema de asignación de aulas actualmente recibe archivos CSV con información estructurada. Como articulación con Procesamiento Digital de Imágenes, se propone una etapa posterior para transformar horarios institucionales escaneados o fotografiados en datos tabulares.

Esta propuesta se presenta de forma diferenciada del MVP: el procesamiento de imágenes todavía no forma parte del flujo implementado y deberá validarse con datos sintéticos o autorizados antes de incorporarse.

## 2. Problema de procesamiento

Una institución puede disponer de horarios en imágenes, documentos escaneados o planillas impresas. Esos archivos no pueden utilizarse directamente por el módulo de asignación, porque primero deben convertirse en registros estructurados.

El objetivo sería obtener un CSV con sesiones, días y horarios, manteniendo una revisión humana antes de ejecutar la asignación.

## 3. Flujo propuesto

```text
Imagen o PDF escaneado
        ↓
Normalización y recorte
        ↓
Escala de grises y reducción de ruido
        ↓
Binarización y corrección de inclinación
        ↓
Detección de líneas y celdas de la tabla
        ↓
OCR opcional de textos
        ↓
Normalización de campos
        ↓
CSV de sesiones
        ↓
Validación del sistema de aulas
```

## 4. Técnicas posibles

### 4.1. Preprocesamiento

- Conversión a escala de grises.
- Reducción de ruido.
- Ajuste de contraste.
- Binarización mediante umbral.
- Corrección de perspectiva e inclinación.

### 4.2. Detección de estructura

- Detección de líneas horizontales y verticales.
- Separación de filas y columnas.
- Identificación de celdas de la tabla.
- Recorte de cada región antes de extraer texto.

### 4.3. Extracción de texto

Como etapa opcional se podría utilizar OCR para reconocer nombres de materias, días y horarios. El OCR no debería considerarse una fuente definitiva: sus resultados tendrían que pasar por las mismas validaciones de formato, rango horario, días e identificadores que los archivos CSV.

## 5. Integración con el proyecto de aulas

La integración recomendada es mantener dos responsabilidades separadas:

1. El módulo de imágenes transforma una fuente visual en datos tabulares.
2. El módulo de aulas valida esos datos y ejecuta conflictos, matching y exportaciones.

```text
Procesamiento de imágenes → CSV normalizado → sistema de asignación
```

De esta manera, un error del OCR no se convierte automáticamente en una asignación. La validación y la revisión humana siguen siendo obligatorias.

## 6. Datos y evaluación

Para un primer prototipo se podrían generar imágenes sintéticas de tablas de horarios, evitando datos personales reales. La evaluación debería considerar:

- porcentaje de celdas detectadas correctamente;
- exactitud de los horarios extraídos;
- exactitud de los días y nombres de materias;
- cantidad de registros que requieren corrección humana;
- cantidad de datos inválidos detectados por el validador posterior.

## 7. Alcance recomendado

Para no ampliar excesivamente el proyecto, se recomienda comenzar con un prototipo pequeño:

1. Una imagen sintética con una tabla simple.
2. Preprocesamiento y detección de líneas.
3. Separación de celdas.
4. Extracción de algunos campos o demostración de las regiones detectadas.
5. Exportación de un CSV de prueba.
6. Validación del CSV con el sistema de aulas.

El OCR completo, el soporte de múltiples formatos y el procesamiento de documentos reales quedarían como evolución posterior.

## 8. Aporte académico

Esta articulación conecta el procesamiento de imágenes con un problema concreto de datos. La imagen no se procesa como un resultado aislado: se convierte en una fuente de información que luego debe ser validada y utilizada por un sistema de decisión explicable.

También permite discutir limitaciones y responsabilidad:

- un OCR puede confundir caracteres y horarios;
- una imagen borrosa puede producir datos incompletos;
- los datos institucionales requieren autorización;
- ningún resultado automático debería publicarse sin revisión responsable.

## 9. Primer incremento implementado

Se implementó el primer incremento reproducible del prototipo en la rama
`alumno/vero-juarez/procesamiento-imagenes-horarios`:

- se generó una imagen sintética de una grilla de horarios de 1000 × 600 píxeles;
- se creó un adaptador independiente del dominio en
  `src/adapters/image_schedule/image_preprocessor.py`;
- se aplican escala de grises, filtro de mediana, autocontraste y binarización;
- se guardan las imágenes intermedias para poder mostrar el antes y el después;
- se agregaron seis pruebas y validaciones de parámetros.

Como segundo incremento, la imagen binaria se analiza por proyecciones de
píxeles oscuros. Las filas y columnas con cobertura suficiente se agrupan como
líneas de la grilla. Sobre la imagen sintética se detectaron 6 líneas
horizontales, 6 verticales y 25 celdas. También se exportó una imagen anotada
en `docs/reportes/imagenes-procesamiento/horario_anotado.png`.

Como tercer incremento, se agregó una transcripción controlada de referencia
para comprobar el contrato de salida sin presentar el resultado como OCR. La
transcripción contiene 16 registros ubicados en celdas detectadas, se exporta a
`comisiones_detectadas.csv` y se valida con `ValidateInputDataUseCase`. El flujo
completo se puede reproducir con:

```bash
python scripts/process_synthetic_schedule.py --output-dir tmp/horario-imagen
```

La ejecución genera un CSV, las imágenes intermedias, la imagen anotada y un
informe Markdown con las métricas.

La verificación del incremento quedó documentada con 45 pruebas aprobadas en
los módulos de imágenes y aulas, 97,45 % de cobertura sobre
`src/adapters/image_schedule` y la verificación de Clean Architecture en estado
correcto.

Este prototipo todavía no interpreta texto automáticamente: el CSV se genera a
partir de una transcripción controlada. Las próximas etapas para fotografías
reales son el OCR y la revisión humana. El sistema de
asignación de aulas ya cuenta con validación, matching, grafos, exportaciones y
pruebas, por lo que el CSV generado podrá reutilizar su flujo de validación.

## 10. Estado de la propuesta

La extracción completa desde imágenes sigue siendo una propuesta de
articulación y debe evaluarse por etapas. El primer paso ya tiene una prueba
reproducible sobre datos sintéticos, sin utilizar información personal ni
presentar el OCR como una funcionalidad terminada.
