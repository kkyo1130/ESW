"""Cached art and timed motion for the lunar landing."""
from functools import lru_cache
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw

if __package__:
    from . import config
    from .interior_art import load_interior_art
    from .menu_art import _frame, _paste, SCREEN_SIZE, START_ACCENT
    from .repair_art import read_png
else:
    import config
    from interior_art import load_interior_art
    from menu_art import _frame, _paste, SCREEN_SIZE, START_ACCENT
    from repair_art import read_png


ASSET_ROOT = Path(__file__).resolve().parent / "assets" / "menu" / "success"
SHIP_SIZE = (82, 64)
ASTRONAUT_SIZE = (32, 48)
WALK_FRAMES = 4
SHIP_START = (54, 18)
SHIP_REST = (54, 92)
ENGINE = (41, 60)
TOUCHDOWN = 2.0
EXIT_AT = 2.36
WALK_AT = 2.56
VICTORY_AT = 3.52
RESULTS_AT = 3.72
ASTRONAUT_START = (119, 108)
ASTRONAUT_END = (157, 108)


def _background():
    image = Image.new("RGB", SCREEN_SIZE, "#080f21")
    draw = ImageDraw.Draw(image)
    rng = Random(23)
    for _ in range(65):
        x, y = rng.randrange(12, 228), rng.randrange(12, 145)
        draw.point((x, y), fill=rng.choice(("#395878", "#6a87a4", "#adccd7")))
    draw.ellipse((171, 58, 211, 98), fill="#235986", outline="#78b4d5", width=2)
    draw.polygon(((176, 69), (187, 63), (193, 66), (190, 74), (183, 79),
                  (181, 85), (175, 81)), fill="#53a490")
    draw.polygon(((198, 76), (206, 77), (205, 86), (194, 93), (191, 87)),
                 fill="#398782")
    draw.line((175, 76, 184, 72, 193, 73), fill="#b3dbe4")
    draw.polygon(((8, 135), (25, 126), (48, 128), (68, 135), (93, 132),
                  (121, 135), (154, 126), (187, 133), (210, 124), (231, 131),
                  (231, 175), (8, 175)), fill="#394456")
    draw.polygon(((8, 146), (32, 141), (64, 138), (120, 140), (146, 138),
                  (186, 142), (231, 140), (231, 173), (8, 173)), fill="#566478")
    for bounds in ((22, 147, 64, 160), (167, 151, 202, 163), (199, 139, 225, 147)):
        draw.ellipse(bounds, fill="#3b4659", outline="#8a95a4")
    for _ in range(50):
        x, y = rng.randrange(12, 228), rng.randrange(139, 166)
        draw.point((x, y), fill=rng.choice(("#354358", "#748296", "#68798f")))
    draw.rectangle((9, 166, 230, 226), fill="#0d1a2a")
    draw.line((12, 166, 227, 166), fill="#62819a")
    _frame(draw, START_ACCENT)
    return image


def _ship():
    image = Image.new("RGBA", SHIP_SIZE)
    draw = ImageDraw.Draw(image)
    draw.line((16, 41, 8, 60, 23, 60), fill="#99b6c7", width=3)
    draw.line((64, 41, 74, 60, 59, 60), fill="#99b6c7", width=3)
    draw.rectangle((5, 60, 23, 63), fill="#344c67")
    draw.rectangle((58, 60, 77, 63), fill="#344c67")
    draw.polygon(((12, 42), (17, 19), (30, 5), (49, 4), (62, 16), (70, 42),
                  (56, 51), (24, 51)), fill="#38536e", outline="#98b8cb", width=2)
    draw.polygon(((20, 32), (24, 19), (33, 9), (47, 9), (57, 17), (62, 32)),
                 fill="#b5ccd6", outline="#e2eced")
    draw.polygon(((26, 28), (30, 18), (50, 18), (55, 28)),
                 fill="#19617b", outline="#7ef1ea")
    draw.line((18, 35, 64, 35), fill="#6585a1", width=2)
    draw.rectangle((53, 36, 63, 47), fill="#152c45", outline="#b4d1d8")
    draw.line((58, 47, 63, 56), fill="#86a6ba", width=2)
    draw.rectangle((34, 49, 48, 60), fill="#122840", outline="#58758a")
    draw.rectangle((19, 39, 24, 41), fill="#ffb967")
    return image


def _victory_pose(front):
    image = front.copy()
    draw = ImageDraw.Draw(image)
    draw.line((23, 31, 29, 24, 29, 13), fill="#2e4d68", width=6)
    draw.line((23, 29, 28, 23, 28, 13), fill="#edf6f5", width=4)
    draw.rectangle((26, 10, 31, 14), fill="#cfe8ef")
    return image


@lru_cache(maxsize=1)
def load_success_art():
    background = read_png(ASSET_ROOT / "background.png", SCREEN_SIZE)
    ship = read_png(ASSET_ROOT / "spaceship.png", SHIP_SIZE)
    idle = read_png(ASSET_ROOT / "astronaut_idle.png", ASTRONAUT_SIZE)
    width, height = ASTRONAUT_SIZE
    sheet = read_png(ASSET_ROOT / "astronaut_walk.png", (width * WALK_FRAMES, height))
    victory = read_png(ASSET_ROOT / "astronaut_victory.png", ASTRONAUT_SIZE)
    if idle is None or sheet is None or victory is None:
        interior = load_interior_art(config.INTERIOR_MAP_SIZE)
        if idle is None:
            idle = interior.idle["right"].resize(ASTRONAUT_SIZE, Image.Resampling.NEAREST)
        if victory is None:
            front = interior.idle["down"].resize(ASTRONAUT_SIZE, Image.Resampling.NEAREST)
            victory = _victory_pose(front)
    if sheet is None:
        walk = tuple(frame.resize(ASTRONAUT_SIZE, Image.Resampling.NEAREST)
                     for frame in interior.walking["right"])
    else:
        walk = tuple(sheet.crop((i * width, 0, (i + 1) * width, height))
                     for i in range(WALK_FRAMES))
    return (_background() if background is None else background,
            _ship() if ship is None else ship, idle, walk, victory)


def draw_landing(age):
    background, ship, idle, walk, victory = load_success_art()
    image = Image.new("RGB", SCREEN_SIZE, "#080f21")
    _paste(image, background, (0, 0))
    draw = ImageDraw.Draw(image)
    approach = min(1, age / TOUCHDOWN)
    x = SHIP_REST[0]
    y = SHIP_START[1] + round((SHIP_REST[1] - SHIP_START[1]) * (2 - approach) * approach)
    engine_x, engine_y = x + ENGINE[0], y + ENGINE[1]
    if age < TOUCHDOWN:
        length = 8 + int(age * 24) % 6
        draw.polygon(((engine_x - 6, engine_y), (engine_x + 6, engine_y),
                      (engine_x, engine_y + length)), fill="#499fc4")
        draw.polygon(((engine_x - 3, engine_y), (engine_x + 3, engine_y),
                      (engine_x, engine_y + length - 3)), fill="#d1fff2")
    elif age < TOUCHDOWN + .68:
        delta = age - TOUCHDOWN
        ground = SHIP_REST[1] + SHIP_SIZE[1] - 1
        for index in range(18):
            dx = (index % 9 + 1) * (3 + delta * 6) * (-1 if index < 9 else 1)
            px = engine_x + round(dx)
            py = ground - 2 + index % 4 - round((index % 3 + 1) * delta * 4)
            size = 2 if delta < .35 else 1
            color = "#adb6bb" if delta < .4 else "#73808f"
            draw.rectangle((px, py, px + size, py + 1), fill=color)
    _paste(image, ship, (x, y))

    if age >= VICTORY_AT:
        _paste(image, victory, ASTRONAUT_END)
    elif age >= WALK_AT:
        elapsed = age - WALK_AT
        left = ASTRONAUT_START[0] + round((ASTRONAUT_END[0] - ASTRONAUT_START[0])
                                         * elapsed / (VICTORY_AT - WALK_AT))
        _paste(image, walk[int(elapsed * 8) % len(walk)], (left, ASTRONAUT_START[1]))
    elif age >= EXIT_AT:
        _paste(image, idle, ASTRONAUT_START)
    return image
