Prepare and publish `action-trim` to GitHub following `.claude/skills/release-publish/SKILL.md`:

1. Read `.claude/skills/release-publish/SKILL.md`.
2. Check `gh auth status` and local `git config user.name` / `user.email`.
3. Ask the user to confirm:
   - Target GitHub username/org and repo name (`action-trim`)
   - Whether to publish immediately as public on GitHub and tag `v0.1.0` + `v1`
   - Whether to also seed the initial `good first issue` tickets from `.claude/skills/oss-growth/SKILL.md`
4. Replace all placeholder strings (`YOUR_USERNAME`, `Your Name`, `you@example.com`) cleanly.
5. Run `/audit-self` verification checks — abort if ANY test or check fails.
6. Create the initial commit, publish the repo with `gh repo create`, set GitHub topics, push `v0.1.0` and `v1` tags, and create the GitHub Release.
7. Output the exact next 2 manual clicks for GitHub Actions Marketplace listing and PyPI Trusted Publishing.
