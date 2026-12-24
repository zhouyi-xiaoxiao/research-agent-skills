# Contributing

1. Create a focused branch from `main`.
2. Keep runtime code within the Python standard library and support Python 3.9 or newer. Test-only dependencies go in the `test` extra.
3. Add or update unit tests for behavior and portability.
4. Run the tests, `skill-lint skills/`, and `python tools/check_readme.py` locally. The README check tests the committed state.
5. Keep skills concise, provider-neutral, and free of credentials, private correspondence, and machine-specific paths.
6. Explain compatibility decisions and limitations in the pull request.

A change to the PDF tool needs a synthetic sample in `tests/pdf_samples.py`. Do not add real documents.

New skills should include a valid `SKILL.md` frontmatter block and keep referenced files inside the skill directory.
