from setuptools import find_packages, setup


setup(
    name="research-agent-skills",
    version="0.1.0",
    package_dir={"": "src"},
    packages=find_packages("src"),
    entry_points={
        "console_scripts": [
            "skill-lint=research_agent_skills.cli:skill_lint_main",
            "duplex-pad-pdf=research_agent_skills.cli:duplex_pad_pdf_main",
        ]
    },
)
