"""Command-line interface for action-trim (including interactive fix wizard & HTML Studio)."""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import webbrowser
from pathlib import Path
from typing import List, Optional, Set

from action_trim import __version__
from action_trim.badge import (
    estimate_co2_grams,
    generate_badge_svg,
    generate_scorecard_svg,
)
from action_trim.claude_setup import install_claude_integration
from action_trim.config import load_config
from action_trim.engine import audit_path, compute_score_and_grade
from action_trim.fixer import compute_fixes
from action_trim.formatters import (
    format_claude,
    format_html,
    format_json,
    format_markdown,
    format_pretty,
    format_sarif,
)
from action_trim.models import Finding, Severity
from action_trim.rules import ALL_RULES
from action_trim.studio import run_studio
from action_trim.swarm_kit import estimate_swarm_savings, install_swarm_kit


def _build_badge_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="action-trim badge",
        description=(
            "Generate a retina CI Efficiency SVG badge and optional Before->After "
            "shareable Scorecard SVG (zero external dependencies)."
        ),
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Repository root, `.github/workflows` directory, or workflow YAML file (default: `.`).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("ci-badge.svg"),
        help="Output path for the shields-style CI Efficiency badge SVG (default: ci-badge.svg).",
    )
    parser.add_argument(
        "--card",
        type=Path,
        default=None,
        help="Optional output path for the 800x420 Before->After shareable Scorecard SVG.",
    )
    parser.add_argument(
        "--label",
        default="CI Efficiency",
        help="Left-side badge label text (default: `CI Efficiency`).",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="RULE_ID",
        help="Rule ID or slug to ignore (repeatable or comma-separated).",
    )
    return parser


def _build_swarm_init_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="action-trim swarm-init",
        description=(
            "Install the Multi-Agent Swarm kit (.claude/swarm-models.json, swarm-ci skill, "
            "Opus 5.6 verifier & Haiku 5.5 triage agent templates) to cut swarm API spend "
            "and prevent CI stampedes."
        ),
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Repository root where `.claude/` swarm kit files should be installed (default: `.`).",
    )
    return parser


def _build_claude_setup_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="action-trim claude-setup",
        description=(
            "Install the Claude Code `/optimize-ci` skill and automatic <20ms "
            "PostToolUse workflow audit hook into `.claude/`."
        ),
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Repository root where `.claude/` should be configured (default: `.`).",
    )
    return parser


def _studio_port(value: str) -> int:
    port = int(value)
    if not 0 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 0 and 65535")
    return port


def _build_studio_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="action-trim studio",
        description=(
            "Launch the live local interactive action-trim Studio web workbench "
            "(bound to 127.0.0.1, zero external dependencies)."
        ),
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Repository root, `.github/workflows` directory, or a single workflow YAML file (default: `.`).",
    )
    parser.add_argument(
        "--port",
        type=_studio_port,
        default=8765,
        help="Local port to bind on 127.0.0.1 (default: 8765; use 0 for an ephemeral port).",
    )
    parser.add_argument(
        "--no-open",
        action="store_true",
        help="Do not automatically open the Studio URL in your browser.",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="RULE_ID",
        help="Rule ID or slug to ignore (repeatable or comma-separated).",
    )
    return parser


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="action-trim",
        description=(
            "Fast, zero-dependency linter, interactive auto-fixer & HTML Studio for "
            "GitHub Actions CI efficiency, speed, and cost hygiene."
        ),
        epilog=(
            "Subcommands:\n"
            "  action-trim studio [path] [--port 8765] [--no-open]   Launch the live local Studio workbench.\n"
            "  action-trim claude-setup [path]                       Install Claude Code hook & /optimize-ci skill.\n"
            "  action-trim swarm-init [path]                         Install multi-agent Claude 5.x Swarm Kit.\n"
            "  action-trim badge [path] [--out ...] [--card ...]     Generate README SVG badge & Before->After scorecard.\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="Repository root, `.github/workflows` directory, or a single workflow YAML file (default: `.`).",
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Automatically apply safe, comment-preserving optimizations in place.",
    )
    parser.add_argument(
        "-i",
        "--interactive",
        action="store_true",
        help="Interactive terminal wizard: review each auto-fix diff and choose [y/n/a/q].",
    )
    parser.add_argument(
        "--diff",
        action="store_true",
        help="Preview unified diffs of all safe auto-fixes without modifying files.",
    )
    parser.add_argument(
        "--format",
        choices=("pretty", "json", "sarif", "markdown", "html", "claude"),
        default="pretty",
        help="Output format (default: pretty). Use `html` for Studio or `claude` for a ~90%% token-compressed brief.",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Generate the interactive HTML Studio dashboard and open it directly in your browser.",
    )
    parser.add_argument(
        "--fail-on",
        choices=("none", "error", "warning", "info"),
        default=None,
        help="Minimum severity level that causes a non-zero exit code (default: error).",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="RULE_ID",
        help="Rule ID or slug to ignore (repeatable or comma-separated, e.g. --ignore AT005,AT007).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Write formatted output to a file path instead of stdout.",
    )
    parser.add_argument(
        "--github-summary",
        action="store_true",
        help="Append a Markdown report to $GITHUB_STEP_SUMMARY when running in GitHub Actions.",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Disable ANSI terminal colors.",
    )
    parser.add_argument(
        "--list-rules",
        action="store_true",
        help="List all built-in rules and exit.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"action-trim {__version__}",
    )
    return parser


def _parse_ignores(raw_ignores: List[str]) -> Set[str]:
    result: Set[str] = set()
    for entry in raw_ignores:
        for item in entry.split(","):
            if item.strip():
                result.add(item.strip())
    return result


def _should_fail(fail_on: str, findings_severities: List[Severity]) -> bool:
    if fail_on == "none" or not findings_severities:
        return False
    threshold = Severity(fail_on).rank
    return any(sev.rank >= threshold for sev in findings_severities)


def _print_rules() -> None:
    print(f"{'ID':<7} {'Severity':<9} {'Fix':<5} {'Category':<12} {'Slug':<30} Title")
    print("-" * 100)
    for rule in ALL_RULES:
        m = rule.meta
        fix_flag = "yes" if m.fixable else "no"
        print(
            f"{m.rule_id:<7} {m.default_severity.value:<9} {fix_flag:<5} "
            f"{m.category.value:<12} {m.slug:<30} {m.title}"
        )


def _run_interactive_wizard(target: Path, ignores: Set[str]) -> int:
    report = audit_path(target, ignore_ids=ignores, apply_fixes=False)
    fixable: List[Finding] = [f for f in report.findings if f.fix is not None]
    if not fixable:
        print("action-trim: no auto-fixable optimizations found.")
        return 0

    selected: List[Finding] = []
    apply_all = False
    print(f"action-trim interactive wizard — {len(fixable)} safe optimization(s) available\n")

    for idx, finding in enumerate(fixable, start=1):
        assert finding.fix is not None
        print(f"[{idx}/{len(fixable)}] {finding.rule_id} ({finding.slug}) — {finding.file_path.name}:{finding.line}")
        print(f"  {finding.fix.description}")
        _, preview_diffs = compute_fixes([finding], write=False)
        for diff_text in preview_diffs.values():
            for line in diff_text.splitlines():
                print(f"  {line}")

        if apply_all:
            selected.append(finding)
            print("  -> auto-applied (all)\n")
            continue

        try:
            choice = input("Apply this fix? [y]es / [n]o / [a]ll / [q]uit: ").strip().lower()
        except EOFError:
            break

        if choice in ("y", "yes"):
            selected.append(finding)
        elif choice in ("a", "all"):
            selected.append(finding)
            apply_all = True
        elif choice in ("q", "quit"):
            break
        print("")

    if not selected:
        print("No changes written.")
        return 0

    applied, _ = compute_fixes(selected, write=True)
    updated = audit_path(target, ignore_ids=ignores, apply_fixes=False)
    print(f"Applied {applied} fix(es). New CI health score: {updated.score}/100 ({updated.grade})")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)

    if raw_argv and raw_argv[0] == "badge":
        badge_parser = _build_badge_parser()
        badge_args = badge_parser.parse_args(raw_argv[1:])
        target = Path(badge_args.path)
        if not target.exists():
            print(f"action-trim: path not found: {target}", file=sys.stderr)
            return 2
        try:
            config = load_config(target)
        except (OSError, ValueError) as exc:
            print(f"action-trim: invalid configuration: {exc}", file=sys.stderr)
            return 2
        ignores = _parse_ignores(config.get("ignore", []) + badge_args.ignore)
        report = audit_path(target, ignore_ids=ignores, apply_fixes=False)

        badge_svg = generate_badge_svg(report.score, report.grade, label=badge_args.label)
        badge_args.out.parent.mkdir(parents=True, exist_ok=True)
        badge_args.out.write_text(badge_svg, encoding="utf-8")
        print(f"Wrote CI badge SVG: {badge_args.out} ({report.grade} {report.score}/100)")

        if badge_args.card is not None:
            remaining = [f for f in report.findings if f.fix is None]
            wf_count = max(1, len(report.workflows))
            after_score, after_grade = compute_score_and_grade(remaining, workflow_count=wf_count)
            sim_minutes = sum(f.estimated_minutes_saved for f in remaining)
            minutes_saved = max(0, report.estimated_monthly_minutes_at_risk - sim_minutes)
            co2_g = estimate_co2_grams(minutes_saved)
            card_svg = generate_scorecard_svg(
                before_score=report.score,
                before_grade=report.grade,
                after_score=after_score,
                after_grade=after_grade,
                fixed_count=report.fixable_count,
                total_count=len(report.findings),
                minutes_saved=minutes_saved,
                repo_name=report.root_path.name or "repository",
            )
            badge_args.card.parent.mkdir(parents=True, exist_ok=True)
            badge_args.card.write_text(card_svg, encoding="utf-8")
            print(
                f"Wrote Scorecard SVG: {badge_args.card} "
                f"({report.score}/{report.grade} -> {after_score}/{after_grade}, "
                f"~{minutes_saved} min/mo, ~{co2_g} g CO2/mo)"
            )

        rel_badge = badge_args.out.as_posix()
        print("\nREADME.md snippet:")
        print(f"[![{badge_args.label}]({rel_badge})](https://github.com/YOUR_USERNAME/action-trim)")
        return 0

    if raw_argv and raw_argv[0] == "swarm-init":
        swarm_parser = _build_swarm_init_parser()
        swarm_args = swarm_parser.parse_args(raw_argv[1:])
        target = Path(swarm_args.path)
        if not target.exists():
            print(f"action-trim: path not found: {target}", file=sys.stderr)
            return 2
        if not target.is_dir():
            print(f"action-trim: swarm-init target must be a directory: {target}", file=sys.stderr)
            return 2
        written = install_swarm_kit(target)
        est = estimate_swarm_savings()
        print("Installed Multi-Agent Swarm Kit (Opus 5.6 / Sonnet 5.6 / Haiku 5.5 / Fable 5.2):")
        for fp in written:
            print(f"  - {fp}")
        print(
            f"Est. 5-worker swarm savings: -{est['model_routing']['api_cost_saved_pct']}% API spend "
            f"(${est['model_routing']['monthly_api_usd_saved']:.2f}/mo) & "
            f"-{est['ci_stampede']['ci_minutes_saved_pct']}% CI stampede "
            f"({est['ci_stampede']['monthly_ci_minutes_saved']:,} min/mo)."
        )
        return 0

    if raw_argv and raw_argv[0] == "claude-setup":
        setup_parser = _build_claude_setup_parser()
        setup_args = setup_parser.parse_args(raw_argv[1:])
        target = Path(setup_args.path)
        if not target.exists():
            print(f"action-trim: path not found: {target}", file=sys.stderr)
            return 2
        if not target.is_dir():
            print(f"action-trim: claude-setup target must be a directory: {target}", file=sys.stderr)
            return 2
        written = install_claude_integration(target)
        print("Installed Claude Code integration:")
        for fp in written:
            print(f"  - {fp}")
        print(
            "Done! Claude Code will now auto-audit `.github/workflows/*.yml` edits (<20ms) "
            "and can run `/optimize-ci` with `--format claude`."
        )
        return 0

    if raw_argv and raw_argv[0] == "studio":
        studio_parser = _build_studio_parser()
        studio_args = studio_parser.parse_args(raw_argv[1:])
        target = Path(studio_args.path)
        if not target.exists():
            print(f"action-trim: path not found: {target}", file=sys.stderr)
            return 2
        ignores = _parse_ignores(studio_args.ignore)
        return run_studio(
            target,
            port=studio_args.port,
            open_browser=not studio_args.no_open,
            ignore_ids=ignores,
        )

    parser = _build_parser()
    args = parser.parse_args(raw_argv)

    if args.list_rules:
        _print_rules()
        return 0

    target = Path(args.path)
    if not target.exists():
        print(f"action-trim: path not found: {target}", file=sys.stderr)
        return 2

    try:
        config = load_config(target)
    except (OSError, ValueError) as exc:
        print(f"action-trim: invalid configuration: {exc}", file=sys.stderr)
        return 2
    ignores = _parse_ignores(config.get("ignore", []) + args.ignore)
    if args.fail_on is None:
        args.fail_on = config.get("fail_on", "error")

    if args.interactive:
        return _run_interactive_wizard(target, ignores)

    if args.diff:
        preview_report = audit_path(target, ignore_ids=ignores, apply_fixes=False)
        count, diffs = compute_fixes(preview_report.findings, write=False)
        if not diffs:
            print("No auto-fixable optimizations found.")
            return 0
        for diff_text in diffs.values():
            print(diff_text, end="")
        print(f"\n# Previewed {count} safe fix(es). Run with `--fix` to apply.")
        return 0

    report = audit_path(target, ignore_ids=ignores, apply_fixes=args.fix)

    fmt = "html" if args.open else args.format
    if fmt == "json":
        rendered = format_json(report)
    elif fmt == "sarif":
        rendered = format_sarif(report)
    elif fmt == "markdown":
        rendered = format_markdown(report)
    elif fmt == "html":
        rendered = format_html(report)
    elif fmt == "claude":
        rendered = format_claude(report)
    else:
        rendered = format_pretty(report, no_color=args.no_color)

    if args.open:
        out_path = args.output or (Path(tempfile.gettempdir()) / "action-trim-studio.html")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered + "\n", encoding="utf-8")
        print(f"Opened interactive action-trim Studio: {out_path}")
        webbrowser.open(out_path.resolve().as_uri())
        return 0

    if args.output is not None:
        try:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"action-trim: cannot write {args.output}: {exc}", file=sys.stderr)
            return 2
    else:
        print(rendered)

    if args.github_summary:
        summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary_path:
            with open(summary_path, "a", encoding="utf-8") as fh:
                fh.write(format_markdown(report) + "\n")

    if _should_fail(args.fail_on, [f.severity for f in report.findings]):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
