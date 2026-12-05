"""Load optional repair artwork and prepare reusable static layers."""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

if __package__:
    from .minigames import Fault
else:
    from minigames import Fault

ASSET_ROOT = Path(__file__).resolve().parent / "assets" / "repair"
PANEL_SIZE = (240, 240)

PANEL_FOLDERS = {Fault.OXYGEN: "oxygen", Fault.POWER: "power", Fault.COMMS: "communication"}
TANK_WINDOWS = ((23, 122, 53, 183), (186, 122, 216, 183))
VALVES = ((38, 111), (201, 111))
PRESSURE_CENTER = (120, 146)
OXYGEN_PIPES = (
    ((38, 184), (38, 195), (69, 195), (69, 166), (84, 166)),
    ((201, 184), (201, 195), (170, 195), (170, 166), (156, 166)),
)
POWER_TRACK = (42, 198)
POWER_TRACES = (
    ((10, 110), (20, 110), (20, 130), (33, 130)),
    ((10, 155), (22, 155), (22, 174), (33, 174)),
    ((229, 110), (219, 110), (219, 130), (207, 130)),
    ((229, 155), (217, 155), (217, 174), (207, 174)),
    ((17, 195), (45, 195), (53, 202), (93, 202)),
    ((223, 195), (195, 195), (187, 202), (147, 202)),
)


def read_png(path, size):
    try:
        with Image.open(path, formats=("PNG",)) as source:
            image = source.convert("RGBA")
            width, height = source.size
            details = f"{width}x{height} {source.mode}"
            if image.size != size:
                image = image.resize(size, Image.Resampling.NEAREST)
                details += f" -> {size[0]}x{size[1]} NEAREST"
            print(f"[ASSET] Loaded: {path} ({details})", flush=True)
            return image
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        print(f"[ASSET] ERROR: {path}: {type(error).__name__}: {error}", flush=True)
        print(f"[ASSET] FALLBACK: {path}", flush=True)
        return None


def refresh_asset_cache(root, loader, previous_signature, *args):
    """Recheck files at scene boundaries; frames only use cached artwork."""
    signature = []
    for path in sorted(root.rglob("*.png")):
        try:
            info = path.stat()
        except OSError:
            continue  # A concurrent copy or removal will be checked on the next entry.
        signature.append((path, info.st_size, info.st_mtime_ns, info.st_ctime_ns))
    signature = tuple(signature)
    if signature != previous_signature:
        loader.cache_clear()
        loader(*args)
    return signature


def _fallback_console(fault):
    image = Image.new("RGB", PANEL_SIZE, "#0b1424")
    draw = ImageDraw.Draw(image)
    draw.polygon(((3, 55), (13, 46), (226, 46), (236, 55), (236, 216),
                  (228, 223), (11, 223), (3, 216)),
                 fill="#263a53", outline="#69839d", width=2)
    draw.rectangle((8, 50, 231, 218), fill="#101d31", outline="#344b66")
    for x in (10, 227):
        for y in (55, 209):
            draw.rectangle((x, y, x + 2, y + 2), fill="#7896ac")
    draw.line((18, 99, 221, 99), fill="#4e6a83")
    if fault is Fault.OXYGEN:
        for pipe in OXYGEN_PIPES:
            draw.line(pipe, fill="#4f758b", width=7, joint="curve")
            draw.line(pipe, fill="#182e42", width=3)
        for left, top, right, bottom in TANK_WINDOWS:
            draw.rounded_rectangle((left - 9, 112, right + 9, 188), 12,
                                   fill="#35536c", outline="#88a7bb", width=2)
            draw.line((left - 5, 127, left - 5, 174), fill="#759ab0", width=2)
            draw.rectangle((left - 3, top - 3, right + 3, bottom + 2), fill="#152c40",
                           outline="#608396")
        draw.ellipse((78, 105, 162, 189), fill="#283f58", outline="#7a9db5", width=2)
        draw.rectangle((83, 189, 157, 205), fill="#091e2b", outline="#52768a")
    elif fault is Fault.POWER:
        for trace in POWER_TRACES:
            draw.line(trace, fill="#425970", width=5, joint="curve")
            x, y = trace[0]
            draw.rectangle((x - 2, y - 2, x + 2, y + 2), fill="#70889f")
        draw.polygon(((37, 103), (202, 103), (211, 112), (211, 188),
                      (202, 197), (37, 197), (28, 188), (28, 112)),
                     fill="#182b40", outline="#7995ad", width=2)
        for x in (35, 204):
            for y in (114, 185):
                draw.point((x, y), fill="#bdd1df")
    else:
        draw.polygon(((19, 101), (220, 101), (230, 111), (230, 196),
                      (220, 206), (19, 206), (9, 196), (9, 111)),
                     fill="#304961", outline="#789bb0", width=2)
        draw.rectangle((15, 106, 224, 200), fill="#081d29", outline="#4d788a")
        for y in (128, 137, 148, 158):
            draw.line((23, y, 216, y), fill="#163945")
        for x in range(26, 215, 16):
            draw.line((x, 129, x, 161), fill="#163945")
    return image


@lru_cache(maxsize=1)
def load_repair_art():
    backgrounds = {}
    for fault, folder in PANEL_FOLDERS.items():
        panel = read_png(ASSET_ROOT / folder / "console.png", PANEL_SIZE)
        if panel is None:
            backgrounds[fault] = _fallback_console(fault)
        else:
            base = Image.new("RGB", PANEL_SIZE, "#0b1424")
            base.paste(panel, (0, 0), panel)
            backgrounds[fault] = base
    return backgrounds
