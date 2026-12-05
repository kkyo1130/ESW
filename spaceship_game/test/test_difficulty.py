from itertools import combinations
from math import hypot
import random
import unittest

from PIL import Image, ImageDraw

if __package__:
    from .. import config, screens
    from ..asteroid import Asteroid, Defense
    from ..game import FlightState, GameState
    from ..minigames import Fault, Repair
else:
    import config
    import screens
    from asteroid import Asteroid, Defense
    from game import FlightState, GameState
    from minigames import Fault, Repair


class DifficultyTests(unittest.TestCase):
    def test_spawns_stay_aimable_separated_and_staggered(self):
        left, top, right, bottom = config.AIM_BOUNDS
        for stage, limit in enumerate(config.ASTEROID_LIMITS):
            with self.subTest(stage=stage + 1):
                defense = Defense()
                rng = random.Random(9)
                peak = 0
                for _ in range(40 * 60):
                    defense.update(1 / 60, 0, 0, False, stage + 1, rng)
                    peak = max(peak, len(defense.asteroids))
                    for rock in defense.asteroids:
                        self.assertTrue(left <= rock.x <= right and top <= rock.y <= bottom)
                    for a, b in combinations(defense.asteroids, 2):
                        self.assertGreater(hypot(a.x - b.x, a.y - b.y), a.radius + b.radius)
                        self.assertGreaterEqual(abs((a.travel_time - a.age)
                                                    - (b.travel_time - b.age)),
                                                config.ASTEROID_IMPACT_GAP - 1e-9)
                self.assertGreaterEqual(peak, 2)
                self.assertLessEqual(peak, limit)

    def test_cap_defers_spawn_and_last_kill_accelerates_replacement(self):
        rng = random.Random(8)
        for level, limit in enumerate(config.ASTEROID_LIMITS, start=1):
            defense = Defense(asteroids=[Asteroid(120, 92, 10, 10) for _ in range(limit)])
            defense.update(0, 0, 0, False, level, rng)
            self.assertEqual(len(defense.asteroids), limit)
        defense = Defense(next_asteroid_at=9, asteroids=[Asteroid(120, 92, 3, 10)])
        self.assertFalse(defense.update(0, 0, 0, True, 1, rng))
        self.assertEqual(defense.destroyed, 1)
        self.assertEqual(defense.next_asteroid_at, config.ASTEROID_EMPTY_RESPAWN)
        defense.update(config.ASTEROID_EMPTY_RESPAWN, 0, 0, False, 1, rng)
        self.assertEqual(len(defense.asteroids), 1)
        self.assertEqual(defense.asteroids[0].radius, 3)

    def test_growth_and_drift_depend_on_time_not_update_rate(self):
        results = []
        for hz in (20, 120):
            rng = random.Random(14)
            defense = Defense()
            defense.update(0, 0, 0, False, 3, rng)
            rock = defense.asteroids[0]
            for _ in range(hz):
                self.assertFalse(defense.update(1 / hz, 0, 0, False, 3, rng))
            results.append((rock.x, rock.y, rock.radius))
        for slow, fast in zip(*results):
            self.assertAlmostEqual(slow, fast)

    def test_resume_grace_defers_impact_and_fault_but_leaves_aim_active(self):
        state = FlightState(started_at=0, fault_interval=(.1, .1))
        state.update(0, pressed={"A"})
        state.screen = GameState.INTERIOR
        rock = Asteroid(80, 100, 1, 10, age=.95)
        state.defense.asteroids.append(rock)
        state.update(10, pressed={"A"})
        self.assertEqual(state.screen, GameState.COCKPIT)
        grace = config.FLIGHT_RESUME_GRACE
        state.update(10 + grace - .01, held={"RIGHT"})
        self.assertEqual((state.screen, state.health, rock.age), (GameState.COCKPIT, 3, .95))
        self.assertGreater(state.defense.aim_x, 120)
        state.next_fault_at = 99
        state.update(10 + grace + .04)
        self.assertAlmostEqual(rock.age, .99)
        state.update(10 + grace + .06)
        self.assertEqual(state.health, 2)

    def test_repair_stages_and_eighth_comms_cell(self):
        rng = random.Random(4)
        for level in (1, 2, 3):
            for special in (False, True):
                oxygen = Repair.start(Fault.OXYGEN, special, 0, rng, level)
                power = Repair.start(Fault.POWER, special, 0, rng, level)
                comms = Repair.start(Fault.COMMS, special, 0, rng, level)
                scale = (1, .9, .8)[level - 1]
                self.assertEqual((oxygen.duration, power.duration, comms.duration),
                                 (config.OXYGEN_DURATION * scale, config.POWER_DURATION * scale,
                                  config.COMMS_DURATION * scale))
                self.assertEqual(oxygen.goal, (16 if special else 12) + level - 1)
                self.assertEqual(len(comms.sequence), (6 if special else 4) + level - 1)
                self.assertAlmostEqual(power.target[1] - power.target[0],
                                       (.1 if special else .2) * (1, .95, .9)[level - 1])
                for step, direction in enumerate(comms.sequence, start=1):
                    self.assertEqual(comms.update(step * .25, {direction}),
                                     True if step == comms.goal else None)

        comms = Repair.start(Fault.COMMS, True, 0, rng, 3)
        comms.progress = 7
        frame = Image.new("RGB", (240, 240))
        screens._draw_comms(ImageDraw.Draw(frame), comms, 0, None, 0)
        self.assertEqual(frame.getpixel((217, 167)), (173, 244, 255))
        self.assertEqual(frame.getpixel((218, 167)), (0, 0, 0))



if __name__ == "__main__":
    unittest.main()
