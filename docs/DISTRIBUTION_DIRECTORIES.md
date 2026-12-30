# Global AI Discovery & Distribution Directory Playbook

> **Verified active directories, registries, `awesome-*` lists, and launch channels (December 2026)** for **`action-trim`** (`https://github.com/AiJere23/action-trim` | `https://aijere23.github.io/action-trim/`).

This playbook prioritizes high-ROI, zero-spam distribution that improves **both human developer discovery** (GitHub Stars, PyPI downloads, external contributors) **and AI search / LLM citation indexing** (`llms.txt`, structured docs, authoritative backlinks).

---

## 1. Day 1 High-Impact Submissions (Highest ROI First)

Execute these in order on launch day — they establish canonical package URLs and machine-readable indexing before you share anywhere on social platforms.

| Priority | Channel / Registry | Verified URL | Action & Why It Matters |
| :---: | :--- | :--- | :--- |
| **1** | **GitHub Actions Marketplace** | `https://github.com/marketplace` (publish via `https://github.com/AiJere23/action-trim/releases/new`) | Draft/edit release -> check **"Publish this Action to the GitHub Marketplace"** (uses root `action.yml`). Every repo adopting `AiJere23/action-trim@v1` grows the GitHub Dependency Graph. |
| **2** | **PyPI (OIDC Trusted Publishers)** | `https://pypi.org/manage/account/publishing/` | Register a Pending Trusted Publisher for `AiJere23/action-trim` and publish via `pypa/gh-action-pypi-publish@release/v1`. Unlocks zero-install `uvx action-trim .` worldwide and feeds PyPI download metrics. |
| **3** | **llms.txt Hub (`llmstxthub.com`)** | `https://llmstxthub.com` / PR to `https://github.com/thedaviddias/llms-txt-hub` | Largest open-source directory for sites implementing the `https://llmstxt.org/` standard. Submit `https://aijere23.github.io/action-trim/` with `llms.txt` and `llms-full.txt` so AI crawlers index all 16 rules accurately. |
| **4** | **`directory.llmstxt.cloud`** | `https://directory.llmstxt.cloud/` | Submit via the web intake form: Product Name (`action-trim`), Website (`https://aijere23.github.io/action-trim/`), `llms.txt` (`https://raw.githubusercontent.com/AiJere23/action-trim/main/llms.txt`), and `llms-full.txt` (`https://raw.githubusercontent.com/AiJere23/action-trim/main/llms-full.txt`). |
| **5** | **`llmstxt.site`** | `https://llmstxt.site/` (`https://github.com/krish-adi/llmstxt-site`) | Submit via the homepage **"Submit"** / **"Add Your Site"** flow to get listed in a second widely scraped `llms.txt` directory. |
| **6** | **Hacker News (`Show HN`)** | `https://news.ycombinator.com/submit` (rules: `https://news.ycombinator.com/showhn.html`) | Post Tue–Thu ~14:00 UTC with a concrete technical title (`Show HN: action-trim – Zero-dep linter & auto-fixer for GitHub Actions & Claude CI`). Stay active in comments for 3+ hours. |
| **7** | **Dev.to & Hashnode** | `https://dev.to/new` • `https://hashnode.com/` | Publish the technical benchmark breakdown (`25/100 F -> 86/100 B+` safe auto-fixes + `-87%` `--format claude` tokens + Claude 5.6 quota protection). Set `canonical_url` to avoid duplicate SEO dilution. |
| **8** | **DevHunt** | `https://devhunt.org/` | Sign in with GitHub and submit to the free open-source dev tool launch queue for high-intent developer discovery and a quality backlink. |
| **9** | **AlternativeTo** | `https://alternativeto.net/` | Create an account -> **"Suggest new application"**. Tag under *Continuous Integration*, *Static Code Analysis*, and *Developer Tools* (positioned as the efficiency & cost companion to `actionlint` and `zizmor`). |

---

## 2. Curated `awesome-*` Lists (Verified Repos + Ready-to-PR Entries)

Before opening any PR, read the target repo's `CONTRIBUTING.md`: maintain alphabetical order, match exact punctuation/dash style, avoid hype words, and submit one clean commit per PR.

| Repository | Verified GitHub URL | Scale / Focus | Target Section / Category |
| :--- | :--- | :--- | :--- |
| **`sdras/awesome-actions`** | `https://github.com/sdras/awesome-actions` | ~28.6k★ — Canonical GitHub Actions hub | *Workflow Tools* or *Static Analysis* |
| **`hesreallyhim/awesome-claude-code`** | `https://github.com/hesreallyhim/awesome-claude-code` | ~60.5k★ — Premier Claude Code ecosystem list | *Tooling* (or *Hooks* / *Agent Skills*) |
| **`agarrharr/awesome-cli-apps`** | `https://github.com/agarrharr/awesome-cli-apps` | Canonical CLI apps list | *Development* → *DevOps* |
| **`vinta/awesome-python`** | `https://github.com/vinta/awesome-python` | Canonical Python ecosystem list | *DevOps Tools* or *Code Analysis* |
| **`bregman-arie/devops-resources`** | `https://github.com/bregman-arie/devops-resources` | ~9.8k★ — Broad DevOps tooling hub | *CI/CD* → *GitHub Actions* |
| **`wmariuss/awesome-devops`** | `https://github.com/wmariuss/awesome-devops` | ~4.5k★ — Curated DevOps tools list | *Continuous Integration* / *Linters* |
| **`Green-Software-Foundation/awesome-green-software`** | `https://github.com/Green-Software-Foundation/awesome-green-software` | Official Green Software Foundation list | *Tooling / Dev* → *Cloud-based* (cuts redundant CI compute & AI runs) |
| **`jmfontaine/awesome-finops`** | `https://github.com/jmfontaine/awesome-finops` | Cloud FinOps hub (also `https://github.com/wearetechnative/awesome-finops`) | *Tools* → *Open Source Tools* |
| **`ligurio/awesome-ci`** | `https://github.com/ligurio/awesome-ci` | CI static analysis & tooling | *Linters* / *GitHub Actions* |
| **`cicdops/awesome-ciandcd`** | `https://github.com/cicdops/awesome-ciandcd` | CI/CD tools & workflows | *GitHub Actions* / *Workflow Tools* |

### Copy-Paste 1-Line Markdown Entries (Tailored by List Style)

- **For GitHub Actions / DevOps / CI lists (`sdras/awesome-actions`, `wmariuss/awesome-devops`, `bregman-arie/devops-resources`, `ligurio/awesome-ci`, `cicdops/awesome-ciandcd`):**
  ```markdown
  - [action-trim](https://github.com/AiJere23/action-trim) - Zero-dependency Python CLI and GitHub Action that audits and safely auto-fixes GitHub Actions CI cost, speed, and Claude AI workflow waste while preserving comments.
  ```

- **For Claude Code lists (`hesreallyhim/awesome-claude-code`):**
  ```markdown
  - [action-trim](https://github.com/AiJere23/action-trim) - Zero-dependency GitHub Actions linter & auto-fixer with a `<20ms` Claude Code `PostToolUse` hook (`claude-setup`), 87% token-compressed `--format claude` output, and `claude-code-action` quota guardrails (`AT013`–`AT016`).
  ```

- **For Python / CLI lists (`vinta/awesome-python`, `agarrharr/awesome-cli-apps`):**
  ```markdown
  * [action-trim](https://github.com/AiJere23/action-trim) - Fast, zero-dependency CLI & interactive local Studio for linting and comment-preserving auto-fixing of GitHub Actions workflows.
  ```

- **For Green Software & FinOps lists (`Green-Software-Foundation/awesome-green-software`, `jmfontaine/awesome-finops`):**
  ```markdown
  - [action-trim](https://github.com/AiJere23/action-trim) - Open-source CLI & GitHub Action that eliminates wasted CI compute (duplicate PR runs, missing caches, 360m zombie timeouts, unbounded AI agent loops) with safe auto-fixes.
  ```

---

## 3. Community Channels, Newsletters & Timing Playbook

### Developer Newsletters (High Signal, Organic Editorial Reach)

| Newsletter | Verified URL / Contact | Best Pitch Angle |
| :--- | :--- | :--- |
| **Console.dev** | `https://console.dev/` — email `hello@console.dev` | Free editorial review built specifically for early-stage / pre-1.0 developer tools with zero signup friction (`v0.1.1` MIT CLI + interactive local Studio is an exact fit). |
| **PyCoder's Weekly** | `https://pycoders.com/submit` | Direct public submission form. Emphasize **zero runtime dependencies** (Python 3.9+ stdlib only), custom line-tracking YAML parser, and `<50ms` speed. |
| **Python Weekly** | `https://www.pythonweekly.com/` | Highlight the pure-stdlib architecture + `uvx action-trim .` instant execution. |
| **DevOps Weekly / DevOps'ish** | `https://www.devopsweekly.com/` (`gareth@morethanseven.net`) • `https://devopsish.com/` | Emphasize the companion gap (`actionlint` = syntax, `zizmor` = security, `action-trim` = cost/speed/AI quota). |
| **TLDR / TLDR DevOps** | `https://tldr.tech/` (sponsorships: `https://tldr.tech/advertise`) | Editorial links are curated from HN, GitHub Trending, and DevOps blogs — strong Show HN + Dev.to traction is the fastest free route to inclusion. |

### High-Value Community Subreddits & Forums

| Community | Verified URL | Winning Technical Angle (Do NOT Reuse One Generic Blurb!) |
| :--- | :--- | :--- |
| **`r/devops`** | `https://www.reddit.com/r/devops/` | How unoptimized GitHub Actions + AI coding agents quietly multiply CI minutes (zombie 360m timeouts, duplicate `push`+`pull_request`, missing caches) + real before/after diff. |
| **`r/github`** | `https://www.reddit.com/r/github/` | The missing third linter alongside `actionlint` and `zizmor`, plus `<0.2s` zero-dep composite Action & SARIF Code Scanning support. |
| **`r/ClaudeAI`** | `https://www.reddit.com/r/ClaudeAI/` | Protecting Claude Opus 5.6 / Sonnet 5.6 API & subscription quota in `claude-code-action@v1` (`AT013`–`AT016`), `<20ms` `PostToolUse` hook, and `-87%` `--format claude` token compression. |
| **`r/Python`** | `https://www.reddit.com/r/Python/` | Why we wrote a zero-dependency stdlib-only line-tracking YAML parser, surgical comment-preserving auto-fixer, and `ThreadingHTTPServer` local Studio in pure Python 3.9+. |
| **`r/opensource`** | `https://www.reddit.com/r/opensource/` | Architecture designed for 30-minute contributor PRs ("1 rule = 1 self-contained file + 1 unit test") and MIT community launch. |
| **`r/commandline`** | `https://www.reddit.com/r/commandline/` | `<50ms` CLI UX: `--diff`, `--fix`, `--interactive`, and `action-trim studio` local workbench. |
| **Lobsters** | `https://lobste.rs/` | Invite-only engineering community. If you or a collaborator have an account, submit the technical write-up (not a landing page) tagged `ci`, `python`, `release`. |

### Timing & Anti-Spam Etiquette (How to Get Upvoted, Never Flagged)
1. **Optimal Launch Window:** Aim for **Tuesday–Thursday, 13:00–16:00 UTC** (08:00–11:00 US Eastern / 15:00–18:00 Finland EET) when both European afternoon and US morning engineering traffic overlap.
2. **Stagger Submissions Over 5–7 Days:**
   - **Day 1:** GitHub Marketplace + PyPI + `llms.txt` directories + Show HN.
   - **Day 2:** Dev.to technical article + `r/devops` + Console.dev / PyCoder's Weekly email/form.
   - **Day 3–4:** `r/ClaudeAI` + `r/Python` + top 3 `awesome-*` PRs (`awesome-actions`, `awesome-claude-code`, `awesome-finops`).
   - **Day 5–7:** `r/github`, `r/opensource`, DevHunt, AlternativeTo, and remaining `awesome-*` PRs.
3. **Lead With Verifiable Engineering Proof:** Share real numbers (`25/100 F -> 86/100 B+` while deliberately leaving `AT006` write-scoped safety untouched on `claude-review.yml`, `63/63` unit tests, `0` runtime dependencies) and explicitly state what `action-trim` does *not* replace (`actionlint`, `zizmor`).
4. **Never Spam Other Maintainers' Repos:** Do not open unsolicited bot PRs on random repositories. Keep all external outreach opt-in, polite, and grounded in genuine value.
5. **Convert Traffic Into Contributors:** Keep 8–12 crisp `good first issue` rule tickets open on `https://github.com/AiJere23/action-trim/issues` before launching so readers who love the tool can land their first PR in 30 minutes.
