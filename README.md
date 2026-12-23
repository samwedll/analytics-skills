# analytics-skills

**A Claude Code plugin that keeps AI analysis honest.** Twelve skills act as gates: before a headline number counts, Claude has to frame the question, log a prediction, and reconcile to the source. A local SQLite calibration database tracks every prediction against the actual result.

Used almost daily for real analysis inside a corporate network. The data is sensitive, so specifics stay private.

MIT · v0.5 · [Install](#installation)

> An agentic skills framework for analytical work. Methodology that keeps numbers rooted in truth.

A Claude Code plugin marketplace built in the spirit of [Superpowers](https://github.com/obra/superpowers) — but where Superpowers enforces software-development discipline (TDD, root-cause debugging, evidence over claims), `analytics-skills` enforces the analytical-work equivalents: framing the question, predicting before querying, reconciling to source, auditing confounds, walking the multiverse of analytical paths, and ensuring every number has a receipt.

## Why this exists

Analysis without methodology is storytelling. The story can be true or false; without methodology, you don't know which. LLMs make this worse: they emit plausible-sounding numbers fast, with clean narratives, and rarely log the choices they made along the way.

This framework exists to enforce the gates that humans skip and LLMs skip even more enthusiastically.

## The methodology shape

```
framing → discovery → planning → predict-then-query → execution
                                                          ↓
                              reconciling-to-source ← (when authoritative source exists)
                                                          ↓
                                          confound-audit + multiverse-analysis
                                                          ↓
                                                sensitivity-analysis
                                                          ↓
                                          analytical-self-review
                                                          ↓
                                                evidence-over-claims
                                                          ↓
                                                       writeup
```

Each arrow is a gate. You don't skip ahead. You don't parade ad-hoc work as rigorous.

## The twelve skills

| Skill | Role |
|---|---|
| `getting-started` | Bootstrap orchestrator |
| `framing-the-question` | Refuses to query until the question is operationalized, decision-anchored, falsifiable, and stakes-flagged |
| `data-discovery` | Schema, grain, freshness, provenance, hygiene before any plan |
| `analytical-planning` | Population, window, metric, segments, validation queries, confound list — written before SQL |
| `predict-then-query` | **Keystone.** Written prediction with reasoning before the headline query runs |
| `reconciling-to-source` | New query must tie out to authoritative source when one exists |
| `confound-audit` | Walk the confound checklist; rule each in or out with evidence |
| `multiverse-analysis` | Log every analyst choice; run plausible alternatives; flag fragile results |
| `sensitivity-analysis` | Identify which parameters move the answer enough to change the decision |
| `analytical-self-review` | Simpson's, base-rate, leakage, falsification, drift check |
| `evidence-over-claims` | Every number traces to a re-runnable artifact |
| `writing-analytical-skills` | Meta-skill for authoring new skills and vertical packs |

## Installation

```
# In Claude Code:
/plugin marketplace add samwedll/analytics-skills
/plugin install analytics-skills@analytics-skills
```

Then start any analytical conversation. The `getting-started` skill bootstraps automatically and routes you through the methodology.

## The methodology DB

A local SQLite database at `.analytics/methodology.db` (created on first use, see `plugins/analytics-skills/scripts/db.py`) turns the framework from a checklist into a learning system. It logs:

- **Predictions** — every predict-then-query call with predicted value, range, reasoning, confidence, actual, delta, and in-range flag. Builds an analyst calibration curve over time.
- **Path decisions** — every analyst choice with rationale, alternatives, and pre-specified vs. post-hoc tag. Forensic record of how the analysis was constructed.
- **Skill activations** — which skills triggered when. Used to evaluate the methodology itself.
- **Confound library** — domain-specific confounds learned and codified over time. Becomes a reusable, domain-specific asset.
- **Source-of-truth registry** — known authoritative numbers for automatic reconciliation.
- **Reconciliations** — every reconcile-to-source check with deltas.

After enough resolved predictions, `calibration_summary()` produces hit-rate-by-confidence-bin so an analyst can see whether their stated confidence is calibrated to actual outcomes.

## Vertical packs

The methodology layer is domain-agnostic. Domain-specific knowledge lives in *vertical packs* — separate plugins that depend on `analytics-skills` and add domain confounds, source-of-truth registries, and domain skills. Planned packs:

- `fintech-analytics` — ledger and settlement schema, regulatory-reporting source-of-truth registries, domain confounds (promo-credit inflation, chargeback timing, settlement-vs-ledger reconciliation), and skills like `settlement-reconciliation`
- More TBD as the framework matures

## Status

v0.5 — twelve skills, domain-generic; domain knowledge belongs in vertical packs. Release notes are in [CHANGELOG.md](CHANGELOG.md).

## Credit

Methodology shape modeled on [Jesse Vincent's Superpowers](https://github.com/obra/superpowers). The "skills as enforcement gates" pattern is theirs; this framework ports that pattern from software development to analytical work. The garden-of-forking-paths framing comes from Andrew Gelman.

## License

MIT.
