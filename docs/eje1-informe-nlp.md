# Eje 1.4 — Informe de Evaluación NLP (Parcial 1)

## 1. Objetivo

Medir objetivamente qué tan bien el pipeline de Procesamiento del Lenguaje
Natural integrado en `develop` (Ejes 1.1 a 1.3) entiende las consultas reales
y documentar los resultados reproducibles del Parcial 1.

---

## 2. Metodología

1. **Set de evaluación (`data/chat/evaluacion/eje1_frases.yaml`):**
   Se evaluaron **28 frases reales** etiquetadas con `intencion_esperada`,
   `entidades_esperadas`, `carrera_esperada` y `tipo` (estándar, abreviaturas,
   modismos/errores ortográficos, siglas, derivaciones a Secretaría y casos
   fuera de dominio).

2. **Pipeline evaluado (sobre `develop`):**
   - **Normalización y análisis morfológico:** `TextMorphologyService` con `NltkNLPGateway`.
   - **Léxico institucional:** `LexicoInstitucionalService`.
   - **Gramática e intenciones:** `GramaticaIntencionesService`.

3. **Script reproducible (`scripts/evaluar_eje1.py`):**
   Ejecuta el pipeline completo sobre las 28 frases y calcula accuracy global,
   accuracy por intención, precisión y recall de entidades, y matriz de
   confusión.

   Comando de reproducción:
   ```bash
   python scripts/evaluar_eje1.py
   ```

---

## 3. Resultados

| Métrica | Valor |
|---------|-------|
| **Total de frases** | 28 |
| **Aciertos de intención** | 20 / 28 |
| **Accuracy global** | **71.43%** |
| **Precisión de entidades** | **54.55%** (TP=12, FP=10) |
| **Recall de entidades** | **52.17%** (TP=12, FN=11) |

### Accuracy por intención

| Intención | Accuracy |
|-----------|----------|
| `becas`, `correlatividades`, `costos`, `duracion`, `fuera_de_dominio`, `horarios`, `info_carrera`, `inscripcion`, `saludo` | **100.00%** |
| `consulta_carreras`, `contacto`, `mesas_de_examen`, `modalidad`, `ubicacion` | **0.00%** |

### Matriz de confusión (Esperada → Predicha: N)

```
becas                  -> {'becas': 1}
consulta_carreras      -> {'info_carrera': 1, 'horarios': 1}
contacto               -> {'fuera_de_dominio': 2}
correlatividades       -> {'correlatividades': 1}
costos                 -> {'costos': 2}
duracion               -> {'duracion': 1}
fuera_de_dominio       -> {'fuera_de_dominio': 4}
horarios               -> {'horarios': 2}
info_carrera           -> {'info_carrera': 4}
inscripcion            -> {'inscripcion': 3}
mesas_de_examen        -> {'mesas_examen': 1}
modalidad              -> {'horarios': 1}
saludo                 -> {'saludo': 2}
ubicacion              -> {'sedes': 2}
```

---

## 4. Análisis de errores (FP/FN) y conclusiones

*(Sección reservada para el análisis de errores sobre los casos detectados por `scripts/evaluar_eje1.py`.)*
