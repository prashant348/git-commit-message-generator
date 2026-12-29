# Conventional Generator (`cogen`) Guide

`cogen` generates Conventional Commit messages from staged Git changes using Groq. It is an explicit CLI tool: it does not install or run Git hooks.

## Requirements and installation

- Python 3.11 or newer
- Git installed and available on `PATH`

From the project checkout in PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install .
```

For editable development and tests:

```powershell
python -m pip install -e ".[test]"
python -m pytest
```

Check the command:

```powershell
cogen
cogen --version
cogen --help
```

The `gcgen` command remains available as a compatibility alias. For example, `gcgen --dry-run` still runs generation.

## Authentication and model settings

### Recommended: OS credential store

Save your Groq key without putting it in command history or process arguments:

```powershell
cogen auth --set-api-key
```

Type or paste the key at the hidden prompt. The key is saved in the operating system credential store (Windows Credential Manager on Windows). **Do not append the actual key as an argument.** `cogen auth --set-api-key` intentionally prompts securely instead.

Show authentication details without revealing the key:

```powershell
cogen auth
cogen auth --get-api-key
cogen auth --get-model-name
```

Set a persistent preferred model in the credential store:

```powershell
cogen auth --set-model "openai/gpt-oss-20b"
```

Remove the saved key:

```powershell
cogen auth --remove-api-key
```

This removes only the key saved by `cogen`; it does not edit environment variables or `.env`.

### Environment variable or `.env` fallback

Alternatively, set `GROQ_API_KEY` in the current PowerShell session:

```powershell
$env:GROQ_API_KEY = "your_groq_api_key"
```

Or create `.env` in the directory where you run `cogen`:

```powershell
Copy-Item .env.example .env
notepad .env
```

Example `.env` values:

```dotenv
GROQ_API_KEY=your_groq_api_key
GCGEN_MODEL=openai/gpt-oss-20b
GCGEN_MAX_DIFF_CHARS=12000
GCGEN_TIMEOUT_S=30
```

`.env` is Git-ignored; never commit or share it. Configuration priority is:

- API key: environment variable, then OS credential store, then `.env`.
- Model: `--model` for this run, then environment variable, then OS credential store, then `.env`, then the default.
- Diff limit and timeout: environment variable, then `.env`, then the default.

If your system has no usable credential-store backend, `cogen auth --set-api-key` reports the issue instead of writing the key to a plaintext file; use the environment-variable or `.env` option instead.

| Setting | Purpose | Default |
| --- | --- | --- |
| `GROQ_API_KEY` | Groq authentication | None |
| `GCGEN_MODEL` | Groq chat model | `openai/gpt-oss-20b` |
| `GCGEN_MAX_DIFF_CHARS` | Maximum diff context size | `12000` |
| `GCGEN_TIMEOUT_S` | Git and API timeout in seconds | `30` |

The model must be available to your Groq account.

## Generate and commit

`cogen` reads staged changes only. Stage the intended files and review the staged summary:

```powershell
git status
git add src/gcgen/cli.py README.md
git diff --cached --stat
```

Generate the message:

```powershell
cogen gen
```

By default, the generated message is prefilled in an editor. On Windows, Notepad is used if neither `$VISUAL` nor `$EDITOR` is set. On other systems, gcgen tries `nano` and then `vi`.

To use VS Code on Windows:

```powershell
$env:EDITOR = "code --wait"
```

After saving and closing the editor, `cogen` displays the edited message and asks:

```text
[c] commit  [e] edit again  [q] quit (default q):
```

Only an explicit `c` commits. Pressing Enter or choosing `q` exits without committing.

### `gen` options

```text
cogen gen [--dry-run | --commit | --copy]
          [--context TEXT] [--model ID] [--include-unstaged-preview]
```

| Option | What it does |
| --- | --- |
| `--dry-run` | Generate, save to history, print, and exit without opening an editor or committing |
| `--commit`, `--yes` | Generate and commit immediately without confirmation |
| `--copy` | Generate, save, copy to clipboard, and exit |
| `--context TEXT`, `--hint TEXT` | Add context to the model prompt |
| `--model ID` | Override the configured model for this run |
| `--include-unstaged-preview` | Add unstaged tracked changes as preview context; only staged changes are committed |

Examples:

```powershell
cogen gen --dry-run
cogen gen --context "Focus on the authentication refactor"
cogen gen --model "openai/gpt-oss-20b"
cogen gen --include-unstaged-preview
cogen gen --copy
cogen gen --commit
```

The unstaged preview is context for message generation only. It does not stage or commit unstaged changes. The command still requires a non-empty staged diff.

## Generated message history

Every generated message is saved as a timestamped `.txt` file under `gen-history/` in the current directory. The directory is created automatically and Git-ignored. Messages are saved for `--dry-run` and `--copy` as well as interactive generation.

```powershell
cogen log
cogen log --prev
cogen log --latest
cogen log --list
cogen log --filename "2026-12-24_12-30-00_123456.txt"
cogen log --all
```

- `cogen log` — show help for history options
- `--prev`, `--latest` — print the exact latest message text
- `--list` — list history filenames, newest first
- `--filename NAME` — print one message by filename (paths outside `gen-history/` are rejected)
- `--all` — print all messages, newest first

## Security and diff handling

- API keys saved with `cogen auth --set-api-key` go to the operating system credential store. `--get-api-key` reports whether a key is configured but never prints the secret.
- The staged diff is filtered for noise files and common secret patterns are redacted. Large diffs are compacted across changed files; if Groq rejects a request as too large, `cogen` retries with less context.
- Redaction is best-effort, not a guarantee. Review staged changes and do not send sensitive repository content to an external service unless you are allowed to do so.
- Commits use `git commit -F` with a temporary message file so multiline messages are preserved. No Git hooks are created or changed.

See the [README](../README.md) for the project overview.
