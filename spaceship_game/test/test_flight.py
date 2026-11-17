import unittest
from PIL import ImageChops
from types import SimpleNamespace
from unittest.mock import patch

if __package__:
    from .. import main
    from ..game import FlightState
    from ..screens import draw_main_screen, ship_position, HUD_HEIGHT, CONTENT_BOX, format_remaining, WINDOW_MASK
else:
    import main
    from game import FlightState
    from screens import draw_main_screen, ship_position, HUD_HEIGHT, CONTENT_BOX, format_remaining, WINDOW_MASK


class FlightTests(unittest.TestCase):
    def test_real_time_and_completion_clamping(self):
        state = FlightState(started_at=100)
        self.assertEqual((state.remaining_seconds, state.progress, state.health, state.max_health),
                         (60, 0, 3, 3))
        state.update(115)
        self.assertEqual((state.remaining_seconds, state.progress), (45, .25))
        state.update(159.9)
        self.assertEqual(state.remaining_seconds, 1)
        state.update(160)
        state.update(1000)
        self.assertEqual((state.remaining_seconds, state.progress), (0, 1))

    def test_duration_option(self):
        self.assertEqual(main.flight_seconds("60"), 60)
        self.assertEqual(main.flight_seconds("10"), 10)
        for value in ("0", "61", "nan", "inf"):
            with self.assertRaises(main.argparse.ArgumentTypeError):
                main.flight_seconds(value)

    def test_invalid_durations(self):
        for value in (0, -1, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                FlightState(duration=value)

    def test_render_and_motion(self):
        state = FlightState(duration=10, started_at=0)
        frames = []
        for now in (0, 5, 10, 100):
            state.update(now)
            frame = draw_main_screen(state)
            self.assertEqual((frame.mode, frame.size), ('RGB', (240, 240)))
            frames.append(frame.tobytes())
        self.assertNotEqual(frames[0], frames[1])
        self.assertNotEqual(frames[1], frames[2])
        self.assertEqual(frames[2], frames[3])
        self.assertLess(ship_position(0), ship_position(.5))
        self.assertLess(ship_position(.5), ship_position(1))

    def test_flight_changes_only_hud(self):
        state = FlightState(started_at=0)
        initial = draw_main_screen(state)
        for now in (30, 60):
            state.update(now)
            frame = draw_main_screen(state)
            self.assertEqual(initial.crop(CONTENT_BOX).tobytes(),
                             frame.crop(CONTENT_BOX).tobytes())
            self.assertNotEqual(initial.crop((0, 0, 240, HUD_HEIGHT)).tobytes(),
                                frame.crop((0, 0, 240, HUD_HEIGHT)).tobytes())
        self.assertEqual([format_remaining(s) for s in (60, 30, 1, 0)],
                         ['01:00', '00:30', '00:01', '00:00'])

    def test_stars_move_only_inside_window(self):
        state = FlightState(started_at=0)
        first = draw_main_screen(state, animation_seconds=0)
        second = draw_main_screen(state, animation_seconds=5)
        for region in ((0, 0, 240, HUD_HEIGHT), (0, 208, 240, 240)):
            self.assertEqual(first.crop(region).tobytes(), second.crop(region).tobytes())
        self.assertNotEqual(first.crop((0, HUD_HEIGHT, 240, 208)).tobytes(),
                            second.crop((0, HUD_HEIGHT, 240, 208)).tobytes())

        self.assertEqual(first.crop((0, HUD_HEIGHT, 9, 208)).tobytes(),
                         second.crop((0, HUD_HEIGHT, 9, 208)).tobytes())

    def test_stars_leave_frame_and_planets_unchanged(self):
        state = FlightState(started_at=0)
        first = draw_main_screen(state, animation_seconds=0)
        outside_window = ImageChops.invert(WINDOW_MASK)
        for seconds in (1, 5, 30, 65):
            frame = draw_main_screen(state, animation_seconds=seconds)
            difference = ImageChops.difference(first, frame)
            self.assertTrue(difference.getbbox() is not None)
            self.assertIsNone(ImageChops.multiply(difference.convert("L"), outside_window).getbbox())

    def test_finished_view_keeps_polling_until_b(self):
        clock = [0.0]
        frames = []
        class FakeHardware:
            polls = 0
            def poll(self):
                self.polls += 1
                return SimpleNamespace(pressed={'B'} if self.polls >= 80 else set())
            def show(self, image): frames.append(image)
        hardware = FakeHardware()
        def sleep(seconds): clock[0] += seconds
        state = FlightState(duration=.1, started_at=0)
        with patch.object(main.time, 'monotonic', side_effect=lambda: clock[0]), \
             patch.object(main.time, 'sleep', side_effect=sleep), \
             patch.object(main, 'FlightState', return_value=state):
            main.run(hardware, .1)
        self.assertEqual(state.progress, 1)
        self.assertEqual(hardware.polls, 80)
        self.assertEqual(frames[-1].crop((0, 0, 240, HUD_HEIGHT)).tobytes(),
                         draw_main_screen(state).crop((0, 0, 240, HUD_HEIGHT)).tobytes())
        self.assertGreater(len(frames), 5)
        self.assertNotEqual(frames[-1].crop(CONTENT_BOX).tobytes(),
                            frames[0].crop(CONTENT_BOX).tobytes())


if __name__ == '__main__':
    unittest.main()
