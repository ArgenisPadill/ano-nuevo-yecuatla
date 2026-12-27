# Año Nuevo en Yecuatla

Un video corto hecho en Python para recibir el 2027 con la escena de Yecuatla:
la iglesia y sus dos palmeras al atardecer, pero dibujadas con caracteres, en
arte ASCII a color. No usa ninguna foto, todo se dibuja desde el código.

Arriba va la animación y abajo un editor que va escribiendo el programa, como
en esos videos de programación que se comparten en redes.

## Qué hace

- Dibuja Yecuatla en arte ASCII: palmeras, torre de la iglesia con su cúpula,
  reloj y cruz, casas del pueblo con las ventanas encendidas y los cerros.
- Cuenta 3, 2, 1 con partículas doradas.
- Lanza un cohete que explota en fuegos artificiales de colores.
- Las chispas forman el saludo **Feliz Año Nuevo 2027** y luego caen.
- Trae música de fondo generada por el mismo programa: campanitas, los
  pitidos de la cuenta, el cohete y la explosión, todo sincronizado.
- El resultado es un MP4 vertical de 12 segundos, 720 × 1280, listo para
  compartir en el celular.

## Cómo correrlo

Se necesita Python 3.10 o más nuevo.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install pillow imageio-ffmpeg
python ano_nuevo_yecuatla.py
```

Al terminar deja el archivo `yecuatla_2027.mp4` en la misma carpeta.

Si tu sistema ya tiene `ffmpeg` instalado, el paquete `imageio-ffmpeg` no es
indispensable, pero no estorba: el programa usa el que encuentre primero.

### En Google Colab

También viene el cuaderno `ano_nuevo_yecuatla_colab.ipynb`. Se sube en Colab
con **Archivo → Subir cuaderno** y se corre con
**Entorno de ejecución → Ejecutar todo**. El video se genera ahí mismo, se
puede ver en el cuaderno y se descarga solo al final.

### Un solo fotograma

Para probar cambios sin generar todo el video:

```bash
python ano_nuevo_yecuatla.py --frame 7.6
```

Eso guarda `fotograma.png` en el segundo que le pidas. Útil para revisar cómo
se ve el saludo o la escena antes de renderizar completo, porque el video
tarda unos 30 segundos en generarse.

## Cómo está armado

Todo vive en un solo archivo, `ano_nuevo_yecuatla.py`, sin más dependencias
que Pillow. Por dentro se divide en partes sencillas:

- **La escena**: primero se dibuja Yecuatla con formas básicas (rectángulos,
  elipses, polígonos) y después esa imagen se convierte a una cuadrícula de
  caracteres. Cada celda lleva un fondo tenue del color que le toca y un
  carácter más brillante encima; así las palmeras y la cruz, que son
  siluetas oscuras, no se pierden contra el cielo.
- **Las partículas**: la cuenta, la explosión y el saludo salen de muestrear
  puntos de un texto dibujado fuera de pantalla. Cada partícula viaja de su
  origen a su lugar con un poco de desorden para que no se vea mecánico.
- **El editor**: es un panel dibujado a mano, con pestaña, números de línea,
  colores de sintaxis y cursor. El código que se va escribiendo es el mismo
  que corre el programa, con los nombres reales de las funciones.
- **La música**: se sintetiza con ondas senoidales y ruido filtrado, nota por
  nota, y se mezcla al video con ffmpeg. No hay archivos de audio externos.

## Para cambiarlo a tu gusto

Casi todo lo ajustable está al principio del archivo o en funciones cortas:

- El texto del saludo y el año están en `build_assets()`.
- Los colores del atardecer y de la escena, en `draw_scene_source()`.
- La duración total es la constante `DURATION` y la velocidad, `FPS`.
- La melodía está en `make_music()`, como lista de notas con su tiempo.
- La semilla `SEED` controla el azar de las partículas; si cambias el número,
  la explosión sale distinta.

## Notas

- En Debian y derivados, `pip install` directo sobre el Python del sistema
  marca error de entorno administrado. Por eso las indicaciones usan un
  entorno virtual; no hace falta forzar nada.
- Las fuentes se buscan en el sistema (DejaVu) y, si no están, en las que
  trae matplotlib. En Colab eso ya viene resuelto.
