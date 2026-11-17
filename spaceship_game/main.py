import argparse
import math
import time

if __package__:
    from .game import FlightState, FLIGHT_DURATION
    from .hardware import Hardware
    from .screens import draw_main_screen
else:
    from game import FlightState, FLIGHT_DURATION
    from hardware import Hardware
    from screens import draw_main_screen


def flight_seconds(value):
    duration = float(value)
    if not math.isfinite(duration) or not 0 < duration <= FLIGHT_DURATION:
        raise argparse.ArgumentTypeError("Test duration must be greater than 0 and at most 60 seconds")
    return duration


def run(hardware, duration=FLIGHT_DURATION):
    state = FlightState(duration=duration)
    frame_period = 1 / 30
    next_frame = time.monotonic()
    while True:
        if not hardware.joystick.button_B.value:
            return
        now = time.monotonic()
        if now >= next_frame:
            state.update(now)
            animation_seconds = now - state.started_at
            image = draw_main_screen(state, animation_seconds)
            hardware.show(image)

            next_frame = time.monotonic() + frame_period
        time.sleep(0.005)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-duration", type=flight_seconds, default=FLIGHT_DURATION,
                        metavar="SECONDS", help="Short flight for device testing (default: 60)")
    parser.add_argument("--rotation", type=int, choices=(0, 90, 180, 270), default=180)
    parser.add_argument("--y-offset", type=int, choices=range(81), default=80)
    parser.add_argument("--no-cs", action="store_true")
    parser.add_argument("--swap-vertical", action="store_true")
    parser.add_argument("--swap-horizontal", action="store_true")
    args = parser.parse_args()
    hardware = None
    try:
        hardware = Hardware(rotation=args.rotation, y_offset=args.y_offset,
                      cs_enabled=not args.no_cs, swap_vertical=args.swap_vertical,
                      swap_horizontal=args.swap_horizontal)
        run(hardware, args.test_duration)
    except KeyboardInterrupt:
        pass
    finally:
        if hardware is not None:
            hardware.close()


if __name__ == "__main__":
    main()
