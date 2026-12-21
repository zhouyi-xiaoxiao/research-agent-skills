# research-agent-skills

Portable, dependency-free skills and checks for research agents. The collection is designed for an Agent Skills directory and works with tools that discover a `SKILL.md` folder, including common coding assistants.

## Included skills

- **physics-paper-writing** helps turn a physics or applied-mathematics project into a readable manuscript. It covers message-first structure, traceable numbers, figure captions, equations, referee responses, and final package review.
- **duplex-safe-pdf-printing** prepares an A4 PDF for a queue that may force duplex printing. Each content page is followed by an empty reverse page.
- **triangulated-adversarial-audit** gives a provider-neutral protocol for independent critics, reproducible empirical arbitration, patching, and convergence.

The skills are guidance files. They contain no provider-specific automation and no network requirement.

## Install

The recommended development install is editable and uses only the Python standard library.

```bash
python3 -m pip install -e .
skill-lint skills/
duplex-pad-pdf input.pdf output_A4_blank_back_duplex_safe.pdf
```

To use the skills with an Agent Skills implementation, copy or link the three directories under the implementation's skills directory. Compatible agent hosts can then discover each `SKILL.md` using their normal skill-loading rules. The repository also remains useful as a standalone reference collection.

## CLI tools

`skill-lint PATH ...` checks frontmatter, directory names, size budgets, relative links, and machine-local paths. It exits nonzero with one finding per line.

`duplex-pad-pdf INPUT OUTPUT` writes a blank-page-interleaved PDF using a standard-library implementation for ordinary indirect-object PDFs. It normalizes page media boxes to A4 and leaves the input unchanged. Use `--dry-run` to inspect the selected backend and page counts. Complex, encrypted, or compressed PDFs are reported so an optional PDF backend can be used deliberately.

## Development

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q src tests
```

The project targets Python 3.9 and newer, uses a `src` layout, and has no runtime dependencies.

## Security and contributions

See [SECURITY.md](SECURITY.md) and [CONTRIBUTING.md](CONTRIBUTING.md). Please keep examples portable and remove credentials, private correspondence, and machine-specific paths from issues and patches.

## Citation

The repository includes a machine-readable [CITATION.cff](CITATION.cff). Cite the release when the skills or validator inform published work.

## Related Repositories & Author

Created by [Xiaoxiao Zhouyi](https://zhouyixiaoxiao.com/). Related work includes [tana-audit-harness](https://github.com/zhouyi-xiaoxiao/tana-audit-harness), [cascaded-bt-ucb-router](https://github.com/zhouyi-xiaoxiao/cascaded-bt-ucb-router), and [oss-portfolio-guardian](https://github.com/zhouyi-xiaoxiao/oss-portfolio-guardian).
