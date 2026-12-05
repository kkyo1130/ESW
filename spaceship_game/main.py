import argparse
from contextlib import nullcontext
import math
import time
from pathlib import Path

if __package__:
    from . import config, interior_art, menu_art, repair_art, success_art
    from .flight_art import load_asteroid_art, load_flight_art
    from .game import FlightState, GameState, FLIGHT_DURATION
    from .hardware import Hardware, BUTTONS, ATTRIBUTES
    from .recording import Mp4Recorder
    from .screens import draw_screen, load_background
else:
    import config
    import interior_art
    import menu_art
    import repair_art
    import success_art
    from flight_art import load_asteroid_art, load_flight_art
    from game import FlightState, GameState, FLIGHT_DURATION
    from hardware import Hardware, BUTTONS, ATTRIBUTES
    from recording import Mp4Recorder
    from screens import draw_screen, load_background


def flight_seconds(value):
    duration = float(value)
    if not math.isfinite(duration) or not 0 < duration <= FLIGHT_DURATION:
        raise argparse.ArgumentTypeError(
            f"Test duration must be greater than 0 and at most {FLIGHT_DURATION:g} seconds")
    return duration


def fault_seconds(value):
    interval = float(value)
    if not math.isfinite(interval) or interval <= 0:
        raise argparse.ArgumentTypeError("Fault interval must be finite and positive")
    return interval


def run(hardware, duration=FLIGHT_DURATION, fault_interval=None, recorder=None):
    def show(frame):
        hardware.show(frame)
        if recorder is not None:
            recorder.capture(frame)

    print(f"[GAME] Entry point: {Path(__file__).resolve()}", flush=True)
    menu_art.load_menu_art()
    state = FlightState(duration=duration, fault_interval=fault_interval)
    show(draw_screen(state, state.started_at))
    displayed = state.screen
    load_background()
    load_background(2)
    load_background(1)
    load_flight_art()
    load_asteroid_art()
    interior_signature = repair_art.refresh_asset_cache(
        interior_art.ASSET_ROOT, interior_art.load_interior_art, None, config.INTERIOR_MAP_SIZE)
    repair_signature = repair_art.refresh_asset_cache(
        repair_art.ASSET_ROOT, repair_art.load_repair_art, None)
    success_art.load_success_art()
    frame_period = 1 / config.FRAME_RATE
    next_frame = state.started_at
    joystick = hardware.joystick
    buttons = {name: getattr(joystick, attr) for name, attr in zip(BUTTONS, ATTRIBUTES)
               if name != "B"}
    held = {name for name, button in buttons.items() if not button.value}
    blocked = held.intersection({"A"})
    success_final_drawn = False
    while True:
        if not joystick.button_B.value:
            return
        now = time.monotonic()
        current = {name for name, button in buttons.items() if not button.value}
        blocked.intersection_update(current)
        previous = state.screen
        state.update(now, current - held - blocked, current - blocked)
        if previous != state.screen:
            success_final_drawn = False
            blocked.update(current.intersection({"A"}))
            if state.screen == GameState.INTERIOR:
                interior_signature = repair_art.refresh_asset_cache(
                    interior_art.ASSET_ROOT, interior_art.load_interior_art,
                    interior_signature, config.INTERIOR_MAP_SIZE)
            elif state.screen == GameState.REPAIR:
                repair_signature = repair_art.refresh_asset_cache(
                    repair_art.ASSET_ROOT, repair_art.load_repair_art, repair_signature)
        held = current

        success_finished = (state.screen == GameState.SUCCESS
                            and now - state.screen_started_at >= success_art.RESULTS_AT)
        if (state.screen != displayed or (success_finished and not success_final_drawn)
                or (not success_final_drawn and now >= next_frame)):
            show(draw_screen(state, now))
            displayed = state.screen
            success_final_drawn = success_finished
            next_frame = max(now + frame_period, time.monotonic())
        time.sleep(config.INPUT_POLL)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-duration", type=flight_seconds, default=FLIGHT_DURATION,
                        metavar="SECONDS", help=f"Flight duration (default: {FLIGHT_DURATION:g})")
    parser.add_argument("--test-fault-interval", type=fault_seconds, metavar="SECONDS",
                        help="Fixed fault interval for testing (default: varies by level)")
    parser.add_argument("--record", type=Path, metavar="OUTPUT.mp4",
                        help="Record the LCD game frames to an MP4 file")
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
        fault_interval = None
        if args.test_fault_interval is not None:
            fault_interval = (args.test_fault_interval, args.test_fault_interval)
        recording = (nullcontext() if args.record is None else
                     Mp4Recorder(args.record, config.FRAME_RATE, (hardware.width, hardware.height)))
        with recording as recorder:
            run(hardware, args.test_duration, fault_interval, recorder)
    except KeyboardInterrupt:
        pass
    finally:
        if hardware is not None:
            hardware.close()


if __name__ == "__main__":
    main()
