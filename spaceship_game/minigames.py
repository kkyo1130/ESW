from dataclasses import dataclass
from enum import Enum

if __package__:
    from . import config
else:
    import config

DIRECTIONS = ("UP", "RIGHT", "DOWN", "LEFT")


class Fault(Enum):
    OXYGEN = ("OXYGEN ERROR", "OXYGEN LEAK", 40, "O2 SUPPLY")
    POWER = ("POWER ERROR", "ENGINE OVERHEAT", 120, "POWER")
    COMMS = ("COMMS ERROR", "SOLAR WIND", 200, "COMMS")

    @property
    def station(self):
        return self.value[2], 164, self.value[3]

    def title(self, special):
        return self.value[int(special)]


@dataclass
class Repair:
    fault: Fault
    special: bool
    started_at: float
    duration: float
    goal: int = 0
    sequence: tuple[str, ...] = ()
    target: tuple[float, float] = (0.0, 0.0)
    progress: int = 0

    @classmethod
    def start(cls, fault, special, now, rng, level=1):
        stage = level - 1
        time_scale = config.REPAIR_TIME_SCALES[stage]
        if fault == Fault.OXYGEN:
            goal = config.SPECIAL_OXYGEN_GOAL if special else config.OXYGEN_GOAL
            goal += config.OXYGEN_EXTRA_PRESSES[stage]
            return cls(fault, special, now, config.OXYGEN_DURATION * time_scale, goal=goal)
        if fault == Fault.POWER:
            width = config.SPECIAL_POWER_TARGET_WIDTH if special else config.POWER_TARGET_WIDTH
            width *= config.POWER_WIDTH_SCALES[stage]
            left = rng.uniform(0.15, 0.85 - width)
            return cls(fault, special, now, config.POWER_DURATION * time_scale,
                       target=(left, left + width))
        length = config.SPECIAL_COMMS_LENGTH if special else config.COMMS_LENGTH
        length += config.COMMS_EXTRA_DIRECTIONS[stage]
        sequence = tuple(rng.choice(DIRECTIONS) for _ in range(length))
        return cls(fault, special, now, config.COMMS_DURATION * time_scale,
                   goal=length, sequence=sequence)

    def marker(self, now):
        phase = (now - self.started_at) % config.POWER_PERIOD / config.POWER_PERIOD
        return 1 - abs(2 * phase - 1)

    def remaining(self, now):
        return max(0.0, self.started_at + self.duration - now)

    def update(self, now, pressed):
        if self.remaining(now) == 0:
            return False
        if self.fault == Fault.OXYGEN and "A" in pressed:
            self.progress += 1
            return True if self.progress == self.goal else None
        if self.fault == Fault.POWER and "A" in pressed:
            return self.target[0] <= self.marker(now) <= self.target[1]
        if self.fault == Fault.COMMS:
            directions = set(DIRECTIONS).intersection(pressed)
            if directions:
                if directions != {self.sequence[self.progress]}:
                    return False
                self.progress += 1
                return True if self.progress == self.goal else None
        return None
