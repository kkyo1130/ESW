from dataclasses import dataclass, field
import math
import time


FLIGHT_DURATION = 60.0

@dataclass
class FlightState:
    duration: float = FLIGHT_DURATION
    health: int = field(default=3, init=False)
    max_health: int = field(default=3, init=False)
    elapsed: float = field(default=0.0, init=False)
    started_at: float = field(default_factory=time.monotonic)

    def __post_init__(self):
        if not math.isfinite(self.duration) or self.duration <= 0:
            raise ValueError("Flight duration must be a finite positive number")

    def update(self, now=None):
        now = time.monotonic() if now is None else now
        self.elapsed = min(self.duration, max(self.elapsed, now - self.started_at))

    @property
    def progress(self):
        return self.elapsed / self.duration

    @property
    def remaining_seconds(self):
        return math.ceil(max(0.0, self.duration - self.elapsed))
