import random
import unittest
from types import SimpleNamespace
from unittest.mock import patch

if __package__:
    from .. import config, main
    from ..asteroid import Asteroid, Defense
    from ..game import FlightState, GameState, Fault
    from ..minigames import Repair
    from ..screens import draw_main_screen, draw_screen, HUD_HEIGHT, WINDOW_MASK
else:
    import config
    import main
    from asteroid import Asteroid, Defense
    from game import FlightState, GameState, Fault
    from minigames import Repair
    from screens import draw_main_screen, draw_screen, HUD_HEIGHT, WINDOW_MASK


def start_flight(duration=120, fault_interval=(1, 1)):
    state = FlightState(duration, 0, fault_interval, random.Random(11))
    state.update(0, pressed={"A"})
    return state


def enter_interior(state, fault, special=False):
    with patch.object(state.rng, "choice", return_value=fault), \
         patch.object(state.rng, "random", return_value=0.1 if special else 0.9):
        state.update(1)
    state.update(1 + config.WARNING_DURATION)


def walk_axis(state, direction, distance):
    state.update(state.last_update_at + distance / config.INTERIOR_SPEED, held={direction})


def reach_repair(state, fault, special=False):
    enter_interior(state, fault, special)
    if fault == Fault.COMMS:
        walk_axis(state, "DOWN", 136)
    else:
        walk_axis(state, "DOWN", 52)
        walk_axis(state, "LEFT" if fault == Fault.OXYGEN else "RIGHT", 90)
    state.update(state.last_update_at + .01, pressed={"A"}, held={"A"})
    return state.repair.started_at


def resume_flight(state):
    x, y = state.walker.layout.spawn
    if state.walker.x != x:
        walk_axis(state, "RIGHT" if state.walker.x < x else "LEFT", abs(x - state.walker.x))
    walk_axis(state, "UP", state.walker.y - y)
    now = state.last_update_at + .01
    state.update(now, pressed={"A"})
    return now


class FlightTests(unittest.TestCase):
    def test_three_levels_and_difficulty(self):
        state = start_flight(fault_interval=None)
        for elapsed, level in ((0, 1), (39.9, 1), (40, 2), (79.9, 2), (80, 3), (120, 3)):
            state.elapsed = elapsed
            self.assertEqual(state.level, level)
            state._schedule_fault()
            minimum, maximum = config.FAULT_INTERVALS[level - 1]
            self.assertLessEqual(elapsed + minimum, state.next_fault_at)
            self.assertLessEqual(state.next_fault_at, elapsed + maximum)

        defenses = [Defense() for _ in range(3)]
        for level, defense in enumerate(defenses, start=1):
            defense.update(0, 0, 0, False, level, random.Random(9))
        self.assertGreater(defenses[0].next_asteroid_at, defenses[1].next_asteroid_at)
        self.assertGreater(defenses[1].next_asteroid_at, defenses[2].next_asteroid_at)
        self.assertGreater(defenses[0].asteroids[0].travel_time, defenses[1].asteroids[0].travel_time)
        self.assertGreater(defenses[1].asteroids[0].travel_time, defenses[2].asteroids[0].travel_time)

        state = start_flight(duration=30)
        state.elapsed = 20
        self.assertEqual(state.level, 3)
        state._schedule_fault()
        self.assertEqual(state.next_fault_at, 21)

    def test_title_timer_and_restart(self):
        state = FlightState(started_at=0, fault_interval=(200, 200))
        state.update(300, held={"A"})
        self.assertEqual((state.screen, state.remaining_seconds), (GameState.TITLE, 120))
        state.update(300, pressed={"A"})
        state.update(301)
        self.assertEqual((state.screen, state.remaining_seconds), (GameState.COCKPIT, 119))
        state.defense.destroyed = 7
        state.repairs_completed = 2
        state.health = 1
        state.update(420)
        self.assertEqual((state.screen, state.remaining_seconds), (GameState.SUCCESS, 0))
        state.update(500, held={"A"})
        self.assertEqual(state.screen, GameState.SUCCESS)
        state.update(501, pressed={"A"})
        self.assertEqual((state.screen, state.health, state.elapsed), (GameState.COCKPIT, 3, 0))
        self.assertEqual((state.defense.destroyed, state.repairs_completed, state.fault), (0, 0, None))
        self.assertEqual(state.defense.asteroids, [])
        self.assertEqual(state.defense.clock, 0)

    def test_defense_spawn_growth_and_window_bounds(self):
        rng = random.Random(9)
        defense = Defense()
        defense.update(0, 0, 0, False, 1, rng)
        rock = defense.asteroids[0]
        self.assertEqual(rock.radius, 3)
        self.assertLessEqual(config.ASTEROID_INTERVALS[0][0], defense.next_asteroid_at)
        self.assertLessEqual(defense.next_asteroid_at, config.ASTEROID_INTERVALS[0][1])
        initial_position = (rock.x, rock.y)
        defense.update(2, -1, -1, False, 1, rng)
        self.assertGreater(rock.radius, 3)
        self.assertNotEqual((rock.x, rock.y), initial_position)
        self.assertEqual((defense.aim_x, defense.aim_y), config.AIM_BOUNDS[:2])
        defense.update(2, 1, 1, False, 1, rng)
        self.assertEqual((defense.aim_x, defense.aim_y), config.AIM_BOUNDS[2:])
        for x in (config.AIM_BOUNDS[0], config.AIM_BOUNDS[2]):
            for y in (config.AIM_BOUNDS[1], config.AIM_BOUNDS[3]):
                self.assertEqual(WINDOW_MASK.getpixel((x, y)), 255)

    def test_laser_hit_miss_and_cooldown(self):
        rng = random.Random(8)
        defense = Defense(next_asteroid_at=99)
        first = Asteroid(120, 92, 4, 10)
        second = Asteroid(85, 92, 4, 10)
        defense.asteroids = [first, second]
        defense.update(0, 0, 0, True, 1, rng)
        self.assertEqual((defense.asteroids, defense.destroyed), ([second], 1))
        self.assertEqual(len(defense.bursts), 1)
        defense.update(.15, 0, 0, True, 1, rng)
        self.assertIsNone(defense.laser)
        defense.update(.15, 0, 0, True, 1, rng)
        self.assertIsNotNone(defense.laser)
        self.assertEqual(defense.asteroids, [second])

    def test_laser_aim_margin_extends_rock_radius(self):
        for gap, expected in ((config.LASER_AIM_MARGIN, 1),
                              (config.LASER_AIM_MARGIN + .01, 0)):
            with self.subTest(gap=gap):
                rock = Asteroid(120, 92, 4, 10)
                defense = Defense(aim_x=rock.x + rock.radius + gap, aim_y=rock.y,
                                  next_asteroid_at=99, asteroids=[rock])
                defense.update(0, 0, 0, True, 1, random.Random(8))
                self.assertEqual(defense.destroyed, expected)

    def test_asteroid_collision_immunity_and_game_over(self):
        state = start_flight(fault_interval=(30, 30))
        state.defense.next_asteroid_at = 99
        for now, health in ((.1, 2), (.3, 2), (1.3, 1), (2.4, 0)):
            state.defense.asteroids.append(Asteroid(80, 90, .05, 10))
            state.update(now)
            self.assertEqual(state.health, health)
            self.assertEqual(state.defense.asteroids, [])
        self.assertEqual(state.screen, GameState.GAME_OVER)
        self.assertEqual(state.failure_reason, "ASTEROID IMPACT")
        state.update(8, pressed={"A"})
        self.assertEqual((state.screen, state.health, state.failure_reason),
                         (GameState.COCKPIT, 3, ""))

    def test_fault_excludes_previous_type_and_clears_flight_effects(self):
        state = start_flight()
        state.defense.next_asteroid_at = 99
        for now, expected in ((1, Fault.OXYGEN), (2, Fault.POWER), (3, Fault.OXYGEN)):
            state.screen = GameState.COCKPIT
            state.next_fault_at = now
            state.defense.bursts.append((80, 100, now - .1))
            with patch.object(state.rng, "choice", side_effect=lambda options: options[0]):
                state.update(now, pressed={"A"})
            self.assertEqual((state.screen, state.fault), (GameState.WARNING, expected))
            self.assertFalse(state.defense.asteroids)
            self.assertFalse(state.defense.bursts)
            self.assertIsNone(state.defense.laser)

    def test_fault_waits_for_last_asteroid_and_suspends_spawn(self):
        state = start_flight()
        defense = state.defense
        defense.next_asteroid_at = 1
        defense.asteroids = [Asteroid(120, 92, 8, 10), Asteroid(120, 92, 9, 10)]
        with patch.object(state.rng, "choice", return_value=Fault.OXYGEN) as choose:
            state.update(1)
            self.assertEqual((state.screen, len(defense.asteroids)), (GameState.COCKPIT, 2))
            self.assertIsNone(state.fault)
            state.update(1.1, pressed={"A"})
            self.assertEqual((state.screen, len(defense.asteroids)), (GameState.COCKPIT, 1))
            state.update(1.5, pressed={"A"})
            self.assertEqual((state.screen, len(defense.asteroids)), (GameState.COCKPIT, 0))
            self.assertEqual(defense.destroyed, 2)
            self.assertEqual(draw_screen(state, 1.5).getpixel((120, 130)), (185, 255, 241))
            warning_at = 1.5 + config.LASER_FLASH_DURATION + .01
            state.update(warning_at, held={"A"})
            self.assertEqual((state.screen, len(defense.asteroids)), (GameState.WARNING, 0))
            self.assertIsNone(defense.laser)
            self.assertEqual(state.screen_started_at, warning_at)
            choose.assert_called_once()

    def test_fault_waits_for_last_impact_effect_without_replacing_asteroid(self):
        state = start_flight()
        defense = state.defense
        defense.asteroids = [Asteroid(80, 100, 1.1, 10)]
        state.update(1)
        state.update(1.11)
        self.assertEqual((state.screen, state.health, len(defense.asteroids)),
                         (GameState.COCKPIT, 2, 0))
        state.update(1.11 + config.IMPACT_FLASH_DURATION + .01)
        self.assertEqual((state.screen, state.health, len(defense.asteroids)),
                         (GameState.WARNING, 2, 0))

    def test_collision_shakes_scene_without_moving_hud(self):
        state = start_flight()
        state.defense.next_asteroid_at = 99
        state.defense.asteroids.append(Asteroid(80, 100, .01, 10))
        state.update(.02)
        shaken = draw_screen(state, .02)
        self.assertEqual(state.health, 2)
        state.defense.flash_until = 0
        stable = draw_screen(state, .02)
        self.assertEqual(shaken.crop((0, 0, 240, HUD_HEIGHT)).tobytes(),
                         stable.crop((0, 0, 240, HUD_HEIGHT)).tobytes())
        scene = (40, 60, 200, 145)
        self.assertNotEqual(shaken.crop(scene).tobytes(), stable.crop(scene).tobytes())
        self.assertEqual(shaken.crop((44, 58, 204, 143)).tobytes(),
                         stable.crop(scene).tobytes())

    def test_fault_chance_and_station_navigation(self):
        for roll, special in ((.299, True), (.30, False)):
            with self.subTest(roll=roll):
                state = start_flight()
                with patch.object(state.rng, "choice", return_value=Fault.COMMS), \
                     patch.object(state.rng, "random", return_value=roll):
                    state.update(1)
                self.assertEqual((state.fault, state.special, state.screen),
                                 (Fault.COMMS, special, GameState.WARNING))
                state.update(1 + config.WARNING_DURATION - .01, pressed={"A"}, held={"DOWN"})
                self.assertEqual(state.screen, GameState.WARNING)
                state.update(1 + config.WARNING_DURATION, pressed={"A"}, held={"DOWN"})
                self.assertEqual(state.screen, GameState.INTERIOR)
                self.assertEqual((state.walker.x, state.walker.y), state.walker.layout.spawn)
                self.assertIsNone(state.repair)

    def test_outside_range_and_normal_device_cannot_start_repair(self):
        state = start_flight()
        enter_interior(state, Fault.OXYGEN)
        state.update(3, pressed={"A"})
        self.assertEqual((state.screen, state.health, state.elapsed), (GameState.INTERIOR, 3, 1))
        walk_axis(state, "DOWN", 52)
        walk_axis(state, "RIGHT", 90)
        self.assertTrue(state.walker.in_range(Fault.POWER))
        state.update(state.last_update_at + .01, pressed={"A"})
        self.assertIsNone(state.repair)
        walk_axis(state, "LEFT", 180)
        state.update(state.last_update_at + .01, held={"A"})
        self.assertIsNone(state.repair)
        now = state.last_update_at + .01
        state.update(now, pressed={"A"})
        self.assertEqual((state.screen, state.repair.started_at, state.repair.progress),
                         (GameState.REPAIR, now, 0))

    def test_level_notice_appears_and_expires_after_point_seven_seconds(self):
        state = start_flight(fault_interval=(100, 100))
        for now, level in ((40, 2), (80, 3)):
            state.update(now)
            self.assertEqual(state.level, level)
            self.assertAlmostEqual(state.level_notice_until, now + .7)
            active = draw_screen(state, now + .69)
            deadline = state.level_notice_until
            expired = draw_screen(state, deadline)
            state.level_notice_until = 0
            self.assertNotEqual(active.tobytes(), draw_screen(state, now + .69).tobytes())
            self.assertEqual(expired.tobytes(), draw_screen(state, deadline).tobytes())

    def test_oxygen_repair_counts_edges_and_pauses_defense_and_result_time(self):
        state = start_flight()
        now = reach_repair(state, Fault.OXYGEN)
        self.assertFalse(state.defense.asteroids)
        clock = state.defense.clock
        for tick in range(1, 13):
            state.update(now + tick * .1, pressed={"A"} if tick == 1 else (), held={"A"})
        self.assertEqual(state.repair.progress, 1)
        for tick in range(13, 24):
            state.update(now + tick * .1, pressed={"A"})
        self.assertEqual((state.screen, state.health, state.repairs_completed),
                         (GameState.RESULT, 3, 1))
        self.assertEqual(state.defense.clock, clock)
        self.assertFalse(state.defense.asteroids)
        elapsed = state.elapsed
        state.update(now + 5)
        self.assertEqual((state.screen, state.elapsed), (GameState.INTERIOR, elapsed))
        resumed_at = resume_flight(state)
        state.update(resumed_at + .1)
        self.assertAlmostEqual(state.elapsed, elapsed + .1)

    def test_oxygen_timeout_and_lethal_repair(self):
        state = start_flight()
        now = reach_repair(state, Fault.OXYGEN)
        state.health = 1
        state.update(now + 7.01, held={"A"})
        self.assertEqual((state.screen, state.health), (GameState.RESULT, 0))
        state.update(now + 10)
        self.assertEqual((state.screen, state.failure_reason),
                         (GameState.GAME_OVER, "OXYGEN ERROR"))

    def test_flight_timer_cannot_finish_while_away_from_controls(self):
        state = start_flight(duration=5)
        now = reach_repair(state, Fault.POWER)
        state.update(now + 4)
        self.assertEqual((state.screen, state.health, state.remaining_seconds),
                         (GameState.REPAIR, 3, 4))
        state.update(now + 5)
        state.update(now + 5 + config.RESULT_DURATION)
        self.assertEqual((state.screen, state.health, state.remaining_seconds),
                         (GameState.INTERIOR, 2, 4))
        resumed_at = resume_flight(state)
        state.next_fault_at = 99
        state.update(resumed_at + 4.01)
        self.assertEqual((state.screen, state.health, state.remaining_seconds),
                         (GameState.SUCCESS, 2, 0))

    def test_power_hit_miss_and_timeout(self):
        rng = random.Random(5)
        for special, width in ((False, .20), (True, .10)):
            repair = Repair.start(Fault.POWER, special, 10, rng)
            self.assertAlmostEqual(repair.target[1] - repair.target[0], width)
            target_middle = sum(repair.target) / 2
            self.assertTrue(repair.update(10 + target_middle * config.POWER_PERIOD / 2, {"A"}))
            self.assertFalse(repair.update(10, {"A"}))
            self.assertEqual(repair.duration, config.POWER_DURATION)
            self.assertFalse(repair.update(15, ()))

    def test_comms_normal_and_special_directions_and_wrong_input(self):
        rng = random.Random(4)
        for special, length in ((False, 4), (True, 6)):
            repair = Repair.start(Fault.COMMS, special, 0, rng)
            self.assertEqual(len(repair.sequence), length)
            self.assertFalse(repair.update(.1, {"UP", "DOWN"}))
            for index, direction in enumerate(repair.sequence):
                result = repair.update(index + 1, {direction})
                self.assertEqual(result, True if index + 1 == length else None)
            self.assertEqual(repair.duration, config.COMMS_DURATION)
            self.assertFalse(repair.update(7, ()))

    def test_power_and_comms_timeout_costs_one_health(self):
        for fault in (Fault.POWER, Fault.COMMS):
            with self.subTest(fault=fault):
                state = start_flight()
                now = reach_repair(state, fault)
                deadline = now + state.repair.duration
                state.update(deadline - 0.1)
                self.assertEqual(state.screen, GameState.REPAIR)
                state.update(deadline)
                self.assertEqual((state.screen, state.repair_success, state.health),
                                 (GameState.RESULT, False, config.START_HEALTH - 1))

    def test_special_rewards_once_and_caps_health(self):
        for starting, expected in ((3, 4), (5, 5)):
            state = start_flight()
            now = reach_repair(state, Fault.OXYGEN, special=True)
            state.health = starting
            self.assertEqual(state.repair.goal, 16)
            for tick in range(1, 18):
                state.update(now + tick * .1, pressed={"A"})
            self.assertEqual((state.health, state.repairs_completed), (expected, 1))

    def test_each_repair_returns_to_flight_after_success(self):
        for fault in Fault:
            with self.subTest(fault=fault):
                state = start_flight()
                now = reach_repair(state, fault)
                self.assertEqual(state.screen, GameState.REPAIR)
                repair = state.repair
                if fault == Fault.OXYGEN:
                    for index in range(repair.goal):
                        state.update(now + (index + 1) * .2, pressed={"A"})
                elif fault == Fault.COMMS:
                    for index, direction in enumerate(repair.sequence):
                        state.update(now + (index + 1) * .3, pressed={direction})
                else:
                    middle = sum(repair.target) / 2
                    state.update(now + middle * config.POWER_PERIOD / 2, pressed={"A"})
                self.assertEqual((state.screen, state.repair_success, state.repairs_completed),
                                 (GameState.RESULT, True, 1))
                position = state.walker.x, state.walker.y
                state.update(state.screen_started_at + config.RESULT_DURATION + .01)
                self.assertEqual((state.screen, state.fault, state.health),
                                 (GameState.INTERIOR, None, config.START_HEALTH))
                self.assertEqual((state.walker.x, state.walker.y), position)
                elapsed, defense_time, defense = state.elapsed, state.defense.clock, state.defense
                state.update(state.last_update_at + 1, pressed={"A"})
                self.assertEqual(state.screen, GameState.INTERIOR)
                resume_flight(state)
                self.assertEqual(state.screen, GameState.COCKPIT)
                self.assertEqual((state.elapsed, state.defense.clock), (elapsed, defense_time))
                self.assertIs(state.defense, defense)
                self.assertGreater(state.next_fault_at, elapsed)

    def test_render_all_screens_and_keep_existing_hud(self):
        state = FlightState(started_at=0)
        self.assertEqual(draw_screen(state, 0).size, (240, 240))
        for fault in Fault:
            state = start_flight()
            now = reach_repair(state, fault, special=True)
            for screen in (GameState.COCKPIT, GameState.WARNING, GameState.INTERIOR, GameState.REPAIR,
                           GameState.RESULT):
                state.screen = screen
                frame = draw_screen(state, now)
                self.assertEqual((frame.mode, frame.size), ("RGB", (240, 240)))
                hud = (0, 0, 240, HUD_HEIGHT)
                self.assertEqual(frame.crop(hud).tobytes(),
                                 draw_main_screen(state).crop(hud).tobytes())

    def test_short_duration_options_and_validation(self):
        self.assertEqual(main.flight_seconds("120"), 120)
        self.assertEqual(main.fault_seconds("0.5"), .5)
        for value in ("0", "121", "nan", "inf"):
            with self.assertRaises(main.argparse.ArgumentTypeError):
                main.flight_seconds(value)
        with self.assertRaises(ValueError):
            FlightState(fault_interval=(25, 15))

    def test_hardware_loop_starts_with_a_then_exits_with_b(self):
        clock = [0.0]
        frames = []

        class Button:
            def __init__(self, value):
                self._value = value

            @property
            def value(self):
                return self._value()

        joystick = SimpleNamespace(**{attr: Button(lambda: True) for attr in main.ATTRIBUTES})
        joystick.button_A = Button(lambda: not (.03 <= clock[0] < .07))
        joystick.button_B = Button(lambda: clock[0] < .3)
        hardware = SimpleNamespace(joystick=joystick, show=frames.append)
        state = FlightState(duration=.1, started_at=0)
        startup_frame = draw_screen(state, 0)
        def check_title_before_preload(*args):
            self.assertEqual(len(frames), 1)
            self.assertEqual(frames[0].tobytes(), startup_frame.tobytes())
        with patch.object(main.time, "monotonic", side_effect=lambda: clock[0]), \
             patch.object(main.time, "sleep", side_effect=lambda dt: clock.__setitem__(0, clock[0] + dt)), \
             patch.object(main, "load_background", side_effect=check_title_before_preload), \
             patch.object(main, "FlightState", return_value=state):
            main.run(hardware, .1)
        self.assertEqual(state.screen, GameState.SUCCESS)
        self.assertGreaterEqual(clock[0], .3)
        self.assertGreaterEqual(len(frames), 3)

    def test_cleanup_on_normal_exit_ctrl_c_and_unexpected_exception(self):
        for error in (None, KeyboardInterrupt, RuntimeError):
            with patch.object(main, "Hardware") as hardware, \
                 patch.object(main, "run", side_effect=error), \
                 patch("sys.argv", ["main.py"]):
                if error is RuntimeError:
                    with self.assertRaises(RuntimeError):
                        main.main()
                else:
                    main.main()
                hardware.return_value.close.assert_called_once_with()

    def test_held_interaction_button_does_not_count_as_first_repair_press(self):
        state = start_flight()
        enter_interior(state, Fault.OXYGEN)
        walk_axis(state, "DOWN", 52)
        walk_axis(state, "LEFT", 90)
        began = state.last_update_at
        clock = [began]

        def a_released():
            elapsed = clock[0] - began
            return not (.03 <= elapsed < .13 or .17 <= elapsed < .24)

        buttons = {attr: SimpleNamespace(value=True) for attr in main.ATTRIBUTES}

        class Button:
            def __init__(self, value):
                self.read = value

            @property
            def value(self):
                return self.read()

        buttons["button_A"] = Button(a_released)
        buttons["button_B"] = Button(lambda: clock[0] - began < .27)
        hardware = SimpleNamespace(joystick=SimpleNamespace(**buttons), show=lambda image: None)
        with patch.object(main, "FlightState", return_value=state), \
             patch.object(main.time, "monotonic", side_effect=lambda: clock[0]), \
             patch.object(main.time, "sleep", side_effect=lambda dt: clock.__setitem__(0, clock[0] + dt)):
            main.run(hardware)
        self.assertEqual((state.screen, state.repair.progress), (GameState.REPAIR, 1))


if __name__ == "__main__":
    unittest.main()
