from functools import lru_cache
from math import cos, tau
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

if __package__:
    from . import config
else:
    import config


ASSET_ROOT = Path(__file__).resolve().parent / "assets" / "flight"
WEAPON_SIZE = (76, 80)
WEAPON_ORIGIN = (82, 154)
MUZZLE = (38, 4)
CORE_BOX = (35, 26, 41, 43)
FLASH_SIZE = (25, 25)
RECOIL_PIXELS = 4
MUZZLE_FLASH_DURATION = 0.065
ASTEROID_SOURCE_SIZE = (49, 49)
ASTEROID_CONTENT_BOX = (1, 1, 48, 48)


def _weapon_placeholder(firing):
    image = Image.new("RGBA", WEAPON_SIZE)
    draw = ImageDraw.Draw(image)
    draw.polygon(((27, 7), (32, 2), (44, 2), (49, 7), (52, 41), (59, 56),
                  (73, 66), (75, 79), (0, 79), (2, 66), (17, 56), (24, 41)),
                 fill="#172843", outline="#080f22", width=2)
    draw.polygon(((30, 12), (46, 12), (49, 45), (60, 65), (65, 76),
                  (11, 76), (16, 65), (27, 45)),
                 fill="#344c6b", outline="#7799ad")
    draw.polygon(((32, 17), (44, 17), (45, 47), (50, 58), (26, 58), (31, 47)),
                 fill="#15293f")
    draw.rectangle((28, 5, 48, 11), fill="#65839c", outline="#152439")
    draw.rectangle((33, 3, 43, 7), fill="#acfdf5" if firing else "#408a99")
    draw.rectangle((33, 24, 43, 45), fill="#0e2131", outline="#608aa3")
    draw.rectangle(CORE_BOX, fill="#a6fff5" if firing else "#339c9f")
    for left in (18, 50):
        draw.rectangle((left, 64, left + 7, 67), fill="#f5a44b")
        draw.rectangle((left - 2, 72, left + 9, 75), fill="#20344c")
    return image


def _flash_placeholder():
    image = Image.new("RGBA", FLASH_SIZE)
    draw = ImageDraw.Draw(image)
    draw.polygon(((12, 0), (15, 8), (24, 11), (16, 15), (12, 24), (9, 16),
                  (0, 12), (8, 9)), fill=(65, 238, 229, 170))
    draw.polygon(((12, 5), (14, 10), (19, 12), (14, 14), (12, 19), (10, 14),
                  (5, 12), (10, 10)), fill="#e0fffa")
    return image


def _load_png(relative_path, size, fallback):
    path = ASSET_ROOT / relative_path
    try:
        with Image.open(path, formats=("PNG",)) as original:
            image = original.convert("RGBA")
        image = image.resize(size, Image.Resampling.NEAREST)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        print(f"[FLIGHT ART] fallback {path}: {error}", flush=True)
        return fallback()
    print(f"[FLIGHT ART] loaded {path}", flush=True)
    return image


@lru_cache(maxsize=1)
def load_flight_art():
    return (
        _load_png("weapon/idle.png", WEAPON_SIZE, lambda: _weapon_placeholder(False)),
        _load_png("weapon/fire.png", WEAPON_SIZE, lambda: _weapon_placeholder(True)),
        _load_png("effects/muzzle_flash.png", FLASH_SIZE, _flash_placeholder),
    )


@lru_cache(maxsize=1)
def load_asteroid_art():
    paths = ("normal.png", "large_hp1.png", "large_hp2.png", "large_hp3.png")
    return tuple(
        _load_png(f"asteroids/{name}", ASTEROID_SOURCE_SIZE, lambda: None)
        for name in paths
    )


@lru_cache(maxsize=32)
def _asteroid_hit_mask(radius):
    diameter = 2 * radius + 1
    mask = Image.new("L", (diameter, diameter))
    mask.putdata([255 if x*x + y*y <= radius*radius else 0
                  for y in range(-radius, radius + 1)
                  for x in range(-radius, radius + 1)])
    return mask


@lru_cache(maxsize=192)
def asteroid_sprite(health, radius, hit=False):
    source = load_asteroid_art()[health]
    if source is None:
        return None
    if hit:
        resting = asteroid_sprite(health, radius)
        image = Image.blend(resting, Image.new("RGBA", resting.size, "#fff2cb"), .38)
        image.putalpha(resting.getchannel("A"))
        return image
    diameter = 2 * radius + 1
    image = source.crop(ASTEROID_CONTENT_BOX).resize((diameter, diameter),
                                                    Image.Resampling.NEAREST)
    image.putalpha(ImageChops.multiply(image.getchannel("A"), _asteroid_hit_mask(radius)))
    return image


def shot_pose(defense, showing_shot):
    x, y = WEAPON_ORIGIN
    shot_age = None
    if showing_shot and defense.laser is not None:
        age = defense.clock - defense.laser[2]
        if 0 <= age < config.LASER_FLASH_DURATION:
            shot_age = age
            y += round(RECOIL_PIXELS * (1 - age / config.LASER_FLASH_DURATION))
    return (x, y), (x + MUZZLE[0], y + MUZZLE[1]), shot_age


def draw_weapon(image, origin, muzzle, shot_age, animation_seconds):
    idle, fire, flash = load_flight_art()
    weapon = idle if shot_age is None else fire
    image.paste(weapon, origin, weapon)
    if shot_age is None:
        pulse = (1 - cos(tau * animation_seconds / 1.8)) / 2
        box = CORE_BOX[0], CORE_BOX[1], CORE_BOX[2] + 1, CORE_BOX[3] + 1
        opacity = weapon.getchannel("A").crop(box).point(
            lambda alpha: round(alpha * (0.05 + 0.22 * pulse)))
        image.paste("#92ffee", (origin[0] + box[0], origin[1] + box[1],
                                origin[0] + box[2], origin[1] + box[3]), opacity)
    elif shot_age < MUZZLE_FLASH_DURATION:
        position = (muzzle[0] - FLASH_SIZE[0] // 2, muzzle[1] - FLASH_SIZE[1] // 2)
        image.paste(flash, position, flash)
