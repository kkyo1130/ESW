import random
import unittest
from unittest.mock import patch

if __package__:
    from .. import config, screens
    from ..game import Fault, FlightState, GameState
else:
    import config
    import screens
    from game import Fault, FlightState, GameState


class CriticalUiTests(unittest.TestCase):
    def render(self, state, now):
        with patch.object(screens, "_text", wraps=screens._text) as text:
            frame = screens.draw_screen(state, now)
        self.assertEqual((frame.mode, frame.size), ("RGB", (240, 240)))
        return frame, {call.args[2] for call in text.call_args_list}

    def test_label_follows_fault_roll_and_clears_after_repair(self):
        # A Stage 1 critical event and a Stage 3 regular event exercise the
        # severity roll independently of the stage number.
        for fault in Fault:
            for special, elapsed in ((True, 0), (False, 81)):
                with self.subTest(fault=fault, special=special):
                    state = FlightState(started_at=0, rng=random.Random(3))
                    state.update(0, pressed={"A"})
                    state.elapsed = state.next_fault_at = elapsed
                    with patch.object(state.rng, "choice", return_value=fault), \
                         patch.object(state.rng, "random",
                                      return_value=0.0 if special else 1.0):
                        state.update(0)
                    self.assertIs(state.screen, GameState.WARNING)
                    self.assertEqual(state.special, special)
                    warning, labels = self.render(state, 0)
                    expected_edge = (255, 48, 77) if special else (237, 145, 60)
                    self.assertEqual(warning.getpixel((0, 100)), expected_edge)
                    edge_later = screens.draw_screen(state, .35).getpixel((0, 100))
                    self.assertNotEqual(edge_later, expected_edge)
                    self.assertEqual("CRITICAL EVENT" in labels, special)
                    self.assertEqual("고난도 긴급 수리" in labels, special)

                    start = config.WARNING_DURATION
                    state.update(start)
                    _, labels = self.render(state, start)
                    station = screens.INTERIOR_STATION_NAMES[fault]
                    self.assertEqual(f"CRITICAL · {station}" in labels, special)
                    self.assertTrue(any(label.endswith(f"{station} 장치로 이동") for label in labels))

                    left, top, right, bottom = state.walker.layout.stations[fault].reach
                    state.walker.x, state.walker.y = (left + right) / 2, (top + bottom) / 2
                    start += .01
                    state.update(start, pressed={"A"})
                    self.assertIs(state.screen, GameState.REPAIR)
                    _, labels = self.render(state, start)
                    repair = state.repair
                    self.assertEqual("CRITICAL EVENT" in labels, special)
                    if special:
                        self.assertIn(f"남은 시간 {repair.duration:.1f} / {repair.duration:.1f}초",
                                      labels)
                        if fault is Fault.POWER:
                            low, high = repair.target
                            self.assertIn(f"목표 {low:.1%}–{high:.1%}", labels)
                        elif fault is Fault.COMMS:
                            self.assertIn(f"입력 0/{repair.goal}", labels)
                        else:
                            self.assertIn(f"A 연타  0/{repair.goal}", labels)

                    state.update(start + repair.duration + .01)
                    self.assertIs(state.screen, GameState.RESULT)
                    state.update(state.screen_started_at + config.RESULT_DURATION + .01)
                    self.assertIs(state.screen, GameState.INTERIOR)
                    self.assertFalse(state.special)
                    self.assertIsNone(state.fault)
                    _, labels = self.render(state, state.screen_started_at)
                    self.assertFalse(any("CRITICAL" in label for label in labels))


if __name__ == "__main__":
    unittest.main()
