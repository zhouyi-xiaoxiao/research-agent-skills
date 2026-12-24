# Arbiter rubric

| Verdict | Meaning | Required record |
| --- | --- | --- |
| Confirmed | The independent check reproduces the concern within its stated scope. | Inputs, method, output, and affected claim |
| Refuted | The independent check contradicts the concern. | Counterexample or computation and assumptions |
| Inconclusive | The question is editorial or the evidence cannot decide it. | Competing evidence and decision rule |

Choose tolerances before running a numerical check. Report assumptions, units, precision, and whether the check is exact, approximate, or empirical.

## Ways to build an independent check

- Evaluate a closed form against direct simulation or direct numerical solution.
- Compare a general result with a special case that can be solved by hand.
- Repeat a calculation at higher precision or finer resolution and confirm that it converges.
- Search for a counterexample at the edges of the claimed range.
- Recompute a quoted number from the archived data with newly written code.
