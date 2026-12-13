import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from research_agent_skills.skill_lint import lint_path, lint_skill


VALID = """---\nname: demo-skill\ndescription: A useful portable skill.\n---\n\n# Demo\n\nSee [the note](references/note.md).\n"""


class SkillLintTests(unittest.TestCase):
    def make_skill(self, root: Path, name: str = "demo-skill", text: str = VALID) -> Path:
        folder = root / name
        (folder / "references").mkdir(parents=True)
        (folder / "SKILL.md").write_text(text, encoding="utf-8")
        (folder / "references" / "note.md").write_text("A note.\n", encoding="utf-8")
        return folder

    def test_shipped_skills_pass(self):
        root = Path(__file__).parents[1] / "skills"
        self.assertEqual(lint_path(root), [])

    def test_valid_skill_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(lint_skill(self.make_skill(Path(directory))), [])

    def test_missing_frontmatter(self):
        with tempfile.TemporaryDirectory() as directory:
            issues = lint_skill(self.make_skill(Path(directory), text="# no frontmatter\n"))
            self.assertTrue(any("frontmatter" in issue.message for issue in issues))

    def test_missing_closing_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            text = "---\nname: demo-skill\ndescription: x\n"
            issues = lint_skill(self.make_skill(Path(directory), text=text))
            self.assertTrue(any("closing" in issue.message for issue in issues))

    def test_name_must_match_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            text = VALID.replace("name: demo-skill", "name: another")
            issues = lint_skill(self.make_skill(Path(directory), text=text))
            self.assertTrue(any("match directory" in issue.message for issue in issues))

    def test_description_required(self):
        with tempfile.TemporaryDirectory() as directory:
            text = VALID.replace("description: A useful portable skill.\n", "")
            issues = lint_skill(self.make_skill(Path(directory), text=text))
            self.assertTrue(any("description" in issue.message for issue in issues))

    def test_broken_link(self):
        with tempfile.TemporaryDirectory() as directory:
            text = VALID.replace("references/note.md", "references/missing.md")
            issues = lint_skill(self.make_skill(Path(directory), text=text))
            self.assertTrue(any("broken relative link" in issue.message for issue in issues))

    def test_absolute_link_is_checked_as_local_path(self):
        with tempfile.TemporaryDirectory() as directory:
            local_fragment = "/" + "Users/example"
            text = VALID.replace("See [the note]", "See " + local_fragment + " [the note]")
            issues = lint_skill(self.make_skill(Path(directory), text=text))
            self.assertTrue(any("machine-local" in issue.message for issue in issues))

    def test_line_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            text = VALID + "\n".join("x" for _ in range(10)) + "\n"
            issues = lint_skill(self.make_skill(Path(directory), text=text), max_lines=8)
            self.assertTrue(any("line budget" in issue.message for issue in issues))

    def test_size_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            text = VALID + "x" * 100
            issues = lint_skill(self.make_skill(Path(directory), text=text), max_bytes=20)
            self.assertTrue(any("size budget" in issue.message for issue in issues))

    def test_file_and_empty_collection_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertTrue(lint_path(root / "missing"))
            self.assertTrue(lint_path(root))


if __name__ == "__main__":
    unittest.main()
