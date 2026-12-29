from gcgen.diff_filter import parse_diff, prepare_diff, redact_secrets, is_ignored


def test_secret_redaction():
    text = "api_key=ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    assert "[REDACTED]" in redact_secrets(text)


def test_ignore_lockfile():
    assert is_ignored("package-lock.json", ("package-lock.json", "*.lock"))


def test_parse_diff_status():
    diff = "diff --git a/src/app.py b/src/app.py\nnew file mode 100644\n"
    files = parse_diff(diff, ())
    assert files[0].path == "src/app.py"
    assert files[0].status == "added"


def test_prepare_diff_preserves_context_from_later_files_within_budget():
    docs = "\n".join(f"+documentation line {index} " + ("x" * 80) for index in range(80))
    diff = (
        "diff --git a/README.md b/README.md\n"
        "--- a/README.md\n+++ b/README.md\n@@ -1 +1,80 @@\n"
        f"{docs}\n"
        "diff --git a/src/app.py b/src/app.py\n"
        "--- a/src/app.py\n+++ b/src/app.py\n@@ -0,0 +1,2 @@\n"
        "+def implement_business_logic():\n+    return 'implemented'\n"
    )

    prepared, _ = prepare_diff(diff, (), 600)

    assert len(prepared) <= 600
    assert "README.md" in prepared
    assert "src/app.py" in prepared
    assert "def implement_business_logic" in prepared


def test_prepare_diff_does_not_restore_ignored_files():
    diff = (
        "diff --git a/yarn.lock b/yarn.lock\n"
        "--- a/yarn.lock\n+++ b/yarn.lock\n@@ -1 +1 @@\n"
        "-old\n+new\n"
    )

    prepared, _ = prepare_diff(diff, ("yarn.lock",), 1000)

    assert prepared == ""
