import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WIDTH = HEIGHT = 240
HUD_HEIGHT = 46
CONTENT_BOX = (0, HUD_HEIGHT, WIDTH, HEIGHT)
SHIP_START = 38
SHIP_END = 200

FONTS = {}

def _font(size):
    if size not in FONTS:
        try:
            FONTS[size] = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
        except OSError:
            FONTS[size] = ImageFont.load_default()
    return FONTS[size]


def _text(draw, xy, text, size=12, fill="white", centered=False):
    font = _font(size)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    x, y = xy
    if centered:
        x -= (right - left) / 2
    draw.text((x - left, y - top), text, font=font, fill=fill)


def _heart(draw, x, y):
    draw.ellipse((x, y, x + 6, y + 6), fill="#ff607a")
    draw.ellipse((x + 5, y, x + 11, y + 6), fill="#ff607a")
    draw.polygon(((x, y + 3), (x + 11, y + 3), (x + 6, y + 12)), fill="#ff607a")


def ship_position(progress):
    if progress < 0:
        progress = 0
    if progress > 1:
        progress = 1
    return SHIP_START + (SHIP_END - SHIP_START) * progress


def format_remaining(seconds):
    minutes = seconds // 60
    seconds = seconds % 60
    return f"{minutes:02d}:{seconds:02d}"


def draw_hud(state):
    image = Image.new("RGB", (WIDTH, HUD_HEIGHT), "#101a30")
    draw = ImageDraw.Draw(image)
    _text(draw, (8, 5), f"TIME {format_remaining(state.remaining_seconds)}", size=13)
    for index in range(min(state.health, state.max_health)):
        _heart(draw, 155 + index * 15, 5)
    draw.line((26, 33, 213, 33), fill="#405672")

    draw.ellipse((8, 24, 26, 42), fill="#247ed1", outline="#83d4ff")
    draw.polygon(((12, 28), (19, 28), (22, 32), (17, 36), (18, 41),
                  (13, 39), (14, 34)), fill="#54bd89")
    draw.ellipse((213, 25, 229, 41), fill="#d0d5de", outline="#f4f5ff")
    draw.ellipse((216, 30, 220, 34), fill="#929cad")
    draw.ellipse((222, 36, 225, 39), fill="#929cad")
    x, y = ship_position(state.progress), 33
    draw.polygon(((x - 7, y - 3), (x - 11, y), (x - 7, y + 3)), fill="#ffb84d")
    draw.polygon(((x - 5, y - 3), (x - 7, y - 7), (x + 2, y - 3)), fill="#ec637d")
    draw.polygon(((x - 5, y + 3), (x - 7, y + 7), (x + 2, y + 3)), fill="#ec637d")
    draw.rectangle((x - 6, y - 3, x + 3, y + 3), fill="#e3edf6")
    draw.polygon(((x + 3, y - 3), (x + 9, y), (x + 3, y + 3)), fill="#ec637d")
    draw.ellipse((x - 2, y - 2, x + 1, y + 1), fill="#4fcbe8")
    draw.line((0, HUD_HEIGHT - 1, 239, HUD_HEIGHT - 1), fill="#405672")
    return image


BACKGROUND_PATH = Path(__file__).resolve().parent / "assets" / "cockpit.png"
BACKGROUND = None

WINDOW_MASK = Image.new("L", (WIDTH, HEIGHT), 0)
mask_draw = ImageDraw.Draw(WINDOW_MASK)
mask_draw.polygon(((25, 47), (213, 47), (231, 120), (214, 184),
                   (204, 195), (35, 195), (26, 185), (9, 122)), fill=255)
mask_draw.ellipse((181, 47, 215, 80), fill=0)
mask_draw.polygon(((5, 125), (36, 127), (62, 142), (82, 166),
                   (94, 196), (5, 196)), fill=0)

random_generator = random.Random(17)
STARS = []
for index in range(33):
    x = random_generator.randrange(222)
    y = random_generator.randrange(149)
    speed = random_generator.choice((1.5, 2.5, 4.0))
    color = random_generator.choice(("#7288aa", "#b8d5ec", "#ffffff"))
    STARS.append((x, y, speed, color))


def draw_moving_stars(image, animation_seconds):
    overlay = image.copy()
    draw = ImageDraw.Draw(overlay)
    for x, y, speed, color in STARS:
        star_x = 9 + int((x - animation_seconds * speed * 0.7) % 222)
        star_y = 47 + int((y + animation_seconds * speed) % 149)
        draw.rectangle((star_x, star_y, star_x + 1, star_y + 1), fill=color)
    image.paste(overlay, (0, 0), WINDOW_MASK)


def draw_main_screen(state, animation_seconds=0.0):
    global BACKGROUND

    if BACKGROUND is None:
        with Image.open(BACKGROUND_PATH) as original:
            BACKGROUND = original.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)

    image = BACKGROUND.copy()
    draw_moving_stars(image, animation_seconds)
    image.paste(draw_hud(state), (0, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle((91, 222, 149, 239), fill="#101a2a")
    _text(draw, (120, 226), "B: EXIT", size=10, centered=True, fill="#c5d9ec")
    return image
