#!/usr/bin/env python3
"""
Año Nuevo en Yecuatla, recreado en Python.

Arriba: la escena de Yecuatla (dos palmeras y la torre de la iglesia al
atardecer) convertida a arte ASCII a color, con cuenta regresiva, cohete,
fuegos artificiales, el saludo «Feliz Año Nuevo» formado con
partículas y música de fondo sintetizada en el mismo programa.
Abajo: un editor donde el código se va escribiendo al mismo tiempo.

Sin fotografía y sin las letras del cartel original: la escena se dibuja
por código y luego se convierte a caracteres ASCII.

Requisitos: Python 3.10+, Pillow y ffmpeg (o el paquete imageio-ffmpeg,
que es lo que se usa en Google Colab).
Uso:
    python ano_nuevo_yecuatla.py                 # genera el video MP4
    python ano_nuevo_yecuatla.py --frame 7.5     # guarda un fotograma PNG
"""

from __future__ import annotations

import argparse
import math
import random
import re
import shutil
import struct
import subprocess
import tempfile
import wave
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

# ---------------------------------------------------------------- constantes
W, H = 720, 1280          # video vertical 9:16
TOP_H = 700               # alto del panel de la animación
FPS = 24
DURATION = 12.0           # segundos
SEED = 2027

GOLD = (255, 205, 92)
WHITE = (255, 250, 235)
PALETTE = [
    (255, 205, 92),    # dorado
    (255, 120, 170),   # rosa
    (110, 220, 255),   # celeste
    (150, 255, 170),   # verde
    (200, 160, 255),   # violeta
    (255, 250, 235),   # blanco cálido
]

# Código que se ve escribiéndose en el editor (es el núcleo real del script).
CODE_LINES = [
    "# Año Nuevo en Yecuatla, en ASCII",
    "from PIL import Image, ImageDraw",
    "",
    "def main():",
    "    background = draw_ascii_yecuatla()",
    '    digits = [digit_points(n) for n in "321"]',
    "    rocket = Rocket(x=360, y=600)",
    "    burst = make_burst(rocket.target)",
    '    greeting = text_points("Feliz Año Nuevo")',
    '    year = text_points("2027")',
    "    music = make_music()",
    "",
    "    for frame in range(FPS * 12):",
    "        image = background.copy()",
    "        draw_countdown(image, digits, frame)",
    "        draw_rocket(image, rocket, frame)",
    "        draw_burst(image, burst, frame)",
    "        draw_greeting(image, greeting, year, frame)",
    "        draw_editor(image, frame)",
    "        writer.write(image)",
    "",
    '    print("¡Feliz Año Nuevo, Yecuatla!")',
]


# ------------------------------------------------------------------- fuentes
def _font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)  # type: ignore[return-value]


def _matplotlib_font(name: str) -> str:
    """Ruta de una fuente de matplotlib (viene instalada en Google Colab)."""
    try:
        import matplotlib
        return str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / name)
    except Exception:
        return ""


def mono_font(size: int) -> ImageFont.FreeTypeFont:
    return _font(
        [
            _matplotlib_font("DejaVuSansMono.ttf"),
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
            "C:/Windows/Fonts/consola.ttf",
            "/System/Library/Fonts/Menlo.ttc",
        ],
        size,
    )


def bold_font(size: int) -> ImageFont.FreeTypeFont:
    return _font(
        [
            _matplotlib_font("DejaVuSans-Bold.ttf"),
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ],
        size,
    )


# ------------------------------------------------- escena de Yecuatla (base)
def _lerp(a: tuple, b: tuple, t: float) -> tuple:
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _gradient(draw: ImageDraw.ImageDraw, y0: int, y1: int, stops: list) -> None:
    """Degradado vertical; stops = [(posición 0..1, color), ...]."""
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0)
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            if p0 <= t <= p1:
                draw.line([(0, y), (W, y)], fill=_lerp(c0, c1, (t - p0) / (p1 - p0)))
                break


def _bezier(p0, p1, p2, steps=24):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t**2 * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t**2 * p2[1]
        pts.append((x, y))
    return pts


def _draw_palm(draw: ImageDraw.ImageDraw, base_x: int, crown: tuple, reach: int):
    """Palmera en silueta: tronco curvo y frondas que caen."""
    dark = (10, 8, 16)
    trunk = _bezier((base_x, TOP_H), (base_x - 6, 480), crown, steps=30)
    draw.line(trunk, fill=dark, width=12)
    cx, cy = crown
    # Frondas: salen hacia arriba y se doblan hacia abajo, como en la foto.
    for angle_deg, length in [
        (-168, 0.95), (-150, 1.05), (-132, 1.12), (-114, 1.08), (-96, 1.0),
        (-78, 1.05), (-60, 1.12), (-42, 1.05), (-24, 0.95), (-8, 0.8),
        (-158, 0.8), (-70, 0.85), (-34, 0.82),
    ]:
        a = math.radians(angle_deg)
        L = reach * length
        mid = (cx + math.cos(a) * L * 0.55, cy + math.sin(a) * L * 0.55 - 26)
        end = (cx + math.cos(a) * L, cy + math.sin(a) * L + L * 0.42)
        draw.line(_bezier((cx, cy), mid, end), fill=dark, width=7)
    for dx, dy in [(-14, 12), (12, 14), (0, 20)]:  # cocos
        draw.ellipse([cx + dx - 11, cy + dy - 11, cx + dx + 11, cy + dy + 11], fill=dark)


def _draw_church(draw: ImageDraw.ImageDraw):
    """Torre de la iglesia de Yecuatla: cúpula a rayas, reloj, cruz y arcos."""
    dark = (14, 11, 20)
    stripe = (158, 148, 142)
    # Cuerpo de la iglesia, abajo a la derecha.
    draw.polygon([(430, TOP_H), (430, 615), (575, 545), (W, 600), (W, TOP_H)], fill=(56, 40, 60))
    draw.polygon([(415, 620), (575, 538), (W, 598), (W, 622), (575, 565), (415, 645)], fill=dark)
    # Torre.
    draw.rectangle([512, 425, 628, TOP_H], fill=dark)
    for x in (534, 558, 582, 606):  # franjas claras verticales
        draw.line([(x, 440), (x, TOP_H)], fill=stripe, width=5)
    # Cúpula.
    dome = []
    for i in range(41):
        a = math.pi + math.pi * i / 40
        dome.append((570 + math.cos(a) * 66, 432 + math.sin(a) * 132))
    draw.polygon(dome + [(636, 432), (504, 432)], fill=dark)
    for dx in (-48, -32, -16, 0, 16, 32, 48):  # rayas de la cúpula
        top_y = 432 - 132 * math.sqrt(max(0.0, 1 - (dx / 66) ** 2))
        draw.line(_bezier((570 + dx, 432), (570 + dx * 0.92, (432 + top_y) / 2),
                          (570 + dx * 0.35, top_y + 6)), fill=stripe, width=5)
    # Cruz.
    draw.line([(570, 238), (570, 302)], fill=dark, width=7)
    draw.line([(548, 262), (592, 262)], fill=dark, width=7)
    # Reloj.
    draw.ellipse([544, 420, 596, 472], fill=(224, 214, 192))
    draw.line([(570, 446), (570, 428)], fill=dark, width=5)
    draw.line([(570, 446), (584, 454)], fill=dark, width=5)
    # Arcos de las campanas, con luz del atardecer.
    for x0 in (528, 582):
        draw.pieslice([x0, 498, x0 + 30, 540], 180, 360, fill=(217, 138, 74))
        draw.rectangle([x0, 518, x0 + 30, 568], fill=(217, 138, 74))
        draw.ellipse([x0 + 7, 522, x0 + 23, 548], fill=dark)  # campana
    # Puerta con arco.
    draw.pieslice([542, 612, 598, 668], 180, 360, fill=(122, 44, 52))
    draw.rectangle([542, 640, 598, TOP_H], fill=(58, 30, 38))


def _draw_town(draw: ImageDraw.ImageDraw):
    """Casas del pueblo abajo a la izquierda, con ventanitas encendidas."""
    rng = random.Random(SEED)
    x = -10
    while x < 440:
        bw = rng.randint(55, 95)
        top = rng.randint(578, 628)
        draw.rectangle([x, top, x + bw, TOP_H], fill=(62, 45, 68))
        draw.rectangle([x - 3, top - 8, x + bw + 3, top], fill=(42, 31, 52))
        for _ in range(rng.randint(2, 5)):
            wx = rng.randint(x + 8, max(x + 9, x + bw - 18))
            wy = rng.randint(top + 16, TOP_H - 26)
            draw.rectangle([wx, wy, wx + 9, wy + 12], fill=(247, 200, 115))
        x += bw + rng.randint(2, 10)


def draw_scene() -> Image.Image:
    """Dibuja la escena (sin foto, sin letras) que luego pasa a ASCII."""
    img = Image.new("RGB", (W, TOP_H))
    draw = ImageDraw.Draw(img)
    _gradient(draw, 0, 545, [
        (0.0, (56, 45, 92)), (0.35, (112, 66, 108)), (0.62, (186, 92, 100)),
        (0.85, (226, 122, 58)), (1.0, (246, 168, 72)),
    ])
    _gradient(draw, 545, TOP_H, [(0.0, (64, 40, 52)), (1.0, (22, 15, 28))])
    # Sierra lejana y cerro de la derecha.
    draw.polygon([(0, 528), (110, 492), (230, 520), (350, 496), (470, 530),
                  (560, 512), (W, 540), (W, 560), (0, 560)], fill=(96, 60, 92))
    draw.polygon([(455, TOP_H), (520, 535), (625, 462), (W, 432), (W, TOP_H)],
                 fill=(42, 30, 48))
    _draw_town(draw)
    _draw_church(draw)
    _draw_palm(draw, 185, (142, 282), reach=152)
    _draw_palm(draw, 320, (310, 250), reach=134)
    return img


def draw_ascii_yecuatla() -> Image.Image:
    """Convierte la escena a arte ASCII a color sobre fondo casi negro."""
    scene = draw_scene()
    cols, rows = 90, 58
    cell_w, cell_h = W // cols, TOP_H // rows
    small = scene.resize((cols, rows), Image.BOX)
    ramp = " .:-=+*#%@"
    font = mono_font(13)
    img = Image.new("RGB", (W, H), (8, 7, 14))
    draw = ImageDraw.Draw(img)
    px = small.load()
    for r in range(rows):
        for c in range(cols):
            color = px[c, r]
            lum = (0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]) / 255
            char = ramp[min(len(ramp) - 1, int(lum * len(ramp) * 1.25))]
            # Fondo tenue de la celda + carácter brillante: así las palmeras
            # y la torre se leen como silueta contra el atardecer.
            draw.rectangle([c * cell_w, r * cell_h, (c + 1) * cell_w, (r + 1) * cell_h],
                           fill=tuple(int(v * 0.42) for v in color))
            if char != " ":
                draw.text((c * cell_w, r * cell_h - 1), char, font=font,
                          fill=tuple(min(255, int(v * 1.3)) for v in color))
    return img


# ------------------------------------------------------- puntos de partículas
def _sample_mask(mask: Image.Image, max_points: int, rng: random.Random):
    pts = [(x, y) for y in range(mask.height) for x in range(mask.width)
           if mask.getpixel((x, y)) > 128]
    rng.shuffle(pts)
    return pts[:max_points]


def digit_points(digit: str):
    """Puntos que forman un dígito grande de la cuenta regresiva."""
    rng = random.Random(SEED + int(digit))
    mask = Image.new("L", (W, TOP_H), 0)
    d = ImageDraw.Draw(mask)
    font = bold_font(210)
    box = d.textbbox((0, 0), digit, font=font)
    d.text(((W - (box[2] - box[0])) / 2 - box[0], 150 - box[1]), digit, font=font, fill=255)
    return _sample_mask(mask, 750, rng)


def text_points(text: str, size: int = 64, y: int = 215, max_points: int = 1100):
    """Puntos que forman una línea de texto con partículas."""
    rng = random.Random(SEED + len(text) * 7 + size)
    mask = Image.new("L", (W, TOP_H), 0)
    d = ImageDraw.Draw(mask)
    font = bold_font(size)
    box = d.textbbox((0, 0), text, font=font)
    d.text(((W - (box[2] - box[0])) / 2 - box[0], y - box[1]), text, font=font, fill=255)
    return _sample_mask(mask, max_points, rng)


class Rocket:
    def __init__(self, x: int, y: int):
        self.x, self.y = x, y
        self.target = (x, 205)
        self.t0, self.t1 = 3.9, 4.7  # segundos: despegue y explosión

    def position(self, t: float):
        p = (t - self.t0) / (self.t1 - self.t0)
        ease = 1 - (1 - p) ** 2
        return (self.x + math.sin(p * 9) * 4, self.y + (self.target[1] - self.y) * ease)


def make_burst(center, count=950, speed=330, t0=4.7, seed=SEED):
    """Partículas de una explosión: ángulo, velocidad, color y tamaño."""
    rng = random.Random(seed)
    parts = []
    for _ in range(count):
        angle = rng.uniform(0, math.tau)
        v = speed * (0.12 + 0.88 * rng.random() ** 1.4)
        parts.append((angle, v, rng.choice(PALETTE), rng.uniform(1.6, 3.4),
                      rng.uniform(0.85, 1.15)))
    return {"center": center, "t0": t0, "parts": parts}


# ------------------------------------------------------------- dibujo por fase
def _scale(color, k):
    return tuple(max(0, min(255, int(c * k))) for c in color)


def _glow_points(img: Image.Image, points, radius=3, blur=7):
    """Dibuja puntos con resplandor: capa borrosa sumada a la imagen."""
    if not points:
        return img
    overlay = Image.new("RGB", (W, TOP_H), (0, 0, 0))
    d = ImageDraw.Draw(overlay)
    for x, y, color in points:
        d.ellipse([x - radius, y - radius, x + radius, y + radius], fill=color)
    blurred = overlay.filter(ImageFilter.GaussianBlur(blur))
    top = ImageChops.screen(img.crop((0, 0, W, TOP_H)), blurred)
    img.paste(top, (0, 0))
    d = ImageDraw.Draw(img)
    for x, y, color in points:
        d.ellipse([x - 1.6, y - 1.6, x + 1.6, y + 1.6], fill=_scale(color, 1.15))
    return img


def draw_stars(img, t):
    rng = random.Random(SEED)
    d = ImageDraw.Draw(img)
    for _ in range(90):
        x, y = rng.uniform(0, W), rng.uniform(0, 330)
        tw = 0.35 + 0.65 * abs(math.sin(t * 1.7 + x))
        c = _scale((255, 244, 214), tw * (1 - y / 420))
        d.point((x, y), fill=c)
        if tw > 0.92:
            d.line([(x - 3, y), (x + 3, y)], fill=c)
            d.line([(x, y - 3), (x, y + 3)], fill=c)
    return img


def draw_countdown(img, digits, t):
    """3, 2, 1 formados con partículas doradas (0.6 s a 3.9 s)."""
    if not (0.6 <= t < 3.9):
        return img
    idx = int((t - 0.6) / 1.1)
    local = (t - 0.6) - idx * 1.1
    rng = random.Random(SEED + idx * 31)
    points = []
    for x, y in digits[idx]:
        # Llegan dispersas, se juntan, brillan y se deshacen.
        spread = max(0.0, 1 - local / 0.35) + max(0.0, (local - 0.85) / 0.25)
        ox, oy = rng.uniform(-70, 70) * spread, rng.uniform(-50, 50) * spread
        jitter = math.sin(t * 9 + x * 0.4 + y) * 1.2
        fade = min(1.0, local / 0.2) * (1 - max(0.0, (local - 0.9) / 0.2))
        color = _scale(GOLD if rng.random() < 0.8 else WHITE, fade)
        points.append((x + ox + jitter, y + oy, color))
    return _glow_points(img, points, radius=3)


def draw_rocket(img, rocket, t):
    if not (rocket.t0 <= t < rocket.t1):
        return img
    x, y = rocket.position(t)
    rng = random.Random(int(t * FPS) * 7 + 3)
    points = [(x, y, WHITE)]
    for i in range(46):  # estela de chispas que caen
        back = i / 46
        points.append((
            x + rng.uniform(-7, 7) * back,
            y + back * 150 + rng.uniform(0, 14),
            _scale(GOLD if i % 3 else (255, 140, 60), 1 - back),
        ))
    return _glow_points(img, points, radius=3)


def _burst_points(burst, t):
    dt = t - burst["t0"]
    if dt < 0 or dt > 2.6:
        return []
    cx, cy = burst["center"]
    points = []
    for angle, v, color, size, life in burst["parts"]:
        drag = (1 - math.exp(-1.15 * dt)) / 1.15
        x = cx + math.cos(angle) * v * drag
        y = cy + math.sin(angle) * v * drag + 95 * dt * dt  # gravedad
        fade = max(0.0, 1 - dt / (2.3 * life))
        if fade > 0.03:
            points.append((x, y, _scale(color, fade)))
    return points


def draw_burst(img, burst, satellites, t):
    points = _burst_points(burst, t)
    dt = t - burst["t0"]
    if 0 <= dt < 0.55:  # destello del centro
        cx, cy = burst["center"]
        rng = random.Random(SEED + 7)
        for _ in range(130):
            a, r = rng.uniform(0, math.tau), rng.uniform(0, 46) * (0.4 + dt)
            points.append((cx + math.cos(a) * r, cy + math.sin(a) * r,
                           _scale(WHITE, 1 - dt / 0.55)))
    for sat in satellites:
        points += _burst_points(sat, t)
    if points:
        img = _glow_points(img, points, radius=3)
    return img


def draw_greeting(img, greeting, year, t):
    """'Feliz Año Nuevo' y '2027' con partículas (6.0 s a 10.4 s)."""
    if not (6.0 <= t < 10.4):
        return img
    rng = random.Random(SEED + 99)
    points = []
    for targets, base_color in [(greeting, WHITE), (year, GOLD)]:
        for x, y in targets:
            if t < 6.9:  # convergen desde la explosión
                p = (t - 6.0) / 0.9
                ease = 1 - (1 - p) ** 3
                sx, sy = 360 + rng.uniform(-260, 260), 205 + rng.uniform(-120, 160)
                px, py = sx + (x - sx) * ease, sy + (y - sy) * ease
                fade = p
            elif t < 8.7:  # se quedan brillando
                px = x + math.sin(t * 7 + x * 0.35 + y) * 1.1
                py = y + math.cos(t * 6 + y * 0.4) * 1.1
                fade = 1.0
            else:  # caen con gravedad y se apagan
                dt = t - 8.7
                px = x + rng.uniform(-14, 14) * dt
                py = y + 150 * dt * dt
                fade = max(0.0, 1 - dt / 1.6)
            color = base_color if rng.random() < 0.75 else rng.choice(PALETTE)
            points.append((px, py, _scale(color, fade)))
    return _glow_points(img, points, radius=2, blur=4)


# -------------------------------------------------------------------- editor
KEYWORDS = {"from", "import", "def", "for", "in", "return", "print", "range"}
TOKEN_RE = re.compile(
    r'(?P<comment>#.*)|(?P<string>"[^"]*"?)|(?P<number>\b\d+\b)|'
    r"(?P<name>[A-Za-z_][A-Za-z0-9_]*)|(?P<other>.)"
)


def _draw_code_line(draw, x, y, line, font):
    colors = {"comment": (110, 118, 135), "string": (165, 214, 140),
              "number": (255, 171, 92), "keyword": (199, 146, 234),
              "func": (130, 200, 255), "plain": (222, 226, 238)}
    cx = x
    char_w = draw.textlength("M", font=font)
    for m in TOKEN_RE.finditer(line):
        kind = m.lastgroup
        text = m.group()
        if kind == "name":
            kind = "keyword" if text in KEYWORDS else (
                "func" if line[m.end():m.end() + 1] == "(" else "plain")
        elif kind == "other":
            kind = "plain"
        draw.text((cx, y), text, font=font, fill=colors[kind])
        cx += char_w * len(text)
    return cx


def draw_editor(img, t):
    """Panel inferior: editor oscuro con el código escribiéndose."""
    d = ImageDraw.Draw(img)
    top = TOP_H
    d.rectangle([0, top, W, H], fill=(13, 17, 26))
    d.rectangle([0, top, W, top + 48], fill=(22, 27, 40))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([18 + i * 26, top + 16, 34 + i * 26, top + 32], fill=c)
    d.rounded_rectangle([112, top + 8, 372, top + 42], radius=8, fill=(13, 17, 26))
    d.text((128, top + 15), "ano_nuevo_yecuatla.py", font=mono_font(17), fill=(200, 208, 224))

    # Cuánto código va escrito según el tiempo.
    total_chars = sum(len(line) + 1 for line in CODE_LINES)
    shown = int(total_chars * min(1.0, max(0.0, (t - 0.3) / 10.6)))
    lines, remaining = [], shown
    for line in CODE_LINES:
        take = max(0, min(len(line), remaining))
        lines.append(line[:take])
        remaining -= len(line) + 1
        if remaining < 0:
            break
    current = len(lines) - 1

    font = mono_font(20)
    line_h, first_y = 30, top + 62
    max_visible = 15
    start = max(0, current - max_visible + 1)
    cursor_x = 78
    for i, line in enumerate(lines[start:], start=start):
        y = first_y + (i - start) * line_h
        d.text((34, y), str(i + 1).rjust(2), font=font, fill=(92, 102, 124))
        end_x = _draw_code_line(d, 78, y, line, font)
        if i == current:
            cursor_x = end_x
            if int(t * 2) % 2 == 0:  # cursor parpadeante
                d.rectangle([cursor_x + 2, y + 2, cursor_x + 12, y + 22],
                            fill=(255, 205, 92))
    # Barra de estado.
    d.rectangle([0, H - 34, W, H], fill=(38, 32, 74))
    col = len(lines[current]) + 1 if lines else 1
    d.text((16, H - 27), f"Python 3.12   Ln {current + 1}, Col {col}   UTF-8",
           font=mono_font(15), fill=(226, 222, 255))
    return img



# --------------------------------------------------------------------- música
def make_music() -> Path:
    """Música de fondo sintetizada: campanitas, cuenta, cohete y explosión.

    Melodía original generada con ondas senoidales, sin archivos externos.
    Devuelve la ruta de un WAV temporal listo para mezclar con el video.
    """
    sr = 44100
    total = int(sr * DURATION)
    buf = [[0.0, 0.0] for _ in range(total)]
    rng = random.Random(SEED + 2027)

    def freq(midi):
        return 440.0 * 2 ** ((midi - 69) / 12)

    def note(start, midi, dur, amp=0.22, pan=0.0):
        """Nota tipo campanita/marimba con armónicos y caída suave."""
        f = freq(midi)
        i0, n = int(start * sr), int(dur * sr)
        left, right = math.sqrt((1 - pan) / 2), math.sqrt((1 + pan) / 2)
        for i in range(n):
            if i0 + i >= total:
                break
            t = i / sr
            env = min(1.0, t / 0.012) * math.exp(-3.2 * t / dur)
            v = (math.sin(math.tau * f * t)
                 + 0.45 * math.sin(math.tau * f * 2 * t)
                 + 0.16 * math.sin(math.tau * f * 3 * t)) * amp * env
            buf[i0 + i][0] += v * left
            buf[i0 + i][1] += v * right

    def noise(start, dur, amp, lowpass=0.18):
        """Ruido filtrado: sirve para el cohete, la explosión y el shaker."""
        i0, n = int(start * sr), int(dur * sr)
        last = 0.0
        for i in range(n):
            if i0 + i >= total:
                break
            last += lowpass * (rng.uniform(-1, 1) - last)
            env = math.exp(-2.6 * i / n)
            buf[i0 + i][0] += last * amp * env
            buf[i0 + i][1] += last * amp * env

    # Introducción suave mientras aparece la escena.
    for i, midi in enumerate([72, 76, 79, 76, 81, 79, 76, 74]):
        note(i * 0.5, midi, 0.55, amp=0.10, pan=-0.3 + 0.08 * i)
    # Pitidos de la cuenta 3, 2, 1.
    for start, midi in [(0.6, 88), (1.7, 88), (2.8, 93)]:
        note(start, midi, 0.32, amp=0.20)
    # Cohete que sube: barrido de frecuencia y ruido.
    i0, n = int(3.9 * sr), int(0.8 * sr)
    phase = 0.0
    for i in range(n):
        f = 380 * (4.2 ** (i / n))
        phase += math.tau * f / sr
        v = math.sin(phase) * 0.07 * (i / n)
        buf[i0 + i][0] += v
        buf[i0 + i][1] += v
    noise(3.9, 0.8, amp=0.35, lowpass=0.08)
    # Explosión.
    noise(4.7, 1.5, amp=1.15, lowpass=0.10)
    note(4.7, 36, 1.1, amp=0.42)

    # Celebración: melodía original de campanitas sobre C - G - Am - F.
    melody = [
        (4.7, 76), (4.95, 79), (5.2, 84), (5.45, 79),
        (5.7, 81), (5.95, 79), (6.2, 76), (6.45, 74),
        (6.7, 74), (6.95, 79), (7.2, 83), (7.45, 79),
        (7.7, 81), (7.95, 83), (8.2, 86), (8.45, 83),
        (8.7, 84), (8.95, 83), (9.2, 81), (9.45, 76),
        (9.7, 81), (9.95, 84), (10.2, 83), (10.45, 81),
        (10.7, 81), (10.95, 79), (11.2, 76), (11.45, 74),
    ]
    for start, midi in melody:
        note(start, midi, 0.42, amp=0.20, pan=0.25 * math.sin(start * 2))
    for start, root in [(4.7, 48), (6.7, 43), (8.7, 45), (10.7, 41)]:
        note(start, root, 1.9, amp=0.20)               # bajo
        for interval in (12, 16, 19):                  # acorde suave
            note(start, root + interval, 1.9, amp=0.055)
    for i in range(28):                                # shaker festivo
        noise(4.7 + i * 0.25, 0.05, amp=0.10, lowpass=0.85)
    for midi in (72, 76, 79, 84):                      # acorde final
        note(11.55, midi, 0.45, amp=0.16)

    peak = max(max(abs(l), abs(r)) for l, r in buf) or 1.0
    gain = 0.89 / peak
    fd, name = tempfile.mkstemp(suffix=".wav")
    with wave.open(name, "wb") as wav:
        wav.setnchannels(2)
        wav.setsampwidth(2)
        wav.setframerate(sr)
        frames = bytearray()
        for i, (l, r) in enumerate(buf):
            fade = min(1.0, (total - i) / (0.35 * sr))
            frames += struct.pack("<hh",
                                  int(max(-1, min(1, l * gain * fade)) * 32767),
                                  int(max(-1, min(1, r * gain * fade)) * 32767))
        wav.writeframes(bytes(frames))
    return Path(name)


# --------------------------------------------------------------------- video
class Writer:
    """Escribe fotogramas a un MP4 usando ffmpeg."""

    def __init__(self, path: Path, audio: Path | None = None):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            try:
                import imageio_ffmpeg
                ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            except Exception:
                sys.exit("Falta ffmpeg: instálalo o instala el paquete "
                         "imageio-ffmpeg (pip install imageio-ffmpeg).")
        cmd = [ffmpeg, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
        if audio is not None:
            cmd += ["-i", str(audio), "-map", "0:v", "-map", "1:a",
                    "-c:a", "aac", "-b:a", "160k", "-shortest"]
        else:
            cmd += ["-an"]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-crf", "19", "-movflags", "+faststart", str(path)]
        self.proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def write(self, image: Image.Image):
        self.proc.stdin.write(image.tobytes())

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()


def build_assets():
    background = draw_ascii_yecuatla()
    digits = [digit_points(n) for n in "321"]
    rocket = Rocket(x=360, y=600)
    burst = make_burst(rocket.target)
    satellites = [
        make_burst((150, 150), count=170, speed=150, t0=5.25, seed=SEED + 1),
        make_burst((585, 135), count=170, speed=150, t0=5.55, seed=SEED + 2),
        make_burst((120, 300), count=140, speed=125, t0=6.5, seed=SEED + 3),
        make_burst((610, 300), count=140, speed=125, t0=7.5, seed=SEED + 4),
        make_burst((205, 165), count=150, speed=140, t0=10.6, seed=SEED + 5),
        make_burst((520, 180), count=150, speed=140, t0=11.15, seed=SEED + 6),
    ]
    greeting = text_points("Feliz Año Nuevo", size=62, y=215, max_points=1700)
    year = text_points("2027", size=96, y=315, max_points=1150)
    return background, digits, rocket, burst, satellites, greeting, year


def render_frame(assets, t: float) -> Image.Image:
    background, digits, rocket, burst, satellites, greeting, year = assets
    image = background.copy()
    image = draw_stars(image, t)
    image = draw_countdown(image, digits, t)
    image = draw_rocket(image, rocket, t)
    image = draw_burst(image, burst, satellites, t)
    image = draw_greeting(image, greeting, year, t)
    image = draw_editor(image, t)
    return image


def main():
    parser = argparse.ArgumentParser(description="Año Nuevo en Yecuatla en ASCII")
    parser.add_argument("--output", default="yecuatla_2027.mp4")
    parser.add_argument("--frame", type=float, default=None,
                        help="guardar solo el fotograma de ese segundo como PNG")
    args = parser.parse_args()

    assets = build_assets()
    here = Path(__file__).resolve().parent
    if args.frame is not None:
        out = here / f"fotograma_{args.frame:.1f}s.png"
        render_frame(assets, args.frame).save(out)
        print(f"Fotograma guardado: {out}")
        return

    out = Path(args.output)
    if not out.is_absolute():
        out = here / out
    music = make_music()
    writer = Writer(out, audio=music)
    for frame in range(int(FPS * DURATION)):
        writer.write(render_frame(assets, frame / FPS))
    writer.close()
    music.unlink(missing_ok=True)
    print(f"¡Feliz Año Nuevo, Yecuatla! Video guardado: {out}")


if __name__ == "__main__":
    main()
