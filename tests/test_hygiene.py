import re
import unittest
from pathlib import Path


ROOT = Path(__file__).parents[1]
SKIP_NAMES = {"__pycache__", ".git", ".venv", "build", "test_hygiene.py"}


class HygieneTests(unittest.TestCase):
    def files(self):
        for path in ROOT.rglob("*"):
            if path.is_file() and not any(part in SKIP_NAMES for part in path.parts):
                yield path

    def test_no_machine_local_paths_in_portable_files(self):
        pattern = re.compile(r"(?:/Users/|/home/|/root/|[A-Za-z]:\\Users\\)")
        for path in self.files():
            if path.suffix.lower() in {".py", ".md", ".toml", ".yml", ".yaml", ".cff", ".txt"}:
                self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")), path)

    def test_no_common_secret_shapes(self):
        patterns = [
            re.compile(r"(?:AKIA|ASIA)[A-Z0-9]{16}"),
            re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
            re.compile(r"(?:ghp|github_pat)_[A-Za-z0-9_]{20,}"),
        ]
        for path in self.files():
            if path.suffix.lower() in {".py", ".md", ".toml", ".yml", ".yaml", ".cff", ".txt"}:
                text = path.read_text(encoding="utf-8")
                for pattern in patterns:
                    self.assertIsNone(pattern.search(text), path)

    def test_skill_frontmatter_is_well_formed(self):
        for path in ROOT.glob("skills/*/SKILL.md"):
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertGreaterEqual(len(lines), 4, path)
            self.assertEqual(lines[0], "---", path)
            self.assertIn("---", lines[1:], path)
            self.assertTrue(any(line.startswith("name:") for line in lines), path)
            self.assertTrue(any(line.startswith("description:") for line in lines), path)

    def test_citation_metadata_is_present(self):
        text = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        self.assertIn("cff-version: 1.2.0", text)
        self.assertRegex(text, r"(?m)^title:\s+\S+")
        self.assertRegex(text, r"(?m)^version:\s+\S+")
        self.assertRegex(text, r"(?m)^license:\s+\S+")

    def test_versions_agree(self):
        version = re.search(r'__version__ = "([^"]+)"', (ROOT / "src/research_agent_skills/__init__.py").read_text(encoding="utf-8")).group(1)
        self.assertIn(f'version: "{version}"', (ROOT / "CITATION.cff").read_text(encoding="utf-8"))
        self.assertIn(f"## {version}\n", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
