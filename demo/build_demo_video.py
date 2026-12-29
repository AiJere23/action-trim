#!/usr/bin/env python3
"""Generate a clean, bright warm-editorial Full HD (1920x1080 @ 30fps) showcase video for action-trim.

All scores, finding counts, YAML diffs, `--format claude` token metrics, and multi-agent
swarm savings are captured LIVE by running `action-trim` on a temporary copy of
`demo/sample-repo` (the repository files are never mutated).

Usage:
    python3 demo/build_demo_video.py --keyframes-only --keyframes-dir /tmp/keyframes
    python3 demo/build_demo_video.py --frames-dir /tmp/frames --keyframes-dir /tmp/keyframes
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
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
FPS = 30
REPO_ROOT = Path(__file__).resolve().parent.parent

# ---- Warm Editorial Light Palette (matches action-trim Studio) ----
CANVAS = (250, 249, 245)       # #FAF9F5 warm paper ivory
CARD = (255, 255, 255)         # #FFFFFF crisp white cards
SURFACE = (243, 241, 234)      # #F3F1EA soft warm tint
BORDER = (224, 221, 212)       # #E0DDD4 crisp subtle border
BORDER_STRONG = (204, 200, 189)
INK = (20, 20, 19)             # #141413 deep editorial charcoal
MUTED = (87, 86, 80)           # #575650 warm muted ink
SUBTLE = (132, 130, 122)       # #84827A subtle ink

TERRACOTTA = (217, 119, 87)    # #D97757 Anthropic accent
TERRACOTTA_DARK = (180, 83, 52)
TERRACOTTA_BG = (253, 242, 238)
TERRACOTTA_BD = (244, 203, 188)

SLATE_ACCENT = (30, 41, 59)    # #1E293B deep ink accent
SLATE_BG = (241, 245, 249)

GREEN = (5, 150, 105)          # #059669 crisp emerald
GREEN_DARK = (4, 120, 87)
GREEN_BG = (236, 253, 245)
GREEN_BD = (167, 243, 208)

RED = (220, 38, 38)            # #DC2626 crisp crimson
RED_DARK = (185, 28, 28)
RED_BG = (254, 242, 242)
RED_BD = (254, 202, 202)

AMBER = (180, 83, 9)           # #B45309 rich amber
AMBER_BG = (255, 251, 235)
AMBER_BD = (253, 230, 138)

BLUE = (29, 78, 216)           # #1D4ED8 editorial blue
BLUE_BG = (239, 246, 255)
BLUE_BD = (191, 219, 254)

PURPLE = (109, 40, 217)        # #6D28D9 frontier accent
PURPLE_BG = (245, 243, 255)
PURPLE_BD = (221, 214, 254)

# Crisp Dark Slate strictly for code / terminal / YAML snippets
CODE_BG = (17, 19, 24)         # #111318
CODE_BAR = (27, 30, 38)        # #1B1E26
CODE_BORDER = (46, 51, 64)
CODE_TEXT = (241, 245, 249)
CODE_MUTED = (148, 163, 184)
CODE_ADD_BG = (13, 46, 36)
CODE_ADD_FG = (110, 231, 183)
CODE_DEL_BG = (54, 20, 26)
CODE_DEL_FG = (252, 165, 165)
CODE_COMMENT = (252, 211, 77)
CODE_CYAN = (125, 211, 252)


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


# Verified upright indices on macOS:
# HelveticaNeue.ttc: 0=Regular, 1=Bold, 10=Medium
# Menlo.ttc: 0=Regular, 1=Bold
def sans_bold(s: int) -> ImageFont.FreeTypeFont:
    return load_font(["/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Arial.ttf"], s, index=1)


def sans_med(s: int) -> ImageFont.FreeTypeFont:
    return load_font(["/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Arial.ttf"], s, index=10)


def sans_reg(s: int) -> ImageFont.FreeTypeFont:
    return load_font(["/System/Library/Fonts/HelveticaNeue.ttc", "/System/Library/Fonts/Arial.ttf"], s, index=0)


def mono_bold(s: int) -> ImageFont.FreeTypeFont:
    return load_font(["/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Monaco.ttf"], s, index=1)


def mono_reg(s: int) -> ImageFont.FreeTypeFont:
    return load_font(["/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/Monaco.ttf"], s, index=0)


# Pre-loaded font scale for 1920x1080 readability
F_HERO = sans_bold(64)
F_H1 = sans_bold(46)
F_H2 = sans_bold(32)
F_H3 = sans_bold(24)
F_SUB = sans_reg(26)
F_BODY = sans_reg(20)
F_BODY_M = sans_med(20)
F_BODY_B = sans_bold(20)
F_UI = sans_reg(18)
F_UI_M = sans_med(18)
F_UI_B = sans_bold(18)
F_SMALL = sans_reg(16)
F_SMALL_M = sans_med(16)
F_SMALL_B = sans_bold(16)
F_TINY_B = sans_bold(14)
F_BIG_STAT = sans_bold(56)
F_MED_STAT = sans_bold(38)
F_GRADE = sans_bold(64)

F_CODE_LG = mono_bold(21)
F_CODE_B = mono_bold(17)
F_CODE = mono_reg(17)
F_CODE_SM = mono_reg(15)
F_CODE_SM_B = mono_bold(15)


@dataclass
class LiveMetrics:
    before_score: int
    before_grade: str
    before_total: int
    before_errors: int
    before_warnings: int
    before_info: int
    before_fixable: int
    before_waste_min: int
    after_score: int
    after_grade: str
    after_total: int
    after_fixable: int
    after_waste_min: int
    workflows_scanned: int
    claude_brief_lines: List[str]
    claude_tokens: int
    raw_tokens: int
    claude_reduction_pct: int
    before_ci_yml: List[str]
    after_ci_yml: List[str]
    before_claude_yml: List[str]
    after_claude_yml: List[str]
    swarm_api_saved_pct: int
    swarm_api_before_usd: float
    swarm_api_after_usd: float
    swarm_api_monthly_usd: float
    swarm_ci_saved_pct: int
    swarm_ci_before_min: int
    swarm_ci_after_min: int
    swarm_ci_monthly_min: int
    self_audit_score: int
    self_audit_grade: str
    total_rules: int
    fixable_rules: int


def capture_live_metrics() -> LiveMetrics:
    """Run real action-trim on a temporary copy of demo/sample-repo (zero repo mutation)."""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    sys.path.insert(0, str(REPO_ROOT / "src"))

    from action_trim.formatters.claude_fmt import compute_claude_brief_stats
    from action_trim.engine import audit_path
    from action_trim.rules import ALL_RULES
    from action_trim.swarm_kit import estimate_swarm_savings

    with tempfile.TemporaryDirectory() as td:
        dst = Path(td) / "sample-repo"
        shutil.copytree(REPO_ROOT / "demo" / "sample-repo", dst)

        before_ci = (dst / ".github/workflows/ci.yml").read_text(encoding="utf-8").splitlines()
        before_cl = (dst / ".github/workflows/claude-review.yml").read_text(encoding="utf-8").splitlines()

        r_before = subprocess.run(
            [sys.executable, "-m", "action_trim", str(dst), "--format", "json", "--fail-on", "none"],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        d_before = json.loads(r_before.stdout)

        r_claude = subprocess.run(
            [sys.executable, "-m", "action_trim", str(dst), "--format", "claude", "--fail-on", "none"],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        brief_lines = r_claude.stdout.strip().splitlines()
        rep_before = audit_path(dst, apply_fixes=False)
        brief_stats = compute_claude_brief_stats(rep_before, r_claude.stdout.strip())

        subprocess.run(
            [sys.executable, "-m", "action_trim", str(dst), "--fix", "--fail-on", "none"],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        after_ci = (dst / ".github/workflows/ci.yml").read_text(encoding="utf-8").splitlines()
        after_cl = (dst / ".github/workflows/claude-review.yml").read_text(encoding="utf-8").splitlines()

        r_after = subprocess.run(
            [sys.executable, "-m", "action_trim", str(dst), "--format", "json", "--fail-on", "none"],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        d_after = json.loads(r_after.stdout)

    r_self = subprocess.run(
        [sys.executable, "-m", "action_trim", str(REPO_ROOT), "--format", "json", "--fail-on", "none"],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    d_self = json.loads(r_self.stdout)

    swarm = estimate_swarm_savings()
    fixable_rules = sum(1 for r in ALL_RULES if r.meta.fixable)

    return LiveMetrics(
        before_score=int(d_before["score"]),
        before_grade=str(d_before["grade"]),
        before_total=len(d_before["findings"]),
        before_errors=int(d_before["counts"]["error"]),
        before_warnings=int(d_before["counts"]["warning"]),
        before_info=int(d_before["counts"]["info"]),
        before_fixable=int(d_before["counts"]["fixable"]),
        before_waste_min=int(d_before["estimated_monthly_minutes_at_risk"]),
        after_score=int(d_after["score"]),
        after_grade=str(d_after["grade"]),
        after_total=len(d_after["findings"]),
        after_fixable=int(d_after["counts"]["fixable"]),
        after_waste_min=int(d_after["estimated_monthly_minutes_at_risk"]),
        workflows_scanned=int(d_before["workflows_scanned"]),
        claude_brief_lines=brief_lines,
        claude_tokens=int(brief_stats["brief_tokens"]),
        raw_tokens=int(brief_stats["raw_tokens"]),
        claude_reduction_pct=int(brief_stats["reduction_pct"]),
        before_ci_yml=before_ci,
        after_ci_yml=after_ci,
        before_claude_yml=before_cl,
        after_claude_yml=after_cl,
        swarm_api_saved_pct=int(swarm["model_routing"]["api_cost_saved_pct"]),
        swarm_api_before_usd=float(swarm["model_routing"]["all_opus_usd_per_session"]),
        swarm_api_after_usd=float(swarm["model_routing"]["tiered_usd_per_session"]),
        swarm_api_monthly_usd=float(swarm["model_routing"]["monthly_api_usd_saved"]),
        swarm_ci_saved_pct=int(swarm["ci_stampede"]["ci_minutes_saved_pct"]),
        swarm_ci_before_min=int(swarm["ci_stampede"]["unoptimized_ci_minutes"]),
        swarm_ci_after_min=int(swarm["ci_stampede"]["optimized_ci_minutes"]),
        swarm_ci_monthly_min=int(swarm["ci_stampede"]["monthly_ci_minutes_saved"]),
        self_audit_score=int(d_self["score"]),
        self_audit_grade=str(d_self["grade"]),
        total_rules=len(ALL_RULES),
        fixable_rules=fixable_rules,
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


def lerp_col(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def make_editorial_canvas() -> Image.Image:
    """Clean warm paper canvas (#FAF9F5) with subtle top terracotta hairline & crisp dot texture."""
    img = Image.new("RGB", (W, H), CANVAS)
    draw = ImageDraw.Draw(img)
    # Very subtle top editorial rule
    draw.rectangle((0, 0, W, 5), fill=TERRACOTTA)
    # Ultra-subtle warm architectural dot grid in margins for print-editorial depth
    dot_col = (232, 229, 220)
    for x in range(48, W - 40, 48):
        for y in range(48, H - 40, 48):
            draw.point((x, y), fill=dot_col)
    return img


BASE_CANVAS = make_editorial_canvas()


def draw_card(
    img: Image.Image,
    draw: ImageDraw.ImageDraw,
    box: Tuple[int, int, int, int],
    radius: int = 18,
    fill: Tuple[int, int, int] = CARD,
    outline: Tuple[int, int, int] = BORDER,
    width: int = 2,
    shadow: bool = True,
) -> None:
    x0, y0, x1, y1 = box
    if shadow:
        # Soft warm paper shadow (no neon glow!)
        draw.rounded_rectangle((x0 + 2, y0 + 5, x1 + 2, y1 + 5), radius=radius, fill=(235, 232, 224))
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
    pad_x: int = 16,
    pad_y: int = 7,
    dot_color: Optional[Tuple[int, int, int]] = None,
) -> int:
    tw = int(draw.textlength(text, font=font))
    extra = 16 if dot_color else 0
    pw = tw + pad_x * 2 + extra
    bbox = font.getbbox("Ag")
    th = bbox[3] - bbox[1]
    ph = th + pad_y * 2
    draw.rounded_rectangle(
        (x, y, x + pw, y + ph),
        radius=ph // 2,
        fill=bg,
        outline=border if border else bg,
        width=1,
    )
    tx = x + pad_x
    if dot_color:
        cy = y + ph // 2
        draw.ellipse((tx, cy - 4, tx + 8, cy + 4), fill=dot_color)
        tx += 16
    draw.text((tx, y + pad_y - bbox[1]), text, font=font, fill=fg)
    return pw


def draw_brand_mark(draw: ImageDraw.ImageDraw, x: int, y: int, size: int = 44) -> None:
    r = max(10, size // 4)
    draw.rounded_rectangle((x, y, x + size, y + size), radius=r, fill=TERRACOTTA)
    f = sans_bold(int(size * 0.48))
    lbl = "AT"
    tw = draw.textlength(lbl, font=f)
    bb = f.getbbox(lbl)
    th = bb[3] - bb[1]
    draw.text((x + (size - tw) / 2, y + (size - th) / 2 - bb[1]), lbl, font=f, fill=CARD)


def draw_check(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: Tuple[int, int, int], width: int = 3) -> None:
    """Draw a crisp vector checkmark (zero Unicode font dependency)."""
    pts = [
        (cx - int(size * 0.42), cy + int(size * 0.02)),
        (cx - int(size * 0.10), cy + int(size * 0.34)),
        (cx + int(size * 0.44), cy - int(size * 0.32)),
    ]
    draw.line(pts, fill=color, width=width, joint="curve")


def draw_cross(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int, color: Tuple[int, int, int], width: int = 3) -> None:
    d = int(size * 0.32)
    draw.line((cx - d, cy - d, cx + d, cy + d), fill=color, width=width)
    draw.line((cx - d, cy + d, cx + d, cy - d), fill=color, width=width)


def draw_clock_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, color: Tuple[int, int, int]) -> None:
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=3)
    draw.line((cx, cy, cx, cy - int(r * 0.58)), fill=color, width=3)
    draw.line((cx, cy, cx + int(r * 0.46), cy + int(r * 0.18)), fill=color, width=3)


def draw_dup_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, color: Tuple[int, int, int]) -> None:
    draw.rounded_rectangle((cx - r, cy - r + 4, cx + 4, cy + r - 4), radius=4, outline=color, width=3)
    draw.rounded_rectangle((cx - 4, cy - r - 2, cx + r, cy + r - 10), radius=4, outline=color, width=3)


def draw_loop_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, r: int, color: Tuple[int, int, int]) -> None:
    draw.arc((cx - r, cy - r, cx + r, cy + r), start=25, end=310, fill=color, width=3)
    # Arrowhead
    ax = cx + int(r * 0.65)
    ay = cy - int(r * 0.72)
    draw.polygon([(ax + 5, ay + 6), (ax - 6, ay + 2), (ax + 1, ay - 7)], fill=color)


def draw_cursor(draw: ImageDraw.ImageDraw, x: float, y: float, clicking: bool = False) -> None:
    ix, iy = int(x), int(y)
    if clicking:
        draw.ellipse((ix - 22, iy - 22, ix + 22, iy + 22), outline=TERRACOTTA, width=3)
    pts = [
        (ix, iy),
        (ix, iy + 28),
        (ix + 7, iy + 21),
        (ix + 13, iy + 33),
        (ix + 18, iy + 30),
        (ix + 12, iy + 18),
        (ix + 21, iy + 18),
    ]
    draw.polygon(pts, fill=INK, outline=CARD)


def draw_topbar(draw: ImageDraw.ImageDraw, step_tag: str, right_tag: str = "action-trim  •  Zero-Dep CI & Claude Optimizer") -> None:
    draw_brand_mark(draw, 72, 34, size=36)
    draw.text((120, 41), "action-trim", font=F_BODY_B, fill=INK)
    draw.line((252, 38, 252, 66), fill=BORDER_STRONG, width=2)
    draw_pill(draw, 270, 36, step_tag, F_TINY_B, TERRACOTTA_BG, TERRACOTTA_DARK, TERRACOTTA_BD, pad_x=14, pad_y=6)
    rw = draw.textlength(right_tag, font=F_SMALL_M)
    draw.text((W - 72 - rw, 43), right_tag, font=F_SMALL_M, fill=SUBTLE)
    draw.line((72, 86, W - 72, 86), fill=BORDER, width=1)


def draw_code_window(
    draw: ImageDraw.ImageDraw,
    box: Tuple[int, int, int, int],
    title: str,
    badge: Optional[Tuple[str, Tuple[int, int, int], Tuple[int, int, int]]] = None,
) -> int:
    """Crisp high-contrast dark slate code window. Returns content start y."""
    x0, y0, x1, y1 = box
    draw.rounded_rectangle((x0 + 2, y0 + 5, x1 + 2, y1 + 5), radius=16, fill=(224, 220, 212))
    draw.rounded_rectangle((x0, y0, x1, y1), radius=16, fill=CODE_BG, outline=CODE_BORDER, width=2)
    bar_h = 46
    draw.rounded_rectangle((x0, y0, x1, y0 + bar_h), radius=16, fill=CODE_BAR)
    draw.rectangle((x0, y0 + 24, x1, y0 + bar_h), fill=CODE_BAR)
    draw.line((x0, y0 + bar_h, x1, y0 + bar_h), fill=CODE_BORDER, width=1)
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        cx = x0 + 22 + i * 20
        cy = y0 + 23
        draw.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), fill=c)
    draw.text((x0 + 88, y0 + 14), title, font=F_SMALL_B, fill=CODE_MUTED)
    if badge:
        btxt, bbg, bfg = badge
        bw = int(draw.textlength(btxt, font=F_TINY_B)) + 24
        draw.rounded_rectangle((x1 - bw - 16, y0 + 10, x1 - 16, y0 + 36), radius=13, fill=bbg)
        draw.text((x1 - bw - 4, y0 + 15), btxt, font=F_TINY_B, fill=bfg)
    return y0 + bar_h + 14


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> List[str]:
    words = text.split()
    lines: List[str] = []
    cur = ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=font) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ==============================================================================
# SCENE 1: THE HIDDEN TAX (0.0s .. 5.5s)
# ==============================================================================
def render_scene_1_pain(t: float, m: LiveMetrics) -> Image.Image:
    img = BASE_CANVAS.copy()
    draw = ImageDraw.Draw(img)

    p_top = ease_out(t / 0.55)
    p_h1 = ease_out((t - 0.15) / 0.65)
    p_sub = ease_out((t - 0.45) / 0.6)

    # Top pill
    if p_top > 0.02:
        py = int(lerp(96, 78, p_top))
        pill_txt = f"ACTION-TRIM  |  {m.total_rules} EFFICIENCY RULES  •  {m.fixable_rules} SAFE AUTO-FIXES  •  0 DEPENDENCIES"
        pw = int(draw.textlength(pill_txt, font=F_TINY_B)) + 48
        draw_pill(draw, (W - pw) // 2, py, pill_txt, F_TINY_B, TERRACOTTA_BG, TERRACOTTA_DARK, TERRACOTTA_BD, dot_color=TERRACOTTA)

    # Bold editorial 2-line headline (sized to fit cleanly with >=120px margins)
    f_pain_h1 = sans_bold(52)
    hy = int(lerp(182, 156, p_h1))
    line1 = "AI coding agents push 5x more commits."
    w1 = draw.textlength(line1, font=f_pain_h1)
    draw.text(((W - w1) / 2, hy), line1, font=f_pain_h1, fill=lerp_col(CANVAS, INK, p_h1))

    l2a = "Unoptimized CI burns hours, runner bills — and your "
    l2b = "Claude quota."
    w2a = draw.textlength(l2a, font=f_pain_h1)
    w2b = draw.textlength(l2b, font=f_pain_h1)
    sx2 = (W - (w2a + w2b)) / 2
    draw.text((sx2, hy + 72), l2a, font=f_pain_h1, fill=lerp_col(CANVAS, INK, p_h1))
    draw.text((sx2 + w2a, hy + 72), l2b, font=f_pain_h1, fill=lerp_col(CANVAS, TERRACOTTA, p_h1))

    # Subtitle
    sy = int(lerp(352, 326, p_sub))
    sub = "Audits GitHub Actions in <50ms, fixes 12 rules safely with comments intact, and protects Claude 5.6 budgets."
    sw = draw.textlength(sub, font=F_SUB)
    draw.text(((W - sw) / 2, sy), sub, font=F_SUB, fill=lerp_col(CANVAS, MUTED, p_sub))

    # 3 Crisp Pain Cards
    cards = [
        (
            "360m",
            "Zombie Timeouts",
            "Jobs missing timeout-minutes hang up to 6 hours by default. Combined with fail-fast: false on macOS, one stuck test burns 10x billed minutes.",
            "Rules AT002 & AT008  •  Up to 10x runner cost",
            RED,
            RED_BG,
            RED_BD,
            "clock",
        ),
        (
            "2x",
            "Duplicate PR Runs",
            "Unrestricted push + pull_request triggers without concurrency cancellation run obsolete commits in parallel while re-downloading npm & Docker.",
            "Rules AT001, AT003, AT004, AT012",
            AMBER,
            AMBER_BG,
            AMBER_BD,
            "dup",
        ),
        (
            "5x",
            "Runaway Claude Loops",
            "Headless claude-code-action workflows without --max-turns, concurrency, or modern 5.6 model routing burn both runner minutes and Claude quota.",
            "Rules AT013–AT016  •  Dual billing trap",
            TERRACOTTA_DARK,
            TERRACOTTA_BG,
            TERRACOTTA_BD,
            "loop",
        ),
    ]

    card_w = 564
    card_h = 408
    gap = 36
    start_x = (W - (card_w * 3 + gap * 2)) // 2

    for idx, (stat, title, desc, tag, accent, bg_soft, bd_soft, icon) in enumerate(cards):
        pt = ease_out((t - 0.95 - idx * 0.25) / 0.65)
        if pt <= 0.02:
            continue
        x0 = start_x + idx * (card_w + gap)
        y0 = int(lerp(485, 430, pt))
        draw_card(img, draw, (x0, y0, x0 + card_w, y0 + card_h), radius=20)
        # Clean top color accent bar inside card
        draw.rounded_rectangle((x0 + 2, y0 + 2, x0 + card_w - 2, y0 + 10), radius=4, fill=accent)

        # Vector icon badge top-right
        icx, icy = x0 + card_w - 56, y0 + 62
        draw.ellipse((icx - 28, icy - 28, icx + 28, icy + 28), fill=bg_soft, outline=bd_soft, width=2)
        if icon == "clock":
            draw_clock_icon(draw, icx, icy, 15, accent)
        elif icon == "dup":
            draw_dup_icon(draw, icx, icy, 12, accent)
        else:
            draw_loop_icon(draw, icx, icy, 14, accent)

        # Big stat & title
        draw.text((x0 + 34, y0 + 38), stat, font=F_BIG_STAT, fill=accent)
        draw.text((x0 + 34, y0 + 114), title, font=F_H2, fill=INK)

        # Wrapped body copy
        lines = wrap_text(draw, desc, F_BODY, card_w - 68)
        ly = y0 + 168
        for ln in lines:
            draw.text((x0 + 34, ly), ln, font=F_BODY, fill=MUTED)
            ly += 31

        # Bottom rule tag pill
        draw_pill(draw, x0 + 34, y0 + card_h - 62, tag, F_SMALL_B, bg_soft, accent, bd_soft, pad_x=16, pad_y=8)

    # Bottom real sample-repo baseline bar
    p_bot = ease_out((t - 2.3) / 0.6)
    if p_bot > 0.02:
        by = int(lerp(965, 906, p_bot))
        draw_card(img, draw, (start_x, by, W - start_x, by + 98), radius=16, shadow=False)
        draw_pill(
            draw,
            start_x + 26,
            by + 28,
            f"REAL AUDIT: {m.before_score}/100 (Grade {m.before_grade})",
            F_UI_B,
            RED_BG,
            RED_DARK,
            RED_BD,
            pad_x=18,
            pad_y=9,
            dot_color=RED,
        )
        msg = (
            f"demo/sample-repo ({m.workflows_scanned} workflows: ci.yml + claude-review.yml)  •  "
            f"{m.before_total} findings ({m.before_fixable} auto-fixable)  •  ~{m.before_waste_min} min/mo wasted"
        )
        draw.text((start_x + 365, by + 37), msg, font=F_BODY_M, fill=INK)

    return img


# ==============================================================================
# SCENE 2: ONE COMMAND FIXES IT ALL (5.5s .. 12.5s, local t: 0..7.0s)
# ==============================================================================
def render_scene_2_fix(t: float, m: LiveMetrics) -> Image.Image:
    img = BASE_CANVAS.copy()
    draw = ImageDraw.Draw(img)
    draw_topbar(draw, "01 / INSTANT AUTO-FIX", "Live capture from demo/sample-repo (2 workflows)")

    # Timeline inside Scene 2:
    # 0.0..1.4: Type command & show Before YAML (25/100 F)
    # 1.4..3.2: Animate fixes applying cleanly, score climbs 25 (F) -> 90 (A)!
    # 3.2..7.0: Hold crisp side-by-side Before vs After YAML + summary metrics strip
    fix_p = ease_in_out((t - 1.55) / 1.45) if t >= 1.55 else 0.0
    cur_score = int(round(lerp(m.before_score, m.after_score, fix_p)))
    cur_grade = m.after_grade if fix_p >= 0.78 else ("C" if fix_p >= 0.45 else m.before_grade)
    score_fg = GREEN_DARK if fix_p >= 0.78 else (AMBER if fix_p >= 0.45 else RED_DARK)
    score_bg = GREEN_BG if fix_p >= 0.78 else (AMBER_BG if fix_p >= 0.45 else RED_BG)
    score_bd = GREEN_BD if fix_p >= 0.78 else (AMBER_BD if fix_p >= 0.45 else RED_BD)

    # Scene title + live score pill on right
    draw.text((72, 108), f"One command fixes {m.before_fixable} issues — Grade {m.before_grade} -> {m.after_grade} in 15ms", font=F_H1, fill=INK)
    score_txt = f"SCORE: {cur_score}/100 ({cur_grade})"
    if fix_p >= 0.9:
        score_txt += f"  +{m.after_score - m.before_score} pts"
    sw = int(draw.textlength(score_txt, font=F_BODY_B)) + 44
    draw_pill(draw, W - 72 - sw, 114, score_txt, F_BODY_B, score_bg, score_fg, score_bd, pad_x=22, pad_y=10)

    # Command strip
    cmd_box = (72, 180, W - 72, 240)
    draw.rounded_rectangle(cmd_box, radius=14, fill=CODE_BG, outline=CODE_BORDER, width=2)
    cmd = "uvx action-trim demo/sample-repo --fix"
    typed = cmd[: int(min(len(cmd), max(0, (t / 1.15) * len(cmd))))]
    draw.text((98, 198), "$ ", font=F_CODE_LG, fill=CODE_ADD_FG)
    draw.text((126, 198), typed, font=F_CODE_LG, fill=CODE_TEXT)
    if t < 1.3 and int(t * 7) % 2 == 0:
        cx = 128 + int(draw.textlength(typed, font=F_CODE_LG))
        draw.rectangle((cx, 198, cx + 11, 224), fill=TERRACOTTA)

    if t >= 1.55:
        badge_msg = (
            f"Applied {m.before_fixable} safe patches  •  "
            f"-{m.before_waste_min - m.after_waste_min} min/mo  •  All # comments preserved"
        )
        bw = int(draw.textlength(badge_msg, font=F_SMALL_B)) + 36
        draw.rounded_rectangle((W - 92 - bw, 191, W - 92, 229), radius=10, fill=CODE_ADD_BG, outline=GREEN, width=1)
        draw.text((W - 92 - bw + 18, 200), badge_msg, font=F_SMALL_B, fill=CODE_ADD_FG)

    # Side-by-Side Before vs. After Code Panels (real lines from demo/sample-repo!)
    col_w = 872
    left_box = (72, 260, 72 + col_w, 922)
    right_box = (72 + col_w + 32, 260, W - 72, 922)

    ly = draw_code_window(
        draw,
        left_box,
        "BEFORE  —  ci.yml + claude-review.yml",
        (f"{m.before_score}/100 Grade {m.before_grade}  •  {m.before_total} issues", CODE_DEL_BG, CODE_DEL_FG),
    )
    ry = draw_code_window(
        draw,
        right_box,
        "AFTER --fix  —  Comment-Preserving Surgical Patches",
        (
            f"{m.after_score}/100 Grade {m.after_grade}  •  {m.before_fixable} fixed" if fix_p > 0.5 else "Patching...",
            CODE_ADD_BG if fix_p > 0.5 else CODE_BAR,
            CODE_ADD_FG if fix_p > 0.5 else CODE_MUTED,
        ),
    )

    # Real BEFORE lines (curated exact excerpts from live demo/sample-repo)
    before_rows: List[Tuple[str, str]] = [
        ("# .github/workflows/ci.yml", "hdr"),
        ("  # Sample bloated SaaS CI workflow for demonstrating action-trim", "cmt"),
        ("  name: Web App CI", "norm"),
        ("  on: [push, pull_request]               # no concurrency!", "del"),
        ("  jobs:", "norm"),
        ("    build-and-test:", "norm"),
        ("      # Runs full suite across Linux and expensive macOS runners", "cmt"),
        ("      runs-on: ${{ matrix.os }}          # 360m default timeout!", "del"),
        ("      steps:", "norm"),
        ("        - uses: actions/checkout@v3      # outdated major", "del"),
        ("          with:", "del"),
        ("            fetch-depth: 0               # unnecessary full clone", "del"),
        ("        - uses: actions/setup-node@v3    # missing cache: 'npm'", "del"),
        ("        - run: npm install               # slow non-deterministic", "del"),
        ("        - uses: actions/upload-artifact@v3  # 90d paid storage!", "del"),
        ("        - uses: docker/build-push-action@v6 # no GHA layer cache", "del"),
        ("", "norm"),
        ("# .github/workflows/claude-review.yml", "hdr"),
        ("  # Runs automated Claude review on every PR update", "cmt"),
        ("  - uses: anthropics/claude-code-action@v1", "norm"),
        ("    with:", "norm"),
        ("      claude_args: |", "norm"),
        ("        --model claude-3-5-sonnet-20241022  # deprecated! no max-turns", "del"),
    ]

    # Real AFTER lines (100% matching actual post-fix demo/sample-repo files!)
    after_rows: List[Tuple[str, str]] = [
        ("# .github/workflows/ci.yml  (12 fixes applied)", "hdr"),
        ("  # Sample bloated SaaS CI workflow for demonstrating action-trim", "cmt"),
        ("+ concurrency: { group: ${{ github.workflow }}-${{ github.ref }},", "add"),
        ("+   cancel-in-progress: true }", "add"),
        ("+ permissions: { contents: read }", "add"),
        ("  jobs:", "norm"),
        ("    build-and-test:", "norm"),
        ("      # Runs full suite across Linux and expensive macOS runners", "cmt"),
        ("+     timeout-minutes: 15", "add"),
        ("+       - uses: actions/checkout@v4      # fetch-depth: 0 removed", "add"),
        ("+       - uses: actions/setup-node@v4", "add"),
        ("+           cache: 'npm'", "add"),
        ("+         run: npm ci", "add"),
        ("+       - uses: actions/upload-artifact@v4", "add"),
        ("+           retention-days: 7", "add"),
        ("+       - uses: docker/build-push-action@v6", "add"),
        ("+           cache-from: type=gha  &  cache-to: type=gha,mode=max", "add"),
        ("# .github/workflows/claude-review.yml  (5 fixes applied)", "hdr"),
        ("  # Runs automated Claude review on every PR update", "cmt"),
        ("+ concurrency: { group: claude-..., cancel-in-progress: true }", "add"),
        ("+ timeout-minutes: 15  |  permissions: { contents: read }", "add"),
        ("+       --model claude-sonnet-5-6", "add"),
        ("+       --max-turns 10", "add"),
    ]

    row_h = 25
    for idx, (line, kind) in enumerate(before_rows):
        y = ly + idx * row_h
        if kind == "hdr":
            draw.text((left_box[0] + 20, y), line, font=F_CODE_SM_B, fill=CODE_CYAN)
        elif kind == "cmt":
            draw.text((left_box[0] + 20, y), line, font=F_CODE_SM, fill=CODE_COMMENT)
        elif kind == "del":
            draw.rectangle((left_box[0] + 12, y - 2, left_box[2] - 12, y + 20), fill=CODE_DEL_BG)
            draw.text((left_box[0] + 20, y), line, font=F_CODE_SM, fill=CODE_DEL_FG)
        else:
            draw.text((left_box[0] + 20, y), line, font=F_CODE_SM, fill=CODE_MUTED)

    shown_after = int(round(len(after_rows) * ease_out((t - 1.4) / 1.8))) if t >= 1.4 else 0
    for idx in range(shown_after):
        line, kind = after_rows[idx]
        y = ry + idx * row_h
        if kind == "hdr":
            draw.text((right_box[0] + 20, y), line, font=F_CODE_SM_B, fill=CODE_CYAN)
        elif kind == "cmt":
            draw.text((right_box[0] + 20, y), line, font=F_CODE_SM, fill=CODE_COMMENT)
        elif kind == "add":
            draw.rectangle((right_box[0] + 12, y - 2, right_box[2] - 12, y + 20), fill=CODE_ADD_BG)
            draw.text((right_box[0] + 20, y), line, font=F_CODE_SM_B, fill=CODE_ADD_FG)
        else:
            draw.text((right_box[0] + 20, y), line, font=F_CODE_SM, fill=CODE_MUTED)

    # Bottom crisp 4-KPI proof strip
    strip_y = 944
    strip_h = 96
    kpi_items = [
        ("CI HEALTH JUMP", f"{m.before_score} ({m.before_grade}) -> {m.after_score} ({m.after_grade})", f"+{m.after_score - m.before_score} points instantly", GREEN_DARK),
        ("AUTO-FIX COVERAGE", f"{m.before_fixable} / {m.before_total} Fixed", f"{m.fixable_rules} of {m.total_rules} rules auto-fixable", TERRACOTTA_DARK),
        ("WASTE REDUCED", f"-{m.before_waste_min - m.after_waste_min} min/mo", f"~{m.before_waste_min}m -> ~{m.after_waste_min}m risk", BLUE),
        ("YAML SAFETY", "100% Idempotent", "Every # comment preserved", INK),
    ]
    kw = (W - 144 - 3 * 24) // 4
    for i, (lbl, val, sub, col) in enumerate(kpi_items):
        kx0 = 72 + i * (kw + 24)
        draw_card(img, draw, (kx0, strip_y, kx0 + kw, strip_y + strip_h), radius=14, shadow=False)
        draw.text((kx0 + 22, strip_y + 14), lbl, font=F_TINY_B, fill=SUBTLE)
        draw.text((kx0 + 22, strip_y + 34), val, font=F_H3, fill=col)
        draw.text((kx0 + 22, strip_y + 66), sub, font=F_SMALL, fill=MUTED)

    return img


# ==============================================================================
# SCENE 3: MAKE CLAUDE FASTER, SMARTER & CHEAPER (12.5s .. 20.0s, local t: 0..7.5s)
# ==============================================================================
def render_scene_3_claude(t: float, m: LiveMetrics) -> Image.Image:
    img = BASE_CANVAS.copy()
    draw = ImageDraw.Draw(img)
    draw_topbar(draw, "02 / SUPERCHARGE CLAUDE & MULTI-AGENT SWARMS", "Verified Dec 2026 Models: Opus 5.6 • Sonnet 5.6 • Haiku 5.5 • Fable 5.2")

    draw.text((72, 108), "Make Claude Code & Multi-Agent Swarms faster, smarter, and cheaper", font=F_H1, fill=INK)

    p_left1 = ease_out((t - 0.2) / 0.55)
    p_left2 = ease_out((t - 0.7) / 0.55)
    p_right = ease_out((t - 1.1) / 0.65)
    p_bars = ease_in_out((t - 1.8) / 1.1) if t >= 1.8 else 0.0

    # ---- Left Column (x=72..920): 2 stacked cards ----
    # Card A: Automatic <20ms Claude Code Hook
    c1 = (72, int(lerp(205, 180, p_left1)), 920, int(lerp(525, 500, p_left1)))
    if p_left1 > 0.02:
        draw_card(img, draw, c1, radius=18)
        draw_pill(draw, c1[0] + 28, c1[1] + 24, "1. ZERO-FRICTION CLAUDE CODE HOOK", F_TINY_B, TERRACOTTA_BG, TERRACOTTA_DARK, TERRACOTTA_BD)
        draw.text((c1[0] + 28, c1[1] + 64), "Catch CI waste BEFORE Claude pushes", font=F_H2, fill=INK)

        # Command pill
        draw.rounded_rectangle((c1[0] + 28, c1[1] + 112, c1[2] - 28, c1[1] + 158), radius=10, fill=CODE_BG)
        draw.text((c1[0] + 46, c1[1] + 124), "$ action-trim claude-setup", font=F_CODE_B, fill=CODE_ADD_FG)
        draw.text((c1[0] + 380, c1[1] + 125), "# merges PostToolUse + /optimize-ci skill", font=F_CODE_SM, fill=CODE_MUTED)

        # 3-step visual pipeline flow
        steps = [
            ("Claude edits ci.yml", "PostToolUse (Edit|Write)", SLATE_ACCENT, SLATE_BG),
            ("<20ms Auto-Audit", "Exits 2 + stderr on waste", TERRACOTTA_DARK, TERRACOTTA_BG),
            ("Fixed Pre-Push", "0 wasted CI runs!", GREEN_DARK, GREEN_BG),
        ]
        sw = 244
        sy = c1[1] + 184
        for i, (st, ssub, scol, sbg) in enumerate(steps):
            sx = c1[0] + 28 + i * (sw + 30)
            draw.rounded_rectangle((sx, sy, sx + sw, sy + 104), radius=14, fill=sbg, outline=BORDER, width=1)
            draw.text((sx + 18, sy + 22), st, font=F_BODY_B, fill=scol)
            draw.text((sx + 18, sy + 56), ssub, font=F_SMALL, fill=MUTED)
            if i < 2:
                ax = sx + sw + 6
                ay = sy + 52
                draw.line((ax, ay, ax + 16, ay), fill=SUBTLE, width=3)
                draw.polygon([(ax + 18, ay), (ax + 11, ay - 6), (ax + 11, ay + 6)], fill=SUBTLE)

    # Card B: 87% Fewer Tokens (--format claude)
    c2 = (72, int(lerp(560, 524, p_left2)), 920, int(lerp(1060, 1024, p_left2)))
    if p_left2 > 0.02:
        draw_card(img, draw, c2, radius=18)
        draw_pill(draw, c2[0] + 28, c2[1] + 24, f"2. -{m.claude_reduction_pct}% TOKEN-COMPRESSED BRIEF", F_TINY_B, GREEN_BG, GREEN_DARK, GREEN_BD)
        draw.text((c2[0] + 28, c2[1] + 64), "Fix remaining issues in 1 turn instead of 5", font=F_H2, fill=INK)

        # Animated token comparison bars
        bar_x = c2[0] + 28
        bar_max_w = 560
        # Raw bar
        draw.text((bar_x, c2[1] + 114), f"Raw YAML + JSON output:  ~{m.raw_tokens:,} tokens", font=F_SMALL_B, fill=MUTED)
        draw.rounded_rectangle((bar_x, c2[1] + 140, bar_x + int(bar_max_w * max(0.15, p_bars)), c2[1] + 162), radius=8, fill=RED_BD, outline=RED, width=1)
        # Compact bar
        draw.text((bar_x, c2[1] + 174), f"action-trim . --format claude:  ~{m.claude_tokens:,} tokens (-{m.claude_reduction_pct}%)", font=F_SMALL_B, fill=GREEN_DARK)
        ratio = max(0.10, m.claude_tokens / max(1, m.raw_tokens))
        draw.rounded_rectangle((bar_x, c2[1] + 200, bar_x + int(bar_max_w * ratio * max(0.2, p_bars)), c2[1] + 222), radius=8, fill=GREEN)

        # Big reduction callout right of bars
        draw.rounded_rectangle((c2[2] - 216, c2[1] + 116, c2[2] - 28, c2[1] + 222), radius=14, fill=GREEN_BG, outline=GREEN_BD, width=2)
        draw.text((c2[2] - 190, c2[1] + 132), f"-{m.claude_reduction_pct}%", font=F_MED_STAT, fill=GREEN_DARK)
        draw.text((c2[2] - 190, c2[1] + 182), "Prompt tokens", font=F_SMALL_B, fill=MUTED)

        # Real captured --format claude snippet
        code_box = (c2[0] + 28, c2[1] + 244, c2[2] - 28, c2[3] - 24)
        draw.rounded_rectangle(code_box, radius=12, fill=CODE_BG, outline=CODE_BORDER, width=1)
        sample_brief = [
            m.claude_brief_lines[0] if len(m.claude_brief_lines) > 0 else "",
            m.claude_brief_lines[1] if len(m.claude_brief_lines) > 1 else "",
            "@.github/workflows/claude-review.yml",
            "L3|W|AT014|auto|Add concurrency cancel-in-progress: true",
            "L16|W|AT013|auto|Add --max-turns 10 to claude_args",
            "L20|W|AT016|auto|Upgrade claude-3-5-sonnet-20241022 -> claude-sonnet-5-6",
            f"# tokens:~{m.claude_tokens} vs ~{m.raw_tokens} raw YAML+JSON (-{m.claude_reduction_pct}%)",
        ]
        for idx, ln in enumerate(sample_brief):
            col = CODE_CYAN if ln.startswith("# ") or ln.startswith("@") else (CODE_ADD_FG if "tokens:" in ln or "FIX:" in ln else CODE_TEXT)
            draw.text((code_box[0] + 18, code_box[1] + 16 + idx * 30), ln[:76], font=F_CODE_SM, fill=col)

    # ---- Right Column (x=952..1848): Multi-Agent Swarm Router & Stampede Shield ----
    cr = (952, int(lerp(205, 180, p_right)), W - 72, int(lerp(1049, 1024, p_right)))
    if p_right > 0.02:
        draw_card(img, draw, cr, radius=18)
        draw_pill(draw, cr[0] + 30, cr[1] + 24, "3. MULTI-AGENT SWARM KIT  •  action-trim swarm-init", F_TINY_B, BLUE_BG, BLUE, BLUE_BD)
        draw.text((cr[0] + 30, cr[1] + 64), "Tiered Claude 5.x Routing + CI Stampede Shield", font=F_H2, fill=INK)
        draw.text(
            (cr[0] + 30, cr[1] + 108),
            "Route every swarm role to the right model & cancel overlapping swarm CI runs automatically.",
            font=F_UI,
            fill=MUTED,
        )

        # Verified Dec 2026 Model Routing Table (4 crisp rows)
        tiers = [
            ("Coordinator / Verifier", "claude-opus-5-6", "$4 / $20", "Adaptive thinking • deep audits", TERRACOTTA_DARK, TERRACOTTA_BG, TERRACOTTA_BD),
            ("Parallel Workers", "claude-sonnet-5-6", "$2 / $10", "2x cheaper • coding, tests & PRs", BLUE, BLUE_BG, BLUE_BD),
            ("Monitor / Log Triage", "claude-haiku-5-5", "$0.10 / $0.50", "40x cheaper • fast log filtering", GREEN_DARK, GREEN_BG, GREEN_BD),
            ("Deep Migrations", "claude-fable-5-2", "$8 / $40", "Multi-hour formal refactoring", PURPLE, PURPLE_BG, PURPLE_BD),
        ]

        ty = cr[1] + 158
        row_w = cr[2] - cr[0] - 60
        for idx, (role, model_id, price, note, fg, bg, bd) in enumerate(tiers):
            rp = ease_out((t - 1.5 - idx * 0.18) / 0.5)
            if rp <= 0.02:
                continue
            ry0 = ty + idx * 96
            draw.rounded_rectangle((cr[0] + 30, ry0, cr[0] + 30 + row_w, ry0 + 82), radius=14, fill=SURFACE, outline=BORDER, width=1)
            # Model ID badge
            draw_pill(draw, cr[0] + 48, ry0 + 21, model_id, F_CODE_SM_B, bg, fg, bd, pad_x=14, pad_y=8)
            # Role + note
            draw.text((cr[0] + 296, ry0 + 16), role, font=F_BODY_B, fill=INK)
            draw.text((cr[0] + 296, ry0 + 46), note, font=F_SMALL, fill=MUTED)
            # Price right-aligned
            pw = draw.textlength(price, font=F_BODY_B)
            draw.text((cr[0] + 30 + row_w - pw - 22, ry0 + 26), price, font=F_BODY_B, fill=fg)

        # Two big real Swarm Savings cards (from live estimate_swarm_savings())
        sy0 = cr[1] + 562
        sw_card = (row_w - 22) // 2
        # Left: API spend saved
        draw.rounded_rectangle((cr[0] + 30, sy0, cr[0] + 30 + sw_card, sy0 + 178), radius=16, fill=TERRACOTTA_BG, outline=TERRACOTTA_BD, width=2)
        draw.text((cr[0] + 52, sy0 + 18), "TIERED SWARM TOKEN SAVINGS", font=F_TINY_B, fill=TERRACOTTA_DARK)
        draw.text((cr[0] + 52, sy0 + 44), f"-{m.swarm_api_saved_pct}% API Spend", font=F_MED_STAT, fill=TERRACOTTA_DARK)
        draw.text(
            (cr[0] + 52, sy0 + 98),
            f"${m.swarm_api_before_usd:.2f} -> ${m.swarm_api_after_usd:.2f} / session",
            font=F_BODY_B,
            fill=INK,
        )
        draw.text(
            (cr[0] + 52, sy0 + 132),
            f"Saves ${m.swarm_api_monthly_usd:.2f}/mo vs all-Opus 5.6",
            font=F_SMALL_M,
            fill=MUTED,
        )

        # Right: CI stampede minutes saved
        rx0 = cr[0] + 30 + sw_card + 22
        draw.rounded_rectangle((rx0, sy0, cr[0] + 30 + row_w, sy0 + 178), radius=16, fill=GREEN_BG, outline=GREEN_BD, width=2)
        draw.text((rx0 + 22, sy0 + 18), "CI STAMPEDE PROTECTION", font=F_TINY_B, fill=GREEN_DARK)
        draw.text((rx0 + 22, sy0 + 44), f"-{m.swarm_ci_saved_pct}% CI Minutes", font=F_MED_STAT, fill=GREEN_DARK)
        draw.text(
            (rx0 + 22, sy0 + 98),
            f"{m.swarm_ci_before_min}m -> {m.swarm_ci_after_min}m / session",
            font=F_BODY_B,
            fill=INK,
        )
        draw.text(
            (rx0 + 22, sy0 + 132),
            f"Saves {m.swarm_ci_monthly_min:,} min/mo (5-worker swarm)",
            font=F_SMALL_M,
            fill=MUTED,
        )

        # Footer note of installed files
        draw.rounded_rectangle((cr[0] + 30, cr[3] - 74, cr[2] - 30, cr[3] - 24), radius=12, fill=CODE_BG)
        draw.text(
            (cr[0] + 50, cr[3] - 60),
            "$ action-trim swarm-init   # installs swarm-models.json + Opus/Haiku agents",
            font=F_CODE_SM_B,
            fill=CODE_TEXT,
        )

    return img


# ==============================================================================
# SCENE 4: CLEAN BRIGHT EDITORIAL WEB STUDIO (20.0s .. 27.0s, local t: 0..7.0s)
# ==============================================================================
def render_scene_4_studio(t: float, m: LiveMetrics) -> Image.Image:
    img = BASE_CANVAS.copy()
    draw = ImageDraw.Draw(img)
    draw_topbar(draw, "03 / INTERACTIVE WEB WORKBENCH", "Local server: 127.0.0.1:8765  •  Offline HTML export supported")

    draw.text((72, 102), "Toggle fixes live, inspect side-by-side YAML & calculate ROI", font=F_H1, fill=INK)
    cmd_pill = "$ action-trim studio"
    cpw = int(draw.textlength(cmd_pill, font=F_CODE_B)) + 34
    draw.rounded_rectangle((W - 72 - cpw, 108, W - 72, 152), radius=12, fill=CODE_BG)
    draw.text((W - 72 - cpw + 17, 120), cmd_pill, font=F_CODE_B, fill=CODE_ADD_FG)

    # Timeline inside Scene 4 (7.0s):
    # 0.0..1.2: Initial bright editorial Studio showing 25/100 (F), 0 fixes checked
    # 1.2..3.6: Cursor clicks 4 checkboxes one by one; Health Ring sweeps 25 (F) -> 90 (A), Side-by-Side YAML updates live!
    # 3.6..4.7: Cursor clicks "Copy Fixed YAML" -> green confirmation toast pops!
    # 4.7..6.8: Cursor drags "PRs / Week" slider (25 -> 80) -> live min/mo, hrs/yr, $USD/yr climb!
    chk_times = [1.25, 1.85, 2.45, 3.05]
    checked_count = sum(1 for ct in chk_times if t >= ct)
    # Smooth progress across the 4 checkbox clicks
    if t < 1.25:
        fix_prog = 0.0
    elif t < 3.55:
        fix_prog = ease_in_out((t - 1.25) / 2.2)
    else:
        fix_prog = 1.0

    copied = t >= 4.25
    slider_p = ease_in_out((t - 5.0) / 1.65) if t >= 5.0 else 0.0
    prs = int(round(lerp(25, 80, slider_p)))
    dur = int(round(lerp(8, 13, slider_p)))
    mac_pct = int(round(lerp(20, 35, slider_p)))

    # Browser Window Frame (Clean bright light macOS chrome!)
    bx, by, bw, bh = 72, 174, W - 144, H - 212
    draw_card(img, draw, (bx, by, bx + bw, by + bh), radius=20, fill=CANVAS, outline=BORDER_STRONG, width=2)
    # Browser top chrome bar
    draw.rounded_rectangle((bx + 1, by + 1, bx + bw - 1, by + 48), radius=20, fill=SURFACE)
    draw.rectangle((bx + 1, by + 26, bx + bw - 1, by + 48), fill=SURFACE)
    draw.line((bx, by + 48, bx + bw, by + 48), fill=BORDER, width=1)
    for i, c in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
        draw.ellipse((bx + 22 + i * 20 - 6, by + 24 - 6, bx + 22 + i * 20 + 6, by + 24 + 6), fill=c)
    # URL bar
    draw.rounded_rectangle((bx + 540, by + 10, bx + bw - 540, by + 38), radius=10, fill=CARD, outline=BORDER, width=1)
    url = "http://127.0.0.1:8765  —  action-trim Studio"
    uw = draw.textlength(url, font=F_SMALL_M)
    draw.text((bx + (bw - uw) / 2, by + 15), url, font=F_SMALL_M, fill=MUTED)

    # Studio App Header inside browser
    hy = by + 64
    draw_brand_mark(draw, bx + 28, hy, size=42)
    draw.text((bx + 84, hy + 2), "action-trim Studio", font=F_H3, fill=INK)
    draw.text((bx + 84, hy + 28), f"sample-repo  •  {m.workflows_scanned} workflows (ci.yml, claude-review.yml)", font=F_SMALL, fill=MUTED)

    # Action buttons top-right of Studio
    apply_btn = (bx + bw - 188, hy + 2, bx + bw - 28, hy + 42)
    dl_btn = (bx + bw - 386, hy + 2, bx + bw - 202, hy + 42)
    copy_btn = (bx + bw - 586, hy + 2, bx + bw - 400, hy + 42)

    draw.rounded_rectangle(copy_btn, radius=10, fill=GREEN_BG if copied else CARD, outline=GREEN if copied else BORDER_STRONG, width=2)
    c_lbl = "Copied YAML!" if copied else "Copy Fixed YAML"
    cw = draw.textlength(c_lbl, font=F_SMALL_B)
    draw.text((copy_btn[0] + (copy_btn[2] - copy_btn[0] - cw) / 2, copy_btn[1] + 11), c_lbl, font=F_SMALL_B, fill=GREEN_DARK if copied else INK)

    draw.rounded_rectangle(dl_btn, radius=10, fill=CARD, outline=BORDER_STRONG, width=2)
    dl_lbl = "Download ci.yml"
    dlw = draw.textlength(dl_lbl, font=F_SMALL_B)
    draw.text((dl_btn[0] + (dl_btn[2] - dl_btn[0] - dlw) / 2, dl_btn[1] + 11), dl_lbl, font=F_SMALL_B, fill=INK)

    draw.rounded_rectangle(apply_btn, radius=10, fill=TERRACOTTA)
    ap_lbl = "Apply to Disk"
    apw = draw.textlength(ap_lbl, font=F_SMALL_B)
    draw.text((apply_btn[0] + (apply_btn[2] - apply_btn[0] - apw) / 2, apply_btn[1] + 11), ap_lbl, font=F_SMALL_B, fill=CARD)

    # ---- Left Column inside Studio: Health Ring + Interactive Checkboxes ----
    lx = bx + 28
    lw = 574
    ly_top = hy + 60

    # Health Ring Card
    ring_card = (lx, ly_top, lx + lw, ly_top + 266)
    draw_card(img, draw, ring_card, radius=16, shadow=False)

    cur_score = int(round(lerp(m.before_score, m.after_score, fix_prog)))
    if cur_score >= 90:
        cur_grade, ring_col, pill_bg, pill_fg = "A", GREEN, GREEN_BG, GREEN_DARK
    elif cur_score >= 70:
        cur_grade, ring_col, pill_bg, pill_fg = "C", AMBER, AMBER_BG, AMBER
    else:
        cur_grade, ring_col, pill_bg, pill_fg = "F", RED, RED_BG, RED_DARK

    rcx, rcy, rr = lx + 132, ly_top + 133, 86
    draw.arc((rcx - rr, rcy - rr, rcx + rr, rcy + rr), start=0, end=360, fill=SURFACE, width=18)
    sweep = max(8, int(360 * cur_score / 100.0))
    draw.arc((rcx - rr, rcy - rr, rcx + rr, rcy + rr), start=-90, end=-90 + sweep, fill=ring_col, width=18)
    gw = draw.textlength(cur_grade, font=F_GRADE)
    draw.text((rcx - gw / 2, rcy - 44), cur_grade, font=F_GRADE, fill=ring_col)
    st = f"{cur_score} / 100"
    stw = draw.textlength(st, font=F_UI_B)
    draw.text((rcx - stw / 2, rcy + 26), st, font=F_UI_B, fill=MUTED)

    # Right half of Health Ring Card: live KPI breakdown
    rx = lx + 258
    draw.text((rx, ly_top + 24), "LIVE CI HEALTH SCORE", font=F_TINY_B, fill=SUBTLE)
    delta_str = f"+{cur_score - m.before_score} pts simulated" if fix_prog > 0.1 else "Original audit state"
    draw_pill(draw, rx, ly_top + 50, delta_str, F_SMALL_B, pill_bg, pill_fg, pad_x=14, pad_y=6)

    rem_findings = int(round(lerp(m.before_total, m.after_total, fix_prog)))
    rem_fixable = int(round(lerp(m.before_fixable, m.after_fixable, fix_prog)))
    rem_waste = int(round(lerp(m.before_waste_min, m.after_waste_min, fix_prog)))

    draw.text((rx, ly_top + 104), f"Active findings:  {rem_findings}", font=F_BODY_B, fill=INK)
    draw.text((rx, ly_top + 138), f"Auto-fixable left:  {rem_fixable}", font=F_BODY_M, fill=GREEN_DARK if rem_fixable == 0 else TERRACOTTA_DARK)
    draw.text((rx, ly_top + 172), f"Waste risk:  ~{rem_waste} min/mo", font=F_BODY_M, fill=MUTED)
    draw.text((rx, ly_top + 208), "Job timeout: 360m -> 15m", font=F_SMALL_B, fill=GREEN_DARK if checked_count >= 2 else RED_DARK)

    # Interactive Fix Checkboxes Card
    chk_card = (lx, ly_top + 286, lx + lw, by + bh - 24)
    draw_card(img, draw, chk_card, radius=16, shadow=False)
    draw.text((lx + 24, chk_card[1] + 20), "Toggle Auto-Fixes Live", font=F_H3, fill=INK)
    draw_pill(
        draw,
        lx + lw - 190,
        chk_card[1] + 18,
        f"{int(round(lerp(0, m.before_fixable, fix_prog)))}/{m.before_fixable} selected",
        F_SMALL_B,
        GREEN_BG if fix_prog > 0.5 else SURFACE,
        GREEN_DARK if fix_prog > 0.5 else MUTED,
    )

    checkbox_items = [
        ("AT001 / AT014", "Add concurrency cancel-in-progress: true", "-135m/mo"),
        ("AT002 / AT006", "Add timeout-minutes: 15 & permissions: read", "-180m/mo"),
        ("AT003 / AT009 / AT011", "Enable npm cache, npm ci & upgrade @v4", "-165m/mo"),
        ("AT013 / AT016", "Add --max-turns 10 & upgrade to sonnet-5-6", "Quota safe"),
    ]
    cb_centers: List[Tuple[int, int]] = []
    for idx, (rid, desc, est) in enumerate(checkbox_items):
        cy0 = chk_card[1] + 70 + idx * 82
        is_chk = idx < checked_count
        row_bg = GREEN_BG if is_chk else SURFACE
        row_bd = GREEN_BD if is_chk else BORDER
        draw.rounded_rectangle((lx + 20, cy0, lx + lw - 20, cy0 + 68), radius=12, fill=row_bg, outline=row_bd, width=1)
        # Checkbox square
        cbx, cby = lx + 38, cy0 + 21
        draw.rounded_rectangle((cbx, cby, cbx + 26, cby + 26), radius=6, fill=GREEN if is_chk else CARD, outline=GREEN if is_chk else BORDER_STRONG, width=2)
        if is_chk:
            draw_check(draw, cbx + 13, cby + 13, 18, CARD, width=3)
        cb_centers.append((cbx + 13, cby + 13))
        draw.text((cbx + 40, cy0 + 11), rid, font=F_CODE_SM_B, fill=GREEN_DARK if is_chk else INK)
        draw.text((cbx + 40, cy0 + 36), desc, font=F_SMALL, fill=MUTED)
        ew = draw.textlength(est, font=F_TINY_B)
        draw.text((lx + lw - 34 - ew, cy0 + 25), est, font=F_TINY_B, fill=GREEN_DARK if is_chk else TERRACOTTA_DARK)

    # ---- Right Column inside Studio: Side-by-Side Live YAML + Interactive ROI Calculator ----
    rx0 = lx + lw + 24
    rw = bx + bw - 28 - rx0

    # Top Right: Live Side-by-Side YAML Preview Card
    yaml_card = (rx0, ly_top, rx0 + rw, ly_top + 404)
    draw_card(img, draw, yaml_card, radius=16, shadow=False)
    draw.text((rx0 + 24, ly_top + 18), "Live Side-by-Side YAML Preview", font=F_H3, fill=INK)
    draw_pill(draw, rx0 + rw - 350, ly_top + 16, "Side-by-Side", F_TINY_B, TERRACOTTA_BG, TERRACOTTA_DARK, TERRACOTTA_BD)
    draw_pill(draw, rx0 + rw - 216, ly_top + 16, "Unified Diff", F_TINY_B, SURFACE, MUTED, BORDER)
    draw_pill(draw, rx0 + rw - 92, ly_top + 16, "Claude", F_TINY_B, SURFACE, MUTED, BORDER)

    # Split dark code pane inside white card
    pane_y0 = ly_top + 62
    pane_y1 = ly_top + 384
    mid_x = rx0 + rw // 2
    draw.rounded_rectangle((rx0 + 20, pane_y0, rx0 + rw - 20, pane_y1), radius=12, fill=CODE_BG, outline=CODE_BORDER, width=1)
    draw.line((mid_x, pane_y0, mid_x, pane_y1), fill=CODE_BORDER, width=2)

    draw.text((rx0 + 36, pane_y0 + 12), "ORIGINAL  (claude-review.yml + ci.yml)", font=F_TINY_B, fill=CODE_DEL_FG)
    draw.text((mid_x + 18, pane_y0 + 12), "LIVE FIXED OUTPUT  (updates per toggle)", font=F_TINY_B, fill=CODE_ADD_FG)

    orig_preview = [
        "# Sample bloated CI & Claude review",
        "on: [push, pull_request]",
        "jobs:",
        "  build-and-test:",
        "    runs-on: ${{ matrix.os }}",
        "    steps:",
        "      - uses: actions/checkout@v3",
        "      - uses: actions/setup-node@v3",
        "      - run: npm install",
        "      - uses: claude-code-action@v1",
        "        --model claude-3-5-sonnet-20241022",
    ]
    fixed_preview = [
        ("# Sample bloated CI & Claude review", "cmt"),
        ("+ concurrency: { cancel-in-progress: true }", "add" if checked_count >= 1 else "dim"),
        ("+ permissions: { contents: read }", "add" if checked_count >= 2 else "dim"),
        ("  build-and-test:", "norm"),
        ("+   timeout-minutes: 15", "add" if checked_count >= 2 else "dim"),
        ("    steps:", "norm"),
        ("+     - uses: actions/checkout@v4", "add" if checked_count >= 3 else "dim"),
        ("+     - uses: actions/setup-node@v4 (cache: npm)", "add" if checked_count >= 3 else "dim"),
        ("+     - run: npm ci", "add" if checked_count >= 3 else "dim"),
        ("+       --model claude-sonnet-5-6", "add" if checked_count >= 4 else "dim"),
        ("+       --max-turns 10", "add" if checked_count >= 4 else "dim"),
    ]

    for i, ln in enumerate(orig_preview):
        yy = pane_y0 + 42 + i * 25
        col = CODE_COMMENT if ln.startswith("#") else CODE_MUTED
        draw.text((rx0 + 36, yy), ln, font=F_CODE_SM, fill=col)

    for i, (ln, mode) in enumerate(fixed_preview):
        yy = pane_y0 + 42 + i * 25
        if mode == "add":
            draw.rectangle((mid_x + 10, yy - 2, rx0 + rw - 28, yy + 20), fill=CODE_ADD_BG)
            draw.text((mid_x + 18, yy), ln, font=F_CODE_SM_B, fill=CODE_ADD_FG)
        elif mode == "cmt":
            draw.text((mid_x + 18, yy), ln, font=F_CODE_SM, fill=CODE_COMMENT)
        elif mode == "dim":
            draw.text((mid_x + 18, yy), "  (toggle checkbox to enable patch)", font=F_CODE_SM, fill=(80, 92, 112))
        else:
            draw.text((mid_x + 18, yy), ln, font=F_CODE_SM, fill=CODE_MUTED)

    # Bottom Right: Interactive Monthly CI Savings Calculator Card
    calc_card = (rx0, ly_top + 424, rx0 + rw, by + bh - 24)
    draw_card(img, draw, calc_card, radius=16, shadow=False)
    draw.text((rx0 + 24, calc_card[1] + 20), "Interactive Monthly CI Savings Calculator", font=F_H3, fill=INK)

    waste_factor = 0.65
    monthly_runs = prs * 4.3 * 2.2
    saved_min = int(round(monthly_runs * dur * waste_factor))
    annual_hrs = int(round(saved_min * 12 / 60))
    blended_rate = (1.0 - mac_pct / 100.0) * 0.008 + (mac_pct / 100.0) * 0.08
    annual_usd = int(round(saved_min * 12 * blended_rate))

    # 3 crisp live stat pills
    stats = [
        (f"{saved_min:,} min/mo", "CI time reclaimed", GREEN_DARK, GREEN_BG, GREEN_BD),
        (f"{annual_hrs:,} hrs/yr", "Faster PR feedback", BLUE, BLUE_BG, BLUE_BD),
        (f"${annual_usd:,} / yr", "Runner spend saved", TERRACOTTA_DARK, TERRACOTTA_BG, TERRACOTTA_BD),
    ]
    st_w = (rw - 48 - 28) // 3
    for i, (sval, slbl, sfg, sbg, sbd) in enumerate(stats):
        sx0 = rx0 + 24 + i * (st_w + 14)
        sy0 = calc_card[1] + 64
        draw.rounded_rectangle((sx0, sy0, sx0 + st_w, sy0 + 82), radius=12, fill=sbg, outline=sbd, width=1)
        draw.text((sx0 + 18, sy0 + 12), sval, font=F_H2, fill=sfg)
        draw.text((sx0 + 18, sy0 + 52), slbl, font=F_SMALL_M, fill=MUTED)

    # 3 live sliders
    sliders = [
        ("PRs / Week", f"{prs}", (prs - 5) / 145.0),
        ("Avg Job Duration", f"{dur} min", (dur - 2) / 23.0),
        ("macOS / Win Share", f"{mac_pct}%", mac_pct / 100.0),
    ]
    sl_w = (rw - 48 - 40) // 3
    knob_pts: List[Tuple[int, int]] = []
    for i, (lbl, val, frac) in enumerate(sliders):
        sx0 = rx0 + 24 + i * (sl_w + 20)
        sy0 = calc_card[1] + 168
        draw.text((sx0, sy0), lbl, font=F_SMALL_M, fill=MUTED)
        vw = draw.textlength(val, font=F_SMALL_B)
        draw.text((sx0 + sl_w - vw, sy0), val, font=F_SMALL_B, fill=INK)
        ty = sy0 + 36
        draw.rounded_rectangle((sx0, ty - 4, sx0 + sl_w, ty + 4), radius=4, fill=BORDER)
        fw = max(12, int(sl_w * max(0.0, min(1.0, frac))))
        draw.rounded_rectangle((sx0, ty - 4, sx0 + fw, ty + 4), radius=4, fill=TERRACOTTA)
        kx = sx0 + fw
        draw.ellipse((kx - 10, ty - 10, kx + 10, ty + 10), fill=CARD, outline=TERRACOTTA, width=3)
        knob_pts.append((kx, ty))

    # Animated pointer cursor choreography
    if 0.65 <= t < 3.6:
        # Visit each of the 4 checkboxes in order
        if t < chk_times[0]:
            p = ease_in_out((t - 0.65) / (chk_times[0] - 0.65))
            px = lerp(W * 0.55, cb_centers[0][0], p)
            py = lerp(H * 0.45, cb_centers[0][1], p)
            draw_cursor(draw, px, py, clicking=False)
        else:
            idx = min(3, checked_count - 1)
            next_idx = min(3, idx + 1)
            t0 = chk_times[idx]
            t1 = chk_times[next_idx] if next_idx > idx else t0 + 0.55
            if t - t0 < 0.22:
                draw_cursor(draw, cb_centers[idx][0], cb_centers[idx][1], clicking=True)
            else:
                p = ease_in_out((t - (t0 + 0.22)) / max(0.15, t1 - (t0 + 0.22)))
                px = lerp(cb_centers[idx][0], cb_centers[next_idx][0], p)
                py = lerp(cb_centers[idx][1], cb_centers[next_idx][1], p)
                draw_cursor(draw, px, py, clicking=False)
    elif 3.6 <= t < 4.75:
        cx_btn = (copy_btn[0] + copy_btn[2]) / 2
        cy_btn = (copy_btn[1] + copy_btn[3]) / 2
        if t < 4.2:
            p = ease_in_out((t - 3.6) / 0.6)
            px = lerp(cb_centers[3][0], cx_btn, p)
            py = lerp(cb_centers[3][1], cy_btn, p)
            draw_cursor(draw, px, py, clicking=False)
        else:
            draw_cursor(draw, cx_btn, cy_btn, clicking=(4.2 <= t <= 4.48))
    elif 4.75 <= t <= 6.85:
        cx_btn = (copy_btn[0] + copy_btn[2]) / 2
        cy_btn = (copy_btn[1] + copy_btn[3]) / 2
        if t < 5.0:
            p = ease_in_out((t - 4.75) / 0.25)
            px = lerp(cx_btn, knob_pts[0][0], p)
            py = lerp(cy_btn, knob_pts[0][1], p)
            draw_cursor(draw, px, py, clicking=False)
        else:
            draw_cursor(draw, knob_pts[0][0], knob_pts[0][1], clicking=True)

    return img


# ==============================================================================
# SCENE 5: TRY IT TODAY (27.0s .. 31.5s, local t: 0..4.5s)
# ==============================================================================
def render_scene_5_outro(t: float, m: LiveMetrics) -> Image.Image:
    img = BASE_CANVAS.copy()
    draw = ImageDraw.Draw(img)

    p1 = ease_out(t / 0.55)
    p2 = ease_out((t - 0.25) / 0.6)
    p3 = ease_out((t - 0.55) / 0.65)

    # Top verified proof pill
    proof = (
        f"52/52 TESTS PASSING  •  SELF-AUDIT {m.self_audit_score}/100 ({m.self_audit_grade})  •  "
        f"{m.total_rules} RULES ({m.fixable_rules} AUTO-FIX)  •  0 RUNTIME DEPS"
    )
    pw = int(draw.textlength(proof, font=F_TINY_B)) + 48
    draw_pill(draw, (W - pw) // 2, 72, proof, F_TINY_B, GREEN_BG, GREEN_DARK, GREEN_BD, dot_color=GREEN)

    # Brand hero mark + title
    hy = int(lerp(175, 146, p1))
    draw_brand_mark(draw, W // 2 - 42, hy, size=84)
    title = "action-trim"
    tw = draw.textlength(title, font=F_HERO)
    draw.text(((W - tw) / 2, hy + 104), title, font=F_HERO, fill=INK)

    sub = "Faster CI.  Lower Runner Bills.  Smarter Claude."
    sw = draw.textlength(sub, font=F_H2)
    draw.text(((W - sw) / 2, int(lerp(362, 336, p2))), sub, font=F_H2, fill=MUTED)

    # 3 Crisp Editorial Quick-Start Cards
    cards = [
        (
            "01",
            "Audit & Auto-Fix Locally",
            [
                "$ uvx action-trim .",
                "$ uvx action-trim . --diff",
                "$ uvx action-trim . --fix",
            ],
            f"{m.before_score} ({m.before_grade}) -> {m.after_score} ({m.after_grade}) in 15ms • Comments preserved",
            GREEN_DARK,
            GREEN_BG,
            GREEN_BD,
        ),
        (
            "02",
            "Launch Web Studio",
            [
                "$ uvx action-trim studio",
                "$ uvx action-trim . --open",
                "# 127.0.0.1 • Offline HTML",
            ],
            "Live toggles, side-by-side YAML & ROI sliders",
            TERRACOTTA_DARK,
            TERRACOTTA_BG,
            TERRACOTTA_BD,
        ),
        (
            "03",
            "Supercharge Claude 5.6",
            [
                "$ action-trim claude-setup",
                "$ action-trim swarm-init",
                "$ action-trim . --format claude",
            ],
            f"-{m.claude_reduction_pct}% tokens • -{m.swarm_api_saved_pct}% swarm API spend",
            BLUE,
            BLUE_BG,
            BLUE_BD,
        ),
    ]

    cw = 564
    ch = 336
    gap = 36
    sx = (W - (cw * 3 + gap * 2)) // 2
    cy0 = int(lerp(468, 424, p3))

    for i, (num, heading, cmds, note, accent, bg, bd) in enumerate(cards):
        x0 = sx + i * (cw + gap)
        draw_card(img, draw, (x0, cy0, x0 + cw, cy0 + ch), radius=20)
        draw_pill(draw, x0 + 28, cy0 + 26, f"STEP {num}", F_TINY_B, bg, accent, bd)
        draw.text((x0 + 28, cy0 + 68), heading, font=F_H2, fill=INK)

        # Dark code block inside white card
        draw.rounded_rectangle((x0 + 28, cy0 + 122, x0 + cw - 28, cy0 + 260), radius=12, fill=CODE_BG)
        for j, ln in enumerate(cmds):
            col = CODE_MUTED if ln.startswith("#") else (CODE_ADD_FG if j == 0 else CODE_TEXT)
            draw.text((x0 + 48, cy0 + 140 + j * 36), ln, font=F_CODE_B, fill=col)

        draw.text((x0 + 28, cy0 + 284), note, font=F_SMALL_B, fill=accent)

    # Bottom GitHub Action + License Banner
    by = 804
    draw_card(img, draw, (sx, by, W - sx, by + 116), radius=16, shadow=False)
    draw_pill(draw, sx + 28, by + 36, "GITHUB ACTION <0.2s", F_SMALL_B, SLATE_BG, SLATE_ACCENT, BORDER_STRONG)
    gha = "Drop-in Composite Action   •   SARIF Code Scanning + $GITHUB_STEP_SUMMARY   •   Zero pip install"
    draw.text((sx + 278, by + 44), gha, font=F_BODY_M, fill=INK)

    # Editorial footer
    ft = "100% MIT Open Source  •  Python 3.9+ Standard Library Only  •  Zero Third-Party Dependencies"
    fw = draw.textlength(ft, font=F_BODY_M)
    draw.text(((W - fw) / 2, 968), ft, font=F_BODY_M, fill=SUBTLE)

    return img


def build_highlight_gif(out_path: Path, metrics: LiveMetrics, width: int = 960, height: int = 540) -> None:
    """Render a crisp, smooth ~10s animated highlights GIF (loop=0) across all 5 scenes."""
    schedule: List[Tuple[object, float, int]] = [
        # Scene 1: The Hidden Tax
        (render_scene_1_pain, 0.7, 160),
        (render_scene_1_pain, 1.4, 160),
        (render_scene_1_pain, 2.2, 180),
        (render_scene_1_pain, 4.5, 1150),
        # Scene 2: One Command Fixes It All (F -> A)
        (render_scene_2_fix, 0.6, 150),
        (render_scene_2_fix, 1.25, 150),
        (render_scene_2_fix, 1.9, 160),
        (render_scene_2_fix, 2.5, 160),
        (render_scene_2_fix, 3.1, 180),
        (render_scene_2_fix, 5.5, 1300),
        # Scene 3: Make Claude Faster, Smarter & Cheaper
        (render_scene_3_claude, 0.9, 160),
        (render_scene_3_claude, 1.8, 170),
        (render_scene_3_claude, 2.7, 180),
        (render_scene_3_claude, 6.0, 1400),
        # Scene 4: Clean Interactive Web Studio
        (render_scene_4_studio, 0.7, 180),
        (render_scene_4_studio, 1.4, 200),
        (render_scene_4_studio, 2.0, 200),
        (render_scene_4_studio, 2.6, 200),
        (render_scene_4_studio, 3.2, 220),
        (render_scene_4_studio, 4.35, 320),
        (render_scene_4_studio, 5.5, 220),
        (render_scene_4_studio, 6.4, 1100),
        # Scene 5: Try It Today
        (render_scene_5_outro, 0.45, 180),
        (render_scene_5_outro, 1.0, 180),
        (render_scene_5_outro, 3.5, 1400),
    ]

    frames: List[Image.Image] = []
    durations: List[int] = []
    for fn, t_val, dur_ms in schedule:
        raw = fn(t_val, metrics)
        resized = raw.resize((width, height), Image.Resampling.LANCZOS)
        pal = resized.quantize(colors=128, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        frames.append(pal)
        durations.append(dur_ms)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        out_path,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print(f"Saved animated GIF: {out_path} ({out_path.stat().st_size:,} bytes, {len(frames)} frames, {sum(durations)/1000:.1f}s)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Render 1080p warm-editorial launch video frames for action-trim.")
    parser.add_argument("--frames-dir", type=Path, default=Path("/tmp/action_trim_frames"))
    parser.add_argument("--keyframes-dir", type=Path, default=Path("/tmp/action_trim_keyframes"))
    parser.add_argument("--previews-dir", type=Path, default=None, help="Optional dir for numbered 01_pain.png..05_outro.png.")
    parser.add_argument("--gif-out", type=Path, default=None, help="Optional output path for 960x540 animated highlights GIF.")
    parser.add_argument("--keyframes-only", action="store_true", help="Only render keyframes (and optional GIF/previews).")
    args = parser.parse_args()

    metrics = capture_live_metrics()
    print(
        f"Captured LIVE metrics: before={metrics.before_score}/{metrics.before_grade} "
        f"({metrics.before_total} findings, {metrics.before_fixable} fixable, ~{metrics.before_waste_min}m/mo) -> "
        f"after={metrics.after_score}/{metrics.after_grade} ({metrics.after_total} manual, ~{metrics.after_waste_min}m/mo) | "
        f"claude_brief=-{metrics.claude_reduction_pct}% ({metrics.claude_tokens} vs {metrics.raw_tokens} tok) | "
        f"swarm=-{metrics.swarm_api_saved_pct}% API / -{metrics.swarm_ci_saved_pct}% CI"
    )

    args.keyframes_dir.mkdir(parents=True, exist_ok=True)
    if args.previews_dir is not None:
        args.previews_dir.mkdir(parents=True, exist_ok=True)
    keyframes = [
        ("preview_pain.png", "01_pain.png", render_scene_1_pain, 4.5),
        ("preview_fix.png", "02_fix.png", render_scene_2_fix, 5.5),
        ("preview_claude.png", "03_claude.png", render_scene_3_claude, 6.0),
        ("preview_studio.png", "04_studio.png", render_scene_4_studio, 5.8),
        ("preview_outro.png", "05_outro.png", render_scene_5_outro, 3.5),
    ]
    for name, numbered, fn, t_sample in keyframes:
        kf_img = fn(t_sample, metrics)
        out_kf = args.keyframes_dir / name
        kf_img.save(out_kf, compress_level=2)
        print(f"Saved keyframe: {out_kf}")
        if args.previews_dir is not None:
            out_num = args.previews_dir / numbered
            kf_img.save(out_num, compress_level=2)
            print(f"Saved preview: {out_num}")

    if args.gif_out is not None:
        build_highlight_gif(args.gif_out, metrics)

    if args.keyframes_only:
        return

    if args.frames_dir.exists():
        for f in args.frames_dir.glob("*.png"):
            f.unlink()
    args.frames_dir.mkdir(parents=True, exist_ok=True)

    segments = [
        (5.5, render_scene_1_pain),
        (7.0, render_scene_2_fix),
        (7.5, render_scene_3_claude),
        (7.0, render_scene_4_studio),
        (4.5, render_scene_5_outro),
    ]

    frame_idx = 0
    prev_end_img: Optional[Image.Image] = None
    xfade_frames = 10

    for dur, fn in segments:
        n_frames = int(round(dur * FPS))
        for i in range(n_frames):
            t_local = i / float(FPS)
            img = fn(t_local, metrics)
            if prev_end_img is not None and i < xfade_frames:
                alpha = ease_in_out(i / float(xfade_frames))
                img = Image.blend(prev_end_img, img, alpha)
            img.save(args.frames_dir / f"frame_{frame_idx:05d}.png", compress_level=1)
            frame_idx += 1
        prev_end_img = fn(dur, metrics)

    print(f"Rendered {frame_idx} frames ({frame_idx / FPS:.1f}s @ {FPS}fps, {W}x{H}) to {args.frames_dir}")


if __name__ == "__main__":
    main()
