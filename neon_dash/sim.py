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
MIN_SPAWN = 0.62
SPAWN_RAMP = 0.02

GRAVITY = -22.0
JUMP_VELOCITY = 8.2
RUNNER_Y = 0.45
RUNNER_HALF = 0.45
LOW_TOP = 0.9
HIGH_TOP = 2.6
LANE_SPEED = 14.0

SPAWN_Z = -38.0
ORB_OFFSET_Z = -0.5
DESPAWN_Z = 6.0
HIT_Z = 1.0
NEAR_MISS_Z = 0.7

BASE_LIVES = 3
INVULN_TIME = 1.0
PICKUP_BONUS = 25
NEAR_MISS_BONUS = 10
POWERUP_BONUS = 50
MAX_COMBO = 9
COMBO_WINDOW = 5.0
STAGE_DISTANCE = 300.0
MAX_STAGE = 6
MAX_DT = 0.05
INTRO_TIMEOUT = 2.5
GOAL_DISTANCE = 1200.0
ZONE_MARKS = (400.0, 800.0)
ZONE_COUNT = len(ZONE_MARKS) + 1
ZONE_BONUS = 100
HUNTER_SPAWN_DISTANCE = 250.0
HUNTER_SPEED_FACTOR = 0.55
HUNTER_RETARGET = 1.0
MAX_HUNTERS = 2

OBSTACLE_LOW = "low"
OBSTACLE_HIGH = "high"

PICKUP_ORB = "orb"
PICKUP_SHIELD = "shield"
PICKUP_SLOW = "slow"
PICKUP_MAGNET = "magnet"
POWERUP_KINDS = (PICKUP_SHIELD, PICKUP_SLOW, PICKUP_MAGNET)
SLOW_FACTOR = 0.6
SLOW_TIME = 6.0
MAGNET_TIME = 8.0
MAGNET_Z = 2.2
MAX_SHIELDS = 2
WARDEN_AT_DISTANCE = 1000.0
WARDEN_SPEED_FACTOR = 0.5
WARDEN_RETARGET = 0.7
WARDEN_CHARGES = 3
WARDEN_BONUS = 500
INPUT_LOG_LIMIT = 7200
BANNER_TIME = 2.0  # seconds a banner stays visible after an event

# Higher-priority events keep their banner when several fire in one tick.
EVENT_PRIORITY = {
    "victory": 100,
    "game_over": 90,
    "warden_down": 85,
    "zone_clear": 80,
    "warden": 75,
    "hunter": 70,
    "shield_break": 60,
    "start": 50,
    "restart": 45,
    "stage": 40,
    "powerup": 30,
    "shield_full": 20,
    "pickup": 20,
    "near_miss": 10,
    "jump": 5,
}

DIFFICULTIES = ("casual", "normal", "hard")
DIFFICULTY_TUNING = {
    "casual": {"lives": 5, "speed": 0.75, "spawn": 1.25},
    "normal": {"lives": 3, "speed": 1.0, "spawn": 1.0},
    "hard": {"lives": 2, "speed": 1.3, "spawn": 0.8},
}


@dataclass
class Barrier:
    """One block occupying a single lane: jump the low kind, dodge the tall kind."""

    lane: int
    z: float
    kind: str = OBSTACLE_LOW
    passed: bool = False


@dataclass
class Orb:
    """One collectible hovering in a single lane."""

    lane: int
    z: float


@dataclass
class PowerUp:
    """One timed ability pickup: shield, slow-motion or magnet."""

    lane: int
    z: float
    kind: str


@dataclass
class Hunter:
    """A pursuing drone that juke-shifts lanes and must be dodged."""

    lane: int
    z: float
    retarget: float = HUNTER_RETARGET
    passed: bool = False


@dataclass
class Warden:
    """Final-zone boss: dodge it, or feed it three orbs to destroy it."""

    lane: int
    z: float
    retarget: float = WARDEN_RETARGET
    charge: int = 0
    passed: bool = False


class NeonDashSim:
    """Advance runner, obstacles and pickups by fixed steps (no I/O)."""

    def __init__(
        self,
        seed: int = 0,
        intro: bool = False,
        goal_distance: float | None = GOAL_DISTANCE,
        difficulty: str = "normal",
    ) -> None:
        self.seed = seed
        self.intro = intro
        self.goal_distance = goal_distance
        self.difficulty = difficulty if difficulty in DIFFICULTY_TUNING else "normal"
        self.tuning = DIFFICULTY_TUNING[self.difficulty]
        self.rng = RandomStream(seed)
        self.event_id = 0
        self.reset()

    def reset(self) -> None:
        """Start a fresh run from the seed so its exported log replays exactly."""
        self.rng = RandomStream(self.seed)
        self.time = 0.0
        self.distance = 0.0
        self.speed = START_SPEED
        self.spawn_interval = START_SPAWN
        self.spawn_timer = 0.45
        self.ready_t = 0.0
        self.lane = 1
        self.x = LANES[1]
        self.y = RUNNER_Y
        self.vy = 0.0
        self.grounded = True
        self.max_lives = self.tuning["lives"]
        self.lives = self.max_lives
        self.stage = 1
        self.zone = 1
        self.zones_cleared = 0
        self._zone_index = 0
        self.combo = 0
        self.combo_timer = 0.0
        self.best_combo = 0
        self.orbs = 0
        self.near_misses = 0
        self.shields = 0
        self.slow_timer = 0.0
        self.magnet_timer = 0.0
        self.bonus = 0
        self.score = 0
        self.best = 0
        self.hits = 0
        self.invuln = 0.0
        self.state = "ready" if self.intro else "running"
        self.banner = ""
        self.banner_t = 999.0
        self.last_event = ""
        self.event_t = 999.0
        self._axis_prev = 0.0
        self.barriers: list[Barrier] = []
        self.orbs_list: list[Orb] = []
        self.powerups: list[PowerUp] = []
        self.hunters: list[Hunter] = []
        self.next_hunter_at = HUNTER_SPAWN_DISTANCE
        self.warden: Warden | None = None
        self.warden_spawned = False
        self.wardens_defeated = 0
        self.input_log: list[dict[str, object]] = []
        self.events: list[str] = []
        self._banner_priority = 0

    def start(self) -> None:
        """Leave the ready state (jump key or intro timeout)."""
        if self.state == "ready":
            self.state = "running"
            self._emit("start", "GO!")

    def step(
        self,
        dt: float,
        right: float = 0.0,
        jump: bool = False,
        restart: bool = False,
    ) -> None:
        """Advance one fixed tick from sampled input flags."""
        dt = max(0.0, min(float(dt), MAX_DT))
        self.events = []
        self._banner_priority = 0
        if restart:
            self.reset()
            self._emit("restart", "NEW RUN")
            # reset() clears the log: record the restart as the new run's first
            # frame so a replay from this log reproduces the banner and events.
            self._log_input(right, jump, restart)
            return
        if self.state in ("won", "over"):
            return  # a finished run is inert until R starts another one
        self._log_input(right, jump, restart)
        self.time += dt
        self.event_t += dt
        self.banner_t += dt
        if self.state == "ready":
            self.ready_t += dt
            if jump or self.ready_t >= INTRO_TIMEOUT:
                self.start()
            else:
                return
        if self.state != "running":
            return

        factor = SLOW_FACTOR if self.slow_timer > 0.0 else 1.0
        self._steer(right)
        self._jump(jump, dt)
        ramp = (SPEED_RAMP + (self.stage - 1) * 0.04) * self.tuning["speed"]
        self.speed = min(MAX_SPEED, self.speed + ramp * dt)
        self.distance += self.speed * factor * dt
        self._update_stage()
        self._update_zones()
        travel = self.speed * factor * dt
        self._update_hunters(dt, travel)
        self._update_warden(dt, travel)
        if (
            self.goal_distance is not None
            and self.distance >= self.goal_distance
            and self.state == "running"
        ):
            self.state = "won"
            self.score = int(self.distance) + self.bonus
            self.best = max(self.best, self.score)
            self._emit("victory", "ESCAPED!")
            return  # freeze the world at the finish line
        if self.combo > 0:
            self.combo_timer -= dt
            if self.combo_timer <= 0.0:
                self.combo = 0
                self.combo_timer = 0.0
        if self.slow_timer > 0.0:
            self.slow_timer = max(0.0, self.slow_timer - dt)
        if self.magnet_timer > 0.0:
            self.magnet_timer = max(0.0, self.magnet_timer - dt)
        self.score = int(self.distance) + self.bonus
        self.best = max(self.best, self.score)
        if self.invuln > 0.0:
            self.invuln = max(0.0, self.invuln - dt)

        self.spawn_timer -= dt * factor
        if self.spawn_timer <= 0.0:
            self._spawn_row()
            shrink = SPAWN_RAMP * self.tuning["spawn"]
            self.spawn_interval = max(MIN_SPAWN, self.spawn_interval - shrink)
            self.spawn_timer += self.spawn_interval

        for barrier in self.barriers:
            barrier.z += travel
        for orb in self.orbs_list:
            orb.z += travel
        for powerup in self.powerups:
            powerup.z += travel
        self._resolve_collisions()
        self.barriers = [b for b in self.barriers if b.z < DESPAWN_Z]
        self.orbs_list = [o for o in self.orbs_list if o.z < DESPAWN_Z]
        self.powerups = [p for p in self.powerups if p.z < DESPAWN_Z]
        self.hunters = [h for h in self.hunters if h.z < DESPAWN_Z]

    def _log_input(self, right: float, jump: bool, restart: bool) -> None:
        """Record one Keystone-compatible action for replay export."""
        pressed: list[str] = []
        if jump:
            pressed.append("jump")
        if restart:
            pressed.append("restart")
        if len(self.input_log) >= INPUT_LOG_LIMIT:
            return  # keep the run's start: a replay must begin from a fresh sim
        self.input_log.append(
            {
                "forward": 0.0,
                "right": right,
                "up": 0.0,
                "look_yaw": 0.0,
                "look_pitch": 0.0,
                "pressed": pressed,
                "held": [],
                "pointer": [0.0, 0.0],
                "mouse_clicked": False,
            }
        )

    def _update_warden(self, dt: float, travel: float) -> None:
        """Spawn the boss in the final zone; it jukes faster than a hunter."""
        if (
            not self.warden_spawned
            and self.goal_distance is not None
            and self.distance >= WARDEN_AT_DISTANCE
        ):
            lane = self.rng.randint(0, LANE_COUNT - 1)
            self.warden = Warden(lane=lane, z=-34.0)
            self.warden_spawned = True
            self._emit("warden", "WARDEN!")
        if self.warden is None:
            return
        warden = self.warden
        warden.z += travel * WARDEN_SPEED_FACTOR
        warden.retarget -= dt
        if warden.retarget <= 0.0:
            warden.retarget = WARDEN_RETARGET
            if warden.lane < self.lane:
                warden.lane += 1
            elif warden.lane > self.lane:
                warden.lane -= 1
        if warden.z >= DESPAWN_Z:
            self.warden = None

    def _update_zones(self) -> None:
        """Cross each checkpoint in order, awarding a shield and bonus."""
        while self._zone_index < len(ZONE_MARKS) and self.distance >= ZONE_MARKS[self._zone_index]:
            self._zone_index += 1
            self.zones_cleared += 1
            self.zone += 1
            self.shields = min(MAX_SHIELDS, self.shields + 1)
            self.bonus += ZONE_BONUS
            self.score = int(self.distance) + self.bonus
            self.best = max(self.best, self.score)
            self._emit("zone_clear", f"ZONE {self.zone} CLEAR")

    def next_target(self) -> float | None:
        """Distance of the next checkpoint, the finish, or None in endless mode."""
        if self.goal_distance is None:
            return None
        if self._zone_index < len(ZONE_MARKS):
            return ZONE_MARKS[self._zone_index]
        return self.goal_distance

    def _update_hunters(self, dt: float, travel: float) -> None:
        """Spawn pursuers at distance milestones and juke them toward the runner."""
        if self.distance >= self.next_hunter_at and len(self.hunters) < MAX_HUNTERS:
            lane = self.rng.randint(0, LANE_COUNT - 1)
            self.hunters.append(Hunter(lane=lane, z=-34.0))
            self.next_hunter_at += HUNTER_SPAWN_DISTANCE
            self._emit("hunter", "HUNTER INBOUND")
        for hunter in self.hunters:
            hunter.z += travel * HUNTER_SPEED_FACTOR
            hunter.retarget -= dt
            if hunter.retarget <= 0.0:
                hunter.retarget = HUNTER_RETARGET
                if hunter.lane < self.lane:
                    hunter.lane += 1
                elif hunter.lane > self.lane:
                    hunter.lane -= 1

    def _update_stage(self) -> None:
        stage = min(MAX_STAGE, 1 + int(self.distance // STAGE_DISTANCE))
        if stage > self.stage:
            self.stage = stage
            self._emit("stage", f"STAGE {stage}")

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

    def _shuffled_lanes(self) -> list[int]:
        order = [0, 1, 2]
        for index in range(LANE_COUNT):
            other = self.rng.randint(index, LANE_COUNT - 1)
            order[index], order[other] = order[other], order[index]
        return order

    def _spawn_row(self) -> None:
        order = self._shuffled_lanes()
        blocked = 1 if self.rng.random() < 0.60 else 2
        high_chance = min(0.35, 0.08 * self.stage)
        for lane in order[:blocked]:
            kind = OBSTACLE_HIGH if self.stage >= 2 and self.rng.random() < high_chance else OBSTACLE_LOW
            self.barriers.append(Barrier(lane=lane, z=SPAWN_Z, kind=kind))
        free = order[blocked:]
        orb_chance = min(0.85, 0.55 + 0.05 * self.stage)
        if free and self.rng.random() < orb_chance:
            self.orbs_list.append(Orb(lane=free[0], z=SPAWN_Z + ORB_OFFSET_Z))
        if free and self.rng.random() < 0.16:
            kind = POWERUP_KINDS[self.rng.randint(0, len(POWERUP_KINDS) - 1)]
            self.powerups.append(PowerUp(lane=free[0], z=SPAWN_Z + ORB_OFFSET_Z - 1.2, kind=kind))

    def _resolve_collisions(self) -> None:
        if self.state != "running":
            return  # a finished run cannot take more damage or score pickups
        for barrier in self.barriers:
            if (
                not barrier.passed
                and barrier.z >= 0.0
                and barrier.lane != self.lane
                and self.state == "running"
            ):
                barrier.passed = True  # already credited as dodged: no longer a hazard
                self.near_misses += 1
                self.bonus += NEAR_MISS_BONUS
                self._emit("near_miss", "NEAR MISS")
        for hunter in self.hunters:
            if (
                not hunter.passed
                and hunter.z >= 0.0
                and hunter.lane != self.lane
                and self.state == "running"
            ):
                hunter.passed = True
                self.near_misses += 1
                self.bonus += NEAR_MISS_BONUS
                self._emit("near_miss", "NEAR MISS")
        warden = self.warden
        if (
            warden is not None
            and not warden.passed
            and warden.z >= 0.0
            and warden.lane != self.lane
            and self.state == "running"
        ):
            warden.passed = True
            self.near_misses += 1
            self.bonus += NEAR_MISS_BONUS * 2
            self._emit("near_miss", "WARDEN DODGED")
        if self.invuln <= 0.0:
            for barrier in self.barriers:
                if barrier.passed or barrier.lane != self.lane or abs(barrier.z) >= HIT_Z:
                    continue
                cleared = barrier.kind == OBSTACLE_LOW and self.y - RUNNER_HALF >= LOW_TOP
                if cleared:
                    continue
                barrier.z = DESPAWN_Z
                if self.shields > 0:
                    self.shields -= 1
                    self.invuln = INVULN_TIME
                    self._emit("shield_break", "SHIELD BROKEN")
                    break
                self.lives -= 1
                self.hits += 1
                self.combo = 0
                self.combo_timer = 0.0
                self.invuln = INVULN_TIME
                self._emit("hit")
                break
            else:
                for hunter in self.hunters:
                    if hunter.passed or hunter.lane != self.lane or abs(hunter.z) >= HIT_Z:
                        continue
                    hunter.z = DESPAWN_Z
                    if self.shields > 0:
                        self.shields -= 1
                        self.invuln = INVULN_TIME
                        self._emit("shield_break", "SHIELD BROKEN")
                        break
                    self.lives -= 1
                    self.hits += 1
                    self.combo = 0
                    self.combo_timer = 0.0
                    self.invuln = INVULN_TIME
                    self._emit("hit")
                    break
        warden = self.warden
        if self.invuln <= 0.0 and warden is not None:
            if not warden.passed and warden.lane == self.lane and abs(warden.z) < HIT_Z:
                self.warden = None
                if self.shields > 0:
                    self.shields -= 1
                    self.invuln = INVULN_TIME
                    self._emit("shield_break", "SHIELD BROKEN")
                else:
                    self.lives -= 1
                    self.hits += 1
                    self.combo = 0
                    self.combo_timer = 0.0
                    self.invuln = INVULN_TIME
                    self._emit("hit")
        for orb in self.orbs_list:
            if self.lives <= 0:
                break  # this tick ended the run; no pickups after death
            magnetised = self.magnet_timer > 0.0 and abs(orb.z) < MAGNET_Z
            if (orb.lane == self.lane and abs(orb.z) < HIT_Z) or magnetised:
                self.orbs += 1
                self.combo = min(MAX_COMBO, self.combo + 1)
                self.combo_timer = COMBO_WINDOW
                self.best_combo = max(self.best_combo, self.combo)
                self.bonus += PICKUP_BONUS * self.combo
                self.score = int(self.distance) + self.bonus
                self.best = max(self.best, self.score)
                orb.z = DESPAWN_Z
                self._emit("pickup", f"COMBO x{self.combo}")
                if (
                    self.warden is not None
                    and not self.warden.passed
                    and self.warden.z < 0.0  # still ahead of the runner
                ):
                    self.warden.charge += 1
                    if self.warden.charge >= WARDEN_CHARGES:
                        self.warden = None
                        self.wardens_defeated += 1
                        self.bonus += WARDEN_BONUS
                        self.score = int(self.distance) + self.bonus
                        self.best = max(self.best, self.score)
                        self._emit("warden_down", "WARDEN DOWN")
                break
        for powerup in self.powerups:
            if self.lives <= 0:
                break
            if powerup.lane != self.lane or abs(powerup.z) >= HIT_Z:
                continue
            if powerup.kind == PICKUP_SHIELD:
                if self.shields >= MAX_SHIELDS:
                    powerup.z = DESPAWN_Z
                    self._emit("shield_full", "SHIELD FULL")
                    break
                self.shields += 1
                label = "SHIELD UP"
            elif powerup.kind == PICKUP_SLOW:
                self.slow_timer = SLOW_TIME
                label = "SLOW MOTION"
            else:
                self.magnet_timer = MAGNET_TIME
                label = "MAGNET"
            self.bonus += POWERUP_BONUS
            self.score = int(self.distance) + self.bonus
            self.best = max(self.best, self.score)
            powerup.z = DESPAWN_Z
            self._emit("powerup", label)
            break
        if self.lives <= 0 and self.state == "running":
            self.state = "over"
            self._emit("game_over")

    def _emit(self, event: str, banner: str | None = None) -> None:
        self.last_event = event
        self.event_t = 0.0
        self.event_id += 1
        self.events.append(event)
        priority = EVENT_PRIORITY.get(event, 0)
        if banner is not None and priority >= self._banner_priority:
            self._banner_priority = priority
            self.banner = banner
            self.banner_t = 0.0

    def snapshot(self) -> dict[str, object]:
        """Public, JSON-safe progress record (hashed by the replay gate)."""
        return {
            "game": "neon-dash",
            "state": self.state,
            "difficulty": self.difficulty,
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
            "stage": self.stage,
            "zone": self.zone,
            "zones_cleared": self.zones_cleared,
            "next_target": self.next_target(),
            "combo": self.combo,
            "best_combo": self.best_combo,
            "orbs": self.orbs,
            "near_misses": self.near_misses,
            "shields": self.shields,
            "slow": round(self.slow_timer, 3),
            "magnet": round(self.magnet_timer, 3),
            "bonus": self.bonus,
            "goal": self.goal_distance,
            "banner": self.banner if self.banner_t < BANNER_TIME else "",
            "barriers": [[b.lane, round(b.z, 3), b.kind] for b in self.barriers],
            "orbs_list": [[o.lane, round(o.z, 3)] for o in self.orbs_list],
            "powerups": [[p.lane, round(p.z, 3), p.kind] for p in self.powerups],
            "hunters": [[h.lane, round(h.z, 3)] for h in self.hunters],
            "warden": (
                [self.warden.lane, round(self.warden.z, 3), self.warden.charge]
                if self.warden is not None
                else None
            ),
            "warden_spawned": self.warden_spawned,
            "wardens_defeated": self.wardens_defeated,
        }

    def full_state(self) -> dict[str, object]:
        """Hidden replay state in Keystone's four sections plus legacy flat keys."""
        barriers = [[b.lane, round(b.z, 6), b.kind, b.passed] for b in self.barriers]
        orbs = [[o.lane, round(o.z, 6)] for o in self.orbs_list]
        powerups = [[p.lane, round(p.z, 6), p.kind] for p in self.powerups]
        hunters = [
            [h.lane, round(h.z, 6), round(h.retarget, 6), h.passed]
            for h in self.hunters
        ]
        warden = (
            [
                self.warden.lane,
                round(self.warden.z, 6),
                round(self.warden.retarget, 6),
                self.warden.charge,
                self.warden.passed,
            ]
            if self.warden is not None
            else None
        )
        return {
            "rng": self.rng.snapshot().to_dict(),
            "spawn_queue": {"barriers": barriers, "orbs": orbs, "powerups": powerups},
            "velocity": {
                "vy": round(self.vy, 6),
                "speed": round(self.speed, 6),
                "grounded": self.grounded,
                "x": round(self.x, 6),
                "y": round(self.y, 6),
            },
            "cooldowns": {
                "time": round(self.time, 6),
                "ready_t": round(self.ready_t, 6),
                "zone_index": self._zone_index,
                "invuln": round(self.invuln, 6),
                "spawn_timer": round(self.spawn_timer, 6),
                "spawn_interval": round(self.spawn_interval, 6),
                "combo_timer": round(self.combo_timer, 6),
                "slow_timer": round(self.slow_timer, 6),
                "magnet_timer": round(self.magnet_timer, 6),
                "axis_prev": round(self._axis_prev, 6),
                # event_id is a feedback counter, not simulation state: it is
                # deliberately excluded from the hashed hidden-state sections.
                "next_hunter_at": (
                    self.next_hunter_at if math.isfinite(self.next_hunter_at) else None
                ),
                "hunters": hunters,
                "warden": warden,
                "warden_spawned": self.warden_spawned,
                "wardens_defeated": self.wardens_defeated,
            },
            # legacy flat keys kept for existing consumers
            "time": round(self.time, 6),
            "ready_t": round(self.ready_t, 6),
            "zone_index": self._zone_index,
            "spawn_timer": round(self.spawn_timer, 6),
            "spawn_interval": round(self.spawn_interval, 6),
            "vy": round(self.vy, 6),
            "grounded": self.grounded,
            "axis_prev": round(self._axis_prev, 6),
            "combo_timer": round(self.combo_timer, 6),
            "slow_timer": round(self.slow_timer, 6),
            "magnet_timer": round(self.magnet_timer, 6),
            "event_id": self.event_id,
            "next_hunter_at": self.next_hunter_at,
            "barriers": barriers,
            "orbs_list": orbs,
            "powerups": powerups,
            "hunters": hunters,
            "warden": warden,
            "warden_spawned": self.warden_spawned,
            "wardens_defeated": self.wardens_defeated,
        }
