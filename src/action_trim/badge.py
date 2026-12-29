"""Zero-dependency SVG badge, Before->After scorecard, and CO2 estimator for action-trim."""

from __future__ import annotations

from xml.sax.saxutils import escape as _xml_escape

CO2_GRAMS_PER_RUNNER_MIN: float = 1.8


def estimate_co2_grams(minutes_saved: int) -> int:
    """Estimate grams of CO2 avoided from saved GitHub Actions runner minutes (~1.8 g/min)."""
    return round(max(0, int(minutes_saved)) * CO2_GRAMS_PER_RUNNER_MIN)


def _score_color(score: int) -> str:
    if score >= 85:
        return "#059669"  # emerald
    if score >= 65:
        return "#D97706"  # amber
    return "#DC2626"  # red


def _score_bg_tint(score: int) -> str:
    if score >= 85:
        return "#ECFDF5"
    if score >= 65:
        return "#FFFBEB"
    return "#FEF2F2"


def _score_border_tint(score: int) -> str:
    if score >= 85:
        return "#A7F3D0"
    if score >= 65:
        return "#FDE68A"
    return "#FECACA"


def _text_width_px(text: str, char_px: float = 6.6) -> int:
    return max(24, round(len(text) * char_px) + 16)


def generate_badge_svg(score: int, grade: str, label: str = "CI Efficiency") -> str:
    """Generate a crisp shields-style retina SVG badge (`CI Efficiency | A+ 100/100`)."""
    clamped = max(0, min(100, int(score)))
    right_text = f"{grade} {clamped}/100"
    color = _score_color(clamped)

    left_w = _text_width_px(label, char_px=6.5)
    right_w = _text_width_px(right_text, char_px=6.8)
    total_w = left_w + right_w
    height = 22

    left_x = left_w / 2.0
    right_x = left_w + (right_w / 2.0)

    safe_label = _xml_escape(label)
    safe_right = _xml_escape(right_text)
    safe_title = _xml_escape(f"{label}: {right_text}")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{height}" viewBox="0 0 {total_w} {height}" role="img" aria-label="{safe_title}">
  <title>{safe_title}</title>
  <linearGradient id="s" x2="0" y2="100%">
    <stop offset="0" stop-color="#ffffff" stop-opacity=".12"/>
    <stop offset="1" stop-color="#000000" stop-opacity=".12"/>
  </linearGradient>
  <clipPath id="r">
    <rect width="{total_w}" height="{height}" rx="4" fill="#ffffff"/>
  </clipPath>
  <g clip-path="url(#r)">
    <rect width="{left_w}" height="{height}" fill="#141413"/>
    <rect x="{left_w}" width="{right_w}" height="{height}" fill="{color}"/>
    <rect width="{total_w}" height="{height}" fill="url(#s)"/>
  </g>
  <g fill="#ffffff" text-anchor="middle" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" text-rendering="geometricPrecision" font-size="11.5">
    <text x="{left_x:.1f}" y="15.5" fill="#000000" fill-opacity=".28">{safe_label}</text>
    <text x="{left_x:.1f}" y="14.5">{safe_label}</text>
    <text x="{right_x:.1f}" y="15.5" fill="#000000" fill-opacity=".28" font-weight="700">{safe_right}</text>
    <text x="{right_x:.1f}" y="14.5" font-weight="700">{safe_right}</text>
  </g>
</svg>
"""


def generate_scorecard_svg(
    before_score: int,
    before_grade: str,
    after_score: int,
    after_grade: str,
    fixed_count: int,
    total_count: int,
    minutes_saved: int,
    repo_name: str,
) -> str:
    """Generate a warm-editorial 800x420 Before->After shareable SVG scorecard."""
    b_score = max(0, min(100, int(before_score)))
    a_score = max(0, min(100, int(after_score)))
    fixed = max(0, int(fixed_count))
    total = max(fixed, int(total_count))
    mins = max(0, int(minutes_saved))
    co2_g = estimate_co2_grams(mins)
    delta = a_score - b_score
    delta_label = f"+{delta} pts" if delta >= 0 else f"{delta} pts"

    b_color = _score_color(b_score)
    b_bg = _score_bg_tint(b_score)
    b_border = _score_border_tint(b_score)

    a_color = _score_color(a_score)
    a_bg = _score_bg_tint(a_score)
    a_border = _score_border_tint(a_score)

    safe_repo = _xml_escape(repo_name or "repository")
    safe_b_grade = _xml_escape(before_grade)
    safe_a_grade = _xml_escape(after_grade)
    safe_delta = _xml_escape(delta_label)
    safe_title = _xml_escape(
        f"action-trim CI Efficiency Scorecard for {repo_name}: "
        f"{b_score}/100 ({before_grade}) to {a_score}/100 ({after_grade})"
    )

    co2_display = f"{co2_g / 1000:.2f} kg" if co2_g >= 1000 else f"{co2_g} g"
    co2_sub = f"~{co2_g:,} g CO2/mo avoided"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="420" viewBox="0 0 800 420" role="img" aria-label="{safe_title}">
  <title>{safe_title}</title>
  <defs>
    <filter id="cardShadow" x="-4%" y="-4%" width="108%" height="112%">
      <feDropShadow dx="0" dy="6" stdDeviation="10" flood-color="#141413" flood-opacity="0.06"/>
    </filter>
  </defs>

  <!-- Warm-editorial outer canvas -->
  <rect width="800" height="420" fill="#FAF9F5"/>

  <!-- Main white card -->
  <rect x="24" y="20" width="752" height="380" rx="18" fill="#FFFFFF" stroke="#E5E3DC" stroke-width="1.5" filter="url(#cardShadow)"/>

  <!-- Header row -->
  <rect x="48" y="42" width="118" height="26" rx="13" fill="#FDF2EE" stroke="#F5CBB9" stroke-width="1"/>
  <circle cx="63" cy="55" r="4.5" fill="#D97757"/>
  <text x="74" y="59" fill="#B85637" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="12" font-weight="700">action-trim</text>

  <text x="178" y="59" fill="#57534E" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="13" font-weight="600">CI &amp; Claude Quota Optimization Scorecard</text>

  <rect x="572" y="42" width="180" height="26" rx="13" fill="#F5F4EE" stroke="#E5E3DC" stroke-width="1"/>
  <text x="662" y="59" text-anchor="middle" fill="#141413" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12" font-weight="600">{safe_repo}</text>

  <!-- Before card -->
  <rect x="48" y="88" width="290" height="154" rx="14" fill="{b_bg}" stroke="{b_border}" stroke-width="1.5"/>
  <text x="72" y="114" fill="#57534E" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="12" font-weight="700" letter-spacing="0.8">BEFORE --FIX</text>
  <text x="72" y="186" fill="{b_color}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="64" font-weight="800">{safe_b_grade}</text>
  <text x="192" y="170" fill="#141413" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="34" font-weight="800">{b_score}</text>
  <text x="242" y="170" fill="#78716C" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="18" font-weight="600">/100</text>
  <text x="72" y="222" fill="#78716C" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="13">{total} efficiency findings detected</text>

  <!-- Center Arrow + Delta Pill -->
  <rect x="352" y="128" width="96" height="28" rx="14" fill="#D97757"/>
  <text x="400" y="147" text-anchor="middle" fill="#FFFFFF" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="13" font-weight="800">{safe_delta}</text>
  <line x1="364" y1="176" x2="426" y2="176" stroke="#141413" stroke-width="3" stroke-linecap="round"/>
  <polyline points="418,168 428,176 418,184" fill="none" stroke="#141413" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="400" y="202" text-anchor="middle" fill="#78716C" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="11">--fix (&lt;20ms)</text>

  <!-- After card -->
  <rect x="462" y="88" width="290" height="154" rx="14" fill="{a_bg}" stroke="{a_border}" stroke-width="1.5"/>
  <text x="486" y="114" fill="#065F46" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="12" font-weight="700" letter-spacing="0.8">AFTER --FIX</text>
  <text x="486" y="186" fill="{a_color}" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="64" font-weight="800">{safe_a_grade}</text>
  <text x="606" y="170" fill="#141413" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="34" font-weight="800">{a_score}</text>
  <text x="656" y="170" fill="#065F46" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="18" font-weight="600">/100</text>
  <text x="486" y="222" fill="#065F46" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="13">100% comments preserved &amp; idempotent</text>

  <!-- Bottom 3 KPI metric cards -->
  <rect x="48" y="260" width="224" height="84" rx="12" fill="#FAF9F5" stroke="#E5E3DC" stroke-width="1"/>
  <text x="66" y="284" fill="#78716C" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="11.5" font-weight="700" letter-spacing="0.6">AUTO-FIXED</text>
  <text x="66" y="315" fill="#141413" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="24" font-weight="800">{fixed}/{total} issues</text>
  <text x="66" y="333" fill="#57534E" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="11.5">Safe surgical YAML patches</text>

  <rect x="288" y="260" width="224" height="84" rx="12" fill="#FAF9F5" stroke="#E5E3DC" stroke-width="1"/>
  <text x="306" y="284" fill="#78716C" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="11.5" font-weight="700" letter-spacing="0.6">CI TIME SAVED</text>
  <text x="306" y="315" fill="#D97757" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="24" font-weight="800">~{mins:,} min/mo</text>
  <text x="306" y="333" fill="#57534E" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="11.5">Runners + Claude quota protected</text>

  <rect x="528" y="260" width="224" height="84" rx="12" fill="#FAF9F5" stroke="#E5E3DC" stroke-width="1"/>
  <text x="546" y="284" fill="#78716C" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="11.5" font-weight="700" letter-spacing="0.6">EST. CO2 AVOIDED</text>
  <text x="546" y="315" fill="#059669" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="24" font-weight="800">{co2_display}/mo</text>
  <text x="546" y="333" fill="#57534E" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="11.5">{co2_sub}</text>

  <!-- Footer -->
  <line x1="48" y1="360" x2="752" y2="360" stroke="#EFECE6" stroke-width="1"/>
  <text x="48" y="382" fill="#78716C" font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" font-size="12">Generated by <tspan fill="#141413" font-weight="700">action-trim</tspan> — Zero-dependency GitHub Actions &amp; Claude 5.6 Optimizer</text>
  <text x="752" y="382" text-anchor="end" fill="#D97757" font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="12" font-weight="700">uvx action-trim . --fix</text>
</svg>
"""
