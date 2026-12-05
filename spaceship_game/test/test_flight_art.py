from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

if __package__:
    from .. import config, flight_art, screens
    from ..asteroid import Asteroid
    from ..game import FlightState, GameState, Fault
else:
    import config
    import flight_art
    import screens
    from asteroid import Asteroid
    from game import FlightState, GameState, Fault


class FlightArtTests(unittest.TestCase):
    def test_asteroid_pngs_follow_hit_radius_and_health(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / "asteroids"
            folder.mkdir()
            colors = {0: "gray", 2: "orange", 3: "brown"}
            for health, name in ((0, "normal.png"), (2, "large_hp2.png"), (3, "large_hp3.png")):
                source = Image.new("RGBA", (49, 49))
                source.paste(colors[health], (1, 1, 48, 48))
                source.putpixel((24, 24), (0, 255, 128, 255))
                source.save(folder / name)
            (folder / "large_hp1.png").write_bytes(b"invalid PNG")
            for cache in (flight_art.asteroid_sprite, flight_art.load_asteroid_art):
                cache.cache_clear()
                self.addCleanup(cache.cache_clear)
            with patch.object(flight_art, "ASSET_ROOT", root):
                small = flight_art.asteroid_sprite(0, 3)
                self.assertEqual(small.size, (7, 7))
                self.assertEqual(small.getpixel((3, 3)), (0, 255, 128, 255))
                self.assertEqual(small.getpixel((0, 0))[3], 0)
                self.assertEqual(small.getpixel((3, 0))[3], 255)
                self.assertIsNone(flight_art.asteroid_sprite(1, 9))

                state = FlightState(started_at=0)
                state.update(0, pressed={"A"})
                rock = Asteroid(110, 101, 3, 18, age=1, max_health=3)
                state.defense.asteroids = [rock]
                state.defense.next_asteroid_at = 99
                state.defense.aim_x, state.defense.aim_y = rock.x, rock.y
                radius = round(rock.radius)
                full = flight_art.asteroid_sprite(3, radius)
                self.assertIs(flight_art.asteroid_sprite(3, radius), full)
                (folder / "large_hp3.png").unlink()
                frame = screens.draw_screen(state, 0)
                self.assertEqual(frame.getpixel((110, 101)), full.getpixel((radius, radius))[:3])
                self.assertEqual(frame.getpixel((110 - radius, 101)), (165, 42, 42))
                state.update(0, pressed={"A"})
                flashed = flight_art.asteroid_sprite(2, radius, True)
                self.assertEqual(flashed.size, full.size)
                self.assertEqual(flashed.getchannel("A").tobytes(), full.getchannel("A").tobytes())
                frame = screens.draw_screen(state, 0)
                self.assertEqual(frame.getpixel((110 - radius, 101)),
                                 flashed.getpixel((0, radius))[:3])
                state.update(config.LASER_COOLDOWN, pressed={"A"})
                self.assertEqual(rock.health, 1)
                after_flash = config.LASER_COOLDOWN + config.ASTEROID_HIT_FLASH + .01
                state.update(after_flash)
                self.assertEqual(screens.draw_screen(state, after_flash).getpixel((110, 101)),
                                 (255, 157, 80))

    def test_load_once_with_rgba_nearest_and_independent_fallbacks(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "weapon").mkdir()
            idle = Image.new("RGBA", (2, 1))
            idle.putpixel((1, 0), (255, 0, 0, 120))
            idle.save(root / "weapon/idle.png")
            (root / "weapon/fire.png").write_bytes(b"invalid")
            flight_art.load_flight_art.cache_clear()
            self.addCleanup(flight_art.load_flight_art.cache_clear)
            with patch.object(flight_art, "ASSET_ROOT", root):
                art = flight_art.load_flight_art()
                self.assertEqual(art[0].size, flight_art.WEAPON_SIZE)
                self.assertEqual(art[0].getpixel((37, 0)), (0, 0, 0, 0))
                self.assertEqual(art[0].getpixel((38, 0)), (255, 0, 0, 120))
                self.assertEqual(art[1].size, flight_art.WEAPON_SIZE)
                self.assertEqual(art[2].size, flight_art.FLASH_SIZE)
                (root / "weapon/idle.png").unlink()
                self.assertIs(flight_art.load_flight_art(), art)

    @patch.object(flight_art, "load_flight_art", return_value=(
        flight_art._weapon_placeholder(False), flight_art._weapon_placeholder(True),
        flight_art._flash_placeholder(),
    ))
    def test_flight_layers_aim_hit_and_recoil(self, load_art):
        state = FlightState(started_at=0, fault_interval=(10, 10))
        state.update(0, pressed={"A"})
        defense = state.defense
        defense.next_asteroid_at = 10
        idle_art, _, _ = load_art.return_value
        for health in (1, 2, 3):
            state.health = health
            idle = screens.draw_screen(state, 0)
            self.assertEqual(idle.crop((0, 0, 240, 46)).tobytes(),
                             screens.draw_hud(state).tobytes())
            self.assertEqual(idle.getpixel((120, 220)), idle_art.getpixel((38, 66))[:3])
            for point in ((40, 213), (200, 213)):
                self.assertEqual(idle.getpixel(point), screens.load_background(
                    health if health in screens.DAMAGED_BACKGROUNDS else None).getpixel(point))

        defense.asteroids.append(Asteroid(150, 92, 4, 10))
        state.update(.3, pressed={"A"}, held={"RIGHT"})
        self.assertEqual((defense.aim_x, defense.aim_y, defense.destroyed), (150, 92, 1))
        origin, muzzle, age = flight_art.shot_pose(defense, True)
        self.assertEqual((origin, muzzle, age), ((82, 158), (120, 162), 0))
        state.update(.33, held={"LEFT"})
        self.assertEqual(defense.aim_x, 147)
        with patch.object(screens.ImageDraw.ImageDraw, "line", autospec=True,
                          side_effect=screens.ImageDraw.ImageDraw.line) as line:
            screens.draw_screen(state, .33)
        self.assertTrue(any(call.args[1] == (120, 161, 147, 92)
                            for call in line.call_args_list))
        state.update(.43)
        self.assertEqual(flight_art.shot_pose(defense, True),
                         ((82, 154), (120, 158), None))

    def test_each_fault_warns_once_and_freezes_collision_and_timer(self):
        for fault, label in ((Fault.OXYGEN, "산소 부족!"), (Fault.POWER, "전력 공급 이상!"),
                             (Fault.COMMS, "통신 장애!")):
            with self.subTest(fault=fault):
                state = FlightState(started_at=0, fault_interval=(1, 1))
                state.update(0, pressed={"A"})
                rock = Asteroid(80, 90, 1.1, 10)
                state.defense.asteroids.append(rock)
                with patch.object(state.rng, "choice", return_value=fault) as choose, \
                     patch.object(state.rng, "random", return_value=1.0):
                    state.update(1)
                    start = state.screen_started_at
                    first = screens.draw_screen(state, start)
                    dim = screens.draw_screen(state, start + .35)
                    self.assertEqual(screens.FAULT_WARNINGS[fault], label)
                    self.assertNotEqual(first.crop((55, 105, 185, 135)).tobytes(),
                                        dim.crop((55, 105, 185, 135)).tobytes())
                    self.assertEqual(first.getpixel((0, 100)), (237, 145, 60))
                    self.assertNotEqual(first.getpixel((0, 100)), dim.getpixel((0, 100)))
                    state.update(start + 1.49, pressed={"A"})
                    self.assertEqual(state.screen, GameState.WARNING)
                    self.assertEqual((state.elapsed, state.defense.clock, rock.age, state.health),
                                     (1, 1, 1, 3))
                    self.assertEqual(state.screen_started_at, start)
                    state.update(start + config.WARNING_DURATION)
                    self.assertEqual(state.screen, GameState.INTERIOR)
                    choose.assert_called_once()


if __name__ == "__main__":
    unittest.main()
