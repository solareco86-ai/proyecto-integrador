### Conversión de espacios de color con `cv2.cvtColor()`

<video controls="controls" preload="metadata"><source src="/static/media/cursos/opencv/espacios-de-color.mp4" type="video/mp4"></video>

`cv2.cvtColor(imagen, código)` recibe un arreglo de NumPy y devuelve otro con la representación solicitada. El código indica cómo interpretar la entrada y qué salida producir. Por ejemplo, `cv2.COLOR_BGR2RGB` cambia el orden de los canales, mientras que `cv2.COLOR_BGR2GRAY` combina los tres canales en una sola intensidad.

- **BGR** ordena los canales como azul, verde y rojo. Es el orden que devuelve `cv2.imread()` al leer una foto en color.
- **RGB** contiene los mismos valores en el orden rojo, verde y azul. Usalo para mostrar la foto con Matplotlib o pasarla a otra herramienta que espere RGB.
- **Escala de grises** representa cada píxel con una intensidad, calculada a partir de los tres canales con mayor peso para el verde. Es útil para buscar bordes o aplicar un umbral de intensidad cuando el color no aporta a la tarea.
- **HSV** separa el matiz (H), la saturación (S) y el valor (V). El matiz indica la familia de color, la saturación mide cuánto se aleja del gris y el valor es el máximo de los tres componentes de color. Usalo para separar objetos por color y ajustar por separado la saturación y el valor.

Con imágenes de 8 bits y `cv2.COLOR_BGR2HSV`, OpenCV codifica H de 0 a 179, y S y V de 0 a 255. Un píxel blanco tiene saturación cercana a cero. Filtrar por saturación ayuda a excluir el fondo blanco aunque el matiz de esos píxeles no sirva para identificar un color.

### Una misma foto en BGR, RGB, grises y HSV

[Descargá la foto como `naranjas.jpg`](/static/media/cursos/opencv/naranjas.jpg) y guardala junto al script, o en el directorio de trabajo del cuaderno. Para ejecutar los ejemplos, instalá OpenCV y Matplotlib con `python -m pip install opencv-python-headless matplotlib`.

```python
import cv2
import matplotlib.pyplot as plt
import numpy as np
from numpy.typing import NDArray

bgr: NDArray[np.uint8] | None = cv2.imread("naranjas.jpg")
if bgr is None:
    raise FileNotFoundError("No se pudo leer naranjas.jpg")

rgb: NDArray[np.uint8] = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
gris: NDArray[np.uint8] = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
hsv: NDArray[np.uint8] = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
matiz, saturacion, valor = cv2.split(hsv)
matiz_visible = np.ma.masked_where(saturacion < 25, matiz)

figura, paneles = plt.subplots(2, 3, figsize=(10, 4.5), layout="constrained")
paneles[0, 0].imshow(bgr)
paneles[0, 0].set_title("BGR leído como RGB")
paneles[0, 1].imshow(rgb)
paneles[0, 1].set_title("RGB")
paneles[0, 2].imshow(gris, cmap="gray", vmin=0, vmax=255)
paneles[0, 2].set_title("Escala de grises")
paneles[1, 0].imshow(matiz_visible, cmap="hsv", vmin=0, vmax=179)
paneles[1, 0].set_title("HSV · Matiz")
paneles[1, 1].imshow(saturacion, cmap="gray", vmin=0, vmax=255)
paneles[1, 1].set_title("HSV · Saturación")
paneles[1, 2].imshow(valor, cmap="gray", vmin=0, vmax=255)
paneles[1, 2].set_title("HSV · Valor")

for panel in paneles.flat:
    panel.set_axis_off()

plt.show()
```

![Comparación de la foto de naranjas en seis paneles. Al interpretar BGR como RGB la fruta se ve azul, en RGB se ve naranja, en grises conserva el contraste y en HSV se muestran por separado matiz, saturación y valor.](/static/media/cursos/opencv/naranjas-conversiones.webp)

El primer panel muestra el error que se produce al entregar BGR a Matplotlib, que interpreta las tres posiciones como R, G y B. Tras la conversión, RGB muestra los colores originales. El arreglo BGR tiene forma `(alto, ancho, 3)` y el de grises, `(alto, ancho)`. En la fila de HSV, el matiz se muestra con una paleta circular y se oculta donde la saturación es muy baja. Los otros dos canales se muestran como intensidades. Fijate cómo el fondo queda oscuro en saturación y claro en valor.

Para acceder a un solo canal podés usar `bgr[:, :, 0]` para el azul o `hsv[:, :, 1]` para la saturación. Esta indexación devuelve una vista del arreglo. `cv2.split()` copia los canales en arreglos separados y `cv2.merge()` permite volver a reunirlos.

### Ejercicio resuelto · ¿Hay una naranja en la foto?

Usá la imagen HSV del ejemplo anterior para crear una máscara de píxeles anaranjados. En esta escena, tomá como señal de presencia que la máscara cubra al menos el 5 % de la imagen. Probá la misma regla con la foto original y con la copia en grises como control sin color.

```python
def segmentar_naranja(imagen_hsv: NDArray[np.uint8]) -> tuple[NDArray[np.uint8], float]:
    mascara: NDArray[np.uint8] = cv2.inRange(imagen_hsv, (5, 100, 80), (30, 255, 255))
    proporcion: float = cv2.countNonZero(mascara) / mascara.size
    return mascara, proporcion


mascara, proporcion = segmentar_naranja(hsv)
recorte: NDArray[np.uint8] = cv2.bitwise_and(rgb, rgb, mask=mascara)

gris_bgr: NDArray[np.uint8] = cv2.cvtColor(gris, cv2.COLOR_GRAY2BGR)
gris_hsv: NDArray[np.uint8] = cv2.cvtColor(gris_bgr, cv2.COLOR_BGR2HSV)
_, proporcion_control = segmentar_naranja(gris_hsv)

assert proporcion >= 0.05
assert proporcion_control < 0.05

for nombre, cobertura in (("Foto", proporcion), ("Control en grises", proporcion_control)):
    decision: str = "presente" if cobertura >= 0.05 else "ausente"
    print(f"{nombre}: naranja {decision} ({cobertura:.1%} de píxeles)")

figura, paneles = plt.subplots(1, 3, figsize=(10, 2.7), layout="constrained")
paneles[0].imshow(rgb)
paneles[0].set_title("Foto original")
paneles[1].imshow(mascara, cmap="gray", vmin=0, vmax=255)
paneles[1].set_title("Máscara")
paneles[2].imshow(recorte)
paneles[2].set_title("Píxeles seleccionados")
for panel in paneles.flat:
    panel.set_axis_off()

plt.show()
```

![La foto original junto a la máscara binaria, que marca la fruta en blanco, y el resultado que conserva sus píxeles sobre fondo negro.](/static/media/cursos/opencv/naranjas-segmentacion.webp)

`cv2.inRange()` marca con 255 los píxeles que cumplen los tres rangos y con 0 los demás. Los valores de S y V mínimos ayudan a descartar el fondo blanco y las zonas muy oscuras. En el control, la saturación es cero y la máscara queda vacía. Con otra iluminación o distancia puede hacer falta ajustar los rangos y el 5 % de cobertura. Un objeto distinto del mismo color también puede activar la detección.

Foto de Evan-Amos, redimensionada y procesada para las figuras y el video. La narración se generó con la voz neural sintética `es-AR-TomasNeural`. [Original en Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Orange-Whole-%26-Split.jpg) · [Licencia CC BY-SA 3.0 de la foto y sus derivados](https://creativecommons.org/licenses/by-sa/3.0/).
