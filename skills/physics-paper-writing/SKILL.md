---
name: physics-paper-writing
description: Rules for drafting, revising, and auditing physics and applied-mathematics manuscripts, including abstracts, introductions, figures, equations, and referee responses. Use before any submission or resubmission.
---

# Physics paper writing

Use this skill when drafting, revising, or auditing a physics or applied-mathematics article or a response letter. A correct paper can still fail because nobody can follow it. The goal is that a reader can identify the model, the question, the evidence, and the scope without reconstructing the project history.

## 1. Failure patterns to watch for

1. **Audit accretion.** Each review round adds a qualifier, a digit, or a caveat, and nothing is removed. Every round must also delete; a fix that adds words should remove more.
2. **Writing to defend instead of to explain.** Precision belongs in tables and appendices. The main text carries the message.
3. **Borrowed templates.** A numbered list of contributions and a detached related-work block are conventions of other fields. In a physics article, weave related work into the introduction.
4. **Scope creep for significance.** A general section with no figure and no link back to the main model weakens the paper. If it fails the deletion test in section 5, it belongs elsewhere.
5. **Title and headline mismatch.** The title must name what the headline figure shows.
6. **Slogans instead of findings.** State exactly what was shown, not a memorable generalization of it.
7. **Misframed validation.** An exact representation cannot produce an artefact. Name the real risks: truncation, discretization, finite size, idealization.
8. **Missing provenance.** A number hard-coded in a script needs its origin stated in the paper.
9. **Rewrites that introduce errors.** Check every new explanatory sentence numerically, as you would an equation. Test a claim about what an observable can detect against the cheapest competing observable.
10. **Citations that drift.** After rewriting a sentence that carries citations, re-read each cited abstract against the new sentence. Cite a paper only for what it shows.
11. **Worked examples that ignore their own parameters.** Evaluate an example with the model that matches its stated parameters, from start to finish.
12. **Counterfactual and causal glosses.** "Without this term the threshold would stay at ..." is a claim. State what was computed.
13. **Unstated parameters.** Every quoted number carries, in the same sentence or paragraph, the parameters needed to recompute it.

## 2. Before drafting

- Write the message in one sentence without symbols. It should appear, nearly verbatim, in the abstract, at the end of the introduction, and at the start of the discussion.
- Outline around figures. The first figure shows the model and what the key observable looks like.
- Keep a terminology ledger with one name per object. Avoid synonyms, and retire coined terms used fewer than three times.
- Order by logic, not by project history. Put the main result and its physical explanation in the main text; put proofs, cutoffs, fit windows, and tolerances in appendices or a table.

## 3. Title and abstract

- The title names the single central finding, without value words such as "genuine" or "universal" and without coined terms.
- The first sentence of the abstract gives the model in plain words. Then come the question, one main result with its support, and the context.
- Aim for 150–250 words in one paragraph, with at most two or three numbers and at most one symbol. Define any abbreviation. Leave out method certification, trial counts, and side results. Check the journal's own limits.

## 4. Introduction

- Follow context, gap, answer, roadmap. The first paragraph states the model and the question, and no technical term appears before the model does.
- Attach each citation to the claim it supports. Give each key comparison one sentence: there the control parameter is X, here it is Y.
- Describe a phenomenon in words before naming it.
- Avoid enumerated contributions, "we are careful to", and lists of priority claims.
- End with a roadmap that gives each section one verb.

## 5. Body

- The first sentence of a section states its purpose or finding, and the last states its conclusion. Headings are findings or precise noun phrases.
- **Deletion test:** if removing a subsection leaves every claim in the title and abstract supported, move it to an appendix or cut it.
- State the standard construction plainly before the model-specific twist. Define every object by what it does, and make every dependence explicit.
- Explain each headline law physically: a scaling argument, dimensionless groups with a stated meaning, limiting cases, and a crude estimate that lands close to the result.
- Give each claim exactly one status: proved, exact closed form, asymptotic, numerical with stated accuracy, or proposed. Do not stack hedges. State scope limits once, positively.
- Use at most two numbers per sentence outside parameter lists. Quote three or four significant digits in the text and full precision in a table. Every number traces to a script and an output file.
- A validation section says what could go wrong and how each check addresses it.
- Label a proposal as a proposal in its first sentence.
- Make each statement in one place. If a corollary appears in several sections, keep the informative copy.

## 6. Figures, captions, and equations

- The first sentence of a caption gives the point of the figure. Then define every symbol, curve, panel, and parameter so that the caption stands alone.
- Artwork carries labels and symbols; captions and tables carry values. A number printed in both places will drift. Define every legend entry in the caption, and do not print claims inside the artwork.
- Use a colour-blind-safe palette together with line styles, embedded fonts without Type 3 (`pdf.fonttype: 42` in Matplotlib), and text of at least 6 pt at print size.
- Shade or label whole regions. A region that stops where the data stop misleads readers.
- Number and punctuate displayed equations as prose. Refer to them by phrase and number. Use one symbol per object, and drop symbols used only once.

## 7. Referee responses

- Open with an overview for the editor, at most one page, that ties the structural changes to the editor's concern.
- Quote every point and split compound ones. Start each reply with a direct answer, then quote the new text and give its location.
- Accept responsibility for unclear presentation. Rebut only with evidence and a concrete change.
- Check by script that every quoted "new text" matches the manuscript verbatim. Check every "previously X, now Y" statement against the original version.
- Supply what the journal asks for, usually a clean copy, a marked-up copy, and a list of changes. Regenerate page and reference counts when packaging.
- Open the marked-up PDF and read it page by page. `latexdiff` output can contain unresolved references, a scrambled bibliography, or overprinted tables. Accept it only with no "??", no undefined or duplicate labels, and the same equation numbers as the clean copy.
- If the letter imports references from the manuscript with `xr`, load `hyperref` with `hidelinks,draft`. Otherwise imported references can become links to a local build path.

## 8. Tool use and confidentiality

- Read the target journal's current policy on generative tools and follow it. Keep a record of what each tool did and how the authors verified it, so that disclosure is accurate.
- Never give referee reports or other peer-review material to a service that the journal's policy does not allow.
- Tell automated reviewers to cut as well as to add.

## 9. Review before submission

Run independent reviews of the full draft. A second reviewer must reproduce each quotation and recompute each number before a fix is accepted.

1. A simulated referee: is every comment addressed in the manuscript itself?
2. A reader from another field: can they state the model, the question, and the answer from the title, abstract, and first caption?
3. Numbers and equations: is every number traced, and every change of notation rechecked?
4. Physics: does an independent calculation support every new claim?
5. Journal style and LaTeX.
6. Removal and consistent terminology.
7. Bibliography: every entry against its DOI record, and every citation against its claim.
8. The upload package: marked-up PDF, metadata, fonts, logs, and the cover letter as pasted.

Any edit made after a review round gets its own review limited to the change. After cutting text, check that every citation has a bibliography entry and every entry is cited. Apply many edits in small batches, locate each by its quoted text because line numbers move, and compile after each batch.

Finish with the [submission checklist](references/submission-checklist.md), which includes search commands for common wording problems.
