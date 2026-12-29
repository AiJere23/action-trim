"""Local interactive web server for `action-trim studio` (pure Python stdlib).

Binds strictly to `127.0.0.1` and exposes:
  - GET  /           -> Live interactive action-trim Studio UI (`studio_mode=True`)
  - GET  /api/state  -> Current audit report, original/fixed YAML, and per-finding patches
  - POST /api/audit  -> In-memory live audit of arbitrary pasted workflow YAML
  - POST /api/apply  -> Safely apply selected patches to discovered workflow files on disk
"""

from __future__ import annotations

import json
import re
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from urllib.parse import urlparse

from action_trim.engine import (
    audit_path,
    audit_workflow_text,
    compute_score_and_grade,
    discover_workflows,
)
from action_trim.fixer import compute_fixes
from action_trim.formatters.html_dashboard import build_studio_state, format_html
from action_trim.models import AuditReport, Finding

_MAX_BODY_BYTES = 1024 * 1024  # 1 MiB safety limit for local JSON payloads
_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _rel_posix(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _sanitize_filename(raw_name: Any) -> str:
    if not isinstance(raw_name, str) or not raw_name.strip():
        return "ci.yml"
    base = Path(raw_name.strip()).name
    if not base or base in (".", "..") or not _SAFE_FILENAME_RE.match(base):
        return "ci.yml"
    if not (base.endswith(".yml") or base.endswith(".yaml")):
        return f"{base}.yml"
    return base


def audit_yaml_in_memory(
    yaml_text: str,
    filename: str = "ci.yml",
    ignore_ids: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """Parse and audit arbitrary workflow YAML text in memory across all rules."""
    safe_name = _sanitize_filename(filename)
    doc, findings = audit_workflow_text(
        yaml_text,
        filename=safe_name,
        ignore_ids=ignore_ids,
        repo_root=None,
    )

    score, grade = compute_score_and_grade(findings)
    est_minutes = sum(f.estimated_minutes_saved for f in findings)
    report = AuditReport(
        root_path=Path("."),
        workflows=[doc],
        findings=findings,
        score=score,
        grade=grade,
        estimated_monthly_minutes_at_risk=est_minutes,
    )
    state = build_studio_state(report, studio_mode=True, include_samples=False)
    state["repo_name"] = safe_name
    state["fixed_yaml"] = state["workflows"][0]["fixed_text"] if state["workflows"] else yaml_text
    return state


def _resolve_allowed_file(
    requested_file: str,
    target: Path,
    allowed_workflows: List[Path],
) -> Optional[Path]:
    """Strictly validate that `requested_file` maps to a discovered workflow under `target`."""
    if not isinstance(requested_file, str):
        return None
    cleaned = requested_file.strip()
    if not cleaned or "\x00" in cleaned:
        return None

    # Reject explicit traversal segments or absolute paths
    if cleaned.startswith("/") or cleaned.startswith("\\"):
        return None
    parts = Path(cleaned).parts
    if ".." in parts:
        return None

    resolved_target = target.resolve()
    allowed_by_rel: Dict[str, Path] = {}
    for wf in allowed_workflows:
        wf_res = wf.resolve()
        # Double-check workflow actually lives under target (or equals target if single file)
        if resolved_target.is_file():
            if wf_res != resolved_target:
                continue
        else:
            try:
                wf_res.relative_to(resolved_target)
            except ValueError:
                continue
        rel = _rel_posix(wf_res, resolved_target)
        allowed_by_rel[rel] = wf_res
        if len(allowed_workflows) == 1:
            allowed_by_rel[wf_res.name] = wf_res

    normalized = Path(cleaned).as_posix()
    return allowed_by_rel.get(normalized)


def _apply_fixes_request(
    target: Path,
    ignore_ids: Optional[Set[str]],
    payload: Dict[str, Any],
) -> Tuple[int, Dict[str, Any]]:
    """Validate and apply requested fixes to discovered workflow files under `target`."""
    allowed_workflows = discover_workflows(target)
    file_filter_path: Optional[Path] = None

    if "file" in payload and payload["file"] is not None:
        raw_file = payload["file"]
        if not isinstance(raw_file, str):
            return HTTPStatus.BAD_REQUEST, {"error": "`file` must be a string path."}
        resolved = _resolve_allowed_file(raw_file, target, allowed_workflows)
        if resolved is None:
            return (
                HTTPStatus.FORBIDDEN,
                {"error": "Refused: `file` is not a discovered workflow inside the target repository."},
            )
        file_filter_path = resolved

    has_rule_ids = "rule_ids" in payload and payload["rule_ids"] is not None
    has_indices = "patch_indices" in payload and payload["patch_indices"] is not None

    rule_ids_set: Optional[Set[str]] = None
    if has_rule_ids:
        raw_rules = payload["rule_ids"]
        if not isinstance(raw_rules, list) or not all(isinstance(r, str) for r in raw_rules):
            return HTTPStatus.BAD_REQUEST, {"error": "`rule_ids` must be a list of strings."}
        rule_ids_set = {r.strip().upper() for r in raw_rules if r.strip()}

    indices_set: Optional[Set[int]] = None
    if has_indices:
        raw_idx = payload["patch_indices"]
        if not isinstance(raw_idx, list) or not all(
            isinstance(i, int) and not isinstance(i, bool) for i in raw_idx
        ):
            return HTTPStatus.BAD_REQUEST, {"error": "`patch_indices` must be a list of integers."}
        indices_set = set(raw_idx)

    report = audit_path(target, ignore_ids=ignore_ids, apply_fixes=False)

    selected: List[Finding] = []
    for idx, finding in enumerate(report.findings):
        if finding.fix is None:
            continue
        if file_filter_path is not None and finding.file_path.resolve() != file_filter_path:
            continue
        if indices_set is not None and idx not in indices_set:
            continue
        if rule_ids_set is not None and finding.rule_id.upper() not in rule_ids_set:
            continue
        if not has_rule_ids and not has_indices and not payload.get("apply_all", False):
            continue
        selected.append(finding)

    applied_count = 0
    modified_files: List[str] = []
    if selected:
        applied_count, diffs_map = compute_fixes(selected, write=True)
        modified_files = [_rel_posix(fp, report.root_path) for fp in diffs_map.keys()]

    refreshed_report = audit_path(target, ignore_ids=ignore_ids, apply_fixes=False)
    refreshed_state = build_studio_state(
        refreshed_report,
        studio_mode=True,
        include_samples=False,
    )
    return HTTPStatus.OK, {
        "ok": True,
        "applied": applied_count,
        "files_modified": modified_files,
        "score": refreshed_state["score"],
        "grade": refreshed_state["grade"],
        "findings": refreshed_state["findings"],
        "state": refreshed_state,
    }


class StudioHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer holding studio target configuration and write lock."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: Tuple[str, int],
        handler_cls: type[BaseHTTPRequestHandler],
        *,
        target: Path,
        ignore_ids: Optional[Set[str]] = None,
        quiet: bool = True,
    ) -> None:
        self.target = target.resolve()
        self.ignore_ids = set(ignore_ids) if ignore_ids else None
        self.quiet = quiet
        self.write_lock = threading.Lock()
        super().__init__(server_address, handler_cls)


class StudioRequestHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the local action-trim Studio API & UI."""

    server: StudioHTTPServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:
        if not getattr(self.server, "quiet", True):
            super().log_message(format, *args)

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, data: Dict[str, Any]) -> None:
        raw = json.dumps(data).encode("utf-8")
        self._send_bytes(status, raw, "application/json; charset=utf-8")

    def _read_json_body(self) -> Tuple[Optional[Dict[str, Any]], Optional[Tuple[int, str]]]:
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            return None, (HTTPStatus.BAD_REQUEST, "Missing Content-Length header.")
        try:
            length = int(raw_len)
        except ValueError:
            return None, (HTTPStatus.BAD_REQUEST, "Invalid Content-Length header.")
        if length < 0 or length > _MAX_BODY_BYTES:
            return None, (HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Payload exceeds 1 MiB limit.")

        raw_bytes = self.rfile.read(length)
        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None, (HTTPStatus.BAD_REQUEST, "Invalid JSON request body.")
        if not isinstance(parsed, dict):
            return None, (HTTPStatus.BAD_REQUEST, "JSON body must be an object.")
        return parsed, None

    def do_GET(self) -> None:
        path = urlparse(self.path).path

        if path in ("/", "/index.html"):
            report = audit_path(self.server.target, ignore_ids=self.server.ignore_ids, apply_fixes=False)
            html_doc = format_html(report, studio_mode=True)
            self._send_bytes(HTTPStatus.OK, html_doc.encode("utf-8"), "text/html; charset=utf-8")
            return

        if path == "/api/state":
            report = audit_path(self.server.target, ignore_ids=self.server.ignore_ids, apply_fixes=False)
            state = build_studio_state(report, studio_mode=True, include_samples=False)
            self._send_json(HTTPStatus.OK, state)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        payload, err = self._read_json_body()
        if err is not None:
            status, msg = err
            self._send_json(status, {"error": msg})
            return
        assert payload is not None

        if path == "/api/audit":
            yaml_text = payload.get("yaml")
            if not isinstance(yaml_text, str):
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "`yaml` string field is required."})
                return
            filename = payload.get("filename", "ci.yml")
            result = audit_yaml_in_memory(
                yaml_text=yaml_text,
                filename=filename if isinstance(filename, str) else "ci.yml",
                ignore_ids=self.server.ignore_ids,
            )
            self._send_json(HTTPStatus.OK, result)
            return

        if path == "/api/apply":
            with self.server.write_lock:
                status, data = _apply_fixes_request(
                    self.server.target,
                    self.server.ignore_ids,
                    payload,
                )
            self._send_json(status, data)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})


def create_studio_server(
    target: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    ignore_ids: Optional[Set[str]] = None,
    quiet: bool = True,
) -> StudioHTTPServer:
    """Create a configured local Studio HTTP server bound to `host:port`."""
    return StudioHTTPServer(
        (host, port),
        StudioRequestHandler,
        target=target,
        ignore_ids=ignore_ids,
        quiet=quiet,
    )


def run_studio(
    target: Path,
    *,
    port: int = 8765,
    open_browser: bool = True,
    ignore_ids: Optional[Set[str]] = None,
) -> int:
    """Launch the local `action-trim studio` web server until Ctrl+C."""
    server = create_studio_server(
        target,
        host="127.0.0.1",
        port=port,
        ignore_ids=ignore_ids,
        quiet=True,
    )
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"
    print(f"action-trim Studio running at {url}")
    print(f"Target: {target.resolve()} (press Ctrl+C to stop)")

    if open_browser:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\naction-trim Studio stopped.")
    finally:
        server.server_close()
    return 0
