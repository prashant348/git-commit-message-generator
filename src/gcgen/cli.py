import argparse
from getpass import getpass
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .config import load_config
from .credentials import (
    API_KEY_ACCOUNT,
    MODEL_ACCOUNT,
    CredentialStoreError,
    remove_credential,
    set_credential,
)
from .diff_filter import prepare_diff, split_diff_chunks
from .history import HistoryError, list_messages, read_message, save_message
from .git_ops import GitError, commit_with_message, get_staged_diff, get_unstaged_preview
from .groq_client import GroqClient, LLMError, LLMRequestTooLargeError
from .prompts import SYSTEM_PROMPT, build_user_prompt, parse_commit
from . import __version__


class EditorError(RuntimeError):
    pass


def copy_text(text: str) -> bool:
    try:
        import pyperclip
        pyperclip.copy(text)
        return True
    except Exception:
        pass
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard"], input=text, text=True, timeout=5)
        return True
    except Exception:
        return False


def _editor_command() -> list[str]:
    configured = os.getenv("VISUAL") or os.getenv("EDITOR")
    if configured:
        try:
            command = shlex.split(configured)
        except ValueError as exc:
            raise EditorError(f"Invalid editor command: {exc}") from exc
        if command:
            return command

    if os.name == "nt":
        return ["notepad.exe"]
    for name in ("nano", "vi"):
        editor = shutil.which(name)
        if editor:
            return [editor]
    raise EditorError("No text editor found. Set VISUAL or EDITOR and try again.")


def _editor_process_args(command: list[str], path: Path) -> list[str]:
    executable = shutil.which(command[0]) or command[0]
    return [executable, *command[1:], str(path)]


def edit_message(message: str) -> str:
    path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", prefix="gcgen-", encoding="utf-8", delete=False
        ) as handle:
            handle.write(message)
            path = Path(handle.name)

        command = _editor_process_args(_editor_command(), path)
        use_shell = Path(command[0]).suffix.lower() in {".cmd", ".bat"}
        subprocess.run(command, check=True, shell=use_shell, timeout=300)
        return path.read_text(encoding="utf-8").strip()
    except (OSError, subprocess.SubprocessError) as exc:
        raise EditorError(f"Could not edit the commit message: {exc}") from exc
    finally:
        if path is not None:
            path.unlink(missing_ok=True)


def edit_and_confirm(message: str, timeout: float) -> int:
    while True:
        edited = edit_message(message)
        if not edited:
            print("The commit message is empty; nothing was committed.", file=sys.stderr)
            choice = input("[e] edit again  [q] quit (default q): ").strip().lower()
            if choice == "e":
                continue
            return 0

        print("\n" + edited + "\n")
        choice = input("[c] commit  [e] edit again  [q] quit (default q): ").strip().lower()
        if choice == "c":
            print(commit_with_message(edited, timeout))
            return 0
        if choice == "e":
            message = edited
            continue
        if choice in ("", "q"):
            return 0
        print("Choose c, e, or q.")


def generate(client: GroqClient, diff: str, hint: str | None, preview: str | None, max_chars: int) -> str:
    current_diff = diff
    current_preview = preview
    warned = False
    while True:
        try:
            if len(current_diff) <= max_chars:
                return client.complete(
                    SYSTEM_PROMPT,
                    build_user_prompt(current_diff, hint, current_preview),
                )
            summaries = []
            for chunk in split_diff_chunks(current_diff, max_chars):
                prompt = "Summarize this Git diff into concise change and reason bullets:\n\n" + chunk
                summaries.append(client.complete(SYSTEM_PROMPT, prompt))
            synthesis = "\n\n".join(summaries)
            return client.complete(
                SYSTEM_PROMPT,
                "Create the final Conventional Commit message from these per-file summaries:\n\n"
                + synthesis + (f"\n\nExtra context: {hint}" if hint else ""),
            )
        except LLMRequestTooLargeError:
            if len(current_diff) <= 2000 and (not current_preview or len(current_preview) <= 2000):
                raise
            if not warned:
                print("Groq rejected the request size; retrying with less diff context.", file=sys.stderr)
                warned = True
            current_diff = current_diff[:max(1000, len(current_diff) // 2)]
            if current_preview:
                current_preview = current_preview[:max(1000, len(current_preview) // 2)]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cogen",
        description="Conventional Generator: generate and manage Git commit messages",
        epilog=f"Version {__version__}. Use 'cogen gen --help', 'cogen auth --help', or 'cogen log --help' for details.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command")

    gen_parser = commands.add_parser("gen", help="Generate a commit message from staged changes")
    output = gen_parser.add_mutually_exclusive_group()
    output.add_argument("--dry-run", action="store_true", help="Generate and print only")
    output.add_argument("--commit", "--yes", dest="yes", action="store_true",
                        help="Commit immediately without confirmation")
    output.add_argument("--copy", action="store_true", help="Generate and copy to clipboard")
    gen_parser.add_argument("--context", "--hint", dest="hint", help="Additional context for generation")
    gen_parser.add_argument("--model", help="Groq model override for this run")
    gen_parser.add_argument(
        "--include-unstaged-preview",
        action="store_true",
        help="Include unstaged changes as preview context; only staged changes can be committed",
    )

    auth_parser = commands.add_parser("auth", help="View or update credentials and model settings")
    auth = auth_parser.add_mutually_exclusive_group()
    auth.add_argument("--set-api-key", action="store_true",
                      help="Prompt securely and save the key in the OS credential store")
    auth.add_argument("--remove-api-key", action="store_true",
                      help="Remove the saved key from the OS credential store")
    auth.add_argument("--get-api-key", action="store_true",
                      help="Show whether a key is configured without revealing it")
    auth.add_argument("--set-model", metavar="MODEL", help="Save the preferred model in the OS credential store")
    auth.add_argument("--get-model-name", action="store_true", help="Show the effective model name")

    log_parser = commands.add_parser("log", help="Read generated commit message history")
    history = log_parser.add_mutually_exclusive_group()
    history.add_argument("--prev", "--latest", dest="previous", action="store_true",
                         help="Print the latest generated message")
    history.add_argument("--list", dest="list_history", action="store_true",
                         help="List saved message filenames, newest first")
    history.add_argument("--filename", help="Print a saved message by filename")
    history.add_argument("--all", dest="all_history", action="store_true",
                         help="Print all saved messages, newest first")
    log_parser.set_defaults(command_parser=log_parser)
    return parser


def _parse_args(parser: argparse.ArgumentParser, argv: list[str] | None) -> argparse.Namespace:
    values = list(sys.argv[1:] if argv is None else argv)
    invoked_as = Path(sys.argv[0]).stem.lower() if argv is None else "cogen"
    if not values:
        if invoked_as == "gcgen":
            values = ["gen"]
    elif values[0].startswith("-") and values[0] not in ("-h", "--help", "--version"):
        values.insert(0, "gen")
    return parser.parse_args(values)


def _handle_auth(args: argparse.Namespace) -> int:
    if args.set_api_key:
        if not sys.stdin.isatty():
            raise CredentialStoreError("Run 'cogen auth --set-api-key' in an interactive terminal.")
        api_key = getpass("Groq API key (input hidden): ").strip()
        if not api_key:
            raise CredentialStoreError("The API key cannot be empty.")
        set_credential(API_KEY_ACCOUNT, api_key)
        print("Groq API key saved in the operating system credential store.")
        return 0

    if args.remove_api_key:
        if remove_credential(API_KEY_ACCOUNT):
            print("Saved API key removed. Environment-variable and .env keys were not changed.")
        else:
            print("No API key was saved in the operating system credential store.")
        return 0

    if args.set_model is not None:
        model = args.set_model.strip()
        if not model:
            raise CredentialStoreError("The model name cannot be empty.")
        set_credential(MODEL_ACCOUNT, model)
        print(f"Preferred model saved: {model}")
        return 0

    config = load_config()
    if args.get_api_key:
        print("API key: configured (hidden)" if config.api_key else "API key: not configured")
    elif args.get_model_name:
        print(config.model)
    else:
        print("API key: configured (hidden)" if config.api_key else "API key: not configured")
        print(f"Model: {config.model}")
    return 0


def _handle_history(args: argparse.Namespace) -> int:
    files = list_messages()
    if args.list_history:
        if files:
            for path in files:
                print(path.name)
        else:
            print("No generated messages have been saved yet.")
        return 0

    if args.filename:
        sys.stdout.write(read_message(args.filename))
        return 0

    if args.all_history:
        if not files:
            print("No generated messages have been saved yet.")
            return 0
        for index, path in enumerate(files):
            if index:
                print()
            print(f"===== {path.name} =====")
            message = read_message(path.name)
            sys.stdout.write(message)
            if not message.endswith("\n"):
                print()
        return 0

    if args.previous:
        if not files:
            raise HistoryError("No generated commit messages are available yet.")
        sys.stdout.write(read_message(files[0].name))
        return 0

    args.command_parser.print_help()
    return 0


def _run_generation(args: argparse.Namespace) -> int:
    config = load_config(args.model)
    staged = get_staged_diff(config.timeout_s)
    if not staged.strip():
        print("No staged changes. Stage files with 'git add ...' or 'git add -p'.", file=sys.stderr)
        return 2

    prepared, _ = prepare_diff(staged, config.ignore_patterns, config.max_diff_chars)
    if not prepared.strip():
        print("The staged diff contains only ignored or binary files.", file=sys.stderr)
        return 2

    preview = None
    if args.include_unstaged_preview:
        unstaged = get_unstaged_preview(config.timeout_s)
        preview, _ = prepare_diff(unstaged, config.ignore_patterns, config.max_diff_chars)
        preview = preview or None
    client = GroqClient(config.api_key, config.model, config.timeout_s)
    raw = generate(client, prepared, args.hint, preview, config.max_diff_chars)
    draft = parse_commit(raw)
    save_message(draft.raw_text)
    print("\n" + draft.raw_text + "\n")

    if args.dry_run:
        return 0
    if args.copy:
        print("Copied to clipboard." if copy_text(draft.raw_text) else "Could not copy; message is shown above.")
        return 0
    if args.yes:
        print(commit_with_message(draft.raw_text, config.timeout_s))
        return 0
    return edit_and_confirm(draft.raw_text, config.timeout_s)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = _parse_args(parser, argv)
    try:
        if args.command is None:
            parser.print_help()
            return 0
        if args.command == "auth":
            return _handle_auth(args)
        if args.command == "log":
            return _handle_history(args)
        return _run_generation(args)
    except GitError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return exc.exit_code
    except (LLMError, CredentialStoreError, HistoryError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return getattr(exc, "exit_code", 3)
    except EditorError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nAborted.")
        return 0
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
