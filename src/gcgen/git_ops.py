import subprocess
import tempfile
from pathlib import Path


class GitError(RuntimeError):
    exit_code = 2


def run_git(args: list[str], timeout: float = 30) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["git", *args], check=False, text=True,
            encoding="utf-8", errors="replace",
            capture_output=True, timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise GitError("Git is not installed or is not on PATH") from exc
    except subprocess.TimeoutExpired as exc:
        raise GitError("Git command timed out") from exc


def ensure_repo(timeout: float = 30) -> None:
    result = run_git(["rev-parse", "--is-inside-work-tree"], timeout)
    if result.returncode != 0 or result.stdout.strip() != "true":
        raise GitError("Not inside a Git repository")


def get_staged_diff(timeout: float = 30) -> str:
    ensure_repo(timeout)
    diff = run_git(["diff", "--staged", "--unified=3"], timeout)
    if diff.returncode != 0:
        raise GitError(diff.stderr.strip() or "Could not read staged diff")
    return diff.stdout


def get_diff_stat(timeout: float = 30) -> str:
    result = run_git(["diff", "--staged", "--stat"], timeout)
    if result.returncode != 0:
        raise GitError(result.stderr.strip() or "Could not read staged diff stat")
    return result.stdout


def get_unstaged_preview(timeout: float = 30) -> str:
    result = run_git(["diff", "--unified=3"], timeout)
    if result.returncode != 0:
        raise GitError(result.stderr.strip() or "Could not read unstaged diff")
    return result.stdout


def commit_with_message(message: str, timeout: float = 30) -> str:
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", prefix="gcgen-", encoding="utf-8", delete=False
    ) as handle:
        handle.write(message.rstrip() + "\n")
        tmp = Path(handle.name)
    try:
        result = run_git(["commit", "-F", str(tmp)], timeout)
        if result.returncode != 0:
            raise GitError(result.stderr.strip() or result.stdout.strip() or "Git commit failed")
        return result.stdout.strip() or "Commit created"
    finally:
        tmp.unlink(missing_ok=True)
