"""A small, dependency-free validator for Agent Skills directories."""

from __future__ import annotations

from dataclasses import dataclass
import re
from pathlib import Path
from typing import Iterable, List, Optional


MAX_LINES = 260
MAX_BYTES = 40_000
_LOCAL_PATH = re.compile(
    r"(?:/" + "Users/" + r"|/" + "home/" + r"|/" + "root/" + r"|[A-Za-z]:" + re.escape("\\") + "Users" + re.escape("\\") + r")"
)
_LINK = re.compile(r"!?(?:\[[^\]]*\])\(([^)]+)\)")


@dataclass(frozen=True)
class LintIssue:
    """One actionable validation finding."""

    path: Path
    message: str

    def __str__(self) -> str:
        return f"{self.path}: {self.message}"


def _frontmatter(text: str) -> tuple[Optional[dict[str, str]], Optional[str]]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, "missing YAML frontmatter opening marker"
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return None, "missing YAML frontmatter closing marker"
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            return None, "frontmatter line is not a key-value pair"
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        if not key or not value:
            return None, "frontmatter contains an empty key or value"
        fields[key] = value
    return fields, None


def _relative_links(text: str) -> Iterable[str]:
    for match in _LINK.finditer(text):
        target = match.group(1).strip().split("#", 1)[0].split("?", 1)[0]
        if target and not re.match(r"(?:[A-Za-z][A-Za-z0-9+.-]*:|//)", target):
            yield target


def lint_skill(skill_dir: Path, *, max_lines: int = MAX_LINES, max_bytes: int = MAX_BYTES) -> List[LintIssue]:
    """Validate one skill directory and return all findings."""

    skill_dir = Path(skill_dir)
    skill_file = skill_dir / "SKILL.md"
    issues: List[LintIssue] = []
    if not skill_dir.is_dir():
        return [LintIssue(skill_dir, "skill directory does not exist")]
    if not skill_file.is_file():
        return [LintIssue(skill_file, "missing SKILL.md")]
    raw = skill_file.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    fields, error = _frontmatter(text)
    if error:
        issues.append(LintIssue(skill_file, error))
    else:
        assert fields is not None
        if not fields.get("name"):
            issues.append(LintIssue(skill_file, "frontmatter requires name"))
        elif fields["name"] != skill_dir.name:
            issues.append(LintIssue(skill_file, "frontmatter name must match directory name"))
        if not fields.get("description"):
            issues.append(LintIssue(skill_file, "frontmatter requires description"))
    if len(text.splitlines()) > max_lines:
        issues.append(LintIssue(skill_file, f"line budget exceeded ({max_lines})"))
    if len(raw) > max_bytes:
        issues.append(LintIssue(skill_file, f"size budget exceeded ({max_bytes} bytes)"))
    if _LOCAL_PATH.search(text):
        issues.append(LintIssue(skill_file, "contains a machine-local path"))
    for target in _relative_links(text):
        if not (skill_file.parent / target).exists():
            issues.append(LintIssue(skill_file, f"broken relative link: {target}"))
    return issues


def lint_path(path: Path) -> List[LintIssue]:
    """Validate a skill directory or every immediate skill under a collection."""

    path = Path(path)
    if path.is_file() and path.name == "SKILL.md":
        return lint_skill(path.parent)
    if (path / "SKILL.md").is_file():
        return lint_skill(path)
    if not path.is_dir():
        return [LintIssue(path, "path does not exist")]
    issues: List[LintIssue] = []
    for child in sorted(path.iterdir()):
        if child.is_dir() and (child / "SKILL.md").exists():
            issues.extend(lint_skill(child))
    if not issues and not any(child.is_dir() for child in path.iterdir()):
        issues.append(LintIssue(path, "no skill directories found"))
    return issues
