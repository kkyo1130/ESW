import math
import random
import unittest
from unittest.mock import patch

if __package__:
    from .. import config, screens, interior_art
    from ..asteroid import Defense
    from ..game import Fault, FlightState, GameState
    from ..interior import Walker, VIEW_SIZE
else:
    import config
    import interior_art
    import screens
    from asteroid import Defense
    from game import Fault, FlightState, GameState
    from interior import Walker, VIEW_SIZE


class TravelAndAsteroidTests(unittest.TestCase):
    def test_spawn_thresholds_and_large_rock_damage(self):
        for level, roll, health in ((1, 0, 1), (2, .20, 1), (2, .19, 2),
                                    (3, .35, 1), (3, .34, 3)):
            with self.subTest(level=level, roll=roll):
                defense, rng = Defense(), random.Random(1)
                with patch.object(rng, "random", return_value=roll):
                    defense.update(0, 0, 0, False, level, rng)
                rock = defense.asteroids[0]
                self.assertEqual((rock.health, rock.large), (health, health > 1))
                if rock.large:
                    self.assertGreaterEqual(rock.max_radius, 13.5)
                    self.assertGreaterEqual(rock.travel_time, 2.5)
                for shot in range(1, health + 1):
                    defense.aim_x, defense.aim_y = rock.x, rock.y
                    defense.update(config.LASER_COOLDOWN, 0, 0, True, level, rng)
                    self.assertEqual(rock.health, health - shot)
                    self.assertEqual(defense.destroyed, int(shot == health))
                    self.assertEqual(rock in defense.asteroids, shot < health)
                    self.assertEqual(rock.hit_at, defense.clock)

    def _warning(self, stage, special, fault=Fault.OXYGEN):
        state = FlightState(started_at=0)
        state.update(0, pressed={"A"})
        state.elapsed = state.next_fault_at = (stage - 1) * 40
        with patch.object(state.rng, "choice", return_value=fault), \
             patch.object(state.rng, "random", return_value=0 if special else .99):
            state.update(0)
        self.assertIs(state.screen, GameState.WARNING)
        self.assertIsNone(state.travel_deadline)
        return state

    def test_deadline_started_on_entry_and_late_interaction_loses_once(self):
        for stage, limits in enumerate(((10, 8), (8, 7), (7, 6)), start=1):
            for critical, limit in enumerate(limits):
                with self.subTest(stage=stage, critical=critical):
                    state = self._warning(stage, critical)
                    state.update(2)  # The warning is processed late by the main loop.
                    self.assertEqual(state.travel_deadline, 2 + limit)
                    state.update(2 + limit - .01)
                    self.assertIs(state.screen, GameState.INTERIOR)
                    state.walker.x, state.walker.y = 100, 151
                    state.update(2 + limit, pressed={"A"})
                    self.assertEqual((state.screen, state.health), (GameState.RESULT, 2))
                    self.assertTrue(state.travel_timed_out)
                    self.assertIsNone(state.travel_deadline)
                    self.assertIsNone(state.repair)
                    state.update(2 + limit + .5, pressed={"A"})
                    self.assertEqual(state.health, 2)
                    state.update(2 + limit + config.RESULT_DURATION)
                    self.assertEqual((state.screen, state.special, state.fault),
                                     (GameState.INTERIOR, False, None))
                    self.assertFalse(state.travel_timed_out)
                    state.update(30)
                    self.assertEqual(state.health, 2)

    def test_repair_timer_starts_separately_and_timeout_can_end_mission(self):
        state = self._warning(3, True)
        state.update(2)
        state.walker.x, state.walker.y = 100, 151
        state.update(7.99, pressed={"A"})
        self.assertIs(state.screen, GameState.REPAIR)
        self.assertEqual(state.repair.started_at, 7.99)
        self.assertAlmostEqual(state.repair.duration, config.OXYGEN_DURATION * .8)
        self.assertIsNone(state.travel_deadline)
        state.update(8.01)
        self.assertIs(state.screen, GameState.REPAIR)
        self.assertEqual(state.elapsed, 80)

        state = self._warning(3, True)
        state.health = 1
        state.update(2)
        state.update(8)
        self.assertEqual((state.health, state.failure_reason), (0, "TRAVEL TIMEOUT"))
        state.update(8 + config.RESULT_DURATION)
        self.assertIs(state.screen, GameState.GAME_OVER)
        self.assertFalse(state.special)

    def test_shortest_routes_allow_interaction(self):
        for fault, horizontal in ((Fault.OXYGEN, -1), (Fault.POWER, 1), (Fault.COMMS, 0)):
            walker = Walker()
            speed = config.INTERIOR_SPEED
            if horizontal:
                walker.move(14.1 * math.sqrt(2) / speed, horizontal, 1)
                walker.move(59 / speed, horizontal, 0)
            else:
                walker.move(119 / speed, 0, 1)
            self.assertTrue(walker.in_range(fault))

    def test_vision_follows_camera_and_guidance_is_drawn_after_mask(self):
        walker = Walker()
        radius = config.FAULT_VISION_RADIUS
        self.assertIs(interior_art._vision_mask(radius), interior_art._vision_mask(radius))
        for x, y in ((180, 133), (65, 260), (310, 285)):
            walker.x, walker.y = x, y
            origin = walker.camera_for(VIEW_SIZE)
            center = (x - origin[0], y - origin[1] - 12)
            normal = interior_art.draw_interior_view(walker, Fault.COMMS, 0)
            with patch.object(interior_art, "_draw_destination",
                              wraps=interior_art._draw_destination) as direction:
                limited = interior_art.draw_interior_view(
                    walker, Fault.COMMS, 0, limited_vision=True)
            self.assertEqual(limited.getpixel(center), normal.getpixel(center))
            self.assertLess(max(limited.getpixel((239, 0))), 50)
            self.assertTrue(direction.call_args.kwargs["highlight"])

        state = self._warning(1, True)
        state.update(2)
        frame = screens.draw_screen(state, 2.1)
        hud = (0, 0, 240, screens.HUD_HEIGHT)
        self.assertEqual(frame.crop(hud).tobytes(), screens.draw_hud(state).tobytes())


if __name__ == "__main__":
    unittest.main()
