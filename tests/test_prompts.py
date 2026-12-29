from gcgen.prompts import parse_commit, strip_fences


def test_strip_fences():
    assert strip_fences("```text\nfeat: add it\n```") == "feat: add it"


def test_parse_multiline_commit():
    draft = parse_commit("feat(core): add parsing\n\n- Parse diffs\n- Improve accuracy\n\nBREAKING CHANGE: API changed")
    assert draft.commit_type == "feat"
    assert draft.scope == "core"
    assert draft.raw_text == "feat(core): add parsing\n\n- Parse diffs\n- Improve accuracy\n\nBREAKING CHANGE: API changed"
