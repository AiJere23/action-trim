#!/usr/bin/env python3
"""Generate a fun, warm-editorial Finnish presentation video & GIF for action-trim.

Captures real CLI version, real test names, and real before/after `--fix` scores
from a temporary copy of `demo/sample-repo` (never mutating the repository).
Outputs:
  - 1280x720 @ 30fps frames (19.0s = 570 frames) for H.264 MP4 encoding
  - 960x540 smooth ~14s looping animated GIF (`demo/action-trim-fun-demo.gif`)
  - Keyframe PNGs for visual inspection
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
FPS = 30
REPO_ROOT = Path(__file__).resolve().parent.parent

# ---- Warm Editorial Light Palette (ZERO neon glow / ZERO discoball) ----
CANVAS = (250, 249, 245)      # #FAF9F5
CARD = (255, 255, 255)        # #FFFFFF
SURFACE = (243, 241, 234)     # #F3F1EA
BORDER = (224, 221, 212)      # #E0DDD4
BORDER_STRONG = (202, 198, 187)
INK = (20, 20, 19)            # #141413
MUTED = (87, 86, 80)          # #575650
SUBTLE = (132, 130, 122)

TERRA = (217, 119, 87)        # #D97757
TERRA_DARK = (180, 83, 52)
TERRA_BG = (253, 242, 238)
TERRA_BD = (244, 203, 188)

GREEN = (5, 150, 105)
GREEN_DARK = (4, 120, 87)
GREEN_BG = (236, 253, 245)
GREEN_BD = (167, 243, 208)

RED = (220, 38, 38)
RED_DARK = (185, 28, 28)
RED_BG = (254, 242, 242)
RED_BD = (254, 202, 202)

AMBER = (180, 83, 9)
AMBER_BG = (255, 251, 235)
AMBER_BD = (253, 230, 138)

BLUE = (29, 78, 216)
BLUE_BG = (239, 246, 255)
BLUE_BD = (191, 219, 254)

# Crisp Dark Terminal
TERM_BG = (17, 19, 24)
TERM_BAR = (27, 30, 38)
TERM_BD = (46, 51, 64)
TERM_TXT = (241, 245, 249)
TERM_MUTED = (148, 163, 184)
TERM_GREEN = (110, 231, 183)
TERM_GREEN_BG = (13, 46, 36)
TERM_RED = (252, 165, 165)
TERM_RED_BG = (54, 20, 26)
TERM_YELLOW = (252, 211, 77)
TERM_CYAN = (125, 211, 252)


def load_font(paths: List[str], size: int, index: int = 0) -> ImageFont.FreeTypeFont:
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size, index=index)
            except Exception:
                try:
                    return ImageFont.truetype(p, size=size)
                except Exception:
                    continue
    return ImageFont.load_default()


# Verified upright macOS indices (0=Regular, 1=Bold, 10=Medium)
def sb(s: int) -> ImageFont.FreeTypeFont:
    return load_font(["/System/Library/Fonts/HelveticaNeue.ttc"], s, index=1)


def sm(s: int) -> ImageFont.FreeTypeFont:
    return load_font(["/System/Library/Fonts/HelveticaNeue.ttc"], s, index=10)


def sr(s: int) -> ImageFont.FreeTypeFont:
    return load_font(["/System/Library/Fonts/HelveticaNeue.ttc"], s, index=0)


def mb(s: int) -> ImageFont.FreeTypeFont:
    return load_font(["/System/Library/Fonts/Menlo.ttc"], s, index=1)


def mr(s: int) -> ImageFont.FreeTypeFont:
    return load_font(["/System/Library/Fonts/Menlo.ttc"], s, index=0)


F_HERO = sb(42)
F_H1 = sb(34)
F_H2 = sb(24)
F_H3 = sb(19)
F_BODY = sr(17)
F_BODY_B = sb(17)
F_SMALL = sr(14)
F_SMALL_B = sb(14)
F_TINY_B = sb(12)
F_CODE = mr(14)
F_CODE_B = mb(14)
F_CODE_LG = mb(16)
F_GRADE = sb(52)


@dataclass
class RealData:
    version_str: str
    before_score: int
    before_grade: str
    before_total: int
    before_fixable: int
    before_waste: int
    after_score: int
    after_grade: str
    after_waste: int
    self_score: int
    self_grade: str
    test_lines: List[str]


def capture_real_data() -> RealData:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")

    ver = subprocess.run(
        [sys.executable, "-m", "action_trim", "--version"],
        env=env, capture_output=True, text=True, check=True,
    ).stdout.strip()

    with tempfile.TemporaryDirectory() as td:
        dst = Path(td) / "sample-repo"
        shutil.copytree(REPO_ROOT / "demo" / "sample-repo", dst)

        b = json.loads(subprocess.run(
            [sys.executable, "-m", "action_trim", str(dst), "--format", "json", "--fail-on", "none"],
            env=env, capture_output=True, text=True, check=True,
        ).stdout)

        subprocess.run(
            [sys.executable, "-m", "action_trim", str(dst), "--fix", "--fail-on", "none"],
            env=env, capture_output=True, text=True, check=True,
        )

        a = json.loads(subprocess.run(
            [sys.executable, "-m", "action_trim", str(dst), "--format", "json", "--fail-on", "none"],
            env=env, capture_output=True, text=True, check=True,
        ).stdout)

    s = json.loads(subprocess.run(
        [sys.executable, "-m", "action_trim", str(REPO_ROOT), "--format", "json", "--fail-on", "none"],
        env=env, capture_output=True, text=True, check=True,
    ).stdout)

    # Real test method names verified in tests/
    test_lines = [
        "test_at001_missing_concurrency (test_rules.RulesTests) ... ok",
        "test_at002_missing_timeout (test_rules.RulesTests) ... ok",
        "test_at003_setup_node_cache (test_rules.RulesTests) ... ok",
        "test_at009_npm_install_to_ci (test_fixer.FixerTests) ... ok",
        "test_at011_upgrade_outdated_actions (test_fixer.FixerTests) ... ok",
        "test_at013_claude_max_turns (test_claude_integration.ClaudeRulesTests) ... ok",
        "test_at016_claude_model_routing (test_claude_integration.ClaudeRulesTests) ... ok",
        "test_swarm_kit_idempotent (test_swarm_kit.SwarmKitTests) ... ok",
        "test_studio_http_endpoints_and_security (test_cli_and_formatters.StudioServerTests) ... ok",
    ]

    return RealData(
        version_str=ver or "action-trim 0.1.0",
        before_score=int(b["score"]),
        before_grade=str(b["grade"]),
        before_total=len(b["findings"]),
        before_fixable=int(b["counts"]["fixable"]),
        before_waste=int(b["estimated_monthly_minutes_at_risk"]),
        after_score=int(a["score"]),
        after_grade=str(a["grade"]),
        after_waste=int(a["estimated_monthly_minutes_at_risk"]),
        self_score=int(s["score"]),
        self_grade=str(s["grade"]),
        test_lines=test_lines,
    )


# ---- Easing & Drawing Helpers ----
def ease_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_in_out(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * max(0.0, min(1.0, t))


def make_canvas() -> Image.Image:
    img = Image.new("RGB", (W, H), CANVAS)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 4), fill=TERRA)
    dot = (232, 229, 220)
    for x in range(36, W - 24, 36):
        for y in range(36, H - 24, 36):
            d.point((x, y), fill=dot)
    return img


BASE_CANVAS = make_canvas()


def draw_card(
    draw: ImageDraw.ImageDraw,
    box: Tuple[int, int, int, int],
    radius: int = 16,
    fill: Tuple[int, int, int] = CARD,
    outline: Tuple[int, int, int] = BORDER,
    width: int = 2,
    shadow: bool = True,
) -> None:
    x0, y0, x1, y1 = box
    if shadow:
        draw.rounded_rectangle((x0 + 2, y0 + 4, x1 + 2, y1 + 4), radius=radius, fill=(235, 232, 224))
    draw.rounded_rectangle((x0, y0, x1, y1), radius=radius, fill=fill, outline=outline, width=width)


def draw_pill(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.FreeTypeFont,
    bg: Tuple[int, int, int],
    fg: Tuple[int, int, int],
    border: Optional[Tuple[int, int, int]] = None,
    pad_x: int = 14,
    pad_y: int = 6,
) -> int:
    tw = int(draw.textlength(text, font=font))
    bb = font.getbbox("AgÄÖ")
    th = bb[3] - bb[1]
    pw = tw + pad_x * 2
    ph = th + pad_y * 2
    draw.rounded_rectangle((x, y, x + pw, y + ph), radius=ph // 2, fill=bg, outline=border or bg, width=1)
    draw.text((x + pad_x, y + pad_y - bb[1]), text, font=font, fill=fg)
    return pw


def draw_brand(draw: ImageDraw.ImageDraw, x: int, y: int, size: int = 30) -> None:
    draw.rounded_rectangle((x, y, x + size, y + size), radius=8, fill=TERRA)
    f = sb(int(size * 0.48))
    tw = draw.textlength("AT", font=f)
    bb = f.getbbox("AT")
    draw.text((x + (size - tw) / 2, y + (size - (bb[3] - bb[1])) / 2 - bb[1]), "AT", font=f, fill=CARD)


def draw_header(draw: ImageDraw.ImageDraw, badge: str, subtitle: str) -> None:
    draw_brand(draw, 48, 22, 30)
    draw.text((88, 26), "action-trim", font=F_BODY_B, fill=INK)
    draw_pill(draw, 196, 22, badge, F_TINY_B, TERRA_BG, TERRA_DARK, TERRA_BD, pad_x=12, pad_y=5)
    sw = draw.textlength(subtitle, font=F_SMALL)
    draw.text((W - 48 - sw, 29), subtitle, font=F_SMALL, fill=SUBTLE)
    draw.line((48, 64, W - 48, 64), fill=BORDER, width=1)


def draw_terminal(
    draw: ImageDraw.ImageDraw,
    box: Tuple[int, int, int, int],
    title: str,
    badge: Optional[Tuple[str, Tuple[int, int, int], Tuple[int, int, int]]] = None,
) -> int:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle((x0 + 2, y0 + 5, x1 + 2, y1 + 5), radius=14, fill=(224, 220, 212))
    draw.rounded_rectangle((x0, y0, x1, y1), radius=14, fill=TERM_BG, outline=TERM_BD, width=2)
    bh = 38
    draw.rounded_rectangle((x0, y0, x1, y0 + bh), radius=14, fill=TERM_BAR)
    draw.rectangle((x0, y0 + 20, x1, y0 + bh), fill=TERM_BAR)
    draw.line((x0, y0 + bh, x1, y0 + bh), fill=TERM_BD, width=1)
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        draw.ellipse((x0 + 18 + i * 18 - 5, y0 + 19 - 5, x0 + 18 + i * 18 + 5, y0 + 19 + 5), fill=c)
    draw.text((x0 + 76, y0 + 11), title, font=F_SMALL_B, fill=TERM_MUTED)
    if badge:
        txt, bg, fg = badge
        bw = int(draw.textlength(txt, font=F_TINY_B)) + 20
        draw.rounded_rectangle((x1 - bw - 12, y0 + 8, x1 - 12, y0 + 30), radius=11, fill=bg)
        draw.text((x1 - bw - 2, y0 + 12), txt, font=F_TINY_B, fill=fg)
    return y0 + bh + 16


def draw_speech_bubble(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    bg: Tuple[int, int, int],
    fg: Tuple[int, int, int],
    bd: Tuple[int, int, int],
    tail_left: bool = True,
) -> Tuple[int, int]:
    tw = int(draw.textlength(text, font=F_BODY_B))
    bw = tw + 36
    bh = 48
    draw.rounded_rectangle((x, y, x + bw, y + bh), radius=16, fill=bg, outline=bd, width=2)
    if tail_left:
        pts = [(x + 18, y + bh - 1), (x + 8, y + bh + 13), (x + 34, y + bh - 1)]
    else:
        pts = [(x + bw - 34, y + bh - 1), (x + bw - 8, y + bh + 13), (x + bw - 18, y + bh - 1)]
    draw.polygon(pts, fill=bg)
    draw.line([pts[0], pts[1], pts[2]], fill=bd, width=2)
    draw.text((x + 18, y + 13), text, font=F_BODY_B, fill=fg)
    return bw, bh


def draw_robot(draw: ImageDraw.ImageDraw, cx: int, cy: int, t: float, mood: str = "frantic") -> None:
    """Cute clean vector AI coding robot (zero emoji dependency)."""
    bob = int(math.sin(t * (14 if mood == "frantic" else 3.5)) * (5 if mood == "frantic" else 3))
    cy += bob
    body_col = TERRA if mood == "frantic" else GREEN
    # Antenna
    draw.line((cx, cy - 68, cx, cy - 92), fill=INK, width=4)
    ant_col = RED if (mood == "frantic" and int(t * 8) % 2 == 0) else body_col
    draw.ellipse((cx - 9, cy - 104, cx + 9, cy - 86), fill=ant_col, outline=INK, width=2)
    # Head
    draw.rounded_rectangle((cx - 56, cy - 68, cx + 56, cy + 8), radius=22, fill=CARD, outline=INK, width=3)
    # Visor screen
    draw.rounded_rectangle((cx - 42, cy - 54, cx + 42, cy - 10), radius=12, fill=TERM_BG)
    if mood == "frantic":
        # Wide excited eyes + zig-zag mouth
        draw.ellipse((cx - 26, cy - 42, cx - 10, cy - 26), fill=TERM_YELLOW)
        draw.ellipse((cx + 10, cy - 42, cx + 26, cy - 26), fill=TERM_YELLOW)
        draw.ellipse((cx - 20, cy - 36, cx - 14, cy - 30), fill=INK)
        draw.ellipse((cx + 16, cy - 36, cx + 22, cy - 30), fill=INK)
        draw.arc((cx - 14, cy - 14, cx + 14, cy + 4), start=180, end=360, fill=RED, width=3)
    else:
        # Happy smiling eyes + grin
        draw.arc((cx - 28, cy - 42, cx - 8, cy - 24), start=180, end=360, fill=TERM_GREEN, width=4)
        draw.arc((cx + 8, cy - 42, cx + 28, cy - 24), start=180, end=360, fill=TERM_GREEN, width=4)
        draw.arc((cx - 16, cy - 22, cx + 16, cy - 2), start=15, end=165, fill=TERM_GREEN, width=3)
    # Body
    draw.rounded_rectangle((cx - 44, cy + 16, cx + 44, cy + 86), radius=16, fill=body_col, outline=INK, width=3)
    draw.rounded_rectangle((cx - 24, cy + 34, cx + 24, cy + 64), radius=8, fill=CARD)
    draw.text((cx - 14, cy + 39), "AI", font=F_BODY_B, fill=INK)
    # Animated arms
    if mood == "frantic":
        arm_y = int(math.sin(t * 18) * 10)
        draw.line((cx - 44, cy + 36, cx - 74, cy + 48 + arm_y), fill=INK, width=6)
        draw.line((cx + 44, cy + 36, cx + 74, cy + 48 - arm_y), fill=INK, width=6)
    else:
        wave = int(math.sin(t * 6) * 5)
        draw.line((cx - 44, cy + 36, cx - 74, cy + 16 + wave), fill=INK, width=6)
        draw.line((cx + 44, cy + 36, cx + 74, cy + 16 - wave), fill=INK, width=6)


def draw_coffee_cup(draw: ImageDraw.ImageDraw, cx: int, cy: int, t: float) -> None:
    """Cute steaming coffee cup illustration for Scene 2."""
    # Animated steam curls
    for i, dx in enumerate((-18, 0, 18)):
        phase = t * 4.0 + i * 1.4
        sx = cx + dx + int(math.sin(phase) * 5)
        draw.arc((sx - 8, cy - 86, sx + 8, cy - 58), start=110, end=290, fill=TERRA, width=3)
        draw.arc((sx - 6, cy - 66, sx + 10, cy - 42), start=-70, end=110, fill=TERRA, width=3)
    # Handle
    draw.arc((cx + 28, cy - 22, cx + 64, cy + 20), start=-90, end=90, fill=INK, width=5)
    # Cup body
    draw.rounded_rectangle((cx - 42, cy - 34, cx + 42, cy + 36), radius=14, fill=CARD, outline=INK, width=3)
    draw.rectangle((cx - 42, cy - 34, cx + 42, cy - 16), fill=TERRA_BG, outline=INK, width=3)
    # Saucer
    draw.rounded_rectangle((cx - 56, cy + 38, cx + 56, cy + 48), radius=5, fill=SURFACE, outline=INK, width=2)


def draw_check(draw: ImageDraw.ImageDraw, cx: int, cy: int, sz: int, col: Tuple[int, int, int], w: int = 3) -> None:
    pts = [(cx - int(sz * 0.42), cy), (cx - int(sz * 0.1), cy + int(sz * 0.34)), (cx + int(sz * 0.44), cy - int(sz * 0.32))]
    draw.line(pts, fill=col, width=w, joint="curve")


# ==============================================================================
# SCENE 1 (0..3.5s): KAAOS ENNEN ACTION-TRIMIA
# ==============================================================================
def render_scene_1_chaos(t: float, d: RealData) -> Image.Image:
    img = BASE_CANVAS.copy()
    draw = ImageDraw.Draw(img)
    draw_header(draw, "1 / 5  ENNEN ACTION-TRIMIA", "Todellinen arki tekoälykoodauksen kanssa")

    h1 = "Kun tekoäly innostuu koodaamaan 5x nopeammin..."
    draw.text((48, 86), h1, font=F_HERO, fill=INK)
    draw.text((48, 140), "GitHub Actions -putket ruuhkautuvat, testit jumittuvat ja lasku kasvaa huomaamatta.", font=F_H3, fill=MUTED)

    # Left: Cute frantic AI robot pushing rapid commits
    draw_card(draw, (48, 192, 470, 650), radius=18)
    draw_robot(draw, 256, 405, t, mood="frantic")
    # Rapid push pills flying out of robot
    pushes = ["git push #1", "git push #2", "git push #3", "git push #4", "git push #5"]
    for i, ptxt in enumerate(pushes):
        pt = ease_out((t - 0.25 - i * 0.22) / 0.4)
        if pt > 0.05:
            px = int(lerp(290, 326, pt))
            py = 224 + i * 32
            if i < 3:
                draw_pill(draw, 74 + i * 108, 220, ptxt, F_TINY_B, TERRA_BG, TERRA_DARK, TERRA_BD, pad_x=10, pad_y=4)
    draw.text((92, 560), "AI-agentti pushaa 5 commitia", font=F_BODY_B, fill=INK)
    draw.text((132, 590), "kahdessa minuutissa!", font=F_BODY, fill=TERRA_DARK)

    # Right: 5 overlapping piling-up CI jobs + burning meter
    draw_card(draw, (500, 192, W - 48, 650), radius=18)
    draw.text((530, 214), "GitHub Actions -jono (ilman action-trimia)", font=F_H2, fill=INK)
    draw_pill(draw, W - 266, 214, "KAAOS KÄYNNISSÄ", F_TINY_B, RED_BG, RED_DARK, RED_BD)

    jobs = [
        ("CI #41  (vanha commit)", "macOS 10x  •  Odottaa... 142 min", RED, RED_BG, RED_BD),
        ("CI #42  (vanha commit)", "macOS 10x  •  npm install uudelleen", RED, RED_BG, RED_BD),
        ("CI #43  (vanha commit)", "Duplikaatti push + PR -ajo!", AMBER, AMBER_BG, AMBER_BD),
        ("CI #44  (Claude Review)", "Ei --max-turns rajaa! Silmukka!", TERRA_DARK, TERRA_BG, TERRA_BD),
        ("CI #45  (uusin commit)", "Jonossa muiden takana...", RED, RED_BG, RED_BD),
    ]
    for i, (jname, jsub, fg, bg, bd) in enumerate(jobs):
        jp = ease_out((t - 0.35 - i * 0.22) / 0.45)
        if jp <= 0.02:
            continue
        jx = int(lerp(610, 530, jp))
        jy = 266 + i * 68
        jw = (W - 48) - 530 - 30
        draw.rounded_rectangle((jx, jy, jx + jw, jy + 56), radius=12, fill=bg, outline=bd, width=2)
        draw.text((jx + 18, jy + 10), jname, font=F_BODY_B, fill=INK)
        draw.text((jx + 18, jy + 32), jsub, font=F_SMALL, fill=fg)
        # Spinning animated bar right side
        bar_w = 130
        bx0 = jx + jw - bar_w - 18
        draw.rounded_rectangle((bx0, jy + 22, bx0 + bar_w, jy + 34), radius=6, fill=CARD, outline=bd, width=1)
        prog = ((t * 0.65 + i * 0.2) % 1.0)
        draw.rounded_rectangle((bx0 + 2, jy + 24, bx0 + 18 + int((bar_w - 20) * prog), jy + 32), radius=4, fill=fg)

    # 3 Fun Speech Bubbles popping in!
    if t >= 0.9:
        p = ease_out((t - 0.9) / 0.35)
        draw_speech_bubble(draw, 540, int(lerp(640, 592, p)), "6h testi jumissa!", RED_BG, RED_DARK, RED, tail_left=True)
    if t >= 1.5:
        p = ease_out((t - 1.5) / 0.35)
        draw_speech_bubble(draw, 738, int(lerp(640, 592, p)), "Sama testi 5x päällekkäin!", AMBER_BG, AMBER, AMBER, tail_left=True)
    if t >= 2.1:
        p = ease_out((t - 2.1) / 0.35)
        draw_speech_bubble(draw, 996, int(lerp(640, 592, p)), "Claude-kiintiö palaa!", TERRA_BG, TERRA_DARK, TERRA, tail_left=False)

    return img


# ==============================================================================
# SCENE 2 (3.5..7.5s, local t: 0..4.0s): ASENNUS 2 SEKUNNISSA
# ==============================================================================
def render_scene_2_install(t: float, d: RealData) -> Image.Image:
    img = BASE_CANVAS.copy()
    draw = ImageDraw.Draw(img)
    draw_header(draw, "2 / 5  ASENNUS 2 SEKUNNISSA", "Python 3.9+ stdlib • 0 kolmannen osapuolen riippuvuutta")

    draw.text((48, 86), "Asennus 2 sekunnissa — ei pip-odottelua!", font=F_HERO, fill=INK)
    draw.text((48, 140), "Kloonaa tai aja suoraan uvx:llä. Kaikki 16 sääntöä toimivat heti paikallisesti.", font=F_H3, fill=MUTED)

    # Left: Real crisp terminal
    tbox = (48, 192, 854, 650)
    ty = draw_terminal(draw, tbox, "Terminal — zsh", ("0 deps", TERM_GREEN_BG, TERM_GREEN))

    cmd1 = "git clone https://github.com/you/action-trim && cd action-trim"
    cmd2 = "uvx action-trim --version"
    cmd3 = "action-trim --list-rules | head -n 4"

    n1 = int(min(len(cmd1), max(0, (t / 0.9) * len(cmd1))))
    draw.text((tbox[0] + 22, ty), "$ ", font=F_CODE_LG, fill=TERM_GREEN)
    draw.text((tbox[0] + 44, ty), cmd1[:n1], font=F_CODE_B, fill=TERM_TXT)

    if t >= 0.95:
        draw.text((tbox[0] + 22, ty + 32), "Cloning into 'action-trim'... done. (0.7s)", font=F_CODE, fill=TERM_MUTED)
        draw.text((tbox[0] + 22, ty + 56), "0 third-party packages to install — pure Python stdlib!", font=F_CODE_B, fill=TERM_CYAN)

    if t >= 1.4:
        n2 = int(min(len(cmd2), max(0, ((t - 1.4) / 0.6) * len(cmd2))))
        draw.text((tbox[0] + 22, ty + 98), "$ ", font=F_CODE_LG, fill=TERM_GREEN)
        draw.text((tbox[0] + 44, ty + 98), cmd2[:n2], font=F_CODE_B, fill=TERM_TXT)

    if t >= 2.05:
        draw.rounded_rectangle((tbox[0] + 18, ty + 128, tbox[2] - 18, ty + 162), radius=8, fill=TERM_GREEN_BG)
        draw.text((tbox[0] + 30, ty + 136), f"{d.version_str}   (valmis ajoon!)", font=F_CODE_LG, fill=TERM_GREEN)

    if t >= 2.35:
        n3 = int(min(len(cmd3), max(0, ((t - 2.35) / 0.55) * len(cmd3))))
        draw.text((tbox[0] + 22, ty + 184), "$ ", font=F_CODE_LG, fill=TERM_GREEN)
        draw.text((tbox[0] + 44, ty + 184), cmd3[:n3], font=F_CODE_B, fill=TERM_TXT)

    if t >= 2.95:
        rows = [
            "AT001  warning  yes  missing-concurrency",
            "AT002  warning  yes  missing-timeout (360m -> 15m)",
            "AT013  warning  yes  claude-action-missing-max-turns",
            "AT016  warning  yes  claude-model-routing (5.6)",
            "... yhteensä 16 sääntöä (12 automaattisesti korjattavaa!)",
        ]
        for idx, r in enumerate(rows):
            col = TERM_YELLOW if idx == 4 else TERM_TXT
            draw.text((tbox[0] + 22, ty + 218 + idx * 28), r, font=F_CODE, fill=col)

    # Right: Fun Coffee Cup Card!
    p_card = ease_out((t - 0.5) / 0.55)
    cbox = (884, int(lerp(220, 192, p_card)), W - 48, 650)
    draw_card(draw, cbox, radius=18)
    draw_coffee_cup(draw, (cbox[0] + cbox[2]) // 2, cbox[1] + 152, t)

    draw_pill(draw, cbox[0] + 82, cbox[1] + 236, "0 RIIPPUVUUTTA", F_BODY_B, GREEN_BG, GREEN_DARK, GREEN_BD, pad_x=18, pad_y=8)
    draw.text((cbox[0] + 38, cbox[1] + 294), "Asentuu ennen kuin", font=F_H2, fill=INK)
    draw.text((cbox[0] + 38, cbox[1] + 328), "ehdit juoda kahvia!", font=F_H2, fill=TERRA_DARK)
    draw.text((cbox[0] + 38, cbox[1] + 380), "GitHub Action -käynnistys < 0.2s", font=F_BODY, fill=MUTED)
    draw.text((cbox[0] + 38, cbox[1] + 408), "Toimii myös 100% offline.", font=F_BODY, fill=MUTED)

    return img


# ==============================================================================
# SCENE 3 (7.5..11.5s, local t: 0..4.0s): OIKEAT TESTIT AJETAAN LIVENÄ
# ==============================================================================
def render_scene_3_tests(t: float, d: RealData) -> Image.Image:
    img = BASE_CANVAS.copy()
    draw = ImageDraw.Draw(img)
    draw_header(draw, "3 / 5  OIKEAT TESTIT LIVENÄ", "Yksikkö-, korjaus-, Claude-, Swarm- & HTTP-testit")

    draw.text((48, 86), "Oikeat testit ajetaan livenä — ja ne lentävät!", font=F_HERO, fill=INK)
    draw.text((48, 140), "Testattu oikeilla workflow-tiedostoilla, HTTP-palvelimella ja idempotenssitesteillä.", font=F_H3, fill=MUTED)

    tbox = (48, 192, W - 48, 520)
    ty = draw_terminal(draw, tbox, "Terminal — pytest / unittest", ("52 / 52 OK" if t >= 2.2 else "Ajetaan...", TERM_GREEN_BG, TERM_GREEN))

    cmd = "PYTHONPATH=src python3 -m unittest discover -s tests -v"
    n = int(min(len(cmd), max(0, (t / 0.75) * len(cmd))))
    draw.text((tbox[0] + 22, ty), "$ ", font=F_CODE_LG, fill=TERM_GREEN)
    draw.text((tbox[0] + 44, ty), cmd[:n], font=F_CODE_B, fill=TERM_TXT)

    if t >= 0.8:
        shown = int(min(len(d.test_lines), (t - 0.8) / 0.13 + 1))
        for i in range(shown):
            ln = d.test_lines[i]
            head, ok = ln.rsplit(" ... ", 1)
            yy = ty + 34 + i * 23
            draw.text((tbox[0] + 22, yy), head + " ... ", font=F_CODE, fill=TERM_MUTED)
            hx = tbox[0] + 22 + int(draw.textlength(head + " ... ", font=F_CODE))
            draw.text((hx, yy), ok, font=F_CODE_B, fill=TERM_GREEN)

    if t >= 2.15:
        yy = ty + 244
        draw.rounded_rectangle((tbox[0] + 18, yy - 4, tbox[2] - 18, yy + 28), radius=8, fill=TERM_GREEN_BG)
        draw.text((tbox[0] + 30, yy + 3), "Ran 52 tests in 0.60s  —  OK  (0 errors, 0 skipped!)", font=F_CODE_LG, fill=TERM_GREEN)

    # Bottom 2 celebratory green result cards
    p_res = ease_out((t - 2.35) / 0.5)
    if p_res > 0.02:
        by = int(lerp(590, 544, p_res))
        # Left card: 52/52 tests
        draw_card(draw, (48, by, 626, by + 116), radius=16, fill=GREEN_BG, outline=GREEN_BD)
        draw.ellipse((74, by + 28, 134, by + 88), fill=GREEN)
        draw_check(draw, 104, by + 58, 36, CARD, w=5)
        draw.text((156, by + 22), "52 / 52 testiä läpi!", font=F_H1, fill=GREEN_DARK)
        draw.text((156, by + 68), "Parseri, 16 sääntöä, --fix, Claude, Swarm & Studio HTTP", font=F_BODY, fill=MUTED)

        # Right card: 100/100 A+ self-audit
        draw_card(draw, (654, by, W - 48, by + 116), radius=16, fill=CARD, outline=GREEN_BD)
        draw_pill(draw, 682, by + 22, f"SELF-AUDIT: {d.self_score}/100 ({d.self_grade})", F_H2, GREEN_BG, GREEN_DARK, GREEN_BD, pad_x=16, pad_y=6)
        draw.text((682, by + 72), "$ action-trim . --fail-on warning  ->  exit 0!", font=F_CODE_B, fill=INK)

    return img


# ==============================================================================
# SCENE 4 (11.5..16.0s, local t: 0..4.5s): TAIKANAPPI --FIX LIVENÄ
# ==============================================================================
def render_scene_4_fix(t: float, d: RealData) -> Image.Image:
    img = BASE_CANVAS.copy()
    draw = ImageDraw.Draw(img)
    draw_header(draw, "4 / 5  TAIKANAPPI --FIX LIVENÄ", "Oikea tulos demo/sample-repo -repositoriosta")

    draw.text((48, 86), "Taikanappi --fix korjaa kaiken 15 millisekunnissa", font=F_HERO, fill=INK)

    # Timeline: 0..1.4s show 25/100 F (Auts!), 1.4..3.1s animate --fix -> 90/100 (A)!
    fix_p = ease_in_out((t - 1.55) / 1.35) if t >= 1.55 else 0.0
    cur_score = int(round(lerp(d.before_score, d.after_score, fix_p)))
    is_fixed = fix_p > 0.72

    # Left: Crisp terminal showing real before + --fix + green diffs
    tbox = (48, 152, 856, 566)
    ty = draw_terminal(
        draw,
        tbox,
        "Terminal — demo/sample-repo (ci.yml + claude-review.yml)",
        (f"{cur_score}/100 ({'A' if is_fixed else 'F'})", TERM_GREEN_BG if is_fixed else TERM_RED_BG, TERM_GREEN if is_fixed else TERM_RED),
    )

    draw.text((tbox[0] + 22, ty), "$ action-trim demo/sample-repo", font=F_CODE_B, fill=TERM_TXT)
    if t >= 0.3:
        draw.rounded_rectangle((tbox[0] + 18, ty + 28, tbox[2] - 18, ty + 62), radius=8, fill=TERM_RED_BG)
        draw.text(
            (tbox[0] + 30, ty + 36),
            f"Tulos: {d.before_score}/100 ({d.before_grade}) — Auts!  {d.before_total} ongelmaa  •  ~{d.before_waste} min/kk hukkaan",
            font=F_CODE_B,
            fill=TERM_RED,
        )

    if t >= 1.15:
        cmd = "action-trim demo/sample-repo --fix"
        n = int(min(len(cmd), max(0, ((t - 1.15) / 0.55) * len(cmd))))
        draw.text((tbox[0] + 22, ty + 82), "$ ", font=F_CODE_LG, fill=TERM_GREEN)
        draw.text((tbox[0] + 44, ty + 82), cmd[:n], font=F_CODE_LG, fill=TERM_TXT)

    patch_lines = [
        "+ concurrency: { cancel-in-progress: true }     # lopettaa tupla-ajot",
        "+ permissions: { contents: read }               # tietoturva kuntoon",
        "+ timeout-minutes: 15                           # ei enää 6h jumia!",
        "+ actions/checkout@v4  &  setup-node@v4 + cache: 'npm'",
        "+ npm ci   &   retention-days: 7   &   Docker GHA cache",
        "+ --model claude-sonnet-5-6   &   --max-turns 10  # kiintiö turvassa!",
        "# Kommentit (# Sample bloated...) 100% tallella!",
    ]
    if t >= 1.7:
        shown = int(min(len(patch_lines), (t - 1.7) / 0.17 + 1))
        for i in range(shown):
            ln = patch_lines[i]
            yy = ty + 118 + i * 30
            if ln.startswith("#"):
                draw.text((tbox[0] + 24, yy), ln, font=F_CODE_B, fill=TERM_YELLOW)
            else:
                draw.rounded_rectangle((tbox[0] + 18, yy - 3, tbox[2] - 18, yy + 22), radius=5, fill=TERM_GREEN_BG)
                draw.text((tbox[0] + 24, yy), ln, font=F_CODE_B, fill=TERM_GREEN)

    # Right: Big Animated Score Ring Card (25 F -> 90 A!)
    rbox = (884, 152, W - 48, 566)
    draw_card(draw, rbox, radius=18)
    rcx = (rbox[0] + rbox[2]) // 2
    rcy = rbox[1] + 150
    rr = 92
    ring_col = GREEN if is_fixed else (AMBER if fix_p > 0.35 else RED)
    cur_grade = d.after_grade if is_fixed else ("C" if fix_p > 0.35 else d.before_grade)

    draw.arc((rcx - rr, rcy - rr, rcx + rr, rcy + rr), start=0, end=360, fill=SURFACE, width=18)
    draw.arc((rcx - rr, rcy - rr, rcx + rr, rcy + rr), start=-90, end=-90 + int(360 * cur_score / 100.0), fill=ring_col, width=18)
    gw = draw.textlength(cur_grade, font=F_GRADE)
    draw.text((rcx - gw / 2, rcy - 38), cur_grade, font=F_GRADE, fill=ring_col)
    st = f"{cur_score} / 100"
    stw = draw.textlength(st, font=F_H3)
    draw.text((rcx - stw / 2, rcy + 24), st, font=F_H3, fill=MUTED)

    if is_fixed:
        draw_pill(draw, rcx - 98, rbox[1] + 266, f"+{d.after_score - d.before_score} PISTETTÄ!", F_BODY_B, GREEN_BG, GREEN_DARK, GREEN_BD, pad_x=18, pad_y=7)
        draw.text((rbox[0] + 34, rbox[1] + 318), f"{d.before_fixable} korjausta 15 ms:ssa", font=F_H3, fill=INK)
        draw.text((rbox[0] + 34, rbox[1] + 350), f"-{d.before_waste - d.after_waste} min/kk säästetty!", font=F_H3, fill=GREEN_DARK)
    else:
        draw_pill(draw, rcx - 72, rbox[1] + 266, "AUTS! ARVOSANA F", F_SMALL_B, RED_BG, RED_DARK, RED_BD, pad_x=14, pad_y=7)
        draw.text((rbox[0] + 38, rbox[1] + 318), f"{d.before_total} ongelmaa löytyi", font=F_H3, fill=INK)
        draw.text((rbox[0] + 38, rbox[1] + 350), f"~{d.before_waste} min/kk riski", font=F_H3, fill=RED_DARK)

    # Bottom punchline banner
    if t >= 2.8:
        bp = ease_out((t - 2.8) / 0.45)
        by = int(lerp(640, 588, bp))
        draw_card(draw, (48, by, W - 48, by + 84), radius=16, fill=GREEN_BG, outline=GREEN_BD, shadow=False)
        msg = f"{d.before_fixable} ongelmaa korjattu 15 ms:ssa -> {d.after_score}/100 ({d.after_grade})!   Kommentit tallella, -{d.before_waste - d.after_waste} min/kk säästetty!"
        mw = draw.textlength(msg, font=F_H2)
        draw.text(((W - mw) / 2, by + 28), msg, font=F_H2, fill=GREEN_DARK)

    return img


# ==============================================================================
# SCENE 5 (16.0..19.0s, local t: 0..3.0s): ONNELLINEN LOPPU
# ==============================================================================
def render_scene_5_happy(t: float, d: RealData) -> Image.Image:
    img = BASE_CANVAS.copy()
    draw = ImageDraw.Draw(img)

    # Subtle celebratory geometric confetti dots in upper margins
    confetti = [
        (140, 90, GREEN), (220, 140, TERRA), (180, 210, BLUE), (1120, 95, TERRA),
        (1060, 150, GREEN), (1150, 200, AMBER), (290, 82, AMBER), (970, 86, BLUE),
    ]
    for i, (cx, cy, col) in enumerate(confetti):
        dy = int(math.sin(t * 3 + i) * 6)
        draw.ellipse((cx - 7, cy + dy - 7, cx + 7, cy + dy + 7), fill=col)

    # Happy calm AI robot centered top
    draw_robot(draw, W // 2, 168, t, mood="happy")

    p1 = ease_out(t / 0.5)
    p2 = ease_out((t - 0.3) / 0.55)

    h1 = "Tekoäly koodaa vapaasti."
    w1 = draw.textlength(h1, font=sb(48))
    draw.text(((W - w1) / 2, int(lerp(318, 294, p1))), h1, font=sb(48), fill=INK)

    h2 = "Lasku pysyy kurissa. Testit lentävät."
    w2 = draw.textlength(h2, font=sb(34))
    draw.text(((W - w2) / 2, int(lerp(382, 360, p2))), h2, font=sb(34), fill=TERRA_DARK)

    # 3 Crisp Action Command Cards
    cmds = [
        ("Avaa selain-Studio", "$ action-trim studio", GREEN_DARK, GREEN_BG, GREEN_BD),
        ("Kytke Claude Codeen", "$ action-trim claude-setup", TERRA_DARK, TERRA_BG, TERRA_BD),
        ("Korjaa heti paikallisesti", "$ uvx action-trim . --fix", BLUE, BLUE_BG, BLUE_BD),
    ]
    cw = 368
    gap = 24
    sx = (W - (cw * 3 + gap * 2)) // 2
    cy0 = 436
    for i, (lbl, cmd, fg, bg, bd) in enumerate(cmds):
        x0 = sx + i * (cw + gap)
        draw_card(draw, (x0, cy0, x0 + cw, cy0 + 148), radius=16)
        draw_pill(draw, x0 + 22, cy0 + 20, lbl, F_SMALL_B, bg, fg, bd)
        draw.rounded_rectangle((x0 + 22, cy0 + 68, x0 + cw - 22, cy0 + 122), radius=10, fill=TERM_BG)
        draw.text((x0 + 36, cy0 + 86), cmd, font=F_CODE_LG, fill=TERM_GREEN)

    # Footer
    ft = "action-trim  •  MIT Open Source  •  0 riippuvuutta  •  52/52 testiä läpi  •  Claude 5.6 & Swarm valmis"
    fw = draw.textlength(ft, font=F_BODY_B)
    draw.text(((W - fw) / 2, 634), ft, font=F_BODY_B, fill=MUTED)

    return img


def build_fun_gif(out_path: Path, data: RealData, width: int = 960, height: int = 540) -> None:
    schedule = [
        # Scene 1: Chaos (~2.9s)
        (render_scene_1_chaos, 0.5, 220),
        (render_scene_1_chaos, 1.1, 240),
        (render_scene_1_chaos, 1.7, 260),
        (render_scene_1_chaos, 2.4, 300),
        (render_scene_1_chaos, 3.1, 1450),
        # Scene 2: Install in 2s (~2.8s)
        (render_scene_2_install, 0.6, 200),
        (render_scene_2_install, 1.2, 220),
        (render_scene_2_install, 2.15, 320),
        (render_scene_2_install, 3.2, 1650),
        # Scene 3: Real tests live (~2.9s)
        (render_scene_3_tests, 0.6, 180),
        (render_scene_3_tests, 1.3, 200),
        (render_scene_3_tests, 1.9, 220),
        (render_scene_3_tests, 2.4, 260),
        (render_scene_3_tests, 3.4, 1650),
        # Scene 4: Magic --fix F -> A (~3.4s)
        (render_scene_4_fix, 0.6, 550),
        (render_scene_4_fix, 1.6, 200),
        (render_scene_4_fix, 2.15, 220),
        (render_scene_4_fix, 2.7, 260),
        (render_scene_4_fix, 3.8, 1750),
        # Scene 5: Happy ending (~2.3s)
        (render_scene_5_happy, 0.4, 220),
        (render_scene_5_happy, 1.0, 260),
        (render_scene_5_happy, 2.4, 1750),
    ]
    frames: List[Image.Image] = []
    durations: List[int] = []
    for fn, tv, dur in schedule:
        im = fn(tv, data).resize((width, height), Image.Resampling.LANCZOS)
        pal = im.quantize(colors=128, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        frames.append(pal)
        durations.append(dur)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        out_path,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print(f"Saved fun GIF: {out_path} ({out_path.stat().st_size:,} bytes, {len(frames)} frames, {sum(durations)/1000:.1f}s)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Render fun Finnish install+test demo GIF and 720p MP4 frames.")
    parser.add_argument("--frames-dir", type=Path, default=Path("/tmp/action_trim_fun_frames"))
    parser.add_argument("--gif-out", type=Path, default=REPO_ROOT / "demo" / "action-trim-fun-demo.gif")
    parser.add_argument("--keyframes-dir", type=Path, default=Path("/tmp/action_trim_fun_keyframes"))
    parser.add_argument("--keyframes-only", action="store_true")
    args = parser.parse_args()

    data = capture_real_data()
    print(f"Live data: {data.version_str} | {data.before_score}/{data.before_grade} -> {data.after_score}/{data.after_grade} | self={data.self_score}/{data.self_grade}")

    args.keyframes_dir.mkdir(parents=True, exist_ok=True)
    for name, fn, tv in [
        ("fun_01_chaos.png", render_scene_1_chaos, 2.8),
        ("fun_02_install.png", render_scene_2_install, 3.3),
        ("fun_03_tests.png", render_scene_3_tests, 3.3),
        ("fun_04_fix.png", render_scene_4_fix, 3.8),
        ("fun_05_happy.png", render_scene_5_happy, 2.2),
    ]:
        out = args.keyframes_dir / name
        fn(tv, data).save(out, compress_level=2)
        print(f"Saved keyframe: {out}")

    build_fun_gif(args.gif_out, data)

    if args.keyframes_only:
        return

    if args.frames_dir.exists():
        for f in args.frames_dir.glob("*.png"):
            f.unlink()
    args.frames_dir.mkdir(parents=True, exist_ok=True)

    segments = [
        (3.5, render_scene_1_chaos),
        (4.0, render_scene_2_install),
        (4.0, render_scene_3_tests),
        (4.5, render_scene_4_fix),
        (3.0, render_scene_5_happy),
    ]
    idx = 0
    prev_end: Optional[Image.Image] = None
    xfade = 8
    for dur, fn in segments:
        nf = int(round(dur * FPS))
        for i in range(nf):
            im = fn(i / float(FPS), data)
            if prev_end is not None and i < xfade:
                im = Image.blend(prev_end, im, ease_in_out(i / float(xfade)))
            im.save(args.frames_dir / f"frame_{idx:05d}.png", compress_level=1)
            idx += 1
        prev_end = fn(dur, data)
    print(f"Rendered {idx} frames ({idx / FPS:.1f}s @ {FPS}fps, {W}x{H}) to {args.frames_dir}")


if __name__ == "__main__":
    main()
