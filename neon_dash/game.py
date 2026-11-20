"""Neon Dash as a Keystone GameModule plug-in.

Keystone owns the window, fixed clock, input sampling, renderer and replay.
This module owns the run state (via :mod:`neon_dash.sim`) and presents it as a
scene plus an optional HUD. Load it with::

    python -m keystone --game neon_dash.game:NeonDash
"""

from __future__ import annotations

import math
from dataclasses import replace

from keystone.assets import AssetRegistry
from keystone.geometry import Material
from keystone.math3d import Quat, Vec3
from keystone.primitives import cube, plane, sphere
from keystone.scene import DirectionalLight, Node, PointLight, Scene, Transform

from .sim import LANES, RUNNER_Y, NeonDashSim
from .ui import draw_neon_dash

BARRIER_POOL = 24
ORB_POOL = 12


class NeonDash:
    """GameModule adapter: translate input, drive the sim, mirror it to a scene."""

    name = "neon-dash"

    def __init__(self, seed: int = 0) -> None:
        self.sim = NeonDashSim(seed)
        self.scene: Scene | None = None
        self.assets: AssetRegistry | None = None
        self.runner: Node | None = None
        self.barrier_nodes: list[Node] = []
        self.orb_nodes: list[Node] = []

    # -- GameModule contract -------------------------------------------------
    def build_scene(self) -> Scene:
        """Build a fresh scene and node pools; the engine calls this once."""
        scene = Scene()
        assets = AssetRegistry()
        assets.register("mesh.floor", plane(80.0))
        assets.register("mesh.runner", cube(0.9))
        assets.register("mesh.barrier", cube(1.0))
        assets.register("mesh.orb", sphere(0.28, segments=12, rings=8))
        assets.register("material.floor", Material(color=Vec3(0.07, 0.09, 0.14), specular=0.05, shininess=6.0))
        assets.register("material.runner", Material(color=Vec3(0.18, 0.90, 0.95), specular=0.8, shininess=96.0))
        assets.register("material.barrier", Material(color=Vec3(0.95, 0.22, 0.48), specular=0.5, shininess=48.0))
        assets.register("material.orb", Material(color=Vec3(1.0, 0.82, 0.25), specular=0.9, shininess=110.0))
        assets.register("material.line", Material(color=Vec3(0.10, 0.24, 0.34), specular=0.1, shininess=8.0))

        scene.background = Vec3(0.020, 0.025, 0.050)
        scene.sky = Vec3(0.010, 0.015, 0.035)
        scene.ambient = Vec3(0.22, 0.24, 0.32)
        scene.fog_density = 0.012
        scene.camera.position = Vec3(0.0, 3.2, 8.5)
        scene.camera.fov_y = 62.0
        scene.camera.look_at(Vec3(0.0, 0.9, -7.0))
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
                transform=Transform(scale=Vec3(1.6, 0.9, 0.8)),
                mesh=assets.require("mesh.barrier").payload,
                material=assets.require("material.barrier").payload,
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

        self.scene = scene
        self.assets = assets
        self._sync_scene()
        return scene

    def update(self, dt: float, actions: object) -> None:
        """Sample input into sim flags, advance the sim, then mirror to scene."""
        right = float(getattr(actions, "right", 0.0))
        pressed = getattr(actions, "pressed", frozenset())
        self.sim.step(
            dt,
            right=right,
            jump="jump" in pressed,
            restart="restart" in pressed,
        )
        self._sync_scene()

    def snapshot(self) -> dict[str, object]:
        return self.sim.snapshot()

    def full_state(self) -> dict[str, object]:
        return self.sim.full_state()

    def actions(self) -> dict[str, object]:
        return {
            "axes": ["right"],
            "buttons": ["jump", "restart"],
            "help": "A/D or left/right arrow: change lane | Space: jump | R: restart",
        }

    def status(self) -> str:
        sim = self.sim
        if sim.state == "over":
            return f"neon dash - game over, score {sim.score}, best {sim.best}"
        return f"neon dash - score {sim.score}, {int(sim.distance)}m, lives {sim.lives}"

    # -- Optional Keystone hooks --------------------------------------------
    def bind_input(self, mapping: object) -> None:
        """Bind the two game buttons on top of the engine's default map."""
        mapping.bind("jump", "space")
        mapping.bind("restart", "r")

    def draw_ui(self, canvas: object, state: object) -> None:
        draw_neon_dash(canvas, state, self.sim)

    # -- Presentation --------------------------------------------------------
    def _sync_scene(self) -> None:
        if self.scene is None or self.runner is None:
            return
        sim = self.sim
        bank = (LANES[sim.lane] - sim.x) * 0.12
        self.runner.transform = replace(
            self.runner.transform,
            position=Vec3(sim.x, sim.y, 0.0),
            rotation=Quat.from_axis_angle(Vec3(0.0, 0.0, 1.0), bank),
        )
        for index, node in enumerate(self.barrier_nodes):
            barrier = sim.barriers[index] if index < len(sim.barriers) else None
            node.visible = barrier is not None
            if barrier is not None:
                node.transform = replace(node.transform, position=Vec3(LANES[barrier.lane], 0.45, barrier.z))
        for index, node in enumerate(self.orb_nodes):
            orb = sim.orbs[index] if index < len(sim.orbs) else None
            node.visible = orb is not None
            if orb is not None:
                spin = Quat.from_axis_angle(Vec3(0.0, 1.0, 0.0), sim.time * 2.4 + index)
                node.transform = replace(
                    node.transform,
                    position=Vec3(LANES[orb.lane], 0.9 + math.sin(sim.time * 3.0 + index) * 0.08, orb.z),
                    rotation=spin,
                )
        self.scene.camera.position = Vec3(
            0.0,
            3.2 + (0.0 if sim.grounded else math.sin(sim.time * 9.0) * 0.035),
            8.5,
        )


def NeonDashGame() -> NeonDash:
    """Factory for ``--game neon_dash.game:NeonDashGame``."""
    return NeonDash()
