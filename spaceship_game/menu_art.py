"""Cached menu artwork and pixel-art placeholders for the two menu screens."""
from dataclasses import dataclass
from functools import lru_cache
from math import sin, tau
from pathlib import Path
import random

from PIL import Image, ImageDraw

if __package__:
    from .repair_art import read_png
else:
    from repair_art import read_png


ASSET_ROOT = Path(__file__).resolve().parent / "assets" / "menu"
SCREEN_SIZE = (240, 240)
SHIP_SIZE = (72, 50)
SHIP_ORIGIN = (84, 96)
ENGINE = (14, 35)
WARNING_SIZE = (32, 32)
WARNING_ORIGIN = (104, 21)
START_ACCENT = "#69e9df"
FAILURE_ACCENT = "#ff716c"

_rng = random.Random(29)
MENU_STARS = tuple((_rng.randrange(200), _rng.randrange(72, 155), _rng.choice((2, 4)),
                    _rng.choice(("#718fac", "#a6bdcf", "#e8f5ff"))) for _ in range(36))


@dataclass(frozen=True)
class MenuArt:
    start_background: Image.Image
    ship: Image.Image
    failure_background: Image.Image
    warning: Image.Image


def _frame(draw, accent):
    draw.polygon(((0, 0), (239, 0), (239, 239), (0, 239)),
                 outline="#0b1423", width=3)
    outline = ((23, 5), (216, 5), (234, 23), (234, 216),
               (216, 234), (23, 234), (5, 216), (5, 23), (23, 5))
    draw.line(outline, fill="#253951", width=9)
    draw.line(outline, fill="#566d87", width=2)
    for x in (15, 224):
        for y in (47, 192):
            draw.rectangle((x - 3, y - 11, x + 3, y + 11), fill="#25364c")
            draw.line((x, y - 8, x, y + 8), fill=accent, width=2)
    for x in (25, 210):
        for y in (23, 214):
            draw.rectangle((x, y, x + 4, y + 4), fill="#55708c")
            draw.point((x + 2, y + 2), fill="#a4b9cd")


def _start_background():
    image = Image.new("RGB", SCREEN_SIZE, "#080f20")
    draw = ImageDraw.Draw(image)
    for y in range(72, 157, 5):
        inset = abs(y - 117) // 2
        draw.rectangle((21 + inset, y, 218 - inset, y + 4), fill="#0d192e")
    draw.ellipse((25, 103, 81, 159), fill="#1a587d", outline="#68bddf", width=2)
    draw.ellipse((30, 106, 73, 146), fill="#246d91")
    draw.polygon(((34, 115), (42, 109), (55, 111), (59, 117), (51, 124), (51, 134),
                  (44, 134), (40, 126), (32, 126)), fill="#53ad92")
    draw.polygon(((57, 131), (69, 128), (74, 135), (67, 143), (60, 151), (55, 143)),
                 fill="#39847c")
    draw.line((35, 116, 44, 113, 52, 114), fill="#a9d6d6", width=2)
    draw.ellipse((172, 71, 209, 108), fill="#54687f", outline="#a8c5d4", width=2)
    draw.ellipse((175, 73, 202, 99), fill="#91a9bb")
    draw.ellipse((181, 78, 189, 85), fill="#61778c")
    draw.ellipse((193, 90, 200, 96), fill="#657c91")
    draw.ellipse((178, 87, 183, 91), fill="#71889a")
    _frame(draw, START_ACCENT)
    return image


def _failure_background():
    image = Image.new("RGB", SCREEN_SIZE, "#130e1b")
    draw = ImageDraw.Draw(image)
    draw.polygon(((22, 31), (217, 31), (225, 157), (206, 190),
                  (33, 190), (14, 157)), fill="#19121f", outline="#514054", width=2)
    for points in (((12, 55), (29, 65), (35, 80), (54, 90), (59, 104)),
                   ((35, 80), (25, 92), (27, 110), (18, 124)),
                   ((229, 57), (210, 68), (207, 89), (188, 99), (181, 111)),
                   ((207, 89), (216, 105), (211, 122), (219, 133)),
                   ((10, 158), (29, 163), (37, 178), (53, 182)),
                   ((229, 155), (210, 165), (202, 181), (185, 189))):
        draw.line(points, fill="#302032", width=4)
        draw.line(points, fill="#865c70")
    draw.polygon(((12, 157), (38, 178), (70, 185), (69, 227), (12, 227)),
                 fill="#263447", outline="#566780", width=2)
    draw.polygon(((227, 157), (201, 178), (169, 185), (170, 227), (227, 227)),
                 fill="#263447", outline="#566780", width=2)
    _frame(draw, FAILURE_ACCENT)
    return image


def _ship_placeholder():
    image = Image.new("RGBA", SHIP_SIZE)
    draw = ImageDraw.Draw(image)
    draw.polygon(((8, 36), (17, 28), (28, 23), (30, 13), (40, 9), (43, 17),
                  (66, 8), (61, 20), (48, 28), (43, 39), (30, 46), (31, 35),
                  (17, 43), (11, 42)), fill="#2c4461", outline="#10192b", width=2)
    draw.polygon(((13, 34), (28, 27), (36, 19), (63, 10), (58, 18), (47, 24),
                  (32, 31), (17, 39)), fill="#adc7d7")
    draw.polygon(((36, 22), (50, 16), (55, 16), (50, 21), (40, 25)), fill="#276983")
    draw.line((35, 26, 48, 20), fill="#83f5ee", width=2)
    draw.line((20, 35, 33, 29), fill="#4c7493", width=2)
    draw.line((11, 37, 16, 34), fill="#9efcf3", width=2)
    draw.point((38, 37), fill="#ffbb66")
    return image


def _warning_placeholder():
    image = Image.new("RGBA", WARNING_SIZE)
    draw = ImageDraw.Draw(image)
    triangle = ((14, 2), (17, 2), (30, 26), (30, 29), (1, 29), (1, 26))
    draw.polygon(triangle, fill="#4e202f", outline="#ff716c", width=2)
    draw.rectangle((14, 10, 17, 19), fill="#fff1e3")
    draw.rectangle((14, 22, 17, 25), fill="#fff1e3")
    return image


@lru_cache(maxsize=1)
def load_menu_art():
    start = read_png(ASSET_ROOT / "start/background.png", SCREEN_SIZE)
    ship = read_png(ASSET_ROOT / "start/spaceship.png", SHIP_SIZE)
    failure = read_png(ASSET_ROOT / "failure/background.png", SCREEN_SIZE)
    warning = read_png(ASSET_ROOT / "failure/warning_icon.png", WARNING_SIZE)
    return MenuArt(
        _start_background() if start is None else start,
        _ship_placeholder() if ship is None else ship,
        _failure_background() if failure is None else failure,
        _warning_placeholder() if warning is None else warning,
    )


def draw_start_scene(art, age):
    image = Image.new("RGB", SCREEN_SIZE, "#080f20")
    _paste(image, art.start_background, (0, 0))
    draw = ImageDraw.Draw(image)
    for x, y, speed, color in MENU_STARS:
        x = 20 + int((x - age * speed) % 200)
        # Keep moving stars clear of the planet silhouettes.
        if not ((25 <= x <= 81 and 103 <= y <= 159) or
                (172 <= x <= 209 and 71 <= y <= 108)):
            draw.point((x, y), fill=color)

    x = SHIP_ORIGIN[0]
    y = SHIP_ORIGIN[1] + round(2 * sin(tau * age / 2.4))
    engine_x, engine_y = x + ENGINE[0], y + ENGINE[1]
    length = 9 + round(4 * (1 + sin(tau * age / .4)))
    draw.polygon(((engine_x, engine_y - 3), (engine_x + 2, engine_y + 3),
                  (engine_x - length, engine_y + 7)), fill="#214e67")
    draw.line((engine_x - length + 3, engine_y + 5, engine_x, engine_y),
              fill="#61ebdf", width=2)
    _paste(image, art.ship, (x, y))
    return image


def draw_failure_scene(art, age):
    image = Image.new("RGB", SCREEN_SIZE, "#130e1b")
    _paste(image, art.failure_background, (0, 0))
    draw = ImageDraw.Draw(image)
    pulse = (1 + sin(tau * age / 1.2)) / 2
    color = (round(151 + 104 * pulse), round(40 + 64 * pulse), round(53 + 49 * pulse))
    for x in (17, 222):
        draw.line((x, 68, x, 99), fill=color, width=3)
        draw.line((x, 146, x, 169), fill=color, width=3)
    _paste(image, art.warning, WARNING_ORIGIN)
    return image


def _paste(image, source, position):
    mask = source if source.mode == "RGBA" else None
    image.paste(source, position, mask)
