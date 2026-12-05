from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

if __package__:
    from .. import config, main, screens, success_art
    from ..asteroid import Asteroid
    from ..game import FlightState, GameState
else:
    import config
    import main
    import screens
    import success_art
    from asteroid import Asteroid
    from game import FlightState, GameState


class LandingAndHudTests(unittest.TestCase):
    def test_success_pngs_load_once_and_split_four_walk_frames(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            for name, size in (("background", (240, 240)), ("spaceship", (82, 64)),
                               ("astronaut_idle", (32, 48)), ("astronaut_victory", (32, 48))):
                Image.new("RGBA", size, (10, 40, 50, 120)).save(folder / f"{name}.png")
            sheet = Image.new("RGBA", (128, 48))
            for index in range(4):
                sheet.paste((40 * index, 10, 20, 255), (32 * index, 0, 32 * (index + 1), 48))
            sheet.save(folder / "astronaut_walk.png")
            self.addCleanup(success_art.load_success_art.cache_clear)
            success_art.load_success_art.cache_clear()
            with patch.object(success_art, "ASSET_ROOT", folder), \
                 patch.object(success_art, "load_interior_art", side_effect=AssertionError):
                art = success_art.load_success_art()
                self.assertEqual([frame.getpixel((0, 0))[0] for frame in art[3]], [0, 40, 80, 120])
                (folder / "astronaut_walk.png").unlink()
                self.assertIs(success_art.load_success_art(), art)
                self.assertEqual(art[1].getpixel((0, 0)), (10, 40, 50, 120))

    def test_success_phases_show_results_at_end_and_allow_restart(self):
        state = FlightState(duration=1, started_at=0)
        state.update(0, pressed={"A"})
        state.defense.destroyed = 7
        state.repairs_completed = 2
        state.update(1)
        self.assertEqual(state.screen, GameState.SUCCESS)
        frames = []
        for age in (.8, 2.1, 2.5, 3.0, success_art.RESULTS_AT + .01, 5):
            with patch.object(screens, "_text", wraps=screens._text) as labels:
                frame = screens.draw_screen(state, 1 + age)
            self.assertEqual((frame.mode, frame.size), ("RGB", (240, 240)))
            text = {call.args[2] for call in labels.call_args_list}
            if age >= success_art.RESULTS_AT:
                self.assertLessEqual({"MISSION COMPLETE", "소행성 격파 7", "수리 성공 2",
                                      "A: 재시작", "B: 종료"}, text)
            else:
                self.assertNotIn("MISSION COMPLETE", text)
            frames.append(frame.tobytes())
        self.assertEqual(len(set(frames)), 5)
        self.assertEqual(frames[-1], frames[-2])
        state.update(7, pressed={"A"})
        self.assertEqual((state.screen, state.health, state.elapsed),
                         (GameState.COCKPIT, config.START_HEALTH, 0))

    def test_loop_draws_one_final_landing_frame_then_stops(self):
        time = [0.0]
        state = FlightState(duration=.1, started_at=0)
        joystick = SimpleNamespace(**{attr: SimpleNamespace(value=True) for attr in main.ATTRIBUTES})

        class StartButton:
            @property
            def value(self):
                return not (.03 <= time[0] < .08)

        class ExitButton:
            @property
            def value(self):
                return time[0] < 4.2

        joystick.button_A = StartButton()
        joystick.button_B = ExitButton()
        hardware = SimpleNamespace(joystick=joystick, show=lambda image: None)
        success_ages = []

        def render(current, now):
            if current.screen == GameState.SUCCESS:
                success_ages.append(now - current.screen_started_at)
            return None

        with patch.object(main, "FlightState", return_value=state), \
             patch.object(main.time, "monotonic", side_effect=lambda: time[0]), \
             patch.object(main.time, "sleep", side_effect=lambda dt: time.__setitem__(0, time[0] + dt)), \
             patch.object(main, "draw_screen", side_effect=render):
            main.run(hardware, .1)
        self.assertGreater(len(success_ages), 20)
        self.assertEqual(sum(age >= success_art.RESULTS_AT for age in success_ages), 1)

    def test_hud_always_has_five_and_animates_only_actual_health_changes(self):
        state = FlightState(started_at=0, fault_interval=(100, 100))
        state.update(0, pressed={"A"})
        states = [(155 + index * 15 + 6, 9) for index in range(5)]
        red, empty = (255, 96, 122), (57, 69, 95)
        self.assertEqual([screens.draw_hud(state, 0).getpixel(p) for p in states],
                         [red, red, red, empty, empty])
        state.defense.next_asteroid_at = 99
        state.defense.asteroids = [Asteroid(80, 90, .1, 9)]
        state.update(.2)
        self.assertEqual(screens.draw_hud(state, .2).getpixel(states[2]), (255, 240, 231))
        self.assertEqual(screens.draw_hud(state, .55).getpixel(states[2]), empty)
        state.special = True
        state._finish_repair(True, 1)
        partial = screens.draw_hud(state, 1.22)
        self.assertEqual(partial.getpixel(states[2]), empty)
        self.assertNotEqual(partial.getpixel((191, 16)), empty)
        with patch.object(screens, "_text", wraps=screens._text) as labels:
            screens.draw_hud(state, 1.75)
            screens.draw_hud(state, 1.81)
        self.assertEqual(sum(call.args[2] == "HP +1" for call in labels.call_args_list), 1)
        state.health = state.max_health
        before = state.health_change
        state._finish_repair(True, 3)
        self.assertEqual(state.health_change, before)
        self.assertEqual([screens.draw_hud(state, 3).getpixel(p) for p in states], [red] * 5)


if __name__ == "__main__":
    unittest.main()
