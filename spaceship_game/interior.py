"""Cockpit world coordinates, collision and joystick movement."""
from dataclasses import dataclass, field
from functools import lru_cache
import math

if __package__:
    from . import config
    from .minigames import Fault
else:
    import config
    from minigames import Fault

DESIGN_SIZE = 360
VIEW_SIZE = (240, 176)
BODY_RADIUS = (7, 5)
DIRECTIONS = ("down", "up", "left", "right")


@dataclass(frozen=True)
class Station:
    art: tuple[int, int, int, int]
    solid: tuple[int, int, int, int]
    reach: tuple[int, int, int, int]
    light: tuple[int, int]


@dataclass(frozen=True)
class Layout:
    size: tuple[int, int]
    floor: tuple[int, int, int, int]
    window: tuple[int, int, int, int]
    stations: dict
    spawn: tuple[int, int]

    @property
    def obstacles(self):
        return (self.window, *(station.solid for station in self.stations.values()))


@lru_cache(maxsize=4)
def get_layout(size):
    width, height = size
    if width < 240 or height < 240:
        raise ValueError("Interior map dimensions must be at least 240 px")

    def point(x, y):
        return round(x * width / DESIGN_SIZE), round(y * height / DESIGN_SIZE)

    def rect(left, top, right, bottom):
        return (*point(left, top), *point(right, bottom))

    def station(art, solid, reach, light):
        return Station(rect(*art), rect(*solid), rect(*reach), point(*light))

    stations = {
        None: station((131, 75, 229, 112), (131, 75, 229, 112),
                      (136, 112, 224, 147), (215, 84)),
        Fault.OXYGEN: station((20, 140, 71, 230), (20, 140, 71, 230),
                              (71, 147, 107, 228), (61, 150)),
        Fault.POWER: station((289, 140, 340, 230), (289, 140, 340, 230),
                             (253, 147, 289, 228), (329, 150)),
        Fault.COMMS: station((125, 286, 235, 335), (125, 286, 235, 335),
                             (127, 252, 233, 286), (223, 296)),
    }
    return Layout(size, rect(14, 14, 346, 346), rect(84, 18, 276, 67),
                  stations, point(180, 133))


def _current_layout():
    return get_layout(config.INTERIOR_MAP_SIZE)


@dataclass
class Walker:
    layout: Layout = field(default_factory=_current_layout)
    x: float = field(init=False)
    y: float = field(init=False)
    facing: str = "down"
    walking: bool = False
    walk_time: float = 0.0

    def __post_init__(self):
        self.x, self.y = self.layout.spawn

    def in_range(self, fault):
        left, top, right, bottom = self.layout.stations[fault].reach
        return left <= self.x < right and top <= self.y < bottom

    def _move_axis(self, axis, distance):
        pos = (self.x, self.y)
        side = 1 - axis
        radius, side_radius = BODY_RADIUS[axis], BODY_RADIUS[side]
        lower = self.layout.floor[axis] + radius
        upper = self.layout.floor[axis + 2] - radius
        for box in self.layout.obstacles:
            if box[side] - side_radius < pos[side] < box[side + 2] + side_radius:
                if pos[axis] <= box[axis] - radius:
                    upper = min(upper, box[axis] - radius)
                elif pos[axis] >= box[axis + 2] + radius:
                    lower = max(lower, box[axis + 2] + radius)
        return min(upper, max(lower, pos[axis] + distance))

    def move(self, dt, dx, dy):
        if dx or dy:
            if dx:
                self.facing = "right" if dx > 0 else "left"
            else:
                self.facing = "down" if dy > 0 else "up"
        distance = config.INTERIOR_SPEED * dt / (math.sqrt(2) if dx and dy else 1)
        previous = self.x, self.y
        # Substeps distribute diagonal movement evenly around corners.
        if distance > 0 and (dx or dy):
            steps = max(1, math.ceil(min(distance, max(self.layout.size) * 2) / 4))
            stride = distance / steps
            for _ in range(steps):
                self.x = self._move_axis(0, dx * stride)
                self.y = self._move_axis(1, dy * stride)
        self.walking = previous != (self.x, self.y)
        self.walk_time = self.walk_time + dt if self.walking else 0.0

    @property
    def frame(self):
        return (int(self.walk_time * 8) % 4) if self.walking else None

    @property
    def camera(self):
        return self.camera_for(VIEW_SIZE)

    def camera_for(self, view_size):
        return tuple(min(world - view, max(0, round(pos - view / 2)))
                     for world, view, pos in zip(self.layout.size, view_size, (self.x, self.y)))
