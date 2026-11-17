import argparse
import time
from PIL import Image, ImageDraw, ImageFont

if __package__:
    from ..hardware import Hardware, BUTTONS, ATTRIBUTES
else:
    from hardware import Hardware, BUTTONS, ATTRIBUTES


def render(held):
    image = Image.new("RGB", (240, 240), (8, 12, 28))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 239, 239), outline="cyan")
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    labels = []
    for name in ("UP", "DOWN", "LEFT", "RIGHT", "CENTER", "A", "B"):
        if name in held:
            labels.append(name)

    lines = []
    for index in range(0, len(labels), 2):
        lines.append(" + ".join(labels[index:index + 2]))
    if not lines:
        lines.append("NONE")
    def centered(text, y, color):
        box = draw.textbbox((0, 0), text, font=font)
        draw.text(((240 - (box[2] - box[0])) / 2 - box[0], y - box[1]),
                  text, font=font, fill=color)
    centered("SPACE GAME", 18, "white")
    for index, line in enumerate(lines):
        centered(line, 120 - len(lines) * 14 + index * 28, "yellow")
    centered("READY", 205, "lime")
    return image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rotation", type=int, choices=(0, 90, 180, 270), default=180)
    parser.add_argument("--y-offset", type=int, choices=range(0, 81), default=80)
    parser.add_argument("--no-cs", action="store_true")
    parser.add_argument("--swap-vertical", action="store_true")
    parser.add_argument("--swap-horizontal", action="store_true")
    args = parser.parse_args()
    try:
        with Hardware(rotation=args.rotation, y_offset=args.y_offset,
                      cs_enabled=not args.no_cs, swap_vertical=args.swap_vertical,
                      swap_horizontal=args.swap_horizontal) as hardware:
            previous = None
            count = 0
            while True:
                held = {name for name, attr in zip(BUTTONS, ATTRIBUTES)
                        if not getattr(hardware.joystick, attr).value}
                pressed = held - (previous or set())
                if held != previous:
                    hardware.show(render(held))
                previous = held
                if pressed:
                    count += len(pressed)
                    print(f"PRESSED {sorted(pressed)} | event count: {count}", flush=True)
                if "B" in held:
                    time.sleep(0.3)
                    break
                time.sleep(0.005)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
