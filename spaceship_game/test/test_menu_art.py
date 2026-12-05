from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

if __package__:
    from .. import menu_art, screens
    from ..game import FlightState, GameState
else:
    import menu_art
    import screens
    from game import FlightState, GameState


class MenuArtTests(unittest.TestCase):
    def test_load_pngs_with_alpha_nearest_and_independent_fallbacks(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "start").mkdir()
            (root / "failure").mkdir()
            source = Image.new("RGBA", (2, 1))
            source.putpixel((1, 0), (20, 140, 255, 160))
            source.save(root / "start/spaceship.png")
            source.save(root / "failure/background.png")
            (root / "failure/warning_icon.png").write_bytes(b"broken PNG")
            menu_art.load_menu_art.cache_clear()
            self.addCleanup(menu_art.load_menu_art.cache_clear)
            with patch.object(menu_art, "ASSET_ROOT", root), patch("builtins.print") as log:
                art = menu_art.load_menu_art()
                self.assertEqual(art.ship.size, (72, 50))
                self.assertEqual(art.ship.getpixel((35, 0)), (0, 0, 0, 0))
                self.assertEqual(art.ship.getpixel((36, 0)), (20, 140, 255, 160))
                self.assertEqual(art.failure_background.size, (240, 240))
                self.assertEqual(art.warning.size, (32, 32))
                self.assertEqual(art.start_background.size, (240, 240))
                (root / "start/spaceship.png").unlink()
                self.assertIs(menu_art.load_menu_art(), art)
            messages = [call.args[0] for call in log.call_args_list]
            self.assertTrue(any("Loaded" in msg and "spaceship.png" in msg for msg in messages))
            self.assertTrue(any("FALLBACK" in msg and "warning_icon.png" in msg for msg in messages))

    def test_title_animation_moves_scene_and_blinks_prompt(self):
        state = FlightState(started_at=10)
        first = screens.draw_screen(state, 10)
        later = screens.draw_screen(state, 10.6)
        self.assertEqual((first.mode, first.size), ("RGB", (240, 240)))
        for region in ((70, 90, 160, 153), (36, 190, 204, 219)):
            self.assertNotEqual(first.crop(region).tobytes(), later.crop(region).tobytes())
        self.assertEqual(first.crop((42, 19, 198, 70)).tobytes(),
                         later.crop((42, 19, 198, 70)).tobytes())
        state.update(11, pressed={"A"})
        self.assertEqual(state.screen, GameState.COCKPIT)

    def test_failure_uses_live_results_animates_lights_and_can_retry(self):
        state = FlightState(started_at=10)
        state.screen = GameState.GAME_OVER
        state.elapsed = 81
        state.defense.destroyed = 17
        state.failure_reason = "ASTEROID IMPACT"
        with patch.object(screens, "_text", wraps=screens._text) as text:
            first = screens.draw_screen(state, 10)
        labels = {call.args[2] for call in text.call_args_list}
        self.assertLessEqual({"임무 실패", "MISSION FAILED", "소행성 충돌", "3", "17",
                              "[ A ] 다시 도전", "B: 종료"}, labels)
        later = screens.draw_screen(state, 10.3)
        self.assertNotEqual(first.getpixel((17, 80)), later.getpixel((17, 80)))
        state.update(11, pressed={"A"})
        self.assertEqual((state.screen, state.defense.destroyed), (GameState.COCKPIT, 0))


if __name__ == "__main__":
    unittest.main()
