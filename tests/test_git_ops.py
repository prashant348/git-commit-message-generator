import subprocess
import sys
from unittest.mock import patch
from gcgen.git_ops import GitError, ensure_repo, commit_with_message
from gcgen import git_ops


@patch("gcgen.git_ops.run_git")
def test_ensure_repo(mock_run):
    mock_run.return_value = subprocess.CompletedProcess([], 0, "true\n", "")
    ensure_repo()


@patch("gcgen.git_ops.run_git")
def test_commit_uses_temp_file(mock_run):
    mock_run.return_value = subprocess.CompletedProcess([], 0, "", "")
    with patch("gcgen.git_ops.run_git") as mocked:
        mocked.return_value = subprocess.CompletedProcess([], 0, "[main] ok", "")
        commit_with_message("feat: add thing")
        args = mocked.call_args.args[0]
        assert args[:2] == ["commit", "-F"]


def test_run_git_replaces_invalid_utf8_output(monkeypatch):
    real_run = subprocess.run

    def run_with_invalid_output(*args, **kwargs):
        return real_run(
            [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'\\x90')"],
            **kwargs,
        )

    monkeypatch.setattr(git_ops.subprocess, "run", run_with_invalid_output)

    result = git_ops.run_git(["--version"])

    assert result.stdout == "\ufffd"
