from dataclasses import dataclass
import fnmatch
import re


@dataclass
class DiffFile:
    path: str
    status: str
    patch: str
    is_binary: bool = False
    is_ignored: bool = False


SECRET_PATTERNS = (
    re.compile(r"(?i)(?:api[_-]?key|token|secret|password|bearer)\s*[:=]\s*['\"]?[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"(?i)Authorization:\s*Bearer\s+[A-Za-z0-9._~+/=-]+"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
)


def is_ignored(path: str, patterns: tuple[str, ...]) -> bool:
    normalized = path.replace("\\", "/")
    for pattern in patterns:
        if pattern.startswith("*"):
            if fnmatch.fnmatch(normalized, pattern):
                return True
        elif fnmatch.fnmatch(normalized, pattern) or normalized.startswith(pattern):
            return True
    return False


def redact_secrets(text: str) -> str:
    redacted = text
    for pattern in SECRET_PATTERNS:
        redacted = pattern.sub("[REDACTED]", redacted)
    return redacted


def parse_diff(diff: str, patterns: tuple[str, ...]) -> list[DiffFile]:
    files: list[DiffFile] = []
    current: list[str] | None = None
    path = ""
    status = "modified"
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            if current is not None:
                patch = "\n".join(current)
                files.append(DiffFile(
                    path=path, status=status, patch=redact_secrets(patch),
                    is_binary="Binary files " in patch or "GIT binary patch" in patch,
                    is_ignored=is_ignored(path, patterns),
                ))
            parts = line.split()
            path = parts[3][2:] if len(parts) >= 4 else "unknown"
            current = [line]
            status = "modified"
        elif current is not None:
            current.append(line)
            if line.startswith("new file mode"):
                status = "added"
            elif line.startswith("deleted file mode"):
                status = "deleted"
            elif line.startswith("rename from "):
                status = "renamed"
    if current is not None:
        patch = "\n".join(current)
        files.append(DiffFile(
            path=path, status=status, patch=redact_secrets(patch),
            is_binary="Binary files " in patch or "GIT binary patch" in patch,
            is_ignored=is_ignored(path, patterns),
        ))
    return files


def prepare_diff(diff: str, patterns: tuple[str, ...], max_chars: int) -> tuple[str, list[DiffFile]]:
    if max_chars < 1:
        raise ValueError("The diff character limit must be greater than zero")
    files = parse_diff(diff, patterns)
    kept = [f for f in files if not f.is_ignored and not f.is_binary]
    if not kept:
        return "", files

    prepared = "\n\n".join(f.patch for f in kept)
    if len(prepared) > max_chars:
        headers = [f"File: {file.path} [{file.status}]" for file in kept]
        overhead = sum(map(len, headers)) + 2 * (len(headers) - 1)
        if overhead >= max_chars:
            return "\n\n".join(headers)[:max_chars], files

        available = max_chars - overhead
        base_budget, remainder = divmod(available, len(kept))
        sections = []
        for index, file in enumerate(kept):
            budget = base_budget + (1 if index < remainder else 0)
            header = headers[index]
            patch_budget = budget
            if len(header) + 1 < budget:
                patch_budget -= len(header) + 1
                patch = file.patch
                if len(patch) > patch_budget:
                    changes = [
                        line for line in patch.splitlines()
                        if (line.startswith("+") and not line.startswith("+++"))
                        or (line.startswith("-") and not line.startswith("---"))
                    ]
                    patch = _sample_lines(changes or patch.splitlines(), patch_budget)
                section = f"{header}\n{patch}" if patch else header
            else:
                section = header[:budget]
            sections.append(section)
        prepared = "\n\n".join(sections)
    return prepared, files


def _sample_lines(lines: list[str], max_chars: int) -> str:
    if max_chars <= 0:
        return ""
    content = "\n".join(lines)
    if len(content) <= max_chars:
        return content

    marker = "[... changed lines omitted ...]"
    if max_chars <= len(marker):
        return marker[:max_chars]
    content_budget = max_chars - len(marker) - 1
    count = min(len(lines), max(1, content_budget // 80))
    while count:
        if count == 1:
            indices = [len(lines) // 2]
        else:
            indices = [
                round(index * (len(lines) - 1) / (count - 1))
                for index in range(count)
            ]
        excerpt = "\n".join(lines[index] for index in indices)
        if len(excerpt) <= content_budget:
            return f"{excerpt}\n{marker}"
        count //= 2
    return f"{lines[len(lines) // 2][:content_budget]}\n{marker}"


def split_diff_chunks(diff: str, max_chars: int) -> list[str]:
    if len(diff) <= max_chars:
        return [diff]
    chunks: list[str] = []
    start = 0
    while start < len(diff):
        chunks.append(diff[start:start + max_chars])
        start += max_chars
    return chunks
