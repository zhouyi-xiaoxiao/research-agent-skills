"""Run every command in README.md, as written, in a fresh virtual environment.

The clone command is redirected to the local checkout, so the committed state
being tested is what gets installed. Usage: python tools/check_readme.py
"""

import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import venv

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/zhouyi-xiaoxiao/research-agent-skills"

sys.path.insert(0, str(ROOT / "tests"))
import pdf_samples  # noqa: E402


def commands():
    blocks = re.findall(r"^```bash\n(.*?)^```", (ROOT / "README.md").read_text(encoding="utf-8"), re.M | re.S)
    return [line for block in blocks for line in block.splitlines() if line.strip()]


def main():
    lines = commands()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        venv.create(root / "env", symlinks=os.name != "nt", with_pip=True)
        sample = root / "sample.pdf"
        sample.write_bytes(pdf_samples.write_compressed(pdf_samples.simple_objects(3, box="0 0 612 792")))
        script = ["set -e"]
        for number, line in enumerate(lines):
            if "input.pdf" in line and not any("input.pdf" in earlier for earlier in lines[:number]):
                script.append(f"cp '{sample}' input.pdf")
            script += [f"printf '$ %s\\n' '{line}'", line]
        script += ["test -s output_A4_blank_back_duplex_safe.pdf", "command -v skill-lint duplex-pad-pdf"]
        environment = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV")}
        environment.update(
            PATH=f"{root / 'env' / 'bin'}{os.pathsep}{environment['PATH']}",
            GIT_CONFIG_COUNT="1",
            GIT_CONFIG_KEY_0=f"url.{ROOT.as_uri()}.insteadOf",
            GIT_CONFIG_VALUE_0=URL,
            REQUIRE_PDF_JUDGES="1",
            PIP_NO_COMPILE="1",
            PYTHONDONTWRITEBYTECODE="1",
        )
        result = subprocess.run(["bash", "-c", "\n".join(script)], cwd=root, env=environment)
    print(f"{len(lines)} README commands:", "passed" if result.returncode == 0 else "FAILED", flush=True)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
