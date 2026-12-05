from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

if __package__:
    from .. import config, interior_art
    from ..interior import BODY_RADIUS, VIEW_SIZE, Walker, get_layout
    from ..minigames import Fault
    from ..repair_art import refresh_asset_cache
else:
    import config
    import interior_art
    from interior import BODY_RADIUS, VIEW_SIZE, Walker, get_layout
    from minigames import Fault
    from repair_art import refresh_asset_cache


class WalkerTests(unittest.TestCase):
    def test_movement_speed_and_facing(self):
        for dx, dy, facing in ((0, 1, "down"), (0, -1, "up"),
                               (-1, 0, "left"), (1, 0, "right"), (1, 1, "right")):
            with self.subTest(facing=facing):
                walker = Walker()
                walker.x, walker.y = start = (180, 190)
                walker.move(.125, dx, dy)
                distance = ((walker.x - start[0]) ** 2 + (walker.y - start[1]) ** 2) ** .5
                self.assertAlmostEqual(distance, config.INTERIOR_SPEED * .125)
                self.assertEqual((walker.facing, walker.frame), (facing, 1))
                walker.move(.125, dx, dy)
                self.assertEqual(walker.frame, 2)
                walker.move(.125, 0, 0)
                self.assertEqual((walker.facing, walker.frame), (facing, None))

    def test_walls_and_devices_block_even_a_long_step(self):
        rx, ry = BODY_RADIUS
        cases = (
            ((180, 133), (0, -1), (180, 112 + ry)),
            ((40, 48), (1, 0), (84 - rx, 48)),
            ((180, 190), (-1, 0), (71 + rx, 190)),
            ((180, 190), (1, 0), (289 - rx, 190)),
            ((180, 190), (0, 1), (180, 286 - ry)),
            ((35, 100), (-1, 0), (14 + rx, 100)),
        )
        for start, direction, stop in cases:
            with self.subTest(start=start, direction=direction):
                walker = Walker()
                walker.x, walker.y = start
                walker.move(10, *direction)
                self.assertEqual((walker.x, walker.y), stop)
                self.assertTrue(walker.walking)
                walker.move(.1, *direction)
                self.assertFalse(walker.walking)

    def test_slides_along_a_device_and_can_leave_the_corner(self):
        walker = Walker()
        walker.x, walker.y = (80, 184)
        walker.move(.5, -1, 1)
        self.assertEqual(walker.x, 71 + BODY_RADIUS[0])
        self.assertGreater(walker.y, 184)
        walker.move(1, 0, 1)
        walker.move(.5, -1, 0)
        self.assertLess(walker.x, 71)

    def test_camera_clamps_and_uses_configured_world_size(self):
        walker = Walker(get_layout((400, 440)))
        for position, origin in (((25, 25), (0, 0)), ((200, 220), (80, 132)),
                                 ((370, 410), (160, 264))):
            walker.x, walker.y = position
            self.assertEqual(walker.camera, origin)


class InteriorArtTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(TemporaryDirectory())
        self.root = Path(temporary)
        self.enterContext(patch.object(interior_art, "ASSET_ROOT", self.root))
        interior_art.load_interior_art.cache_clear()
        self.addCleanup(interior_art.load_interior_art.cache_clear)

    def test_assets_added_after_startup_replace_cached_fallback(self):
        layout_size = Walker().layout.size
        loader = interior_art.load_interior_art
        signature = refresh_asset_cache(self.root, loader, None, layout_size)
        fallback = loader(layout_size)
        Image.new("RGB", layout_size, "purple").save(self.root / "cockpit_room.png")
        updated = refresh_asset_cache(self.root, loader, signature, layout_size)
        self.assertNotEqual(updated, signature)
        loaded = loader(layout_size)
        self.assertIsNot(fallback, loaded)
        self.assertEqual(loaded.room.getpixel((0, 0)), (128, 0, 128))
        self.assertEqual(refresh_asset_cache(self.root, loader, updated, layout_size), updated)
        self.assertIs(loader(layout_size), loaded)

    def test_missing_art_animates_and_draws_an_offscreen_target(self):
        walker = Walker()
        art = interior_art.load_interior_art(walker.layout.size)
        self.assertNotEqual(art.idle["up"].tobytes(), art.idle["down"].tobytes())
        self.assertNotEqual(art.walking["down"][0].tobytes(), art.walking["down"][2].tobytes())
        # From the starting position the communications target lies beyond the bottom edge.
        frame = interior_art.draw_interior_view(walker, Fault.COMMS, 0)
        self.assertEqual((frame.mode, frame.size), ("RGB", VIEW_SIZE))
        self.assertIn((255, 212, 105), frame.crop((0, 146, 240, 176)).getdata())
        self.assertNotEqual(frame.tobytes(),
                            interior_art.draw_interior_view(walker, Fault.COMMS, .3).tobytes())

    def test_custom_background_and_sheet_are_cached_and_used(self):
        Image.new("RGB", (2, 2), "purple").save(self.root / "cockpit_room.png")
        astronaut = self.root / "astronaut"
        astronaut.mkdir()
        (astronaut / "walk_down.png").write_bytes(b"invalid PNG")
        sheet = Image.new("RGBA", (64, 24), "cyan")
        sheet.paste("orange", (16, 0, 32, 24))
        sheet.save(astronaut / "idle.png")
        walker = Walker()
        walker.facing = "up"
        interior_art.load_interior_art(walker.layout.size)
        with patch.object(Image, "open", side_effect=AssertionError("Frame decoded PNG")):
            frame = interior_art.draw_interior_view(walker, Fault.COMMS, 0)
            self.assertEqual(frame.getpixel((0, 0)), (128, 0, 128))
            self.assertEqual(frame.getpixel((120, 80)), (255, 165, 0))
            walker.move(.2, 0, 1)
            self.assertEqual(interior_art.draw_interior_view(walker, None, .2).size, VIEW_SIZE)
