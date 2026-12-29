## Yeh Tool Actual Mein Kaise Kaam Karega

1. **Repo & Diff Discovery:** Tool check karega ki current directory ek valid Git repo hai ya nahi, aur `git diff --staged` (agar kuch staged nahi hai toh user ko clearly bataayega ya `--all` flag se unstaged/tracked changes option dega).
2. **Noise Filtering & Chunking:** Lockfiles (`package-lock.json`, `poetry.lock`, `uv.lock`), binaries, aur generated builds ko diff se trim/skip karega. Agar diff context limit se bada ho toh file-level summaries banaake map-reduce style mein merge karega.
3. **Prompting Groq (Free API):** System prompt mein Conventional Commits rules, imperative mood, scope detection, aur breaking-change detection pass karega; user prompt mein sanitized diff + optional user hint (`--scope`, `--type`, `--context`) bhejega.
4. **Interactive CLI Loop:** Terminal mein generated commit message (subject + body + footer) show karega aur options dega:
* `c` — Commit directly (`git commit -m ...` / temp file se multiline safe commit)
* `e` — Edit in `$EDITOR` / inline before commit
* `r` — Regenerate (optional feedback ke saath)
* `y` — Copy to clipboard (optional/graceful fallback)
* `q` — Abort without touching Git



---

# AGENTS.md — AI Git Commit Message Generator (Python CLI + Groq)

## 1. Objective
Build a fast, reliable, explicit **Python CLI tool** that reads Git changes in the current repository, calls the **Groq API** (free-tier compatible), and generates detailed, Conventional Commits–compliant Git commit messages.

### Hard Constraints
- **Language & Packaging:** Python 3.11+, `pyproject.toml`, `uv` or standard `pip`/venv friendly, CLI entrypoint (e.g., `gcgen`).
- **LLM Provider:** Groq API via environment variable `GROQ_API_KEY` (no hardcoded keys).
- **NO Git Hooks:** Do NOT create, install, or wire `.git/hooks/*` (`prepare-commit-msg`, `commit-msg`, etc.). Execution must always be explicit from the CLI.
- **Safety First:** Never run destructive git commands (`reset --hard`, `push --force`, `clean`). Never leak secrets/tokens from diffs blindly without redaction checks.

---

## 2. Core User Workflow
1. User stages changes (`git add ...`) and runs `gcgen` (or `gcgen --dry-run` / `gcgen --copy`).
2. Tool validates Git repo state and reads `git diff --staged` (plus `--stat` and untracked file names if relevant).
3. Tool filters out noise/lockfiles and enforces token/character budgets.
4. Tool sends a structured prompt to Groq and parses a detailed commit message:
   - Header: `<type>(<scope>): <concise summary>`
   - Body: bullet points explaining *what* changed and *why* (grouped by module/concern)
   - Footer: `BREAKING CHANGE:` or issue refs if applicable
5. Interactive terminal prompt lets the user:
   - **[a] Accept & Commit** (uses a temporary file with `git commit -F <tmp>` so multiline messages stay intact)
   - **[e] Edit** (opens `$VISUAL`/`$EDITOR` or allows inline edit, then commits)
   - **[r] Regenerate** (supports an optional user hint like `"focus on auth refactor"`)
   - **[y] Copy** (copies message to clipboard if available, else prints clearly)
   - **[q] Quit** (exits cleanly with code 0/1 without committing)

---

## 3. Proposed Project Structure
```text
ai-commit-cli/
├── AGENTS.md
├── pyproject.toml
├── README.md
├── .env.example
├── src/
│   └── gcgen/
│       ├── __init__.py
│       ├── cli.py            # Argument parsing & interactive loop (Typer/Click + Rich)
│       ├── git_ops.py        # Subprocess wrappers: repo check, diff, stat, commit
│       ├── diff_filter.py    # Ignore rules, secret redaction, chunking/summarization
│       ├── groq_client.py    # Groq API client, retries, rate-limit & timeout handling
│       ├── prompts.py        # System & user prompt templates + output parser/validator
│       └── config.py         # Env/config loading (model, max_diff_chars, conventions)
└── tests/
    ├── test_git_ops.py
    ├── test_diff_filter.py
    ├── test_prompts.py
    └── test_cli.py

```

---

## 4. Technical Specifications & Edge Cases

* **Git Operations (`git_ops.py`):**
* Use `subprocess.run(..., check=False, text=True)` with explicit timeouts.
* Detect: not a git repo, git not installed, empty staged diff (suggest `git add -p` or `--unstaged` read-only preview flag).
* Support `--dry-run` (print generated message & exit without prompting to commit).


* **Diff Filtering & Context Budget (`diff_filter.py`):**
* Default ignore patterns: `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `poetry.lock`, `Cargo.lock`, `uv.lock`, `*.min.js`, `*.map`, `dist/`, `build/`, `__pycache__/`, `*.png`, `*.jpg`, `*.pdf`, `*.lock`.
* Basic secret pattern scrubbing before sending to LLM (API keys, bearer tokens, private key headers).
* **Large Diff Strategy:** If total diff exceeds `MAX_DIFF_CHARS`, summarize per-file hunks in batches first, then synthesize the final commit message from those summaries.


* **Groq Client (`groq_client.py`):**
* Use official `groq` SDK (or clean HTTP client with `httpx` if lighter; keep dependencies minimal).
* Configurable model via `GCGEN_MODEL` (default to a fast current free-tier Groq chat model; keep model name centralized in `config.py` so it's easy to update).
* Handle HTTP 429 (rate limit), 5xx, network timeouts, and missing `GROQ_API_KEY` with actionable error messages.


* **Prompting & Formatting (`prompts.py`):**
* Enforce Conventional Commits (`feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `perf`, `build`, `ci`).
* Strip markdown code fences if the model wraps the commit message in `````.
* Keep subject line <= 72 chars when possible.



---

## 5. CLI Flags to Implement

* `gcgen` — Interactive generate + commit flow on staged changes
* `gcgen --dry-run` — Print commit message only
* `gcgen --yes` — Non-interactive commit (skip confirmation prompt)
* `gcgen --hint "..."` — Extra context for Groq
* `gcgen --model <id>` — Override model for this run
* `gcgen --include-unstaged-preview` — Read unstaged diff only for drafting (still refuse to auto-commit unstaged changes silently)
* `gcgen --version`

---

## 6. Testing & Verification Plan

* Unit tests with `pytest` using mocked subprocess outputs and mocked Groq responses.
* Verify multiline commit messages preserve blank lines between subject, body, and footer.
* Verify no `.git/hooks` files are ever created or modified during tests or runtime.
* Smoke-test in a temporary `git init` repo with real staged edits.

---

## 7. Implementation Order for Copilot

1. Scaffold `pyproject.toml`, `.env.example`, and `src/gcgen/` package layout.
2. Implement `config.py` and `git_ops.py` + unit tests.
3. Implement `diff_filter.py` (filtering, redaction, chunked summarization) + unit tests.
4. Implement `prompts.py` and `groq_client.py` + unit tests.
5. Implement `cli.py` interactive loop and wire the `gcgen` entrypoint.
6. Add `README.md` with setup, `.env` / `GROQ_API_KEY` instructions, and example output.

Yeh raha `gcgen` ka clean, modular **CLI architecture**—jise tu directly `AGENTS.md` mein append kar sakta hai.

## 8. Architecture & Data Contracts
- **Strict Layering:** `cli.py` -> (`git_ops.py`, `diff_filter.py`, `config.py`) -> (`groq_client.py`, `prompts.py`). No circular imports.
- **Internal Data Models (dataclasses):**
  - `DiffFile(path: str, status: str, patch: str, is_binary: bool, is_ignored: bool)`
  - `CommitDraft(commit_type: str, scope: str | None, subject: str, body: str, footer: str | None, raw_text: str)`
  - `RuntimeConfig(api_key: str, model: str, max_diff_chars: int, timeout_s: float, ignore_patterns: tuple[str, ...])`
- **Failure Boundaries:**
  - Git errors return typed `GitError` with exit code `2`.
  - Missing `GROQ_API_KEY` or API/rate-limit errors raise `LLMError` with exit code `3`.
  - User abort (`q` / `Ctrl+C`) exits `0` or `1` without writing to `.git/COMMIT_EDITMSG` or `.git/hooks`.
  
## High-Level Flow

```text
[User runs `gcgen`]
        │
        ▼
┌───────────────┐    (no repo / empty diff)    ┌──────────────────────┐
│    cli.py     │ ───────────────────────────► │ Exit with actionable │
└───────┬───────┘                              │ message (no hooks)   │
        │                                      └──────────────────────┘
        ▼
┌───────────────┐
│   git_ops.py  │  git rev-parse, diff --staged, stat
└───────┬───────┘
        │
        ▼
┌───────────────┐
│ diff_filter.py│  ignore lockfiles/binaries, redact secrets, chunk hunks
└───────┬───────┘
        │
        ├─ small diff ────────────────────┐
        │                                 ▼
        └─ large diff ─► map-reduce ─► groq_client.py ◄── config.py
                                          │
                                          ▼
                                     prompts.py   (parse, strip fences, validate)
                                          │
                                          ▼
                                  Interactive Loop (cli.py)
                              [a] commit -F  [e] edit  [r] regen  [y] copy  [q]

```

## Layer Responsibilities & Boundaries

| Layer | Modules | Owns | Must NOT Do |
| --- | --- | --- | --- |
| **Interface** | `cli.py` | Flags (`--dry-run`, `--yes`, `--hint`, `--model`), Rich output, interactive prompt, clipboard fallback | Run raw `git` commands directly or construct Groq HTTP payloads |
| **VCS Adapter** | `git_ops.py` | Subprocess wrappers with timeouts, repo checks, staged/stat reads, `git commit -F <temp>` | Touch `.git/hooks`, amend/force-push, or filter LLM secrets |
| **Sanitization & Budget** | `diff_filter.py` | Lockfile/binary exclusion, regex secret scrubbing, char/token budgeting, chunked summaries | Call network APIs or mutate working-tree files |
| **AI & Formatting** | `groq_client.py`, `prompts.py` | Retries, 429/timeout handling, system prompt, Conventional Commits parsing, fence stripping | Read CLI flags or execute `git commit` |
| **Config** | `config.py` | Env/config loading (`GROQ_API_KEY`, `GCGEN_MODEL`, `MAX_DIFF_CHARS`, ignore list) | Hardcode secrets or silently swallow missing required auth |

## Key Design Decisions

* **Temp-file commits (`git commit -F`):** Multiline body aur `BREAKING CHANGE:` footers shell-escaping bugs ke bina pass hote hain.
* **Two-stage large diffs:** Pehle per-file chunks ka compact summary banta hai, phir un summaries se final commit message—is se free-tier token spikes aur 413/429 errors kam hote hain.
* **Redaction before egress:** Diff filtering aur secret scrubbing `groq_client.py` se pehle hoti hai taaki API keys/tokens Groq tak na jaayein.
* **Zero hook coupling:** Repo ke andar sirf read queries aur explicit user-confirmed `commit` chalti hain.



---

## Quick Tip Before Running Copilot
* Groq ke free-tier model IDs time ke saath change/deprecate hote rehte hain, isliye `config.py` mein env-based override (`GCGEN_MODEL`) rakha hai—agar koi model ID 404/decommissioned aaye toh sirf env ya config badalna padega.
* Ek baar `gcgen` CLI ready ho jaaye, toh next logical step **JSON/structured output + repo-specific `COMMIT_STYLE` presets** (e.g., Angular vs. monorepo scopes) add karna hoga.

