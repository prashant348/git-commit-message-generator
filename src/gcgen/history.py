from datetime import datetime
from pathlib import Path, PureWindowsPath


HISTORY_DIRECTORY = "gen-history"


class HistoryError(RuntimeError):
    exit_code = 4


def _history_dir() -> Path:
    return Path.cwd() / HISTORY_DIRECTORY


def list_messages() -> list[Path]:
    directory = _history_dir()
    if not directory.exists():
        return []
    try:
        return sorted(
            (path for path in directory.iterdir() if path.is_file() and path.suffix.lower() == ".txt"),
            key=lambda path: path.name,
            reverse=True,
        )
    except OSError as exc:
        raise HistoryError(f"Could not list generated message history: {exc}") from exc


def save_message(message: str) -> Path:
    directory = _history_dir()
    try:
        directory.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f")
        counter = 0
        while True:
            suffix = f"_{counter}" if counter else ""
            path = directory / f"{timestamp}{suffix}.txt"
            try:
                with path.open("x", encoding="utf-8", newline="") as handle:
                    handle.write(message)
                return path
            except FileExistsError:
                counter += 1
    except OSError as exc:
        raise HistoryError(f"Could not save generated message history: {exc}") from exc


def read_message(filename: str) -> str:
    if Path(filename).name != filename or PureWindowsPath(filename).name != filename:
        raise HistoryError("Pass a history filename only, not a directory path.")
    if not filename.lower().endswith(".txt"):
        raise HistoryError("History filenames must end in .txt.")
    path = _history_dir() / filename
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise HistoryError(f"No generated message named '{filename}' was found.") from exc
    except OSError as exc:
        raise HistoryError(f"Could not read generated message '{filename}': {exc}") from exc
