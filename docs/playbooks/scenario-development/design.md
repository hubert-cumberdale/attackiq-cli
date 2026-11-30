# Design before coding

Turn an objective into a contract that another engineer can review without running anything.
For this course, the objective is to exercise a harmless local behavior and record exact evidence.
In an authorized lab, you can also ask whether a specific sensor recorded that behavior.

## Write the contract

| Question | Local canary example |
| --- | --- |
| Objective | Write, read, and remove a known marker |
| Prerequisites | Writable temporary directory; permitted local execution |
| Inputs | A short validated label, never an arbitrary path |
| Preflight | Reject malformed labels before allocating a workspace |
| Action | Write 18 fixed bytes inside a newly owned directory |
| Observable evidence | Exact byte comparison and byte count |
| Success criterion | Exact match and completed cleanup |
| Cleanup | Remove only the workspace created by this execution |
| Interpretation limit | Confirms this local operation; does not prove detection, exploitation, or prevention |

Keep the lab hypothesis separate: name the sensor, expected event fields, time window, and
independent evidence source. A scenario's own success flag cannot prove that another system
detected it. For an attack-type scenario the platform's passed/failed verdict is framed from the
defender's perspective; a successful critical action can produce a failed defense verdict.
Inspect phase outcomes and the scenario type rather than equating a UI label with Python `True`.

## Choose your next step

- Need to learn Python and filesystem lifecycle? Build the [local canary](local-canary.md).
- Already understand local cleanup? Compare [HTTP failure categories](bounded-http.md).
- Need dependent phases and result aggregation? Study the [multi-phase example](multi-phase.md).

<details markdown="1">
<summary>Exercise: improve a vague objective</summary>

Rewrite: "Check that security works." Include a permitted behavior, prerequisites, expected
evidence, cleanup, and a statement of what your result cannot establish.

</details>

<details markdown="1">
<summary>One possible solution</summary>

"On an approved disposable agent, write and read the fixed course marker in an owned temporary
directory, then remove that directory. Record the byte count and exact-match result. Correlate
the run window with the named filesystem sensor. A matching marker proves the local write/read;
only independent sensor evidence supports a detection claim. An absent event alone does not
prove prevention."

</details>

## Review before implementation

- [ ] The action is authorized for the intended environment.
- [ ] Inputs have explicit types, ranges, and allowed values.
- [ ] Success depends on observable evidence with a narrow interpretation.
- [ ] Dependent work is skipped after prerequisite failure.
- [ ] Every artifact has an owner and a cleanup rule.
- [ ] Failures and logs cannot expose credentials or response contents.

**Next:** [Local canary](local-canary.md). [Return to course](index.md).
