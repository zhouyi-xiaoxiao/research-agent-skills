# research-agent-skills

Three skills for research agents, and two small command-line tools that go with them. The skills are plain `SKILL.md` folders that work with tools supporting the Agent Skills layout. The command-line tools need Python 3.9 or newer and nothing else.

## Skills

- **physics-paper-writing**: drafting and revising physics and applied-mathematics manuscripts, from the one-sentence message to figures, equations, referee responses, and the upload package.
- **duplex-safe-pdf-printing**: preparing a PDF for a print queue that forces duplex, so that each page still comes out on its own sheet.
- **triangulated-adversarial-audit**: a review protocol in which independent critics raise findings and a reproducible computation settles disagreements.

## Install

```bash
git clone https://github.com/zhouyi-xiaoxiao/research-agent-skills
cd research-agent-skills
python3 -m pip install .
```

The package is not on PyPI. The project of the same name there is unrelated.

To use the skills, copy or link the folders under `skills/` into the skills directory of your agent.

## Command-line tools

### skill-lint

```bash
skill-lint skills/
```

Checks frontmatter, folder names, size limits, relative links, and machine-local paths. It prints one finding per line and exits with status 1 if there are any.

### duplex-pad-pdf

```bash
duplex-pad-pdf input.pdf --dry-run
duplex-pad-pdf input.pdf output_A4_blank_back_duplex_safe.pdf
```

Writes a new PDF with an empty page after every page. Every page of the result is A4 (595.28 by 841.89 points).

- Pages are centred. Larger pages are scaled down in proportion; smaller ones keep their size.
- Landscape pages are placed on a portrait sheet that carries a viewing rotation, so they still open as landscape.
- Text, fonts, and vector graphics are copied, not rasterized. Content outside the crop box stays hidden.
- Annotations marked for printing, such as stamps and filled form fields, are drawn into the page. Screen-only annotations are left out, and the tool says how many. Link borders are not drawn.
- Bookmarks, links, form interactivity, and document metadata are not carried over, because the result is meant for printing.

Before writing, the tool reads its own result back and checks page order, sheet size, blank reverse pages, and that page content and resources equal those in the source. `--dry-run` does all of this without writing.

PDFs with object streams, cross-reference streams, and incremental updates are supported. If a file cannot be converted faithfully, the tool gives the reason, exits with status 2, and writes nothing. This includes encrypted files, files with damaged cross-reference data, printable annotations without a stored appearance, and dynamic XFA forms. [Queue troubleshooting](skills/duplex-safe-pdf-printing/references/queue-troubleshooting.md) says what to do in each case.

## Development

```bash
python3 -m pip install ".[test]"
python3 -m unittest discover -s tests
python3 -m compileall -q src tests
```

The `test` extra installs pypdf and pypdfium2. The tests use them to compare each converted sample with its source, by extracted text and by rendered image. The tools themselves do not use them.

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and the [changelog](CHANGELOG.md).

## Citation and author

Citation metadata is in [CITATION.cff](CITATION.cff). Written by [Xiaoxiao Zhouyi](https://zhouyixiaoxiao.com/). Related projects: [tana-audit-harness](https://github.com/zhouyi-xiaoxiao/tana-audit-harness), [cascaded-bt-ucb-router](https://github.com/zhouyi-xiaoxiao/cascaded-bt-ucb-router), and [oss-portfolio-guardian](https://github.com/zhouyi-xiaoxiao/oss-portfolio-guardian).
