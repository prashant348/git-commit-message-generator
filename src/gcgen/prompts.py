from dataclasses import dataclass
import re


@dataclass
class CommitDraft:
    commit_type: str
    scope: str | None
    subject: str
    body: str
    footer: str | None
    raw_text: str


SYSTEM_PROMPT = """You write concise, accurate Git commit messages.
Return only the commit message, with no markdown fences or commentary.
Use Conventional Commits: feat, fix, refactor, docs, test, chore, perf, build, or ci.
Format:
<type>(<scope>): <subject>

- <what changed>
- <why it changed>

BREAKING CHANGE: <details> (only if truly breaking)
Use imperative mood and keep the subject at or below 72 characters."""


def build_user_prompt(diff: str, hint: str | None = None, unstaged_preview: str | None = None) -> str:
    parts = [
        "Generate a Conventional Commit message for these staged changes. "
        "Consider every listed file and prioritize implementation behavior over documentation when describing the main change.\n\n"
        f"{diff}"
    ]
    if hint:
        parts.append(f"\n\nExtra context: {hint}")
    if unstaged_preview:
        parts.append(
            "\n\nUnstaged changes are preview-only and must NOT influence whether unstaged work is committed:\n"
            + unstaged_preview[:20000]
        )
    return "".join(parts)


def strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


def parse_commit(text: str) -> CommitDraft:
    raw = strip_fences(text).strip()
    lines = raw.splitlines()
    header = lines[0].strip() if lines else ""
    match = re.match(r"^(feat|fix|refactor|docs|test|chore|perf|build|ci)(?:\(([^\)]+)\))?:\s*(.+)$", header)
    if not match:
        header = f"chore: {header or 'update project files'}"
        match = re.match(r"^(feat|fix|refactor|docs|test|chore|perf|build|ci)(?:\(([^\)]+)\))?:\s*(.+)$", header)
    commit_type, scope, subject = match.groups()
    subject = subject[:72].rstrip()
    body_lines = [line for line in lines[1:] if not re.match(r"^BREAKING CHANGE:", line)]
    body = "\n".join(body_lines).strip()
    footer_match = re.search(r"(?m)^BREAKING CHANGE:\s*(.+)$", raw)
    footer = f"BREAKING CHANGE: {footer_match.group(1)}" if footer_match else None
    rendered = header if header else raw
    if subject and rendered.startswith(f"{commit_type}"):
        rendered = f"{commit_type}" + (f"({scope})" if scope else "") + f": {subject}"
    if body:
        rendered += "\n\n" + body
    if footer:
        rendered += "\n\n" + footer
    return CommitDraft(commit_type, scope, subject, body, footer, rendered)
