# Welcome to `action-trim`!

> **Thank you for downloading `action-trim`!**
> Whether you unpacked a ZIP archive or cloned this repository, you now have a zero-dependency GitHub Actions & Claude Code efficiency toolkit ready to run in under 20 milliseconds.

---

## What `action-trim` Does (in Plain English)

Modern AI coding assistants push 3x–5x more commits than before. Without simple CI guardrails, GitHub Actions silently burns runner minutes, hangs for 6 hours on default timeouts, runs duplicate builds on every push, and drains your Claude API/subscription quota.

`action-trim` scans any repository's `.github/workflows/*.yml` files across **16 rules (`AT001`–`AT016`)** and **safely auto-fixes 12 of them** while preserving 100% of your `# comments`.

---

## Pick Your 30-Second Start

### Option A — Interactive AI Onboarding (Recommended!)
Opened this folder in **Claude Code**, **Cursor**, **Codex**, or **Antigravity**?
- In **Claude Code**: type **`/start`**
- In **any AI editor**: simply say **"help me get started"**

Your AI assistant will greet you, explain the tools in plain language, optionally scan your nearby local repositories (read-only, with your permission), and offer **4 interactive first missions** tailored to your own projects!

### Option B — Open the Visual Studio Immediately (Zero Setup)
- **Offline Preview (instant):** Double-click or open `demo/action-trim-studio.html` in any browser to toggle real fixes live, inspect Side-by-Side Before/After YAML, and download a shareable SVG scorecard.
- **Live Local Workbench:** Run:
  ```bash
  PYTHONPATH=src python3 -m action_trim studio demo/sample-repo
  ```
  *(Or install once with `pip install -e .` and run `action-trim studio` on any of your own repos!)*

### Option C — Run Your First 1-Command Audit & Fix
```bash
# Audit any repository (read-only)
PYTHONPATH=src python3 -m action_trim /path/to/your-repo

# Preview exact comment-preserving diffs
PYTHONPATH=src python3 -m action_trim /path/to/your-repo --diff

# Apply all safe auto-fixes in <20ms
PYTHONPATH=src python3 -m action_trim /path/to/your-repo --fix
```

---

## All Built-In Tools at a Glance

| Command / Mode | What It Does |
| :--- | :--- |
| `action-trim <repo> --fix` | Safely auto-fixes 12 CI & Claude quota issues (comments 100% preserved) |
| `action-trim studio <repo>` | Opens the bright interactive local Web Studio (`127.0.0.1`) |
| `action-trim badge <repo> --card card.svg` | Exports crisp README SVG badge + Before->After scorecard with CO2 saved |
| `action-trim claude-setup <repo>` | Installs the `<20ms` Claude Code auto-hook + skills + `/ci-roast`, `/swarm-planner`, `/pr-budget` |
| `action-trim swarm-init <repo>` | Sets up tiered `claude-opus-5-6` / `claude-sonnet-5-6` / `claude-haiku-5-5` swarm routing (`-61%` API spend) |
| `action-trim <repo> --format claude` | Emits an ~87–90% token-compressed brief so Claude fixes manual items in 1 turn |
| `/start`, `/ci-roast`, `/swarm-planner`, `/pr-budget` | Interactive Claude Code slash commands built right into `.claude/commands/` |

Need deeper technical docs? See `README.md`, `docs/CLAUDE_MODELS_AND_WORKFLOWS.md`, and `docs/SWARM_WITH_NEW_MODELS.md`.
