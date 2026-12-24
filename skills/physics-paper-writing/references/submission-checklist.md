# Submission checklist

- [ ] The title, abstract, first figure, and discussion carry the same central message.
- [ ] Every symbol and abbreviation is defined before use.
- [ ] Every number has a traceable source, its parameters nearby, and appropriate precision.
- [ ] Every claim has one status: proved, exact, asymptotic, numerical, or proposed.
- [ ] Captions stand alone and describe all panels and encodings.
- [ ] Citations support the exact claims where they appear, and no bibliography entry is unused.
- [ ] A marked-up copy has been read page by page when required.
- [ ] Quotations in the response letter match the revised manuscript verbatim.
- [ ] The use of generative tools is recorded and disclosed as the journal requires.
- [ ] The source tree, PDF metadata, link targets, fonts, and generated files contain no local paths or confidential material.

## Searches that find common problems

Run these on the LaTeX source, here called `paper.tex`. A hit is a prompt to look, not an error.

```bash
# symbols and capitalised abbreviations in the abstract
awk '/begin{abstract}/,/end{abstract}/' paper.tex | grep -oE '\$[^$]*\$|[A-Z]{3,}' | sort | uniq -c

# lines with two or more hedges
grep -noiwE 'may|might|could|appears?|suggests?|approximately|essentially' paper.tex | cut -d: -f1 | uniq -c | awk '$1 >= 2'

# inflated words
grep -niwE 'genuine|nontrivial|remarkabl[ey]|robust(ly)?|universal|rigorous|crucial(ly)?|importantly' paper.tex

# unresolved references in the log
grep -nE 'undefined|multiply defined' paper.log
```
