from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import gcgen.cli as cli
from gcgen.cli import build_parser, generate
from gcgen.groq_client import LLMRequestTooLargeError
import pytest


def test_parser_supports_gen_auth_and_log_syntax():
    parser = build_parser()
    gen = parser.parse_args([
        "gen", "--context", "focus on auth", "--model", "test-model",
        "--include-unstaged-preview",
    ])
    auth = parser.parse_args(["auth", "--set-model", "test-model"])
    log = parser.parse_args(["log", "--latest"])

    assert gen.command == "gen"
    assert gen.hint == "focus on auth"
    assert gen.model == "test-model"
    assert gen.include_unstaged_preview
    assert auth.set_model == "test-model"
    assert log.previous


def test_legacy_flags_map_to_gen_subcommand():
    args = cli._parse_args(build_parser(), ["--dry-run"])

    assert args.command == "gen"
    assert args.dry_run


def test_auth_key_command_does_not_accept_key_as_argument():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["auth", "--set-api-key", "literal-key"])


def test_auth_set_key_prompts_and_never_echoes_secret(monkeypatch, capsys):
    args = build_parser().parse_args(["auth", "--set-api-key"])
    saved = Mock()
    monkeypatch.setattr(cli.sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(cli, "getpass", lambda prompt: "test-secret")
    monkeypatch.setattr(cli, "set_credential", saved)

    assert cli._handle_auth(args) == 0
    saved.assert_called_once_with(cli.API_KEY_ACCOUNT, "test-secret")
    assert "test-secret" not in capsys.readouterr().out


def test_auth_get_key_never_prints_secret(monkeypatch, capsys):
    args = build_parser().parse_args(["auth", "--get-api-key"])
    monkeypatch.setattr(
        cli, "load_config",
        lambda: SimpleNamespace(api_key="test-secret", model="test-model"),
    )

    assert cli._handle_auth(args) == 0
    output = capsys.readouterr().out
    assert "configured" in output
    assert "test-secret" not in output


def test_generation_saves_message_and_opens_editor_by_default(tmp_path, monkeypatch):
    args = build_parser().parse_args(["gen"])
    config = SimpleNamespace(
        api_key="key", model="model", timeout_s=30, ignore_patterns=(), max_diff_chars=12000
    )
    client = Mock()
    saved = []
    editor = Mock(return_value=0)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "load_config", lambda model: config)
    monkeypatch.setattr(cli, "get_staged_diff", lambda timeout: "staged diff")
    monkeypatch.setattr(cli, "prepare_diff", lambda diff, patterns, limit: ("prepared", []))
    monkeypatch.setattr(cli, "GroqClient", lambda *args: client)
    monkeypatch.setattr(cli, "generate", lambda *args: "feat(core): add feature")
    monkeypatch.setattr(cli, "save_message", lambda message: saved.append(message))
    monkeypatch.setattr(cli, "edit_and_confirm", editor)

    assert cli._run_generation(args) == 0
    assert saved == ["feat(core): add feature"]
    editor.assert_called_once_with("feat(core): add feature", 30)


def test_unstaged_preview_is_filtered_before_prompting(tmp_path, monkeypatch):
    args = build_parser().parse_args(["gen", "--dry-run", "--include-unstaged-preview"])
    config = SimpleNamespace(
        api_key="key", model="model", timeout_s=30, ignore_patterns=(), max_diff_chars=12000
    )
    prepared_inputs = iter([("staged context", []), ("redacted preview", [])])
    generate_message = Mock(return_value="feat(core): add feature")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "load_config", lambda model: config)
    monkeypatch.setattr(cli, "get_staged_diff", lambda timeout: "staged diff")
    monkeypatch.setattr(cli, "get_unstaged_preview", lambda timeout: "unfiltered preview")
    monkeypatch.setattr(
        cli, "prepare_diff",
        lambda diff, patterns, limit: next(prepared_inputs),
    )
    monkeypatch.setattr(cli, "GroqClient", lambda *args: Mock())
    monkeypatch.setattr(cli, "generate", generate_message)
    monkeypatch.setattr(cli, "save_message", Mock())

    assert cli._run_generation(args) == 0
    assert generate_message.call_args.args[3] == "redacted preview"


def test_log_latest_prints_exact_saved_message(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    cli.save_message("feat: exact message\n\n- Preserve body")
    args = build_parser().parse_args(["log", "--prev"])

    assert cli._handle_history(args) == 0
    assert capsys.readouterr().out == "feat: exact message\n\n- Preserve body"


def test_log_all_prints_messages_newest_first(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    older = cli.save_message("feat: older")
    newer = cli.save_message("fix: newer")
    args = build_parser().parse_args(["log", "--all"])

    assert cli._handle_history(args) == 0
    output = capsys.readouterr().out

    assert output.index(newer.name) < output.index(older.name)
    assert output.index("fix: newer") < output.index("feat: older")


def test_edit_message_prefills_editor_and_cleans_up_temp_file(monkeypatch):
    temp_paths = []

    def fake_editor(command, check, shell, timeout):
        path = Path(command[-1])
        temp_paths.append(path)
        assert not shell
        assert path.read_text(encoding="utf-8") == "feat: generated message"
        path.write_text("feat: edited message\n\n- Keep the body", encoding="utf-8")

    monkeypatch.setattr(cli, "_editor_command", lambda: ["fake-editor"])
    monkeypatch.setattr(cli.subprocess, "run", fake_editor)

    edited = cli.edit_message("feat: generated message")

    assert edited == "feat: edited message\n\n- Keep the body"
    assert len(temp_paths) == 1
    assert not temp_paths[0].exists()


def test_cmd_editor_launcher_resolves_launcher_path(monkeypatch):
    monkeypatch.setattr(
        cli.shutil, "which",
        lambda name: r"C:\Program Files\Microsoft VS Code\bin\code.cmd",
    )

    args = cli._editor_process_args(
        ["code", "--wait"], Path(r"C:\Users\test\gcgen message.txt")
    )

    assert args == [
        r"C:\Program Files\Microsoft VS Code\bin\code.cmd",
        "--wait",
        r"C:\Users\test\gcgen message.txt",
    ]


def test_edit_and_confirm_enter_quits_without_committing(monkeypatch):
    monkeypatch.setattr(cli, "edit_message", lambda message: "feat: edited message")
    monkeypatch.setattr("builtins.input", lambda prompt: "")
    commit = Mock()
    monkeypatch.setattr(cli, "commit_with_message", commit)

    assert cli.edit_and_confirm("feat: generated message", 30) == 0
    commit.assert_not_called()


def test_edit_and_confirm_commits_only_after_explicit_choice(monkeypatch):
    edited = iter(["feat: first edit", "feat: final edit"])
    choices = iter(["e", "c"])
    commits = []
    monkeypatch.setattr(cli, "edit_message", lambda message: next(edited))
    monkeypatch.setattr("builtins.input", lambda prompt: next(choices))
    monkeypatch.setattr(cli, "commit_with_message", lambda message, timeout: commits.append(message) or "ok")

    assert cli.edit_and_confirm("feat: generated message", 30) == 0
    assert commits == ["feat: final edit"]


def test_generate_retries_with_smaller_diff_after_413():
    class SizeLimitedClient:
        def __init__(self):
            self.prompt_sizes = []

        def complete(self, system_prompt, user_prompt):
            self.prompt_sizes.append(len(user_prompt))
            if len(user_prompt) > 1500:
                raise LLMRequestTooLargeError("request too large")
            return "chore: update project"

    client = SizeLimitedClient()

    message = generate(client, "x" * 10000, None, None, 12000)

    assert message == "chore: update project"
    assert client.prompt_sizes[0] > client.prompt_sizes[-1]
