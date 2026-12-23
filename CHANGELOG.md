# Changelog

## v0.5

Same twelve skills, now closing the **missing-adjacent-context** gap surfaced by the post-v0.4 dogfood. An analyst (or LLM session) framing a new question can be unaware that a sibling question — sitting in the same `.analytics/questions/` directory — already documents an intervention that will explain the new question's results. When that happens, `predict-then-query` predictions go OUT_OF_RANGE for a reason the framework could have known about up front. v0.5 adds two gates that close this loop:

- **`framing-the-question`** acquires an *Adjacent context check* section. After the four tests, the analyst must run a new `adjacent-questions` CLI command, review each surfaced sibling question, and either incorporate its findings as confounds or log a `context-check-dismissed` path-decision. Empty results also require a path-decision — the audit trail records the check itself, not just non-empty findings.
- **`predict-then-query`** acquires a *corrective context check* in its OUT_OF_RANGE branch. Before drilling into query-bug-vs-model-update, the skill re-runs the adjacency CLI and asks the user three concrete questions (active intervention? parallel analysis? pipeline change?), logging an `out-of-range-context-check` path-decision regardless of whether new context surfaces.
- **`db.py`** acquires the `adjacent-questions` CLI command. Scoring combines slug-token overlap (weight 3.0), decision-keyword overlap (2.0), in-flight status (1.5), and recency (1.0). Pure stdlib; tested via `test_db.py`.

Defense in depth: the preventive check at framing catches filesystem-discoverable context; the corrective check at OUT_OF_RANGE catches everything else.

## v0.4

Still in effect:

- Bootstrap picks the highest-version cached `db.py`; docs cover the `/plugin update` + `/reload-plugins` refresh ritual.
- `framing-the-question` working-assumption protocol, pre-aggregated source handling, and Revisions-log re-framing procedure.
- `data-discovery` sample-metric sanity check, "what NOT to look at" guard, and back-edge handoff to framing.
