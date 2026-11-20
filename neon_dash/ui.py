"""Neon Dash HUD. Presentation only: reads sim state, never mutates it.

Keystone's own overlay owns the top-left title/status and top-right stats and
bottom-left key hints, so the game HUD lives in the free top-centre and
bottom-centre bands instead of drawing on top of the engine text.
"""

from __future__ import annotations

from keystone.ui.font import text_width

from .sim import BASE_LIVES, COMBO_WINDOW, ZONE_COUNT


def _centered(canvas: object, cx: int, y: int, text: str, color: object, scale: int = 2) -> None:
    canvas.text(cx - text_width(text, scale) // 2, y, text, color, scale)


def draw_neon_dash(canvas: object, state: object, sim: object, game: object | None = None) -> None:
    """Draw score, progression, combo, lives, banners and the game-over panel."""
    width = int(state.width)
    height = int(state.height)
    center = width // 2
    white = (0.95, 0.95, 0.97, 1.0)
    accent = (0.25, 0.95, 0.95, 1.0)
    gold = (1.0, 0.82, 0.25, 1.0)
    danger = (1.0, 0.35, 0.35, 1.0)
    dim = (0.22, 0.24, 0.30, 1.0)
    hint = (0.62, 0.66, 0.74, 1.0)
    panel = (0.03, 0.04, 0.07, 0.82)

    _centered(canvas, center, 16, f"SCORE {sim.score}", accent, 3)
    _centered(canvas, center, 42, f"BEST {sim.best}  {int(sim.distance)}m  SPEED {sim.speed:.1f}", white, 2)
    stage_line = f"STAGE {sim.stage}"
    if sim.combo > 1:
        stage_line += f"   COMBO x{sim.combo}"
    _centered(canvas, center, 66, stage_line, gold if sim.combo > 1 else white, 2)
    if sim.combo > 1 and sim.combo_timer > 0.0:
        bar_width = int(120 * sim.combo_timer / COMBO_WINDOW)
        canvas.rect(center - 60, 88, 120, 4, dim)
        canvas.rect(center - 60, 88, bar_width, 4, gold)

    target = sim.next_target()
    bar_w = 260
    canvas.rect(center - bar_w // 2, 96, bar_w, 5, dim)
    if target is not None:
        progress = min(1.0, max(0.0, sim.distance / target))
        canvas.rect(center - bar_w // 2, 96, int(bar_w * progress), 5, accent)
        label = f"ZONE {sim.zone}/{ZONE_COUNT}  {int(sim.distance)}/{int(target)}m"
    else:
        canvas.rect(center - bar_w // 2, 96, bar_w, 5, accent)
        label = f"ENDLESS  ZONE {sim.zone}"
    _centered(canvas, center, 103, label, white, 1)

    if sim.banner and sim.banner_t < 2.0 and sim.state == "running":
        alpha = max(0.0, min(1.0, (2.0 - sim.banner_t) / 0.6))
        _centered(canvas, center, 130, sim.banner, (1.0, 0.82, 0.25, alpha), 3)
    if sim.state == "running" and sim.invuln > 0.0:
        _centered(canvas, center, 158, "INVULNERABLE", danger, 2)

    effects: list[str] = []
    if sim.shields:
        effects.append(f"SHIELD x{sim.shields}" if sim.shields > 1 else "SHIELD")
    if sim.slow_timer > 0.0:
        effects.append(f"SLOW {sim.slow_timer:.1f}s")
    if sim.magnet_timer > 0.0:
        effects.append(f"MAGNET {sim.magnet_timer:.1f}s")
    if any(hunter.z > -14.0 for hunter in sim.hunters):
        effects.append("HUNTER")
    if effects:
        _centered(canvas, center, height - 100, "  ".join(effects), (0.35, 0.95, 0.90, 1.0), 2)

    life_w, gap = 18, 6
    left = center - (BASE_LIVES * (life_w + gap) - gap) // 2
    _centered(canvas, center, height - 66, "LIVES", white, 2)
    for index in range(BASE_LIVES):
        color = danger if index < sim.lives else dim
        canvas.rect(left + index * (life_w + gap), height - 40, life_w, 18, color)

    if sim.state == "ready":
        canvas.rect(center - 240, height // 2 - 110, 480, 220, panel)
        _centered(canvas, center, height // 2 - 78, "NEON DASH", accent, 4)
        _centered(canvas, center, height // 2 - 22, "PRESS SPACE TO START", white, 2)
        _centered(canvas, center, height // 2 + 18, "A / D  change lane", hint, 2)
        _centered(canvas, center, height // 2 + 42, "SPACE  jump low barriers", hint, 2)
        _centered(canvas, center, height // 2 + 66, "R  restart   P  pause", hint, 2)

    if sim.state == "won":
        canvas.rect(center - 220, height // 2 - 100, 440, 200, panel)
        _centered(canvas, center, height // 2 - 76, "ESCAPED!", accent, 4)
        _centered(canvas, center, height // 2 - 32, f"SCORE {sim.score}", gold, 3)
        _centered(
            canvas, center, height // 2 + 6,
            f"ZONE {sim.zone}/{ZONE_COUNT}  {int(sim.distance)}m  ORBS {sim.orbs}  "
            f"COMBO x{sim.best_combo}  NEAR {sim.near_misses}",
            white, 2,
        )
        if game is not None and game.new_best:
            _centered(canvas, center, height // 2 + 38, "NEW BEST!", gold, 2)
        _centered(canvas, center, height // 2 + 68, "PRESS R FOR ANOTHER RUN", hint, 2)

    if sim.state == "over":
        canvas.rect(center - 200, height // 2 - 96, 400, 192, panel)
        _centered(canvas, center, height // 2 - 74, "GAME OVER", danger, 3)
        if game is not None and game.new_best:
            _centered(canvas, center, height // 2 - 40, "NEW BEST!", gold, 3)
        else:
            _centered(canvas, center, height // 2 - 40, f"BEST {sim.best}", white, 2)
        _centered(canvas, center, height // 2 - 8, f"SCORE {sim.score}", accent, 3)
        _centered(
            canvas, center, height // 2 + 26,
            f"ZONE {sim.zone}/{ZONE_COUNT}  {int(sim.distance)}m  ORBS {sim.orbs}  "
            f"COMBO x{sim.best_combo}  NEAR {sim.near_misses}",
            white, 2,
        )
        _centered(canvas, center, height // 2 + 62, "PRESS R TO RESTART", accent, 2)
