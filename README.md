# Año Nuevo en Yecuatla

Hice este video en Python para recibir el 2027. Es la iglesia de Yecuatla con
sus dos palmeras al atardecer, pero dibujada con caracteres, en arte ASCII.
No lleva foto, la escena se dibuja desde el código.

Arriba se ve la animación y abajo un editor que va escribiendo el programa,
como los videos de programación que luego se comparten.

El video dura 12 segundos y sale en vertical, 720 x 1280. Primero cuenta
3, 2, 1, luego sube un cohete, explota y las chispas forman el "Feliz Año
Nuevo 2027". También trae música, pero esa igual la genera el programa:
campanitas, los pitidos de la cuenta y el ruido de la explosión. No ocupé
ningún archivo de audio.

## Para correrlo

Necesitas Python 3.10 o más nuevo. Yo lo corro así:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install pillow imageio-ffmpeg
python ano_nuevo_yecuatla.py
```

Cuando termina deja un archivo que se llama `yecuatla_2027.mp4` en la misma
carpeta. Tarda como medio minuto en generarse, es normal.

En Debian el `pip install` directo marca error porque el Python del sistema
viene protegido, por eso uso el entorno virtual. Si ya tienes ffmpeg
instalado en tu máquina, el `imageio-ffmpeg` casi ni hace falta, el programa
usa el que encuentre.

## En Colab

También dejo el cuaderno `ano_nuevo_yecuatla_colab.ipynb` por si no quieres
instalar nada. En Google Colab se sube en Archivo > Subir cuaderno y luego
Entorno de ejecución > Ejecutar todo. Ahí mismo se ve el video y al final se
descarga solo.

## Probar un solo cuadro

Si estás moviendo colores o el texto y no quieres esperar todo el video:

```bash
python ano_nuevo_yecuatla.py --frame 7.6
```

Eso guarda una imagen, `fotograma.png`, en el segundo que le pongas. El 7.6
es donde ya se lee completo el saludo.

## Cómo está hecho

Todo está en un solo archivo, `ano_nuevo_yecuatla.py`. La única librería que
ocupo es Pillow.

La escena primero se dibuja normal, con rectángulos y círculos, y después se
pasa a una cuadrícula de caracteres. Cada cuadrito lleva un fondo tenue de su
color y una letra más brillante encima. Eso lo tuve que hacer porque las
palmeras y la cruz son oscuras y contra el cielo de la tarde se perdían.

La cuenta, la explosión y las letras del saludo son partículas. Para sacar
los puntos dibujo el texto en una imagen aparte y de ahí tomo las
posiciones. Cada partícula llega a su lugar con un poco de desorden, si no
se ve muy tieso.

El editor de abajo también está dibujado a mano: la pestaña, los números de
línea, los colores y el cursor que parpadea. El código que se va escribiendo
es el mismo que corre, con los nombres reales de las funciones.

La música se arma nota por nota con ondas senoidales y un poco de ruido
filtrado para el cohete y la explosión. Al final ffmpeg mezcla el audio con
el video.

## Si quieres cambiar algo

El texto del saludo y el año están en la función `build_assets()`. Los
colores del atardecer están en `draw_scene_source()`. La duración es la
constante `DURATION`, hasta arriba del archivo, y la melodía está en
`make_music()` como una lista de notas con su tiempo.

También hay una semilla, `SEED`. Si le cambias el número, la explosión sale
diferente.

## Licencia

MIT. Úsalo, cámbialo y compártelo, nomás deja el aviso de la licencia.
