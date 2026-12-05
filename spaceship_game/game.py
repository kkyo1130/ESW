from dataclasses import dataclass, field
from enum import Enum, auto
import math
import random
import time

if __package__:
    from . import config
    from .asteroid import Defense
    from .interior import Walker
    from .minigames import Fault, Repair
else:
    import config
    from asteroid import Defense
    from interior import Walker
    from minigames import Fault, Repair

FLIGHT_DURATION = config.FLIGHT_DURATION


class GameState(Enum):
    TITLE = auto()
    COCKPIT = auto()
    WARNING = auto()
    INTERIOR = auto()
    REPAIR = auto()
    RESULT = auto()
    SUCCESS = auto()
    GAME_OVER = auto()


@dataclass
class FlightState:
    duration: float = FLIGHT_DURATION
    started_at: float = field(default_factory=time.monotonic)
    fault_interval: tuple[float, float] | None = None
    rng: random.Random = field(default_factory=random.Random, repr=False)
    health: int = field(default=config.START_HEALTH, init=False)
    max_health: int = field(default=config.MAX_HEALTH, init=False)
    health_change: tuple[int, float] | None = field(default=None, init=False)
    elapsed: float = field(default=0.0, init=False)
    screen: GameState = field(default=GameState.TITLE, init=False)
    fault: Fault | None = field(default=None, init=False)
    last_fault: Fault | None = field(default=None, init=False)
    special: bool = field(default=False, init=False)
    repair: Repair | None = field(default=None, init=False)
    repair_success: bool | None = field(default=None, init=False)
    travel_deadline: float | None = field(default=None, init=False)
    travel_timed_out: bool = field(default=False, init=False)
    repairs_completed: int = field(default=0, init=False)
    failure_reason: str = field(default="", init=False)
    screen_started_at: float = field(init=False)
    next_fault_at: float = field(default=0.0, init=False)
    level_notice_until: float = field(default=0.0, init=False)
    walker: Walker = field(default_factory=Walker, init=False)
    last_update_at: float = field(init=False)
    defense: Defense = field(default_factory=Defense, init=False)

    def __post_init__(self):
        if not math.isfinite(self.duration) or self.duration <= 0:
            raise ValueError("Flight duration must be a finite positive number")
        if self.fault_interval is not None:
            minimum, maximum = self.fault_interval
            if not 0 < minimum <= maximum < math.inf:
                raise ValueError("Fault interval must be finite, positive, and ordered")
        self.screen_started_at = self.last_update_at = self.started_at

    def _start(self, now):
        fresh = FlightState(self.duration, now, self.fault_interval, self.rng)
        self.__dict__.clear()
        self.__dict__.update(vars(fresh))
        self._schedule_fault()
        self._enter(GameState.COCKPIT, now)

    def _schedule_fault(self):
        interval = self.fault_interval or config.FAULT_INTERVALS[self.level - 1]
        self.next_fault_at = self.elapsed + self.rng.uniform(*interval)

    def _enter(self, screen, now):
        self.screen = screen
        self.screen_started_at = now

    def update(self, now=None, pressed=(), held=()):
        now = time.monotonic() if now is None else now
        dt = max(0, now - self.last_update_at)
        self.last_update_at = now

        if self.screen in (GameState.TITLE, GameState.SUCCESS, GameState.GAME_OVER):
            if "A" in pressed:
                self._start(now)
            return
        if self.screen == GameState.RESULT:
            if now - self.screen_started_at >= config.RESULT_DURATION:
                self._leave_result(now)
            return

        if self.screen == GameState.WARNING:
            if now >= self.screen_started_at + config.WARNING_DURATION:
                self.walker = Walker()
                self.travel_deadline = now + self.travel_limit
                self._enter(GameState.INTERIOR, now)
            return
        if self.screen == GameState.REPAIR:
            result = self.repair.update(now, pressed)
            if result is not None:
                self._finish_repair(result, now)
            return

        dx = ("RIGHT" in held) - ("LEFT" in held)
        dy = ("DOWN" in held) - ("UP" in held)
        if self.screen == GameState.INTERIOR:
            if self.travel_deadline is not None and now >= self.travel_deadline:
                self.travel_timed_out = True
                self._finish_repair(False, now)
                return
            self.walker.move(dt, dx, dy)
            if "A" in pressed and self.walker.in_range(self.fault):
                if self.fault is None:
                    self._schedule_fault()
                    grace = config.FLIGHT_RESUME_GRACE
                    self.next_fault_at = max(self.next_fault_at, self.elapsed + grace)
                    self.defense.approach_paused_until = self.defense.clock + grace
                    self._enter(GameState.COCKPIT, now)
                else:
                    self.travel_deadline = None
                    self.repair = Repair.start(self.fault, self.special, now, self.rng, self.level)
                    self._enter(GameState.REPAIR, now)
            return

        previous_level = self.level
        self.elapsed = min(self.duration, self.elapsed + dt)
        if self.level > previous_level:
            self.level_notice_until = now + config.LEVEL_NOTICE_DURATION
        if self.elapsed >= self.duration:
            self._enter(GameState.SUCCESS, now)
            return

        if dx and dy:
            dx /= math.sqrt(2)
            dy /= math.sqrt(2)
        self._update_defense(now, dt, dx, dy, "A" in held or "A" in pressed)

    def _set_health(self, health, now):
        if self.health != health:
            self.health_change = (self.health, now)
            self.health = health

    def _update_defense(self, now, dt, dx, dy, firing):
        fault_due = self.elapsed >= self.next_fault_at
        if self.defense.update(dt, dx, dy, firing, self.level, self.rng,
                               allow_spawn=not fault_due):
            self._set_health(self.health - 1, now)
            if self.health == 0:
                self.failure_reason = "ASTEROID IMPACT"
                self._enter(GameState.GAME_OVER, now)
                return
        if (fault_due and not self.defense.asteroids
                and self.defense.clock >= self.defense.flash_until):
            laser = self.defense.laser
            bursts = self.defense.bursts
            if laser is not None and bursts and laser[2] == bursts[-1][2]:
                return
            self.fault = self.rng.choice(tuple(fault for fault in Fault if fault != self.last_fault))
            self.last_fault = self.fault
            self.special = self.rng.random() < config.SPECIAL_CHANCE
            self.defense.bursts.clear()
            self.defense.laser = None
            self._enter(GameState.WARNING, now)

    def _finish_repair(self, success, now):
        self.travel_deadline = None
        self.repair_success = success
        if success:
            self.repairs_completed += 1
            if self.special:
                self._set_health(min(self.max_health, self.health + 1), now)
        else:
            self._set_health(self.health - 1, now)
            if self.health == 0:
                self.failure_reason = ("TRAVEL TIMEOUT" if self.travel_timed_out
                                       else self.fault.title(self.special))
        self._enter(GameState.RESULT, now)

    def _leave_result(self, now):
        self.special = False
        self.travel_timed_out = False
        if self.health == 0:
            self._enter(GameState.GAME_OVER, now)
            return
        self.fault = self.repair = self.repair_success = None
        self._enter(GameState.INTERIOR, now)

    @property
    def travel_limit(self):
        return config.FAULT_TRAVEL_LIMITS[self.level - 1][int(self.special)]

    @property
    def level(self):
        levels = len(config.FAULT_INTERVALS)
        return min(levels, int(self.elapsed / (self.duration / levels)) + 1)

    @property
    def progress(self):
        return self.elapsed / self.duration

    @property
    def remaining_seconds(self):
        return math.ceil(max(0.0, self.duration - self.elapsed))
