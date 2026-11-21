"""Neon Dash as a Keystone GameModule plug-in.

Keystone owns the window, fixed clock, input sampling, renderer and replay.
This module owns the run state (via :mod:`neon_dash.sim`), its sensory feedback
and the persisted profile, and presents it as a scene plus an optional HUD.
Load it with ``--game neon_dash.game:NeonDashGame``.
"""

from __future__ import annotations

import math
from dataclasses import replace

from keystone.assets import AssetRegistry
from keystone.audio import Mixer, noise, sine, square
from keystone.camera_shake import CameraShake
from keystone.geometry import Material
from keystone.math3d import Quat, Vec3
from keystone.particles import Emitter, ParticleSystem
from keystone.primitives import cube, plane, sphere
from keystone.scene import DirectionalLight, Node, PointLight, Scene, Transform

from . import profile, replay
from .sim import (
    DIFFICULTIES,
    DIFFICULTY_TUNING,
    GOAL_DISTANCE,
    HIGH_TOP,
    LANES,
    LOW_TOP,
    PICKUP_MAGNET,
    PICKUP_SHIELD,
    PICKUP_SLOW,
    RUNNER_Y,
    OBSTACLE_HIGH,
    NeonDashSim,
)
from .ui import draw_neon_dash

BARRIER_POOL = 24
ORB_POOL = 12
POWERUP_POOL = 6
HUNTER_POOL = 2
WARDEN_POOL = 1


class NeonDash:
    """GameModule adapter: translate input, drive the sim, mirror it to a scene."""

    name = "neon-dash"

    def __init__(
        self,
        seed: int = 0,
        persist: bool = True,
        intro: bool = False,
        goal_distance: float | None = None,  # None = use the saved goal mode
        difficulty: str | None = None,
    ) -> None:
        self._persist = persist
        self.profile = (
            profile.load_profile()
            if persist
            else {
                "schema": profile.SCHEMA,
                "difficulty": "normal",
                "endless": False,
                "music": True,
                "best": 0,
                "runs": 0,
                "wins": 0,
                "best_zone": 0,
                "history": [],
            }
        )
        chosen = difficulty if difficulty in DIFFICULTIES else self.profile["difficulty"]
        self.difficulty = chosen if chosen in DIFFICULTIES else "normal"
        self.music_enabled = self.profile["music"]
        self.new_best = False
        self._saved_run = False
        chosen_goal = (
            goal_distance
            if goal_distance is not None
            else (None if self.profile["endless"] else GOAL_DISTANCE)
        )
        self.sim = NeonDashSim(
            seed, intro=intro, goal_distance=chosen_goal, difficulty=self.difficulty
        )
        self.sim.best = self.profile["best"]

        self.particles = ParticleSystem()
        self.mixer = Mixer()
        self.shake = CameraShake(
            seed=seed + 1, amplitude=0.14, rotation_amplitude=0.010, decay=2.2
        )
        self.clips = {
            "pickup": sine(880.0, 0.10, name="dash-pickup"),
            "near": sine(1320.0, 0.06, name="dash-near"),
            "jump": square(300.0, 0.09, name="dash-jump"),
            "hit": noise(0.22, seed=3, name="dash-hit"),
            "stage": sine(220.0, 0.35, name="dash-stage"),
        }
        self._base_yaw = 0.0
        self._base_pitch = 0.0

        self.scene: Scene | None = None
        self.assets: AssetRegistry | None = None
        self.runner: Node | None = None
        self.barrier_nodes: list[Node] = []
        self.orb_nodes: list[Node] = []
        self.powerup_nodes: list[Node] = []
        self.hunter_nodes: list[Node] = []
        self.warden_nodes: list[Node] = []

    # -- GameModule contract -------------------------------------------------
    def build_scene(self) -> Scene:
        """Build a fresh scene, node pools and feedback systems (called once)."""
        scene = Scene()
        assets = AssetRegistry()
        assets.register("mesh.floor", plane(80.0))
        assets.register("mesh.runner", cube(0.9))
        assets.register("mesh.barrier", cube(1.0))
        assets.register("mesh.orb", sphere(0.28, segments=12, rings=8))
        assets.register("material.floor", Material(color=Vec3(0.07, 0.09, 0.14), specular=0.05, shininess=6.0))
        assets.register("material.runner", Material(color=Vec3(0.18, 0.90, 0.95), specular=0.8, shininess=96.0))
        assets.register("material.low", Material(color=Vec3(0.95, 0.22, 0.48), specular=0.5, shininess=48.0))
        assets.register("material.high", Material(color=Vec3(1.0, 0.45, 0.12), specular=0.6, shininess=64.0))
        assets.register("material.orb", Material(color=Vec3(1.0, 0.82, 0.25), specular=0.9, shininess=110.0))
        assets.register("material.shield", Material(color=Vec3(0.20, 0.95, 0.85), specular=0.9, shininess=110.0))
        assets.register("material.slow", Material(color=Vec3(0.35, 0.60, 1.0), specular=0.9, shininess=110.0))
        assets.register("material.magnet", Material(color=Vec3(0.75, 0.40, 1.0), specular=0.9, shininess=110.0))
        assets.register("material.hunter", Material(color=Vec3(1.0, 0.16, 0.12), specular=0.9, shininess=110.0))
        assets.register("material.warden", Material(color=Vec3(0.70, 0.18, 1.0), specular=1.0, shininess=120.0))
        assets.register("material.line", Material(color=Vec3(0.10, 0.24, 0.34), specular=0.1, shininess=8.0))

        scene.background = Vec3(0.020, 0.025, 0.050)
        scene.sky = Vec3(0.010, 0.015, 0.035)
        scene.ambient = Vec3(0.22, 0.24, 0.32)
        scene.fog_density = 0.012
        scene.camera.position = Vec3(0.0, 3.2, 8.5)
        scene.camera.fov_y = 62.0
        scene.camera.look_at(Vec3(0.0, 0.9, -7.0))
        self._base_yaw = scene.camera.yaw
        self._base_pitch = scene.camera.pitch
        scene.light = DirectionalLight(
            direction=Vec3(-0.35, -1.0, -0.45),
            color=Vec3(0.95, 0.96, 1.0),
            intensity=1.15,
        )
        scene.point_light = PointLight(
            position=Vec3(0.0, 5.0, -6.0),
            color=Vec3(0.30, 0.75, 1.0),
            intensity=1.0,
            radius=22.0,
        )

        scene.add(Node("floor", id="floor", mesh=assets.require("mesh.floor").payload,
                       material=assets.require("material.floor").payload))
        for index, lane_edge in enumerate((-1.1, 1.1)):
            scene.add(Node(
                f"lane-line-{index}",
                id=f"lane-line-{index}",
                transform=Transform(
                    position=Vec3(lane_edge, 0.012, -14.0),
                    scale=Vec3(0.035, 0.012, 60.0),
                ),
                mesh=assets.require("mesh.barrier").payload,
                material=assets.require("material.line").payload,
            ))

        self.runner = Node(
            "runner",
            id="runner",
            tags={"player"},
            transform=Transform(position=Vec3(self.sim.x, self.sim.y, 0.0)),
            mesh=assets.require("mesh.runner").payload,
            material=assets.require("material.runner").payload,
        )
        scene.add(self.runner)

        self.barrier_nodes = []
        for index in range(BARRIER_POOL):
            node = Node(
                f"barrier-{index}",
                id=f"barrier-{index}",
                tags={"obstacle"},
                visible=False,
                transform=Transform(scale=Vec3(1.6, LOW_TOP, 0.8)),
                mesh=assets.require("mesh.barrier").payload,
                material=assets.require("material.low").payload,
            )
            scene.add(node)
            self.barrier_nodes.append(node)

        self.orb_nodes = []
        for index in range(ORB_POOL):
            node = Node(
                f"orb-{index}",
                id=f"orb-{index}",
                tags={"pickup"},
                visible=False,
                mesh=assets.require("mesh.orb").payload,
                material=assets.require("material.orb").payload,
            )
            scene.add(node)
            self.orb_nodes.append(node)

        powerup_materials = {
            PICKUP_SHIELD: assets.require("material.shield").payload,
            PICKUP_SLOW: assets.require("material.slow").payload,
            PICKUP_MAGNET: assets.require("material.magnet").payload,
        }
        self.powerup_nodes = []
        for index in range(POWERUP_POOL):
            node = Node(
                f"powerup-{index}",
                id=f"powerup-{index}",
                tags={"powerup"},
                visible=False,
                transform=Transform(scale=Vec3(1.35, 1.35, 1.35)),
                mesh=assets.require("mesh.orb").payload,
                material=powerup_materials[PICKUP_SHIELD],
            )
            scene.add(node)
            self.powerup_nodes.append(node)

        self.hunter_nodes = []
        for index in range(HUNTER_POOL):
            node = Node(
                f"hunter-{index}",
                id=f"hunter-{index}",
                tags={"hunter"},
                visible=False,
                transform=Transform(scale=Vec3(1.7, 1.7, 1.7)),
                mesh=assets.require("mesh.orb").payload,
                material=assets.require("material.hunter").payload,
            )
            scene.add(node)
            self.hunter_nodes.append(node)

        self.warden_nodes = []
        for index in range(WARDEN_POOL):
            node = Node(
                f"warden-{index}",
                id=f"warden-{index}",
                tags={"boss"},
                visible=False,
                transform=Transform(scale=Vec3(2.4, 2.4, 2.4)),
                mesh=assets.require("mesh.orb").payload,
                material=assets.require("material.warden").payload,
            )
            scene.add(node)
            self.warden_nodes.append(node)

        self.particles.add(Emitter(name="trail", rate=0.0, lifetime=0.35, speed=1.2,
                                   spread=0.5, direction=Vec3(0.0, 0.0, 1.0),
                                   gravity=Vec3(), size=0.45, seed=11))
        self.particles.add(Emitter(name="pickup_fx", rate=0.0, lifetime=0.7, speed=3.5,
                                   spread=0.9, direction=Vec3(0.0, 1.0, 0.0),
                                   gravity=Vec3(0.0, -4.0, 0.0), size=0.9, seed=23))
        self.particles.add(Emitter(name="hit_fx", rate=0.0, lifetime=0.9, speed=5.0,
                                   spread=1.2, direction=Vec3(0.0, 1.0, 0.0),
                                   gravity=Vec3(0.0, -7.0, 0.0), size=1.2, seed=31))

        self.scene = scene
        self.assets = assets
        self._sync_scene()
        return scene

    def _apply_replay_context(self, actions: object) -> None:
        """Restore seed, difficulty and goal carried by a replay's first frame."""
        markers: dict[str, str] = {}
        for name in getattr(actions, "held", ()):
            if not isinstance(name, str) or ":" not in name:
                continue
            key, value = name.split(":", 1)
            if key in ("run_seed", "run_difficulty", "run_goal"):
                markers[key] = value
        if not markers:
            return
        # An action log starts mid-session: a restart in it must not send us
        # back to the title screen, even when the factory was built with intro.
        self.sim.intro = False
        seed: int | None = None
        raw_seed = markers.get("run_seed")
        if raw_seed is not None:
            try:
                seed = int(raw_seed)
            except ValueError as exc:
                raise ValueError(f"invalid run_seed marker: {raw_seed!r}") from exc
        difficulty = markers.get("run_difficulty")
        reset_needed = False
        if seed is not None and seed != self.sim.seed:
            self.sim.seed = seed
            reset_needed = True
        if difficulty in DIFFICULTIES and difficulty != self.difficulty:
            self.difficulty = difficulty
            self.sim.difficulty = difficulty
            self.sim.tuning = DIFFICULTY_TUNING[difficulty]
            reset_needed = True
        if reset_needed:
            self.sim.reset()
            self.sim.best = self.profile["best"]
        goal = markers.get("run_goal")
        if goal is not None:
            self.sim.goal_distance = None if goal == "endless" else float(goal)
        # An action log starts at the first playing frame, not the title screen.
        self.sim.state = "running"

    def update(self, dt: float, actions: object) -> None:
        """Sample input, advance the sim, react to events, then mirror to scene."""
        self._apply_replay_context(actions)
        right = float(getattr(actions, "right", 0.0))
        pressed = getattr(actions, "pressed", frozenset())
        self.sim.step(
            dt,
            right=right,
            jump="jump" in pressed,
            restart="restart" in pressed,
        )
        self._react_events()
        if self.sim.state == "running":
            self.particles.burst("trail", 2, Vec3(self.sim.x, self.sim.y - 0.2, 0.35))
        self.particles.step(dt)
        self.shake.update(dt)
        self._sync_scene()

    def snapshot(self) -> dict[str, object]:
        return self.sim.snapshot()

    def full_state(self) -> dict[str, object]:
        return self.sim.full_state()

    def actions(self) -> dict[str, object]:
        return {
            "axes": ["right"],
            "buttons": ["jump", "restart"],
            "help": "A/D lane | Space jumps low barriers and starts a run | tall walls must be dodged | R restarts",
            "powerups": ["shield", "slow", "magnet"],
        }

    def status(self) -> str:
        """Short engine status line; the rich scoreboard is the game HUD."""
        sim = self.sim
        mode = f"{self.difficulty.upper()} {'ENDLESS' if sim.goal_distance is None else 'ESCAPE'}"
        if sim.state == "won":
            result = f"escaped {sim.score} pts"
        elif sim.state == "over":
            result = f"over {sim.score} pts"
        else:
            result = f"Z{sim.zone} {sim.score} pts"
        return f"neon dash - {result} [{mode}]"

    # -- Optional Keystone hooks --------------------------------------------
    def bind_input(self, mapping: object) -> None:
        mapping.bind("jump", "space")
        mapping.bind("restart", "r")

    def ui_actions(self) -> tuple[tuple[str, str, object], ...]:
        """Add two game entries to Keystone's pause menu."""
        return (
            ("RESTART RUN", "dash_restart", self._menu_restart),
            ("TOGGLE MUSIC", "dash_music", self._menu_music),
            ("TOGGLE GOAL", "dash_goal", self._menu_goal),
            ("CYCLE DIFFICULTY", "dash_difficulty", self._menu_difficulty),
        )

    def _menu_restart(self) -> None:
        self.sim.reset()
        self.sim.best = self.profile["best"]
        self.particles.particles.clear()
        self.mixer.clear()
        self.shake.reset()
        self.new_best = False
        self._saved_run = False

    def _menu_music(self) -> None:
        self.music_enabled = not self.music_enabled
        self.profile["music"] = self.music_enabled
        if self._persist:
            profile.save_profile(self.profile)

    def _menu_goal(self) -> None:
        """Switch between the 1200 m escape goal and unlimited endless runs."""
        self.sim.goal_distance = (
            None if self.sim.goal_distance is not None else GOAL_DISTANCE
        )
        self.profile["endless"] = self.sim.goal_distance is None
        if self._persist:
            profile.save_profile(self.profile)

    def _menu_difficulty(self) -> None:
        """Cycle casual -> normal -> hard, then start a fresh run."""
        index = DIFFICULTIES.index(self.difficulty)
        self.difficulty = DIFFICULTIES[(index + 1) % len(DIFFICULTIES)]
        self.sim.difficulty = self.difficulty
        self.sim.tuning = DIFFICULTY_TUNING[self.difficulty]
        self._menu_restart()
        self.profile["difficulty"] = self.difficulty
        if self._persist:
            profile.save_profile(self.profile)

    def draw_ui(self, canvas: object, state: object) -> None:
        draw_neon_dash(canvas, state, self.sim, self)

    # -- Feedback ------------------------------------------------------------
    def _react_events(self) -> None:
        for event in dict.fromkeys(self.sim.events):
            self._react_one(event)
        if self.mixer.voice_count() > 24:
            self.mixer.clear()

    def _react_one(self, event: str) -> None:
        if event == "pickup":
            self.particles.burst("pickup_fx", 16 + self.sim.combo * 2, Vec3(self.sim.x, 0.9, -0.4))
            self.mixer.play(self.clips["pickup"], gain=0.5, pitch=1.0 + self.sim.combo * 0.07)
        elif event == "near_miss":
            self.mixer.play(self.clips["near"], gain=0.3, pitch=1.2)
        elif event == "jump":
            self.mixer.play(self.clips["jump"], gain=0.3)
        elif event == "hit":
            self.particles.burst("hit_fx", 36, Vec3(self.sim.x, 0.8, 0.0))
            self.shake.add(0.75)
            self.mixer.play(self.clips["hit"], gain=0.8)
        elif event == "stage":
            self.mixer.play(self.clips["stage"], gain=0.6)
        elif event == "powerup":
            self.particles.burst("pickup_fx", 28, Vec3(self.sim.x, 1.0, -0.3))
            self.mixer.play(self.clips["pickup"], gain=0.6, pitch=1.4)
        elif event == "shield_break":
            self.particles.burst("hit_fx", 22, Vec3(self.sim.x, 0.9, 0.0))
            self.shake.add(0.45)
            self.mixer.play(self.clips["hit"], gain=0.5)
        elif event == "shield_full":
            self.mixer.play(self.clips["pickup"], gain=0.25, pitch=0.8)
        elif event == "zone_clear":
            self.particles.burst("pickup_fx", 48, Vec3(self.sim.x, 1.2, -0.6))
            self.shake.add(0.3)
            self.mixer.play(self.clips["stage"], gain=0.7, pitch=1.3)
        elif event == "warden":
            self.shake.add(0.6)
            self.mixer.play(self.clips["stage"], gain=0.8, pitch=0.7)
        elif event == "warden_down":
            self.particles.burst("pickup_fx", 96, Vec3(self.sim.x, 1.2, -0.6))
            self.shake.add(0.9)
            self.mixer.play(self.clips["stage"], gain=0.9)
        elif event == "hunter":
            self.mixer.play(self.clips["hit"], gain=0.4, pitch=1.6)
        elif event == "start":
            self.mixer.play(self.clips["stage"], gain=0.5, pitch=1.6)
        elif event == "victory":
            self.particles.burst("pickup_fx", 64, Vec3(self.sim.x, 1.2, -0.5))
            self.mixer.play(self.clips["stage"], gain=0.8)
            self._persist_victory()
        elif event == "game_over":
            self._persist_run()
        elif event == "restart":
            self.sim.best = self.profile["best"]
            self.particles.particles.clear()
            self.mixer.clear()
            self.shake.reset()
            self.new_best = False
            self._saved_run = False

    def _persist_run(self) -> None:
        if not self._persist or self._saved_run:
            return
        self._saved_run = True
        self.profile["runs"] += 1
        self.profile["best_zone"] = max(self.profile["best_zone"], self.sim.zone)
        profile.record_run(
            self.profile,
            {
                "score": self.sim.score,
                "distance": int(self.sim.distance),
                "zone": self.sim.zone,
                "result": self.sim.state,
                "seed": self.sim.seed,
            },
        )
        replay.save_actions(
            self.sim.input_log,
            seed=self.sim.seed,
            score=self.sim.score,
            difficulty=self.difficulty,
            goal=self.sim.goal_distance,
        )
        if self.sim.score > self.profile["best"]:
            self.profile["best"] = self.sim.score
            self.sim.best = self.sim.score
            self.new_best = True
        profile.save_profile(self.profile)

    def _persist_victory(self) -> None:
        if not self._persist:
            return
        self.profile["wins"] += 1
        self._persist_run()

    # -- Presentation --------------------------------------------------------
    def _sync_scene(self) -> None:
        if self.scene is None or self.runner is None or self.assets is None:
            return
        sim = self.sim
        bank = (LANES[sim.lane] - sim.x) * 0.12
        self.runner.transform = replace(
            self.runner.transform,
            position=Vec3(sim.x, sim.y, 0.0),
            rotation=Quat.from_axis_angle(Vec3(0.0, 0.0, 1.0), bank),
        )
        low_material = self.assets.require("material.low").payload
        high_material = self.assets.require("material.high").payload
        for index, node in enumerate(self.barrier_nodes):
            barrier = sim.barriers[index] if index < len(sim.barriers) else None
            node.visible = barrier is not None
            if barrier is None:
                continue
            tall = barrier.kind == OBSTACLE_HIGH
            node.material = high_material if tall else low_material
            node.transform = replace(
                node.transform,
                position=Vec3(LANES[barrier.lane], HIGH_TOP / 2 if tall else LOW_TOP / 2, barrier.z),
                scale=Vec3(1.6, HIGH_TOP if tall else LOW_TOP, 0.8),
            )
        for index, node in enumerate(self.orb_nodes):
            orb = sim.orbs_list[index] if index < len(sim.orbs_list) else None
            node.visible = orb is not None
            if orb is not None:
                spin = Quat.from_axis_angle(Vec3(0.0, 1.0, 0.0), sim.time * 2.4 + index)
                node.transform = replace(
                    node.transform,
                    position=Vec3(LANES[orb.lane], 0.9 + math.sin(sim.time * 3.0 + index) * 0.08, orb.z),
                    rotation=spin,
                )
        for index, node in enumerate(self.powerup_nodes):
            powerup = sim.powerups[index] if index < len(sim.powerups) else None
            node.visible = powerup is not None
            if powerup is not None:
                node.material = self.assets.require(f"material.{powerup.kind}").payload
                spin = Quat.from_axis_angle(Vec3(0.0, 1.0, 0.0), sim.time * 3.2 + index)
                node.transform = replace(
                    node.transform,
                    position=Vec3(
                        LANES[powerup.lane],
                        1.0 + math.sin(sim.time * 4.0 + index) * 0.12,
                        powerup.z,
                    ),
                    rotation=spin,
                )
        for index, node in enumerate(self.hunter_nodes):
            hunter = sim.hunters[index] if index < len(sim.hunters) else None
            node.visible = hunter is not None
            if hunter is not None:
                spin = Quat.from_axis_angle(Vec3(0.0, 0.0, 1.0), sim.time * 4.0 + index)
                node.transform = replace(
                    node.transform,
                    position=Vec3(
                        LANES[hunter.lane],
                        1.4 + math.sin(sim.time * 5.0 + index) * 0.14,
                        hunter.z,
                    ),
                    rotation=spin,
                )
        for index, node in enumerate(self.warden_nodes):
            warden = sim.warden
            node.visible = warden is not None and index == 0
            if warden is not None and index == 0:
                spin = Quat.from_axis_angle(Vec3(0.0, 1.0, 0.0), sim.time * 2.2)
                node.transform = replace(
                    node.transform,
                    position=Vec3(LANES[warden.lane], 1.5, warden.z),
                    rotation=spin,
                    scale=Vec3(2.4 + warden.charge * 0.2, 2.4 + warden.charge * 0.2, 2.4),
                )
        offset = self.shake.sample()
        self.scene.camera.position = Vec3(
            offset.position.x,
            3.2 + (0.0 if sim.grounded else math.sin(sim.time * 9.0) * 0.035) + offset.position.y,
            8.5 + offset.position.z,
        )
        self.scene.camera.yaw = self._base_yaw + offset.yaw
        self.scene.camera.pitch = self._base_pitch + offset.pitch


def NeonDashGame() -> NeonDash:
    """Deterministic factory (no intro) for headless tests and Replay CLI."""
    return NeonDash()


def NeonDashGameIntro() -> NeonDash:
    """Player-facing factory: show the start screen before the first run."""
    return NeonDash(intro=True)
