"""Cached interior artwork and world-to-viewport rendering."""
from dataclasses import dataclass
from functools import lru_cache
import math
from pathlib import Path

from PIL import Image, ImageDraw

if __package__:
    from . import config
    from .interior import DESIGN_SIZE, DIRECTIONS, VIEW_SIZE, get_layout
    from .minigames import Fault
    from .repair_art import read_png
else:
    import config
    from interior import DESIGN_SIZE, DIRECTIONS, VIEW_SIZE, get_layout
    from minigames import Fault
    from repair_art import read_png

ASSET_ROOT = Path(__file__).resolve().parent / "assets" / "interior"
SPRITE_SIZE = (16, 24)


@dataclass(frozen=True)
class InteriorArt:
    room: Image.Image
    idle: dict
    walking: dict
    warning_light: Image.Image
    normal_light: Image.Image
    arrows: tuple


def _fallback_room():
    layout = get_layout((DESIGN_SIZE, DESIGN_SIZE))
    image = Image.new("RGB", layout.size, "#10182d")
    draw = ImageDraw.Draw(image)
    draw.rectangle((3, 3, 356, 356), outline="#465a7d", width=4)
    draw.rectangle((13, 13, 346, 346), fill="#23334b", outline="#7485a5", width=2)
    for offset in range(32, 343, 32):
        draw.line((15, offset, 344, offset), fill="#293b53")
        draw.line((offset, 15, offset, 344), fill="#293b53")
    for x in (8, 349):
        for y in (38, 114, 239, 311):
            draw.rectangle((x, y, x + 2, y + 17), fill="#3c9cbd")
    left, top, right, bottom = layout.window
    draw.rectangle((left, top, right - 1, bottom - 1), fill="#070e28",
                   outline="#5c82a7", width=3)
    for x, y in ((96, 38), (122, 29), (128, 53), (154, 43), (175, 29),
                 (188, 55), (209, 42), (233, 53), (261, 32)):
        draw.rectangle((x, y, x + 1, y + 1), fill="#a0dfff")
    draw.ellipse((235, 31, 251, 46), fill="#a2b6cb")
    draw.ellipse((243, 38, 247, 41), fill="#788ea6")
    for station in layout.stations.values():
        left, top, right, bottom = station.art
        draw.rectangle((left, top, right - 1, bottom - 1), fill="#19283c",
                       outline="#8394ab", width=2)
        draw.line((left + 3, bottom - 3, right - 4, bottom - 3), fill="#435674", width=2)

    draw.rectangle((142, 81, 204, 95), fill="#0a2335", outline="#5bafca")
    draw.line((149, 92, 160, 86, 176, 91, 194, 85), fill="#57d8e6", width=2)
    draw.rounded_rectangle((165, 96, 196, 110), radius=3, fill="#536783",
                           outline="#9eb6d3")
    for x in (27, 46):
        draw.rounded_rectangle((x, 157, x + 15, 198), radius=4, fill="#295066",
                               outline="#86dceb")
        draw.line((x + 7, 157, x + 7, 152, 51, 152), fill="#58c1db", width=3)
        draw.rectangle((x + 4, 168, x + 11, 187), fill="#3e9bb8")
    draw.rectangle((300, 158, 326, 199), fill="#5b493b", outline="#ffbe67", width=2)
    draw.line((302, 158, 297, 153, 296, 174), fill="#ce884b", width=2)
    draw.polygon(((314, 164), (306, 181), (313, 181), (309, 193), (322, 175),
                  (315, 175), (320, 164)), fill="#ffcb71")
    draw.rectangle((144, 298, 209, 324), fill="#081c29", outline="#4e839a", width=2)
    for y in (306, 312, 318):
        draw.line((216, y, 227, y), fill="#778eab", width=2)
    return image


def _fallback_astronaut(facing, step=0):
    image = Image.new("RGBA", SPRITE_SIZE)
    draw = ImageDraw.Draw(image)
    draw.ellipse((0, 19, 15, 23), fill="#152236")
    draw.rounded_rectangle((2, 9, 13, 18), radius=2, fill="#c4d7e8", outline="#405775")
    draw.rectangle((3, 16, 6, 20 + step), fill="#b2c9e0", outline="#405775")
    draw.rectangle((9, 16, 12, 20 - step), fill="#d9e8f5", outline="#405775")
    draw.rounded_rectangle((2, 1, 13, 12), radius=3, fill="#e4edf6", outline="#546b87")
    visor = {"left": (2, 5, 8, 9), "right": (7, 5, 13, 9), "down": (4, 5, 11, 9)}
    if facing == "up":
        draw.rectangle((4, 11, 11, 17), fill="#62839f", outline="#405775")
        draw.line((6, 13, 9, 13), fill="#73d8ed")
    else:
        draw.rectangle(visor[facing], fill="#1b6289")
        x, y, _, _ = visor[facing]
        draw.line((x + 1, y, x + 4, y), fill="#72dff2")
    return image


def _sheet_frames(path, count):
    width, height = SPRITE_SIZE
    sheet = read_png(path, (width * count, height))
    if sheet is None:
        return None
    return tuple(sheet.crop((i * width, 0, (i + 1) * width, height)) for i in range(count))


def _load_light(path, color):
    source = read_png(path, (12, 12))
    if source is not None:
        return source
    source = Image.new("RGBA", (12, 12))
    draw = ImageDraw.Draw(source)
    draw.rectangle((1, 1, 10, 10), fill="#111e31", outline="#64778f")
    draw.rectangle((3, 3, 8, 8), fill=color)
    return source


@lru_cache(maxsize=4)
def load_interior_art(size):
    panel = read_png(ASSET_ROOT / "cockpit_room.png", size)
    if panel is None:
        room = _fallback_room().resize(size, Image.Resampling.NEAREST)
    else:
        room = Image.new("RGB", size, "#10182d")
        room.paste(panel, (0, 0), panel)

    astronaut = ASSET_ROOT / "astronaut"
    idle = _sheet_frames(astronaut / "idle.png", len(DIRECTIONS))
    if idle is None:
        idle = tuple(_fallback_astronaut(direction) for direction in DIRECTIONS)
    walking = {}
    for direction in DIRECTIONS:
        frames = _sheet_frames(astronaut / f"walk_{direction}.png", 3)
        if frames is None:
            frames = tuple(_fallback_astronaut(direction, step) for step in (-2, 0, 2))
        walking[direction] = (*frames, frames[1])

    effects = ASSET_ROOT / "effects"
    arrow = read_png(effects / "direction_arrow.png", (18, 18))
    if arrow is None:
        arrow = Image.new("RGBA", (18, 18))
        ImageDraw.Draw(arrow).polygon(((9, 1), (16, 10), (11, 10), (11, 16),
                                       (6, 16), (6, 10), (1, 10)),
                                      fill="#ffd469", outline="#161b2b")
    arrows = tuple(arrow.rotate(-45 * index, Image.Resampling.NEAREST) for index in range(8))
    return InteriorArt(room, dict(zip(DIRECTIONS, idle)), walking,
                       _load_light(effects / "warning_light.png", "#ff535c"),
                       _load_light(effects / "normal_light.png", "#55e1cb"), arrows)


def _draw_station_activity(draw, origin, size, now):
    x, y = origin

    def local(px, py):
        return round(px * size[0] / DESIGN_SIZE) - x, round(py * size[1] / DESIGN_SIZE) - y

    tick = int(now * 6)
    for index in range(5):
        px = 27 + index * 8
        draw.rectangle((*local(px, 210), *local(px + 4, 218)),
                       fill="#73e5f1" if index == tick % 5 else "#2c6174")
    draw.rectangle((*local(297, 209), *local(332, 219)), fill="#bc6d36")
    px = 297 + (tick % 6) * 6
    draw.rectangle((*local(px, 209), *local(px + 5, 219)), fill="#ffd079")
    draw.line([local(147 + i * 6, 311 + (0, 2, -3, 5, -5, 0)[(i + tick) % 6])
               for i in range(10)], fill="#63e3b5", width=2)


def _draw_destination(image, target, arrows, returning, highlight=False):
    width, height = image.size
    tx, ty = target
    if 9 <= tx < width - 9 and 9 <= ty < height - 9:
        if highlight or (returning and ty >= 29):
            arrow = arrows[4]
            image.paste(arrow, (tx - 9, max(0, ty - 28)), arrow)
        return
    cx, cy = width / 2, height / 2
    dx, dy = tx - cx, ty - cy
    scale = 1 / max(abs(dx) / (cx - 11), abs(dy) / (cy - 11))
    direction = round(math.atan2(dx, -dy) / (math.pi / 4)) % 8
    arrow = arrows[direction]
    image.paste(arrow, (round(cx + dx * scale) - 9, round(cy + dy * scale) - 9), arrow)


@lru_cache(maxsize=2)
def _vision_mask(radius):
    size = 2 * radius + 1
    feather = max(1, radius // 4)
    mask = Image.new("L", (size, size))
    mask.putdata([
        round(246 * min(1, max(0, (math.hypot(x - radius, y - radius)
                                  - (radius - feather)) / feather)))
        for y in range(size) for x in range(size)
    ])
    return mask


def draw_interior_view(walker, fault, now, view_size=VIEW_SIZE, limited_vision=False):
    art = load_interior_art(walker.layout.size)
    x, y = walker.camera_for(view_size)
    width, height = view_size
    image = art.room.crop((x, y, x + width, y + height))
    draw = ImageDraw.Draw(image)
    _draw_station_activity(draw, (x, y), walker.layout.size, now)
    for key, station in walker.layout.stations.items():
        lx, ly = station.light[0] - x, station.light[1] - y
        if key is not None and key == fault:
            if int(now * 4) % 2:
                draw.rectangle((lx - 4, ly - 4, lx + 3, ly + 3), fill="#432c3a")
                continue
            light = art.warning_light
        else:
            light = art.normal_light
        image.paste(light, (lx - 6, ly - 6), light)
    if walker.frame is None:
        sprite = art.idle[walker.facing]
    else:
        sprite = art.walking[walker.facing][walker.frame]
    px, py = round(walker.x) - x, round(walker.y) - y
    image.paste(sprite, (px - 8, py - 23), sprite)
    if limited_vision:
        radius = config.FAULT_VISION_RADIUS
        mask = Image.new("L", view_size, 246)
        mask.paste(_vision_mask(radius), (px - radius, py - 12 - radius))
        image.paste("#040610", (0, 0, width, height), mask)
    tx, ty = walker.layout.stations[fault].light
    _draw_destination(image, (tx - x, ty - y), art.arrows, returning=fault is None,
                      highlight=limited_vision and math.hypot(tx - x - px, ty - y - py + 12) > radius)
    return image
