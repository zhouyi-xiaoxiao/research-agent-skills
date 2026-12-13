---
name: triangulated-adversarial-audit
description: A provider-neutral method for adversarial review of research claims with independent evidence and an empirical arbiter.
---

# Triangulated adversarial audit

Use this skill when correctness matters more than speed and a research package, codebase, or claim set needs independent challenge. The method separates criticism from authority and resolves falsifiable disagreements with a reproducible computation.

## Roles

- **Conductor** freezes the baseline, defines the audit charter, tracks findings, and decides when the review is dry.
- **Heterogeneous critics** inspect the same baseline independently. Use different reasoning styles or implementations when practical.
- **Empirical arbiter** runs a small, reproducible check for every disagreement that can be falsified. The computation decides the claim.
- **Synthesizer** records surviving findings, rejected objections, evidence, and the changes applied.

## Protocol

1. Freeze the exact commit or file set and write the claims under review.
2. Dispatch independent critics with the same charter. Do not reveal one critic's findings to another during the first pass.
3. Classify each finding as factual, numerical, implementation, exposition, or unresolved.
4. Turn each factual or numerical disagreement into a falsifier. Prefer an independent code path, a small exact calculation, or a held-out example.
5. Accept a finding when the arbiter confirms it. Reject it when the arbiter refutes it. For framing questions that cannot be computed, record the evidence and use a stated editorial decision rule.
6. Patch only confirmed or clearly supported findings. Keep a baseline diff and preserve reproducibility.
7. Re-audit the patched state. Continue until consecutive rounds produce no new surviving finding.
8. Commit locally and treat publication or other irreversible actions as a separate approval gate.

## Finding record

For each item record the claim, critic, evidence, arbiter method, result, decision, patch, and verification command. Distinguish a model's suggestion from an independently established fact. A critic can be right for the wrong reason, so preserve the arbiter result and reasoning separately.

## Scope and safety

Keep the audit provider-neutral. Do not depend on browser automation, account sessions, or a particular vendor. Do not include confidential source material in an external audit. Store generated reports with the audited baseline and remove local paths, credentials, and private correspondence before sharing.
