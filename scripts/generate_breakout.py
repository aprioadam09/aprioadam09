"""Generate pure CSS-animated Block Breaker (Breakout) GitHub contribution graph SVGs."""

from __future__ import annotations

import json
import math
import os
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_USERNAME", "aprioadam09")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
ROOT = Path(__file__).resolve().parent.parent
OUT_DARK = ROOT / "assets" / "breakout-dark.svg"
OUT_LIGHT = ROOT / "assets" / "breakout-light.svg"

# Layout constants
SVG_W = 900
SVG_H = 268
COLS = 52
ROWS = 7
CELL = 12
GAP = 4
STEP = CELL + GAP  # 16
GRID_X = 36
GRID_Y = 54
GRID_W = COLS * STEP - GAP  # 828
GRID_H = ROWS * STEP - GAP  # 108

ARENA_LEFT = GRID_X - 4
ARENA_RIGHT = GRID_X + GRID_W + 4
ARENA_TOP = 46
PADDLE_Y = 238
PADDLE_W = 78
PADDLE_H = 8
BALL_R = 4.5


def fetch_contributions() -> tuple[list[list[int]], int]:
    """Return a 52x7 grid of contribution levels (0..4) and total count."""
    if TOKEN:
        query = """
        query($login: String!) {
          user(login: $login) {
            contributionsCollection {
              contributionCalendar {
                totalContributions
                weeks {
                  contributionDays {
                    contributionCount
                    contributionLevel
                  }
                }
              }
            }
          }
        }
        """
        level_map = {
            "NONE": 0,
            "FIRST_QUARTILE": 1,
            "SECOND_QUARTILE": 2,
            "THIRD_QUARTILE": 3,
            "FOURTH_QUARTILE": 4,
        }
        try:
            headers = {
                "User-Agent": "aprioadam09-breakout-generator",
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {TOKEN}",
            }
            req = urllib.request.Request(
                "https://api.github.com/graphql",
                data=json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8"),
                headers=headers,
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
            weeks = cal["weeks"][-COLS:]
            grid: list[list[int]] = []
            for w in weeks:
                col = [level_map.get(d["contributionLevel"], 0) for d in w["contributionDays"]]
                while len(col) < ROWS:
                    col.append(0)
                grid.append(col[:ROWS])
            while len(grid) < COLS:
                grid.insert(0, [0] * ROWS)
            return grid, int(cal["totalContributions"])
        except Exception as exc:
            print(f"[breakout] GraphQL fetch failed, using fallback grid: {exc}")

    # Deterministic realistic fallback matching portfolio githubFallback.ts
    grid = []
    total = 0
    for w in range(COLS):
        col = []
        for d in range(ROWS):
            wave = (w * 7 + d * 3 + (w % 5) * 2) % 11
            recent_boost = 1 if w > 30 else 0
            if wave < 4:
                level = 0
            elif wave < 7:
                level = 1
            elif wave < 9:
                level = min(4, 2 + recent_boost)
            else:
                level = min(4, 3 + recent_boost)
            count = 0 if level == 0 else level * 2 + (d % 2)
            total += count
            col.append(level)
        grid.append(col)
    return grid, total


def simulate_breakout(grid: list[list[int]], duration: float = 24.0) -> dict[str, Any]:
    """Simulate a crisp Breakout run over the 52x7 contribution brick wall."""
    active = {(c, r): grid[c][r] for c in range(COLS) for r in range(ROWS) if grid[c][r] > 0}
    hit_times: dict[tuple[int, int], float] = {}

    dt = 1.0 / 60.0
    play_duration = duration - 1.8  # Last 1.8s smoothly respawns bricks
    steps = int(play_duration / dt)

    bx = float(GRID_X + GRID_W * 0.5)
    by = float(PADDLE_Y - BALL_R - 1.0)
    speed = 340.0
    angle = -math.radians(58)
    vx = speed * math.cos(angle)
    vy = speed * math.sin(angle)

    px = bx - PADDLE_W / 2.0

    # Record keyframes at bounces + periodic checkpoints for compact, silky CSS animation
    ball_frames: list[tuple[float, float, float]] = [(0.0, bx, by)]
    paddle_frames: list[tuple[float, float]] = [(0.0, px)]
    last_recorded_t = 0.0
    bounce_count = 0

    for step in range(1, steps + 1):
        t = step * dt
        prev_bx, prev_by = bx, by
        bx += vx * dt
        by += vy * dt

        bounced = False

        # Side walls
        if bx - BALL_R <= ARENA_LEFT:
            bx = ARENA_LEFT + BALL_R
            vx = abs(vx)
            bounced = True
        elif bx + BALL_R >= ARENA_RIGHT:
            bx = ARENA_RIGHT - BALL_R
            vx = -abs(vx)
            bounced = True

        # Top wall
        if by - BALL_R <= ARENA_TOP:
            by = ARENA_TOP + BALL_R
            vy = abs(vy)
            bounced = True

        # Brick collisions (check nearby cells)
        c_min = max(0, int((bx - BALL_R - GRID_X) // STEP))
        c_max = min(COLS - 1, int((bx + BALL_R - GRID_X) // STEP))
        r_min = max(0, int((by - BALL_R - GRID_Y) // STEP))
        r_max = min(ROWS - 1, int((by + BALL_R - GRID_Y) // STEP))

        hit_cell = None
        for c in range(c_min, c_max + 1):
            for r in range(r_min, r_max + 1):
                if (c, r) not in active:
                    continue
                rx = GRID_X + c * STEP
                ry = GRID_Y + r * STEP
                # AABB vs circle check
                closest_x = max(rx, min(bx, rx + CELL))
                closest_y = max(ry, min(by, ry + CELL))
                dx = bx - closest_x
                dy = by - closest_y
                if dx * dx + dy * dy <= BALL_R * BALL_R:
                    hit_cell = (c, r, rx, ry)
                    break
            if hit_cell:
                break

        if hit_cell:
            c, r, rx, ry = hit_cell
            del active[(c, r)]
            hit_times[(c, r)] = t
            # Determine dominant impact axis
            cx = rx + CELL / 2.0
            cy = ry + CELL / 2.0
            if abs(prev_bx - cx) > abs(prev_by - cy):
                vx = -vx
            else:
                vy = -vy
            # Slight deterministic angle variation to sweep across the entire calendar
            bounce_count += 1
            nudge = ((bounce_count % 5) - 2) * 0.045
            cur_angle = math.atan2(vy, vx) + nudge
            # Keep vertical component steep enough so ball doesn't stall horizontally
            if abs(math.sin(cur_angle)) < 0.38:
                cur_angle = math.copysign(0.45, math.sin(cur_angle)) if vx > 0 else math.pi - math.copysign(0.45, math.sin(cur_angle))
            vx = speed * math.cos(cur_angle)
            vy = speed * math.sin(cur_angle)
            bounced = True

        # Paddle tracking (smooth follow with lookahead)
        target_px = bx - PADDLE_W / 2.0 + (vx * 0.06 if vy > 0 else 0.0)
        target_px = max(ARENA_LEFT + 2.0, min(ARENA_RIGHT - PADDLE_W - 2.0, target_px))
        px += (target_px - px) * min(1.0, 14.0 * dt)

        # Paddle bounce
        if vy > 0 and by + BALL_R >= PADDLE_Y:
            by = PADDLE_Y - BALL_R
            # Aim slightly toward remaining active bricks to keep action lively
            rel = ((bx - (px + PADDLE_W / 2.0)) / (PADDLE_W / 2.0))
            rel = max(-0.85, min(0.85, rel + (((bounce_count % 7) - 3) * 0.14)))
            out_angle = -math.pi / 2.0 + rel * 0.92
            vx = speed * math.cos(out_angle)
            vy = speed * math.sin(out_angle)
            bounce_count += 1
            bounced = True

        if bounced or (t - last_recorded_t >= 0.32):
            ball_frames.append((t, bx, by))
            paddle_frames.append((t, px))
            last_recorded_t = t

    # Smoothly return ball & paddle to starting position during respawn tail
    ball_frames.append((play_duration, bx, by))
    ball_frames.append((duration, float(GRID_X + GRID_W * 0.5), float(PADDLE_Y - BALL_R - 1.0)))
    paddle_frames.append((play_duration, px))
    paddle_frames.append((duration, float(GRID_X + GRID_W * 0.5 - PADDLE_W / 2.0)))

    return {
        "duration": duration,
        "hit_times": hit_times,
        "ball_frames": ball_frames,
        "paddle_frames": paddle_frames,
        "bricks_cleared": len(hit_times),
    }


def render_breakout_svg(grid: list[list[int]], total: int, sim: dict[str, Any], mode: str) -> str:
    is_dark = mode == "dark"
    palette = (
        {
            "bg": "#14100C",
            "topbar": "#1A140F",
            "border": "#3A2D22",
            "accent": "#EE7D26",
            "paddle": "#F3EAD9",
            "paddle_edge": "#EE7D26",
            "ball": "#FFC15E",
            "text": "#F3EAD9",
            "muted": "#B3A38E",
            "dim": "#7D6B57",
            "slot_border": "#2A2118",
            "levels": ["#1E1813", "#5C2E0E", "#A84D12", "#EE7D26", "#FFC15E"],
            "scan_op": "0.05",
        }
        if is_dark
        else {
            "bg": "#F6EFE2",
            "topbar": "#E9DEC9",
            "border": "#CBB99F",
            "accent": "#C85A17",
            "paddle": "#1C1611",
            "paddle_edge": "#C85A17",
            "ball": "#C85A17",
            "text": "#1C1611",
            "muted": "#5C4D3E",
            "dim": "#8A7662",
            "slot_border": "#DFD2BC",
            "levels": ["#EAE0CE", "#E6BE8A", "#DF8E42", "#CC5F1A", "#8F3708"],
            "scan_op": "0.025",
        }
    )

    dur = sim["duration"]
    hit_times: dict[tuple[int, int], float] = sim["hit_times"]

    # Build ball CSS keyframes
    ball_kf_lines = []
    for t, x, y in sim["ball_frames"]:
        pct = min(100.0, max(0.0, (t / dur) * 100.0))
        ball_kf_lines.append(f"{pct:.2f}%{{transform:translate({x:.1f}px,{y:.1f}px)}}")
    ball_kf = "@keyframes ballMove{" + "".join(ball_kf_lines) + "}"

    # Build paddle CSS keyframes
    paddle_kf_lines = []
    for t, px in sim["paddle_frames"]:
        pct = min(100.0, max(0.0, (t / dur) * 100.0))
        paddle_kf_lines.append(f"{pct:.2f}%{{transform:translateX({px:.1f}px)}}")
    paddle_kf = "@keyframes paddleMove{" + "".join(paddle_kf_lines) + "}"

    # Build brick keyframes + SVG elements
    brick_css = []
    brick_elems = []
    hit_idx = 0
    for c in range(COLS):
        for r in range(ROWS):
            lvl = grid[c][r]
            x = GRID_X + c * STEP
            y = GRID_Y + r * STEP
            fill = palette["levels"][lvl]
            if lvl == 0:
                brick_elems.append(
                    f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{fill}" stroke="{palette["slot_border"]}" stroke-width="0.6"/>'
                )
            elif (c, r) in hit_times:
                hit_idx += 1
                ht = hit_times[(c, r)]
                p0 = max(0.1, (ht / dur) * 100.0)
                p1 = min(93.5, p0 + 1.1)
                cls = f"b{hit_idx}"
                brick_css.append(
                    f"@keyframes {cls}{{0%,{p0:.2f}%{{opacity:1}}{p1:.2f}%,94.5%{{opacity:0}}100%{{opacity:1}}}}"
                    f".{cls}{{animation:{cls} {dur:.1f}s linear infinite}}"
                )
                brick_elems.append(
                    f'<rect class="{cls}" x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{fill}"/>'
                )
            else:
                brick_elems.append(
                    f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{fill}"/>'
                )

    # Legend squares
    legend_elems = []
    for i, col_hex in enumerate(palette["levels"]):
        lx = 776 + i * 15
        legend_elems.append(
            f'<rect x="{lx}" y="15" width="10" height="10" rx="2" fill="{col_hex}" stroke="{palette["slot_border"]}" stroke-width="0.6"/>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_W}" height="{SVG_H}" viewBox="0 0 {SVG_W} {SVG_H}" role="img" aria-label="Block Breaker GitHub Contribution Graph for {USERNAME}">
  <defs>
    <style>
      .hud {{ font-family: 'Consolas', 'SFMono-Regular', ui-monospace, monospace; font-size: 11px; font-weight: 700; letter-spacing: 1.1px; }}
      .hud-sm {{ font-family: 'Consolas', 'SFMono-Regular', ui-monospace, monospace; font-size: 10px; font-weight: 600; letter-spacing: 0.7px; }}
      .ball {{ animation: ballMove {dur:.1f}s linear infinite; }}
      .paddle {{ animation: paddleMove {dur:.1f}s linear infinite; }}
      {ball_kf}
      {paddle_kf}
      {''.join(brick_css)}
    </style>
    <pattern id="brk-scan" width="4" height="4" patternUnits="userSpaceOnUse">
      <rect width="4" height="1" fill="{palette['text']}" fill-opacity="{palette['scan_op']}"/>
    </pattern>
  </defs>

  <!-- Chassis -->
  <rect x="1" y="1" width="{SVG_W - 2}" height="{SVG_H - 2}" rx="10" fill="{palette['bg']}" stroke="{palette['border']}" stroke-width="1.5"/>
  <rect x="1" y="1" width="{SVG_W - 2}" height="{SVG_H - 2}" rx="10" fill="url(#brk-scan)"/>

  <!-- Top Arcade HUD -->
  <path d="M 11 1 H {SVG_W - 11} A 10 10 0 0 1 {SVG_W - 1} 11 V 40 H 1 V 11 A 10 10 0 0 1 11 1 Z" fill="{palette['topbar']}"/>
  <line x1="1" y1="40" x2="{SVG_W - 1}" y2="40" stroke="{palette['border']}" stroke-width="1"/>

  <!-- Life Orbs (Google Block Breaker nod) -->
  <circle cx="26" cy="20" r="4.5" fill="{palette['accent']}"/>
  <circle cx="40" cy="20" r="4.5" fill="none" stroke="{palette['accent']}" stroke-width="1.5"/>
  <circle cx="54" cy="20" r="4.5" fill="none" stroke="{palette['accent']}" stroke-width="1.5"/>
  <text x="72" y="24" class="hud" fill="{palette['text']}">BLOCK BREAKER // CONTRIBUTION LOG</text>

  <text x="450" y="24" text-anchor="middle" class="hud" fill="{palette['accent']}">{total:,} CONTRIBS</text>

  <text x="768" y="23.5" text-anchor="end" class="hud-sm" fill="{palette['dim']}">LESS</text>
  {''.join(legend_elems)}
  <text x="856" y="23.5" class="hud-sm" fill="{palette['dim']}">MORE</text>

  <!-- Arena Guide Rails -->
  <line x1="{ARENA_LEFT}" y1="{ARENA_TOP}" x2="{ARENA_LEFT}" y2="{PADDLE_Y + 12}" stroke="{palette['border']}" stroke-width="1" stroke-dasharray="3 4"/>
  <line x1="{ARENA_RIGHT}" y1="{ARENA_TOP}" x2="{ARENA_RIGHT}" y2="{PADDLE_Y + 12}" stroke="{palette['border']}" stroke-width="1" stroke-dasharray="3 4"/>

  <!-- Contribution Bricks (52x7) -->
  <g id="bricks">
    {''.join(brick_elems)}
  </g>

  <!-- Animated Ball -->
  <g class="ball">
    <circle cx="0" cy="0" r="{BALL_R}" fill="{palette['ball']}"/>
  </g>

  <!-- Animated Paddle -->
  <g class="paddle">
    <rect x="0" y="{PADDLE_Y}" width="{PADDLE_W}" height="{PADDLE_H}" rx="4" fill="{palette['paddle']}"/>
    <rect x="18" y="{PADDLE_Y + 2}" width="{PADDLE_W - 36}" height="4" rx="2" fill="{palette['paddle_edge']}"/>
  </g>
</svg>
"""


def main() -> None:
    grid, total = fetch_contributions()
    sim = simulate_breakout(grid)
    OUT_DARK.parent.mkdir(parents=True, exist_ok=True)
    OUT_DARK.write_text(render_breakout_svg(grid, total, sim, "dark"), encoding="utf-8")
    OUT_LIGHT.write_text(render_breakout_svg(grid, total, sim, "light"), encoding="utf-8")
    print(
        f"[breakout] Generated {OUT_DARK.name} ({OUT_DARK.stat().st_size} bytes) "
        f"& {OUT_LIGHT.name} ({OUT_LIGHT.stat().st_size} bytes) | "
        f"bricks cleared/loop: {sim['bricks_cleared']}"
    )


if __name__ == "__main__":
    main()
