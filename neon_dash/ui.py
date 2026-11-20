"""Neon Dash HUD. Presentation only: reads sim state, never mutates it.

Keystone's own overlay owns the top-left title/status and top-right stats and
bottom-left key hints, so the game HUD lives in the free top-centre and
bottom-centre bands instead of drawing on top of the engine text.
"""

from __future__ import annotations

from keystone.ui.font import text_width

from .sim import BASE_LIVES


def _centered(canvas: object, cx: int, y: int, text: str, color: object, scale: int = 2) -> None:
    canvas.text(cx - text_width(text, scale) // 2, y, text, color, scale)


def draw_neon_dash(canvas: object, state: object, sim: object) -> None:
    """Draw score, distance, speed, lives and the game-over prompt."""
    width = int(state.width)
    height = int(state.height)
    center = width // 2
    white = (0.95, 0.95, 0.97, 1.0)
    accent = (0.25, 0.95, 0.95, 1.0)
    gold = (1.0, 0.82, 0.25, 1.0)
    danger = (1.0, 0.35, 0.35, 1.0)
    dim = (0.22, 0.24, 0.30, 1.0)
    panel = (0.03, 0.04, 0.07, 0.82)

    _centered(canvas, center, 16, f"SCORE {sim.score}", accent, 3)
    _centered(canvas, center, 42, f"BEST {sim.best}  {int(sim.distance)}m  SPEED {sim.speed:.1f}", white, 2)
    if sim.state == "running" and sim.invuln > 0.0:
        _centered(canvas, center, 66, "INVULNERABLE", gold, 2)

    life_w, gap = 18, 6
    left = center - (BASE_LIVES * (life_w + gap) - gap) // 2
    _centered(canvas, center, height - 66, "LIVES", white, 2)
    for index in range(BASE_LIVES):
        color = danger if index < sim.lives else dim
        canvas.rect(left + index * (life_w + gap), height - 40, life_w, 18, color)

    if sim.state == "over":
        canvas.rect(center - 170, height // 2 - 76, 340, 152, panel)
        _centered(canvas, center, height // 2 - 48, "GAME OVER", danger, 3)
        _centered(canvas, center, height // 2 - 6, f"SCORE {sim.score}  BEST {sim.best}", white, 2)
        _centered(canvas, center, height // 2 + 28, "PRESS R TO RESTART", accent, 2)
