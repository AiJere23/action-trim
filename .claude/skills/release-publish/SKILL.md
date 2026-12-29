---
name: release-publish
description: Finalize personalization, run full QA verification, create the public GitHub repository, push initial release tag, and publish action-trim to GitHub Actions Marketplace and PyPI.
---

# Skill: Release & Publish `action-trim`

Use this skill when preparing to publish `action-trim` publicly to GitHub, GitHub Actions Marketplace, and PyPI.

## Pre-Flight Checklist (Do Not Skip)

1. **Detect GitHub username & author identity**
   - Run `gh auth status` and `git config user.name` / `git config user.email`.
   - Confirm the target GitHub username and repository name (`action-trim`) with the user before mutating anything remote.

2. **Replace ALL placeholder strings**
   - Search the repo for `YOUR_USERNAME`, `Your Name`, and `you@example.com`.
   - Replace them cleanly in:
     - `pyproject.toml`
     - `README.md`
     - `action.yml`
     - `src/action_trim/formatters/sarif.py`
     - `SECURITY.md`
     - `LICENSE`
     - `.github/ISSUE_TEMPLATE/new-rule.yml`

3. **Run full verification suite**
   ```bash
   PYTHONPATH=src python3 -m unittest discover -s tests -v
   PYTHONPATH=src python3 -m action_trim . --fail-on warning
   PYTHONPATH=src python3 -m action_trim . --format sarif > /tmp/action-trim.sarif
   ```
   - Ensure exit codes are `0` and zero warnings remain.

4. **Initialize Git & Create Public Repo via `gh`**
   ```bash
   git init -b main
   git add .
   git commit -m "feat: initial release of action-trim v0.1.0"
   gh repo create action-trim --public \
     --description "Fast, zero-dependency linter & auto-fixer for GitHub Actions CI efficiency, speed, and cost hygiene" \
     --source=. --remote=origin --push
   ```

5. **Configure Discoverability (Topics & Release)**
   ```bash
   gh repo edit --add-topic github-actions,ci-cd,devtools,linter,python,cli,cost-optimization,sarif,open-source
   git tag -a v0.1.0 -m "v0.1.0 — Initial public release"
   git tag -f v1 -m "Rolling v1 tag for GitHub Actions Marketplace"
   git push origin v0.1.0 v1
   gh release create v0.1.0 --title "v0.1.0 — Initial Release" --generate-notes
   ```

6. **Publish to GitHub Actions Marketplace & PyPI**
   - **GitHub Actions Marketplace:** Open the `v0.1.0` release on GitHub web UI, check "Publish this Action to the GitHub Marketplace", choose categories (`Code quality` + `Continuous integration`), and publish.
   - **PyPI (with `uv`):**
     ```bash
     uv build
     uv publish
     ```
     (Or configure PyPI Trusted Publishing via GitHub Actions OIDC so future tagged releases auto-publish securely with zero stored API tokens!)
