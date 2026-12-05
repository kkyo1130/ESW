from functools import lru_cache
import random
from math import cos, radians, sin
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

if __package__:
    from . import config
    from .flight_art import asteroid_sprite, draw_weapon, shot_pose
    from .interior import VIEW_SIZE
    from .game import GameState
    from .interior_art import draw_interior_view
    from . import menu_art, success_art
    from .minigames import Fault
    from . import repair_art
else:
    import config
    from flight_art import asteroid_sprite, draw_weapon, shot_pose
    from interior import VIEW_SIZE
    from game import GameState
    from interior_art import draw_interior_view
    import menu_art
    import success_art
    from minigames import Fault
    import repair_art

WIDTH = HEIGHT = 240
HUD_HEIGHT = 46
TRAVEL_STRIP_HEIGHT = 22
CRITICAL_RED = "#ff657a"
CONTENT_BOX = (0, HUD_HEIGHT, WIDTH, HEIGHT)
SHIP_START = 38
SHIP_END = 200

FONT_PATH = "/usr/share/fonts/truetype/naver-d2coding/D2Coding-Ver1.3.2-20180524-all.ttc"
FONTS = {}

FAULT_WARNINGS = {
    Fault.OXYGEN: "산소 부족!",
    Fault.POWER: "전력 공급 이상!",
    Fault.COMMS: "통신 장애!",
}
FAULT_TITLES = {
    Fault.OXYGEN: ("산소 장치 고장", "산소 누출"),
    Fault.POWER: ("전력 장치 고장", "엔진 과열"),
    Fault.COMMS: ("통신 장치 고장", "태양풍"),
}
FAILURE_LABELS = {
    fault.title(special): titles[int(special)]
    for fault, titles in FAULT_TITLES.items()
    for special in (False, True)
}
FAILURE_LABELS["ASTEROID IMPACT"] = "소행성 충돌"
FAILURE_LABELS["TRAVEL TIMEOUT"] = "이동 시간 초과"


def _font(size):
    if size not in FONTS:
        FONTS[size] = ImageFont.truetype(FONT_PATH, size)
    return FONTS[size]


def _text(draw, xy, text, size=12, fill="white", centered=False, stroke_width=0):
    font = _font(size)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    x, y = xy
    if centered:
        x -= (right - left) / 2
    draw.text((x - left, y - top), text, font=font, fill=fill,
              stroke_width=stroke_width, stroke_fill="#200a15")


HEART_ROWS = (
    ".###....###.", "#####..#####", "############", "############", "############",
    ".##########.", ".##########.", "..########..", "...######...", "....####....",
    ".....##.....", ".....##.....", "......#.....",
)
HEART_MASK = Image.new("L", (12, 13))
HEART_MASK.putdata([255 if cell == "#" else 0 for row in HEART_ROWS for cell in row])
HEALTH_LOSS_FLASH = .30
HEALTH_GAIN_FILL = .45
HEALTH_GAIN_NOTICE = .80


def _draw_hearts(image, state, x, y, now):
    previous, changed_at = state.health_change or (state.health, now)
    age = now - changed_at
    gaining = previous < state.health and 0 <= age < HEALTH_GAIN_NOTICE
    losing = previous > state.health and 0 <= age < HEALTH_LOSS_FLASH
    for index in range(state.max_health):
        left = x + index * 15
        color = "#ff607a" if index < state.health else "#39455f"
        if losing and state.health <= index < previous and int(age * 20) % 2 == 0:
            color = "#fff0e7"
        if gaining and previous <= index < state.health:
            image.paste("#39455f", (left, y, left + 12, y + 13), HEART_MASK)
            top = 13 - min(13, round(13 * age / HEALTH_GAIN_FILL))
            if top < 13:
                mask = HEART_MASK.crop((0, top, 12, 13))
                flash = "#ffd5db" if int(age * 15) % 2 == 0 else color
                image.paste(flash, (left, y + top, left + 12, y + 13), mask)
        else:
            image.paste(color, (left, y, left + 12, y + 13), HEART_MASK)
    return gaining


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


def draw_hud(state, now=None):
    now = state.last_update_at if now is None else now
    image = Image.new("RGB", (WIDTH, HUD_HEIGHT), "#101a30")
    draw = ImageDraw.Draw(image)
    _text(draw, (8, 5), f"남은 시간 {format_remaining(state.remaining_seconds)}", size=13)
    _text(draw, (112, 6), f"단계 {state.level}", size=12, fill="#9dd8ff")
    if _draw_hearts(image, state, 155, 5, now):
        _text(draw, (192, 18), "HP +1", size=8, fill="#ffd5db", centered=True)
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
DAMAGED_BACKGROUNDS = {2: "cockpit-1.png", 1: "cockpit-2.png"}
COCKPIT_CRACKS = (
    ((31, 48), (37, 58), (35, 68), (46, 79), (57, 83), (65, 91)),
    ((35, 68), (27, 74), (21, 83)),
    ((46, 79), (48, 91), (55, 99)),
    ((219, 140), (206, 147), (205, 157), (193, 166), (185, 180), (172, 191)),
    ((193, 166), (181, 164), (169, 155)),
    ((185, 180), (195, 183), (203, 191)),
    ((117, 47), (124, 56), (138, 61), (144, 76), (157, 84)),
    ((138, 61), (149, 56), (156, 48)),
    ((13, 117), (25, 118), (39, 125), (51, 127), (65, 138)),
    ((39, 125), (43, 137), (54, 143)),
    ((126, 194), (133, 181), (129, 171), (137, 161), (146, 154)),
    ((133, 181), (145, 183), (157, 192)),
    ((220, 91), (211, 99), (199, 102), (187, 114), (176, 116)),
)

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


@lru_cache(maxsize=3)
def _load_background_image(path):
    with Image.open(path) as original:
        return original.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


@lru_cache(maxsize=3)
def load_background(health=None):
    damaged_name = DAMAGED_BACKGROUNDS.get(health)
    if damaged_name:
        try:
            return _load_background_image(BACKGROUND_PATH.with_name(damaged_name))
        except (OSError, ValueError, Image.DecompressionBombError):
            image = _load_background_image(BACKGROUND_PATH).copy()
            draw = ImageDraw.Draw(image)
            cracks = COCKPIT_CRACKS if health == 1 else COCKPIT_CRACKS[:6]
            for crack in cracks:
                draw.line(crack, fill="#3f578b", width=3)
                draw.line(crack, fill="#bcd7f0")
            return image
    return _load_background_image(BACKGROUND_PATH)


def draw_main_screen(state, animation_seconds=0.0):
    image = load_background(state.health if state.health in DAMAGED_BACKGROUNDS else None).copy()
    draw_moving_stars(image, animation_seconds)
    image.paste(draw_hud(state), (0, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle((91, 222, 149, 239), fill="#101a2a")
    _text(draw, (120, 226), "B: 종료", size=10, centered=True, fill="#c5d9ec")
    return image


def _draw_window_targets(image, defense, muzzle, firing):
    layer = image.copy()
    draw = ImageDraw.Draw(layer)
    for rock in defense.asteroids:
        x, y, r = round(rock.x), round(rock.y), round(rock.radius)
        hit = rock.large and defense.clock - rock.hit_at < config.ASTEROID_HIT_FLASH
        sprite = asteroid_sprite(rock.health if rock.large else 0, r, hit)
        if sprite is not None:
            layer.paste(sprite, (x - r, y - r), sprite)
            continue
        outline = ((x - r, y), (x - r // 2, y - r), (x + r // 2, y - r),
                   (x + r, y - r // 3), (x + r // 2, y + r), (x - r // 2, y + r))
        if rock.large:
            _draw_large_asteroid(draw, rock, outline, x, y, r, hit)
        else:
            draw.polygon(outline, fill="#78675f", outline="#d8b7a4")
            if r >= 6:
                draw.ellipse((x - r // 2, y - r // 2, x, y), fill="#524542")
    for x, y, began in defense.bursts:
        spread = 4 + 45 * (defense.clock - began)
        for dx, dy in ((-1, -.65), (.65, -.9), (1, .45), (-.45, 1)):
            px, py = round(x + dx * spread), round(y + dy * spread)
            draw.rectangle((px, py, px + 2, py + 2), fill="#ffc488")

    if firing:
        aim = round(defense.aim_x), round(defense.aim_y)
        draw.line((*muzzle, *aim), fill="#259baf", width=5)
        draw.line((*muzzle, *aim), fill="#b9fff1", width=2)
    image.paste(layer, (0, 0), WINDOW_MASK)


def _draw_large_asteroid(draw, rock, outline, x, y, radius, hit):
    draw.polygon(outline, fill="#58404a" if hit else "#302631",
                 outline="#ffe0a6" if hit else "#a67969")
    r = radius
    cracks = (
        ((x - r // 2, y - r + 1), (x - r // 4, y - r // 3), (x, y - r // 4), (x, y)),
        ((x, y - r // 4), (x + r // 3, y - r // 2), (x + r // 2, y - r // 3)),
        ((x, y), (x - r // 3, y + r // 3), (x - r // 4, y + r - 1)),
    )
    for points in cracks[:1 + rock.max_health - rock.health]:
        draw.line(points, fill="#fff2cb" if hit else "#ff9d50", width=2 if hit else 1)


def _draw_crosshair(image, defense):
    layer = image.copy()
    draw = ImageDraw.Draw(layer)
    x, y = round(defense.aim_x), round(defense.aim_y)
    inner = config.CROSSHAIR_INNER_RADIUS
    outer = config.CROSSHAIR_OUTER_RADIUS
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        draw.line((x + dx * inner, y + dy * inner, x + dx * outer, y + dy * outer),
                  fill="#73dfff")
    image.paste(layer, (0, 0), WINDOW_MASK)


def _draw_fault_warning(image, state, now):
    age = max(0, now - state.screen_started_at)
    draw = ImageDraw.Draw(image)
    bright = int(age / 0.25) % 2 == 0
    if state.special:
        edge = "#ff304d" if bright else "#962838"
        draw.rectangle((0, HUD_HEIGHT, WIDTH - 1, HEIGHT - 1), outline=edge, width=5)
        draw.rectangle((5, HUD_HEIGHT + 5, WIDTH - 6, HEIGHT - 6), outline="#701a2c")
        color = "#ff6277" if bright else "#dc4059"
        _text(draw, (120, 85), "CRITICAL EVENT", size=15, fill=color, centered=True,
              stroke_width=2)
        _text(draw, (120, 143), "고난도 긴급 수리", size=14, fill="#ffabb5", centered=True,
              stroke_width=2)
    else:
        if age < 0.30:
            draw.rectangle((0, HUD_HEIGHT, WIDTH - 1, HEIGHT - 1), outline="#ed913c", width=3)
        color = "#ffb260" if bright else "#de843d"
    label = FAULT_WARNINGS[state.fault]
    font = _font(26)
    left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
    draw.text(((WIDTH - left - right) // 2, (HEIGHT - top - bottom) // 2),
              label, font=font, fill=color, stroke_width=2, stroke_fill="#200a15")


def draw_cockpit(state, now):
    warning = state.screen == GameState.WARNING
    image = load_background(state.health if state.health in DAMAGED_BACKGROUNDS else None).copy()
    draw_moving_stars(image, state.elapsed)
    origin, muzzle, shot_age = shot_pose(state.defense, not warning)
    _draw_window_targets(image, state.defense, muzzle, shot_age is not None)
    draw_weapon(image, origin, muzzle, shot_age, state.elapsed)
    _draw_crosshair(image, state.defense)
    if not warning:
        flash_remaining = state.defense.flash_until - state.defense.clock
        if flash_remaining > 0:
            offsets = ((4, -2), (-4, 2), (3, 2), (-2, -1), (1, 1), (-1, 0))
            elapsed = config.IMPACT_FLASH_DURATION - flash_remaining
            index = min(len(offsets) - 1, max(0, int(elapsed * len(offsets)
                                                       / config.IMPACT_FLASH_DURATION)))
            shifted = Image.new("RGB", image.size, "#101a30")
            shifted.paste(image, offsets[index])
            image = shifted
        if flash_remaining > 0 and (flash_remaining >= 0.16 or flash_remaining <= 0.08):
            ImageDraw.Draw(image).rectangle((1, HUD_HEIGHT, 238, 220),
                                            outline="#ff576b", width=4)
    image.paste(draw_hud(state, now), (0, 0))
    if warning:
        _draw_fault_warning(image, state, now)
    else:
        _draw_level_notice(image, state, now)
    return image


INTERIOR_STATION_NAMES = {
    None: "조종석",
    Fault.OXYGEN: "산소",
    Fault.POWER: "전력",
    Fault.COMMS: "통신",
}


def draw_interior(state, now):
    image = Image.new("RGB", (WIDTH, HEIGHT), "#101a2a")
    critical = state.special and state.fault is not None
    timed = state.travel_deadline is not None
    strip_height = TRAVEL_STRIP_HEIGHT if timed or critical else 0
    view_size = (VIEW_SIZE[0], VIEW_SIZE[1] - strip_height)
    image.paste(draw_interior_view(state.walker, state.fault, now, view_size,
                                   limited_vision=critical),
                (0, HUD_HEIGHT + strip_height))
    image.paste(draw_hud(state, now), (0, 0))
    draw = ImageDraw.Draw(image)
    station = INTERIOR_STATION_NAMES[state.fault]
    if strip_height:
        _draw_travel_strip(draw, state, now, station, critical)
    if state.walker.in_range(state.fault):
        prompt = f"A: {station} 수리" if state.fault else "A: 비행 재개"
        color = "#84f2d1"
    else:
        prompt = f"{station} 장치로 이동" if state.fault else "조종석으로 복귀"
        for key, name in INTERIOR_STATION_NAMES.items():
            if state.walker.in_range(key):
                status = f"{name} 정상" if key is not None else "수리 후 비행 가능"
                prompt = f"{status}  |  {prompt}"
                break
        color = "#ffe4a4"
    _text(draw, (112, 226), prompt, size=11, centered=True, fill=color)
    _text(draw, (231, 226), "B", size=10, centered=True, fill="#c5d9ec")
    return image


def _draw_travel_strip(draw, state, now, station, critical):
    draw.rectangle((0, HUD_HEIGHT, WIDTH - 1, HUD_HEIGHT + TRAVEL_STRIP_HEIGHT - 1),
                   fill="#321623" if critical else "#13283b")
    if critical:
        _text(draw, (8, 49), f"CRITICAL · {station}", size=11, fill="#ffc0c8")
    if state.travel_deadline is None:
        return
    remaining = max(0, state.travel_deadline - now)
    color = "#69e9df"
    if remaining <= 3:
        color = "#ff657a" if int(now * 4) % 2 == 0 else "#ce4458"
    _text(draw, (174 if critical else 120, 49), f"이동 {remaining:.1f}초",
          size=12, fill=color, centered=True)
    draw.rectangle((8, 63, 231, 65), fill="#415066")
    filled = min(224, round(224 * remaining / state.travel_limit))
    if filled:
        draw.rectangle((8, 63, 7 + filled, 65), fill=color)


def _draw_oxygen(draw, repair, now, outcome, age):
    progress = repair.progress / repair.goal
    stable = outcome is True
    color = "#66efdb" if outcome is not False else "#ff657a"
    for left, top, right, bottom in repair_art.TANK_WINDOWS:
        draw.rectangle((left, top, right, bottom), fill="#071e2c")
        fill = round((bottom - top + 1) * progress)
        if fill:
            surface = bottom - fill + 1
            draw.rectangle((left, surface, right, bottom), fill="#168b93")
            draw.line((left, surface, right, surface), fill=color, width=2 if fill > 1 else 1)
        for y in range(top + 7, bottom, 8):
            draw.line((left, y, left + 4, y), fill="#7299a8")

    for index, (x, y) in enumerate(repair_art.VALVES):
        draw.ellipse((x - 8, y - 8, x + 8, y + 8), fill="#17283b", outline="#a0bdcd")
        angle = progress * 8 + (min(age, .45) * 5 if stable else 0) + index
        for spoke in range(3):
            theta = angle + spoke * 2.0944
            draw.line((x, y, round(x + 6*cos(theta)), round(y + 6*sin(theta))),
                      fill=color, width=2)
    for index, pipe in enumerate(repair_art.OXYGEN_PIPES):
        if progress and (stable or (int(now * 8) + index) % 3 != 0):
            draw.line(pipe, fill=color, width=2)

    x, y = repair_art.PRESSURE_CENTER
    draw.ellipse((82, 108, 158, 184), fill="#091c2e", outline="#8ea9ba", width=2)
    draw.arc((87, 113, 153, 179), 135, 405, fill="#426d83", width=2)
    for index in range(9):
        angle = radians(135 + index * 33.75)
        draw.line((x + round(28*cos(angle)), y + round(28*sin(angle)),
                   x + round(32*cos(angle)), y + round(32*sin(angle))),
                  fill=color if index / 8 <= progress else "#527486", width=2)
    angle = radians(135 + progress * 270)
    draw.line((x, y, x + round(24*cos(angle)), y + round(24*sin(angle))),
              fill="#ffe1a0" if outcome is not False else color, width=2)
    draw.ellipse((117, 143, 123, 149), fill="#a9c4d7")
    _text(draw, (120, 156), f"{progress:.0%}", size=12, fill=color, centered=True)
    _text(draw, (120, 191), f"A 연타  {repair.progress}/{repair.goal}", size=11,
          centered=True, fill="#e4faff")


def _draw_power(draw, repair, now, outcome, age):
    track_left, track_right = repair_art.POWER_TRACK
    track_width = track_right - track_left
    position = repair.marker(now)
    phase = int((age if outcome is not None else now) * 16)
    color = "#6bf7e7" if outcome is True else "#ff657a" if outcome is False else "#ffc67a"
    for index, trace in enumerate(repair_art.POWER_TRACES):
        if outcome is True or (phase + index) % 4 < 2:
            draw.line(trace, fill=color, width=2)
        if outcome is True:
            start, end = list(zip(trace, trace[1:]))[(phase // 4 + index) % (len(trace) - 1)]
            step = (phase % 4) / 4
            x, y = (round(a + (b-a)*step) for a, b in zip(start, end))
            draw.rectangle((x - 1, y - 1, x + 1, y + 1), fill="#d8ffff")
        elif (phase + index * 3) % 17 == 0:
            x, y = trace[0]
            draw.line((x - 3, y + 3, x + 3, y - 3), fill="#fff2b5")
            draw.point((x - 4, y - 2), fill=color)

    _text(draw, (120, 110), "초록 구간에서 A 누르기", size=12, centered=True)
    if repair.special:
        low, high = repair.target
        _text(draw, (120, 126), f"목표 {low:.1%}–{high:.1%}", size=10,
              fill="#ffc0c8", centered=True)
    draw.rectangle((37, 143, 202, 174), fill="#081d2b", outline="#57768c")
    left, right = (track_left + round(value * track_width) for value in repair.target)
    draw.rectangle((left, 149, right, 168), fill="#41bd82", outline="#85ffb7")
    for x in range(track_left, track_right + 1, 13):
        draw.line((x, 171, x, 173), fill="#7198a7")
    marker = track_left + round(position * track_width)
    draw.line((marker, 146, marker, 170), fill="#fff6dc", width=2)
    draw.polygon(((marker - 4, 146), (marker + 4, 146), (marker, 151)), fill="#fff6dc")
    _text(draw, (120, 181), f"전압 {position:.0%}", size=12, fill=color, centered=True)


def _draw_arrow(draw, x, y, direction, color):
    dx, dy = {"UP": (0, -1), "RIGHT": (1, 0), "DOWN": (0, 1), "LEFT": (-1, 0)}[direction]
    draw.line((x - dx * 6, y - dy * 6, x + dx * 6, y + dy * 6), fill=color, width=3)
    draw.polygon(((x + dx * 8, y + dy * 8), (x - dy * 5, y + dx * 5),
                  (x + dy * 5, y - dx * 5)), fill=color)


def _draw_comms(draw, repair, now, outcome, age):
    progress = repair.progress / repair.goal
    color = "#68edd5" if outcome is not False else "#ff657a"
    phase = int((now + age if outcome is not None else now) * 12)
    samples = (0, 1, 2, 3, 2, 1, 0, -1, -2, -3, -2, -1)
    noise = (1, -3, 2, -2, 0, 3, -1)
    points = [
        (26 + i * 4, 147 + 2 * samples[(i - phase) % len(samples)]
         + round((1 - progress) * 3 * noise[(i * 3 + phase) % len(noise)]))
        for i in range(48)
    ]
    draw.line(points, fill=color, width=2)
    _text(draw, (120, 110), "화살표 순서대로 입력", size=12, centered=True)
    _text(draw, (120, 125), f"입력 {repair.progress}/{repair.goal}", size=10,
          fill=color, centered=True)

    stride = min(32, 200 // repair.goal)
    left = (WIDTH - repair.goal * stride) // 2
    for index, direction in enumerate(repair.sequence):
        x = left + index * stride + 1
        complete = index < repair.progress
        selected = outcome is None and index == repair.progress
        fill = "#15574f" if complete else "#24485f" if selected else "#11283a"
        edge = "#6debd3" if complete else "#adf4ff" if selected else "#3e5b70"
        draw.rectangle((x, 167, x + stride - 4, 194), fill=fill, outline=edge)
        _draw_arrow(draw, x + (stride - 4) // 2, 180, direction,
                    "#dffff8" if complete or selected else "#8aa4bc")

    wrong_input = outcome is False and repair.remaining(now) > 0
    if wrong_input and age < .35:
        for index in range(4):
            x = 27 + (phase * 29 + index * 43) % 151
            y = 135 + (phase * 7 + index * 11) % 27
            draw.line((x, y, x + 18, y), fill="#ff5072", width=2)


def _draw_repair_console(state, now):
    image = repair_art.load_repair_art()[state.fault].copy()
    image.paste(draw_hud(state, now), (0, 0))
    draw = ImageDraw.Draw(image)
    repair = state.repair
    outcome = bool(state.repair_success) if state.screen == GameState.RESULT else None
    age = max(0, now - state.screen_started_at)
    view_time = state.screen_started_at if outcome is not None else now
    if state.special and repair is not None:
        draw.rectangle((62, 47, 177, 59), fill="#391521", outline="#a73449")
        _text(draw, (120, 49), "CRITICAL EVENT", size=11, fill="#ffc0c8", centered=True)

    if outcome is None:
        title = FAULT_TITLES[state.fault][int(state.special)]
        _text(draw, (120, 64), title, size=17, centered=True)
        remaining = repair.remaining(now)
        color = CRITICAL_RED if remaining <= 2 or state.special else "#89e5eb"
        timer = (f"남은 시간 {remaining:.1f} / {repair.duration:.1f}초" if state.special
                 else f"남은 시간 {remaining:.1f}초")
        _text(draw, (120, 83), timer, size=13, fill=color, centered=True)
        draw.rectangle((16, 210, 223, 218), fill="#081321", outline="#63849a")
        length = min(202, round(202 * remaining / repair.duration))
        if length:
            draw.rectangle((19, 212, 18 + length, 216), fill=color)
        if remaining <= 2 and int(now * 6) % 2 == 0:
            draw.rectangle((2, 46, 237, 220), outline="#ff4e69", width=2)
    else:
        color = "#72f0db" if outcome else CRITICAL_RED
        title = "수리 성공" if outcome else "수리 실패"
        if state.travel_timed_out:
            _text(draw, (120, 110), "이동 시간 초과!", size=23, fill=color,
                  centered=True, stroke_width=2)
        else:
            _text(draw, (120, 64), title, size=18, fill=color, centered=True)
            draw.line((16, 214, 223, 214), fill=color, width=3)
        bright = outcome or age < .6 and int(age * 8) % 2 == 0
        if bright:
            for x in (5, 232):
                draw.line((x, 66, x, 205), fill=color, width=2)

    draw.rectangle((217, 68, 222, 73), fill=color)
    if repair is not None:
        if state.fault == Fault.OXYGEN:
            _draw_oxygen(draw, repair, now, outcome, age)
        elif state.fault == Fault.POWER:
            _draw_power(draw, repair, view_time, outcome, age)
        else:
            _draw_comms(draw, repair, view_time, outcome, age)
    _text(draw, (120, 226), "B: 종료", size=10, fill="#c5d9ec", centered=True)
    if now < state.level_notice_until:
        draw.rectangle((8, 222, 62, 237), fill="#101a30", outline="#73dfff")
        _text(draw, (35, 225), f"{state.level}단계", size=11, centered=True, fill="#e3f8ff")
    return image


def _draw_level_notice(image, state, now):
    if now < state.level_notice_until:
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((56, 101, 184, 139), radius=5, fill="#101a30",
                               outline="#73dfff", width=2)
        _text(draw, (120, 110), f"{state.level}단계", size=22,
              fill="#e3f8ff", centered=True)


def _draw_menu_button(draw, label, accent):
    outline = ((43, 191), (197, 191), (203, 197), (203, 212),
               (197, 218), (43, 218), (37, 212), (37, 197))
    draw.polygon(outline, fill="#101e31", outline=accent, width=2)
    _text(draw, (120, 197), label, size=16, fill=accent, centered=True)
    draw.rectangle((94, 222, 146, 233), fill="#101e31")
    _text(draw, (120, 224), "B: 종료", size=10, fill="#b8c8da", centered=True)


def _draw_start_menu(state, now):
    age = max(0, now - state.screen_started_at)
    image = menu_art.draw_start_scene(menu_art.load_menu_art(), age)
    draw = ImageDraw.Draw(image)
    _text(draw, (120, 24), "SPACESHIP", size=34, fill="#e5fbff", centered=True)
    _text(draw, (120, 56), "EARTH TO MOON", size=14, fill=menu_art.START_ACCENT, centered=True)
    _text(draw, (120, 163), "조이스틱: 조준 / 이동", size=12, fill="#c5d9ec", centered=True)
    _text(draw, (120, 177), "A: 발사  |  경고가 뜨면 수리", size=12, fill="#c5d9ec", centered=True)
    accent = menu_art.START_ACCENT if int(age / .55) % 2 == 0 else "#6da7b1"
    _draw_menu_button(draw, "[ A ] 임무 시작", accent)
    return image


def _draw_failure_menu(state, now):
    age = max(0, now - state.screen_started_at)
    image = menu_art.draw_failure_scene(menu_art.load_menu_art(), age)
    draw = ImageDraw.Draw(image)
    _text(draw, (120, 61), "임무 실패", size=28, fill="#ffe9e2", centered=True)
    _text(draw, (120, 90), "MISSION FAILED", size=14, fill=menu_art.FAILURE_ACCENT,
          centered=True)
    reason = FAILURE_LABELS.get(state.failure_reason, state.failure_reason)
    _text(draw, (120, 107), reason, size=13, fill="#f2b3af", centered=True)

    draw.rectangle((33, 128, 206, 181), fill="#191723", outline="#624255")
    draw.line((44, 154, 195, 154), fill="#624255")
    _text(draw, (64, 134), "도달 단계", size=12, fill="#f5d7d2")
    _text(draw, (64, 161), "소행성 격파", size=12, fill="#f5d7d2")
    _text(draw, (164, 132), str(state.level), size=17, fill="#fff1e3", centered=True)
    _text(draw, (164, 159), str(state.defense.destroyed), size=17, fill="#fff1e3",
          centered=True)
    _draw_menu_button(draw, "[ A ] 다시 도전", menu_art.FAILURE_ACCENT)
    return image


def _draw_success_menu(state, now):
    age = max(0, now - state.screen_started_at)
    image = success_art.draw_landing(age)
    if age < success_art.RESULTS_AT:
        return image
    ImageDraw.Draw(image, "RGBA").rectangle((25, 170, 214, 225),
                                            fill=(8, 20, 35, 220),
                                            outline=(105, 153, 172, 200))
    draw = ImageDraw.Draw(image)
    _text(draw, (120, 23), "MISSION COMPLETE", size=23, centered=True, fill="#d8fff4",
          stroke_width=1)
    _text(draw, (41, 176), "남은 체력", size=11, fill="#c5d9ec")
    _draw_hearts(image, state, 111, 174, now)
    _text(draw, (65, 195), f"소행성 격파 {state.defense.destroyed}", size=11,
          fill="#d8eef2", centered=True)
    _text(draw, (175, 195), f"수리 성공 {state.repairs_completed}", size=11,
          fill="#d8eef2", centered=True)
    _text(draw, (65, 213), "A: 재시작", size=12, centered=True, fill=menu_art.START_ACCENT)
    _text(draw, (175, 213), "B: 종료", size=12, centered=True, fill="#c5d9ec")
    return image


def draw_screen(state, now):
    screen = state.screen
    if screen == GameState.TITLE:
        return _draw_start_menu(state, now)
    if screen == GameState.GAME_OVER:
        return _draw_failure_menu(state, now)
    if screen in (GameState.COCKPIT, GameState.WARNING):
        return draw_cockpit(state, now)

    if screen == GameState.INTERIOR:
        return draw_interior(state, now)

    if screen in (GameState.REPAIR, GameState.RESULT):
        return _draw_repair_console(state, now)

    return _draw_success_menu(state, now)
