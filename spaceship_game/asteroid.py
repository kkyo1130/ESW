from dataclasses import dataclass, field
from math import hypot

if __package__:
    from . import config
else:
    import config


@dataclass
class Asteroid:
    x: float
    y: float
    travel_time: float
    max_radius: float
    age: float = 0.0
    drift_x: float = 0.0
    drift_y: float = 0.0
    max_health: int = 1
    health: int = field(init=False)
    hit_at: float = -float("inf")

    def __post_init__(self):
        self.health = self.max_health

    @property
    def large(self):
        return self.max_health > 1

    @property
    def radius(self):
        start = 3 * config.LARGE_ASTEROID_SIZE_SCALE if self.large else 3
        return start + (self.max_radius - start) * min(1, self.age / self.travel_time)


@dataclass
class Defense:
    aim_x: float = 120.0
    aim_y: float = 92.0
    clock: float = 0.0
    asteroids: list[Asteroid] = field(default_factory=list)
    bursts: list[tuple[float, float, float]] = field(default_factory=list)
    laser: tuple[float, float, float] | None = None
    next_shot_at: float = 0.0
    next_asteroid_at: float = 0.0
    immune_until: float = 0.0
    flash_until: float = 0.0
    destroyed: int = 0
    approach_paused_until: float = 0.0
    _pending_spawn: tuple[int, bool] | None = field(default=None, init=False, repr=False)

    def update(self, dt, dx, dy, firing, level, rng, *, allow_spawn=True):
        previous_clock = self.clock
        self.clock += dt
        left, top, right, bottom = config.AIM_BOUNDS
        self.aim_x = min(right, max(left, self.aim_x + dx * config.AIM_SPEED * dt))
        self.aim_y = min(bottom, max(top, self.aim_y + dy * config.AIM_SPEED * dt))
        self.bursts = [burst for burst in self.bursts if self.clock - burst[2] < 0.3]
        if self.laser and self.clock - self.laser[2] >= config.LASER_FLASH_DURATION:
            self.laser = None

        travel_dt = max(0.0, self.clock - max(previous_clock, self.approach_paused_until))
        for rock in self.asteroids:
            rock.age += travel_dt
            x_margin, y_margin = (16, 13) if rock.large else (8, 8)
            rock.x = min(right - x_margin, max(left + x_margin, rock.x + rock.drift_x * travel_dt))
            rock.y = min(bottom - y_margin, max(top + y_margin, rock.y + rock.drift_y * travel_dt))
        active = [rock for rock in self.asteroids if rock.age < rock.travel_time]
        collision = len(active) != len(self.asteroids)
        self.asteroids = active
        stage = level - 1
        if (allow_spawn and self.clock >= max(self.next_asteroid_at, self.approach_paused_until)
                and len(active) < config.ASTEROID_LIMITS[stage]):
            self._spawn(stage, rng)

        if firing and self.clock >= self.next_shot_at:
            self._fire()

        if collision and self.clock >= self.immune_until:
            self.immune_until = self.clock + config.DAMAGE_IMMUNITY
            self.flash_until = self.clock + config.IMPACT_FLASH_DURATION
            return True
        return False

    def _spawn(self, stage, rng):
        left, top, right, bottom = config.AIM_BOUNDS
        if self._pending_spawn is None or self._pending_spawn[0] != stage:
            chance = config.LARGE_ASTEROID_CHANCE[stage]
            self._pending_spawn = stage, chance > 0 and rng.random() < chance
        _, large = self._pending_spawn
        speed = config.ASTEROID_APPROACH_SPEEDS[stage]
        size = 1.0
        x_margin, y_top, y_bottom = 10, 12, 10
        if large:
            speed *= config.LARGE_ASTEROID_SPEED_SCALE[stage]
            size = config.LARGE_ASTEROID_SIZE_SCALE
            x_margin, y_top, y_bottom = 16, 18, 13
        for _ in range(config.ASTEROID_SPAWN_ATTEMPTS):
            candidate = Asteroid(
                rng.uniform(left + x_margin, right - x_margin),
                rng.uniform(top + y_top, bottom - y_bottom),
                rng.uniform(*config.ASTEROID_TRAVEL_TIMES[stage])
                * config.ASTEROID_IMPACT_TIME_SCALE / speed,
                rng.uniform(9, 15) * size * config.ASTEROID_IMPACT_RADIUS_SCALE,
                drift_x=rng.uniform(-4, 4), drift_y=rng.uniform(1, 3),
                max_health=config.LARGE_ASTEROID_HEALTH[stage] if large else 1)
            if all(self._has_clearance(candidate, rock) for rock in self.asteroids):
                self.asteroids.append(candidate)
                self._pending_spawn = None
                self.next_asteroid_at = self.clock + rng.uniform(*config.ASTEROID_INTERVALS[stage])
                return
        self.next_asteroid_at = self.clock + config.ASTEROID_SPAWN_RETRY

    @staticmethod
    def _has_clearance(candidate, rock):
        remaining = rock.travel_time - rock.age
        if abs(candidate.travel_time - remaining) < config.ASTEROID_IMPACT_GAP:
            return False
        # Bound how far both centers can move while both rocks are still present.
        drift_budget = min(candidate.travel_time, remaining) * (
            hypot(candidate.drift_x, candidate.drift_y) + hypot(rock.drift_x, rock.drift_y))
        distance = hypot(candidate.x - rock.x, candidate.y - rock.y)
        return distance >= (candidate.max_radius + rock.max_radius
                            + config.ASTEROID_TARGET_CLEARANCE + drift_budget)

    def _fire(self):
        self.laser = (self.aim_x, self.aim_y, self.clock)
        self.next_shot_at = self.clock + config.LASER_COOLDOWN
        hits = [rock for rock in self.asteroids
                if rock.age < rock.travel_time and
                (rock.x - self.aim_x) ** 2 + (rock.y - self.aim_y) ** 2
                <= (rock.radius + config.LASER_AIM_MARGIN) ** 2]
        if hits:
            rock = max(hits, key=lambda target: target.age / target.travel_time)
            rock.health -= 1
            rock.hit_at = self.clock
            if rock.health > 0:
                return
            self.asteroids.remove(rock)
            self.bursts.append((rock.x, rock.y, self.clock))
            self.destroyed += 1
            if not self.asteroids:
                self.next_asteroid_at = min(self.next_asteroid_at,
                                            self.clock + config.ASTEROID_EMPTY_RESPAWN)
