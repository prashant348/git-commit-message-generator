from gcgen.history import HistoryError, list_messages, read_message, save_message


def test_saves_and_reads_messages_newest_first(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    older = save_message("feat: first")
    newer = save_message("fix: second")

    assert read_message(older.name) == "feat: first"
    assert read_message(newer.name) == "fix: second"
    assert list_messages() == [newer, older]


def test_history_rejects_paths_outside_history(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    try:
        read_message("../secret.txt")
    except HistoryError as exc:
        assert "filename only" in str(exc)
    else:
        raise AssertionError("Path traversal should be rejected")


def test_history_lists_empty_when_directory_has_not_been_created(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    assert list_messages() == []
