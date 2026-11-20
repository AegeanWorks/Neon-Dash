"""Neon Dash deterministic simulation core.

Pure state and rules: no rendering, no window, no filesystem. Every draw comes
from a seeded ``RandomStream`` so a run replays byte-for-byte under
``keystone.testing.assert_deterministic``. The GameModule adapter in
``neon_dash.game`` is responsible only for presenting this state.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from keystone.rng import RandomStream

LANES = (-2.2, 0.0, 2.2)
LANE_COUNT = len(LANES)

START_SPEED = 9.0
MAX_SPEED = 22.0
SPEED_RAMP = 0.25
START_SPAWN = 1.4
MIN_SPAWN = 0.72
SPAWN_RAMP = 0.02

GRAVITY = -22.0
JUMP_VELOCITY = 8.2
RUNNER_Y = 0.45
RUNNER_HALF = 0.45
BARRIER_TOP = 0.9
LANE_SPEED = 14.0

SPAWN_Z = -38.0
ORB_OFFSET_Z = -0.5
DESPAWN_Z = 6.0
HIT_Z = 1.0

BASE_LIVES = 3
INVULN_TIME = 1.0
PICKUP_BONUS = 25
MAX_DT = 0.05


@dataclass
class Barrier:
    """One low block occupying a single lane."""

    lane: int
    z: float


@dataclass
class Orb:
    """One collectible hovering in a single lane."""

    lane: int
    z: float


class NeonDashSim:
    """Advance runner, obstacles and pickups by fixed steps (no I/O)."""

    def __init__(self, seed: int = 0) -> None:
        self.seed = seed
        self.rng = RandomStream(seed)
        self.reset()

    def reset(self) -> None:
        """Start a fresh run; the RNG stream continues for the next sequence."""
        self.time = 0.0
        self.distance = 0.0
        self.speed = START_SPEED
        self.spawn_interval = START_SPAWN
        self.spawn_timer = 0.45
        self.lane = 1
        self.x = LANES[1]
        self.y = RUNNER_Y
        self.vy = 0.0
        self.grounded = True
        self.lives = BASE_LIVES
        self.score = 0
        self.best = 0
        self.pickups_taken = 0
        self.hits = 0
        self.invuln = 0.0
        self.state = "running"
        self.last_event = ""
        self.event_t = 999.0
        self._axis_prev = 0.0
        self.barriers: list[Barrier] = []
        self.orbs: list[Orb] = []

    def step(
        self,
        dt: float,
        right: float = 0.0,
        jump: bool = False,
        restart: bool = False,
    ) -> None:
        """Advance one fixed tick from sampled input flags."""
        dt = max(0.0, min(float(dt), MAX_DT))
        if restart:
            self.reset()
            self._emit("restart")
            return
        self.time += dt
        self.event_t += dt
        if self.state != "running":
            return

        self._steer(right)
        self._jump(jump, dt)
        self.speed = min(MAX_SPEED, self.speed + SPEED_RAMP * dt)
        self.distance += self.speed * dt
        self.score = int(self.distance) + self.pickups_taken * PICKUP_BONUS
        self.best = max(self.best, self.score)
        if self.invuln > 0.0:
            self.invuln = max(0.0, self.invuln - dt)

        self.spawn_timer -= dt
        if self.spawn_timer <= 0.0:
            self._spawn_row()
            self.spawn_interval = max(MIN_SPAWN, self.spawn_interval - SPAWN_RAMP)
            self.spawn_timer += self.spawn_interval

        travel = self.speed * dt
        for barrier in self.barriers:
            barrier.z += travel
        for orb in self.orbs:
            orb.z += travel
        self._resolve_collisions()
        self.barriers = [b for b in self.barriers if b.z < DESPAWN_Z]
        self.orbs = [o for o in self.orbs if o.z < DESPAWN_Z]

    def _steer(self, right: float) -> None:
        """Change lane on an axis edge, then glide toward the target lane."""
        if self._axis_prev <= 0.5 and right > 0.5:
            self.lane = min(LANE_COUNT - 1, self.lane + 1)
        elif self._axis_prev >= -0.5 and right < -0.5:
            self.lane = max(0, self.lane - 1)
        self._axis_prev = right

    def _glide(self, dt: float) -> None:
        """Glide the runner toward the current lane centre."""
        target = LANES[self.lane]
        diff = target - self.x
        step = LANE_SPEED * dt
        if abs(diff) <= step:
            self.x = target
        else:
            self.x += math.copysign(step, diff)

    def _jump(self, jump: bool, dt: float) -> None:
        self._glide(dt)
        if jump and self.grounded:
            self.vy = JUMP_VELOCITY
            self.grounded = False
            self._emit("jump")
        if not self.grounded:
            self.vy += GRAVITY * dt
            self.y += self.vy * dt
            if self.y <= RUNNER_Y:
                self.y = RUNNER_Y
                self.vy = 0.0
                self.grounded = True

    def _spawn_row(self) -> None:
        order = [0, 1, 2]
        for index in range(LANE_COUNT):
            other = self.rng.randint(index, LANE_COUNT - 1)
            order[index], order[other] = order[other], order[index]
        blocked = 1 if self.rng.random() < 0.65 else 2
        for lane in order[:blocked]:
            self.barriers.append(Barrier(lane=lane, z=SPAWN_Z))
        free = order[blocked:]
        if free and self.rng.random() < 0.6:
            self.orbs.append(Orb(lane=free[0], z=SPAWN_Z + ORB_OFFSET_Z))

    def _resolve_collisions(self) -> None:
        if self.invuln <= 0.0:
            for barrier in self.barriers:
                if (
                    barrier.lane == self.lane
                    and abs(barrier.z) < HIT_Z
                    and self.y - RUNNER_HALF < BARRIER_TOP
                ):
                    self.lives -= 1
                    self.hits += 1
                    self.invuln = INVULN_TIME
                    barrier.z = DESPAWN_Z
                    self._emit("hit")
                    break
        for orb in self.orbs:
            if orb.lane == self.lane and abs(orb.z) < HIT_Z:
                self.pickups_taken += 1
                self.score = int(self.distance) + self.pickups_taken * PICKUP_BONUS
                self.best = max(self.best, self.score)
                orb.z = DESPAWN_Z
                self._emit("pickup")
                break
        if self.lives <= 0:
            self.state = "over"

    def _emit(self, event: str) -> None:
        self.last_event = event
        self.event_t = 0.0

    def snapshot(self) -> dict[str, object]:
        """Public, JSON-safe progress record (hashed by the replay gate)."""
        return {
            "game": "neon-dash",
            "state": self.state,
            "time": round(self.time, 4),
            "distance": round(self.distance, 3),
            "score": self.score,
            "best": self.best,
            "lives": self.lives,
            "hits": self.hits,
            "lane": self.lane,
            "x": round(self.x, 3),
            "y": round(self.y, 3),
            "speed": round(self.speed, 3),
            "pickups": self.pickups_taken,
            "invuln": round(self.invuln, 3),
            "barriers": [[b.lane, round(b.z, 3)] for b in self.barriers],
            "orbs": [[o.lane, round(o.z, 3)] for o in self.orbs],
        }

    def full_state(self) -> dict[str, object]:
        """Hidden replay state: RNG, timers and velocity (not the HUD record)."""
        return {
            "rng": self.rng.snapshot().to_dict(),
            "time": round(self.time, 6),
            "spawn_timer": round(self.spawn_timer, 6),
            "spawn_interval": round(self.spawn_interval, 6),
            "vy": round(self.vy, 6),
            "grounded": self.grounded,
            "axis_prev": round(self._axis_prev, 6),
            "barriers": [[b.lane, round(b.z, 6)] for b in self.barriers],
            "orbs": [[o.lane, round(o.z, 6)] for o in self.orbs],
        }
