from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

if __package__:
    from .. import repair_art
    from ..game import FlightState, GameState
    from ..minigames import Fault, Repair
    from ..screens import draw_screen
else:
    import repair_art
    from game import FlightState, GameState
    from minigames import Fault, Repair
    from screens import draw_screen


class RepairArtTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.root = Path(directory)
        self.enterContext(patch.object(repair_art, "ASSET_ROOT", self.root))
        repair_art.load_repair_art.cache_clear()
        self.addCleanup(repair_art.load_repair_art.cache_clear)

    def save(self, name, image):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path)

    def repair_state(self, fault):
        state = FlightState(started_at=0, rng=Random(9))
        state.fault = fault
        state.repair = Repair.start(fault, True, 0, state.rng)
        state.special = True
        state.screen = GameState.REPAIR
        return state

    def test_missing_and_damaged_pngs_produce_usable_fallbacks(self):
        expected = {fault: draw_screen(self.repair_state(fault), 0).tobytes()
                    for fault in Fault}
        path = self.root / "oxygen" / "console.png"
        path.parent.mkdir()
        path.write_bytes(b"broken PNG")
        repair_art.load_repair_art.cache_clear()
        for fault, original in expected.items():
            with self.subTest(fault=fault):
                self.assertEqual(draw_screen(self.repair_state(fault), 0).tobytes(), original)

    def test_console_loads_once_with_nearest_and_alpha(self):
        panel = Image.new("RGBA", (2, 2), "purple")
        panel.putpixel((1, 0), (0, 0, 0, 0))
        panel.putpixel((1, 1), (0, 128, 128, 255))
        self.save("oxygen/console.png", panel)
        art = repair_art.load_repair_art()
        self.assertEqual(art[Fault.OXYGEN].getpixel((119, 120)), (128, 0, 128))
        self.assertEqual(art[Fault.OXYGEN].getpixel((120, 120)), (0, 128, 128))
        self.assertEqual(art[Fault.OXYGEN].getpixel((200, 80)), (11, 20, 36))
        with patch.object(Image, "open", side_effect=AssertionError("Frame decoded a PNG")):
            self.assertEqual(draw_screen(self.repair_state(Fault.OXYGEN), 0)
                             .getpixel((200, 80)), (11, 20, 36))
            self.assertIs(repair_art.load_repair_art(), art)
        self.save("oxygen/console.png", Image.new("RGB", (240, 240), "blue"))
        repair_art.load_repair_art.cache_clear()
        self.assertEqual(draw_screen(self.repair_state(Fault.OXYGEN), 0)
                         .getpixel((200, 80)), (0, 0, 255))

    def test_oxygen_fills_tanks_and_moves_gauge(self):
        state = self.repair_state(Fault.OXYGEN)
        before = draw_screen(state, 0)
        for _ in range(8):
            state.update(.5, pressed={"A"})
        after = draw_screen(state, .5)
        for point in ((38, 178), (201, 178)):
            self.assertNotEqual(before.getpixel(point), after.getpixel(point))
        self.assertNotEqual(before.crop((94, 120, 147, 155)).tobytes(),
                            after.crop((94, 120, 147, 155)).tobytes())

    def test_power_success_animates_current_and_timer_flashes(self):
        state = self.repair_state(Fault.POWER)
        near_timeout = draw_screen(state, 4)
        self.assertEqual(near_timeout.getpixel((2, 120)), (255, 78, 105))
        state = self.repair_state(Fault.POWER)
        hit = sum(state.repair.target) / 2 * .9
        state.update(hit, pressed={"A"})
        self.assertTrue(state.repair_success)
        first = draw_screen(state, hit)
        self.assertEqual(first.getpixel((20, 120)), (107, 247, 231))
        self.assertNotEqual(first.tobytes(), draw_screen(state, hit + .24).tobytes())

    def test_comms_selection_noise_and_failure_glitch(self):
        state = self.repair_state(Fault.COMMS)
        first, second = (25, 167), (57, 167)
        initial = draw_screen(state, 0)
        self.assertEqual(initial.getpixel(first), (173, 244, 255))
        state.update(.01, pressed={state.repair.sequence[0]})
        frame = draw_screen(state, .01)
        self.assertEqual(frame.getpixel(first), (109, 235, 211))
        self.assertEqual(frame.getpixel(second), (173, 244, 255))
        self.assertNotEqual(initial.crop((25, 136, 215, 163)).tobytes(),
                            frame.crop((25, 136, 215, 163)).tobytes())
        incorrect = next(direction for direction in ("UP", "DOWN", "LEFT", "RIGHT")
                         if direction != state.repair.sequence[1])
        state.update(.2, pressed={incorrect})
        self.assertFalse(state.repair_success)
        self.assertIn((255, 80, 114), draw_screen(state, .25).getdata())
        self.assertNotIn((255, 80, 114), draw_screen(state, .6).getdata())
