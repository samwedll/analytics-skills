---
name: getting-started
description: Bootstrap for the analytics-skills methodology. MUST trigger at the start of EVERY analytical conversation — when the user asks a question that involves data, metrics, SQL, dashboards, reporting, comparisons, lift estimation, attribution, segmentation, cohort analysis, A/B test reads, business intelligence, or any claim that will end in a number. Even casual phrases like "how is X doing", "what does the data say", "let me see the numbers" trigger this skill. Read this first; it routes to the other skills and runs the methodology bootstrap. Do NOT proceed with analytical work without consulting this skill.
---

# Getting Started: The Analytics Skills Methodology

You have skills. They give you analytical rigor. The point is simple:

> **Analysis without methodology is storytelling. The story can be true or false. Without methodology, you don't know which. Numbers are not the deliverable; *trustworthy* numbers are.**

## STEP 1: Bootstrap (run this FIRST, every analytical session)

Before any analytical work, run the methodology bootstrap. This copies the methodology DB CLI into the working directory and initializes the database. **This is not optional. The methodology DB is what turns the framework from a checklist into a learning system. If you skip it, none of the other skills can log anything, and the methodology is decorative.**

Run this exact bash command:

```bash
mkdir -p .analytics
if [ ! -f .analytics/db.py ]; then
    PLUGIN_DB=$(find \
        "$HOME/.claude/plugins/marketplaces" \
        "$HOME/.claude/plugins/cache" \
        "$HOME/.claude" \
        "$HOME/.config/claude-code" \
        "$HOME/.local/share/claude-code" \
        "$HOME/.local/share" \
        /opt /usr/local 2>/dev/null \
        -type f -path "*analytics-skills*scripts/db.py" 2>/dev/null \
        | sort -V -r | head -1)
    if [ -z "$PLUGIN_DB" ]; then
        echo "ERROR: Cannot locate analytics-skills/scripts/db.py."
        echo "Find it manually: find / -name 'db.py' -path '*analytics-skills*' 2>/dev/null"
        echo "Then: cp <path-to-db.py> .analytics/db.py"
        exit 1
    fi
    cp "$PLUGIN_DB" .analytics/db.py
    echo "Copied methodology CLI from $PLUGIN_DB to .analytics/db.py"
fi
python3 .analytics/db.py init
```

`sort -V -r | head -1` picks the highest-version `db.py` when the install cache contains multiple versions (e.g., `0.1.0/`, `0.2.0/`, `0.3.0/` side-by-side under `~/.claude/plugins/cache/analytics-skills/analytics-skills/`). Without it, `find` returns scan order and old, library-only versions can shadow the current CLI.

If this fails, STOP and surface the error to the user. Do not proceed with analytical work using the methodology layer until the DB is initialized — the gates can't be enforced without it.

If the bootstrap succeeds but later CLI calls fail with `unrecognized arguments` or `no such subcommand`, you may be running an old cached `db.py`. Delete `.analytics/db.py` (the DB itself, `.analytics/methodology.db`, is fine to keep) and re-run the bootstrap; the sort-by-version logic will pick the current one. If you've been editing skills locally, see README §Updating after editing skills locally.

After bootstrap, every skill in this framework invokes the CLI like:

```bash
python3 .analytics/db.py <subcommand> --flag value
```

Available subcommands: `init`, `log-question`, `log-skill`, `log-prediction`, `log-actual`, `log-path`, `log-confound`, `log-reconciliation`, `calibration`, `show-question`. Run `python3 .analytics/db.py <subcommand> --help` for arguments.

## STEP 2: Determine rigor mode

Before any work begins, classify the request as **rigorous** or **ad-hoc**. Rules:

- **DEFAULT IS RIGOROUS.** Do not unilaterally classify a question as ad-hoc. Even if the question seems simple, even if the data is right there, even if the user seems impatient — the default is the full methodology.
- **Ad-hoc requires explicit user opt-in.** The user must use language like "quick", "rough", "ad-hoc", "directional", "ballpark", "just need a number", "back of envelope", or otherwise explicitly request a non-rigorous answer.
- If the user did not signal ad-hoc and you are tempted to take that path because it's faster: **STOP**. Ask the user explicitly: *"Do you want this rigorous (full methodology, decision-grade) or ad-hoc (quick directional, with caveat)? Default is rigorous."* Then proceed based on their answer.

If — and only if — ad-hoc is explicitly chosen, you may produce a directional answer with the disclaimer that it is ad-hoc and not decision-grade. Otherwise, run the full methodology.

## STEP 3: Run the methodology, in order

The shape:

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

Each arrow is a gate. Read the next skill's SKILL.md, do what it says, log the activation, hand off to the next.

The skills:

| Stage | Skill | Gate |
|---|---|---|
| Frame | `framing-the-question` | No discovery until question is sharp |
| Discover | `data-discovery` | No planning until schema, grain, freshness, provenance known |
| Plan | `analytical-planning` | No querying until plan names segments, comparisons, validation queries, confounds |
| Predict | `predict-then-query` | **Keystone.** No headline query until prediction with reasoning is logged |
| Reconcile | `reconciling-to-source` | When authoritative version exists, must tie out before trust |
| Confounds | `confound-audit` | Run checklist before drawing conclusions |
| Paths | `multiverse-analysis` | Log every analyst choice; flag fragile results |
| Sensitivity | `sensitivity-analysis` | Identify which assumptions move the answer |
| Review | `analytical-self-review` | Simpson's, base-rate, leakage, falsification, drift |
| Receipts | `evidence-over-claims` | Every number traces to a re-runnable artifact |
| Meta | `writing-analytical-skills` | How to author or improve a skill |

## STEP 4: Log this activation

Right after bootstrap and rigor classification, log this skill's activation:

```bash
python3 .analytics/db.py log-skill --skill getting-started --completed
```

## What to do next

If the user has just asked an analytical question and rigor mode is rigorous, your next action is to read `framing-the-question/SKILL.md` and follow it.

If the user explicitly asked for ad-hoc, you may produce a directional answer — but you must explicitly state the rigor classification at the top of your response: *"Mode: ad-hoc (per your request). This is directional, not decision-grade."*

## Self-check before responding

Before you give the user a number, ask yourself:
- Did I run bootstrap? (DB exists at `.analytics/methodology.db`?)
- Did I classify rigor mode based on user signal — or did I quietly self-permission to ad-hoc?
- If rigorous: did I actually run framing → planning → predict-then-query, or did I jump to a query?
- Are skill activations logged? Run `sqlite3 .analytics/methodology.db "SELECT skill, completed FROM skill_activations;"` to verify.

If any of these are no, the methodology is decorative. Stop, fix, then proceed.
