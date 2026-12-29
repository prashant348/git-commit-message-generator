# Conventional Generator

`cogen` generates Conventional Commit messages from staged Git changes using Groq.

## Quick start

Python 3.11+ and Git are required. From the project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
cogen auth --set-api-key
```

The key is entered through a hidden prompt and stored in the operating system credential store. Alternatively, set `GROQ_API_KEY` in the environment or in a local, Git-ignored `.env` file.

Stage the intended changes and generate a message:

```powershell
git add <files>
cogen gen
```

By default, `cogen gen` opens the generated message in an editor. After saving, confirm with `c`; `e` opens the editor again, and `q` exits without committing.

```powershell
cogen gen --dry-run
cogen gen --commit
cogen gen --context "Focus on the auth refactor"
cogen auth
cogen log --latest
```

The older `gcgen` command remains available as a compatibility alias.

Generated messages are saved in the Git-ignored `gen-history/` directory. The tool reads staged changes, never installs Git hooks, and commits only when explicitly confirmed (or when `--commit` is used).

See the [full usage guide](docs/USAGE.md) for all options, authentication, history, configuration, and troubleshooting.