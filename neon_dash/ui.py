"""Neon Dash HUD. Presentation only: reads sim state, never mutates it."""

from __future__ import annotations

from keystone.ui.font import text_width

from .sim import BASE_LIVES


def _centered(canvas: object, cx: int, y: int, text: str, color: object, scale: int = 2) -> None:
    canvas.text(cx - text_width(text, scale) // 2, y, text, color, scale)


def draw_neon_dash(canvas: object, state: object, sim: object) -> None:
    """Draw score, distance, speed, lives and the game-over prompt."""
    width = int(state.width)
    height = int(state.height)
    white = (0.95, 0.95, 0.97, 1.0)
    accent = (0.25, 0.95, 0.95, 1.0)
    gold = (1.0, 0.82, 0.25, 1.0)
    danger = (1.0, 0.35, 0.35, 1.0)
    panel = (0.03, 0.04, 0.07, 0.82)

    canvas.text(16, 16, f"SCORE {sim.score}", accent, 2)
    canvas.text(16, 36, f"BEST  {sim.best}", white, 2)
    canvas.text(16, 56, f"{int(sim.distance)}m  SPEED {sim.speed:.1f}", white, 2)
    if sim.state == "running" and sim.invuln > 0.0:
        canvas.text(16, 76, "INVULNERABLE", gold, 2)

    for index in range(BASE_LIVES):
        color = danger if index < sim.lives else (0.22, 0.24, 0.30, 1.0)
        canvas.rect(width - 24 - index * 20, 18, 14, 14, color)

    if sim.state == "over":
        canvas.rect(width // 2 - 170, height // 2 - 76, 340, 152, panel)
        _centered(canvas, width // 2, height // 2 - 48, "GAME OVER", danger, 3)
        _centered(canvas, width // 2, height // 2 - 6, f"SCORE {sim.score}  BEST {sim.best}", white, 2)
        _centered(canvas, width // 2, height // 2 + 28, "PRESS R TO RESTART", accent, 2)
