---
name: triangulated-adversarial-audit
description: A provider-neutral method for adversarial review of research claims with independent critics and a reproducible computation as the judge. Use when being right matters more than being fast.
---

# Triangulated adversarial audit

Use this skill when a research package, codebase, or set of claims needs independent challenge before it is submitted or shipped. Critics propose; a reproducible computation decides.

## Why it works

- **Different critics miss different things.** Reviewers built on different models or methods have blind spots that do not fully overlap. The union of their findings is more complete than any one list.
- **Authority does not settle a disagreement.** The harshest or most capable critic can still be wrong on a formula. When critics disagree, compute.
- **A wrong objection can still help.** Refuting it often forces a check that was missing.

## Roles

| Role | Does | Cannot do |
| --- | --- | --- |
| Conductor | Freezes the baseline, writes the charter, tracks findings, applies patches, decides when to stop | Overrule the arbiter by preference |
| Independent critics (two or more) | Inspect the same baseline separately and report findings with evidence | See each other's findings in the first pass |
| Verifier | Tries to refute each finding before it is accepted | Accept a finding it could not reproduce |
| Empirical arbiter | Runs a small calculation or test for each claim that can be falsified | Decide questions of framing or novelty |

## Protocol

1. **Freeze the baseline.** Record the exact commit or file set and list the claims under review.
2. **Write one charter** for all critics: scope, claims, what counts as a finding, and the evidence required. Ask critics to propose cuts as well as additions.
3. **Dispatch critics independently**, in parallel when possible. Do not share your own conclusion or another critic's findings.
4. **Classify** each finding as factual, numerical, implementation, exposition, or unresolved, and merge duplicates.
5. **Arbitrate.** Turn each disagreement and each claim the conclusions depend on into a falsifier: compute the quantity in two independent ways and compare within a tolerance chosen beforehand.
   - The arbiter confirms the finding: accept it, whoever objected.
   - The arbiter refutes it: reject it, whoever supported it.
   - The arbiter cannot decide: record the evidence, apply a stated editorial rule, and ask a person to confirm.
6. **Push incomplete answers further.** If a critic asserts a step, ask for the derivation. If it brackets a value, ask for the value. Do this before arbitration.
7. **Patch** only confirmed findings. Keep the diff, and record who was wrong and why.
8. **Audit the patched state again.** Patches introduce errors. Stop when a number of consecutive rounds fixed in advance, for example two, produce no new surviving finding.
9. **Hold at the gate.** Commit locally. Publishing, sending, or any other irreversible step needs separate approval.

## Finding record

For each item record the claim, critic, evidence, arbiter method, result, decision, patch, and verification command. A critic can be right for the wrong reason, so keep the arbiter's result separate from the critic's argument. See the [arbiter rubric](references/arbiter-rubric.md).

## Common failures

| Problem | Response |
| --- | --- |
| A critic returns nothing, or stops halfway | Resume or repeat that critic; do not count silence as agreement |
| A critic invents a formula or citation | Let the arbiter or the primary source decide, and record the refutation |
| Critics agree, but nobody computed anything | Agreement is not evidence; arbitrate the claims the conclusions depend on |
| The arbiter reuses the audited code path | Write a separate implementation or use an exact special case |
| The baseline changed during the audit | Freeze again and repeat the affected reviews |
| Findings never run out | Check whether new ones are only matters of taste, and apply the stopping rule |

## Output

Produce one document with a verdict for each claim, the critic that raised it, the arbiter's result, the overall judgement on readiness, and ranked next actions. Commit any arbiter script that settled an important claim.

## Scope and safety

Do not depend on one vendor, browser automation, or a personal account session. Confirm that you may share the material before giving it to an external critic; never include confidential reviews or unpublished third-party work without permission. Remove local paths, credentials, and private correspondence from reports before sharing them.
