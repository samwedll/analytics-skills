"""Methodology DB for analytics-skills.

This module is BOTH a library (importable functions) AND a CLI (invocable via
bash). Skills should use the CLI form to eliminate Python import-path concerns.

CLI usage from skills:
    python3 .analytics/db.py init
    python3 .analytics/db.py log-question --slug X --stakes medium --decision Y \\
        --falsifying "<2% lift" "outlier-driven"
    python3 .analytics/db.py log-prediction --question-slug X \\
        --predicted 14.0 --range-low 8.0 --range-high 22.0 \\
        --reasoning "..." --confidence 0.6
    python3 .analytics/db.py log-actual --prediction-id 1 --actual 16.3
    python3 .analytics/db.py calibration

The DB lives at .analytics/methodology.db relative to the current directory.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DB_DIR = Path(os.environ.get("ANALYTICS_SKILLS_DIR", ".analytics"))
DB_PATH = DB_DIR / "methodology.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    stakes TEXT NOT NULL CHECK (stakes IN ('low','medium','high')),
    decision TEXT NOT NULL,
    falsifying TEXT,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS skill_activations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    skill TEXT NOT NULL,
    question_id INTEGER REFERENCES questions(id),
    activated_at TEXT NOT NULL DEFAULT (datetime('now')),
    completed_at TEXT,
    completed INTEGER NOT NULL DEFAULT 0,
    notes TEXT
);
CREATE TABLE IF NOT EXISTS predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL REFERENCES questions(id),
    skill TEXT NOT NULL,
    predicted_value REAL,
    range_low REAL,
    range_high REAL,
    reasoning TEXT NOT NULL,
    confidence REAL CHECK (confidence BETWEEN 0 AND 1),
    surprise_condition TEXT,
    actual_value REAL,
    delta REAL,
    in_range INTEGER,
    actual_notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    resolved_at TEXT
);
CREATE TABLE IF NOT EXISTS path_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL REFERENCES questions(id),
    decision_type TEXT NOT NULL,
    chosen TEXT NOT NULL,
    alternatives TEXT,
    rationale TEXT NOT NULL,
    pre_specified INTEGER NOT NULL,
    multiverse_run INTEGER NOT NULL DEFAULT 0,
    fragility_note TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS confound_library (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    detection_pattern TEXT,
    mitigation TEXT,
    times_observed INTEGER NOT NULL DEFAULT 1,
    last_observed TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (domain, name)
);
CREATE TABLE IF NOT EXISTS source_of_truth (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    metric TEXT NOT NULL UNIQUE,
    authoritative_source TEXT NOT NULL,
    grain TEXT NOT NULL,
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS reconciliations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL REFERENCES questions(id),
    metric TEXT NOT NULL,
    grain TEXT NOT NULL,
    new_query_value REAL,
    source_value REAL,
    variance REAL,
    variance_explained TEXT,
    passed INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_predictions_q ON predictions(question_id);
CREATE INDEX IF NOT EXISTS idx_path_q ON path_decisions(question_id);
CREATE INDEX IF NOT EXISTS idx_skill_q ON skill_activations(question_id);
"""


def _ensure_db():
    DB_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(SCHEMA)


@contextmanager
def connect():
    _ensure_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _resolve_qid(conn, slug, qid):
    if qid is not None:
        return qid
    if not slug:
        raise ValueError("Either --question-slug or --question-id required")
    row = conn.execute("SELECT id FROM questions WHERE slug=?", (slug,)).fetchone()
    if not row:
        raise ValueError(f"No question with slug={slug!r}; run log-question first")
    return row["id"]


def _emit(d):
    print(json.dumps(d, default=str, indent=2))


# ---------- library API ----------

def log_question(slug, stakes, decision, falsifying_conditions=None, notes=None):
    falsifying = json.dumps(list(falsifying_conditions or []))
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO questions (slug,stakes,decision,falsifying,notes) VALUES (?,?,?,?,?)",
            (slug, stakes, decision, falsifying, notes),
        )
        return cur.lastrowid


def log_skill_activation(skill, question_id=None, completed=False, notes=None):
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO skill_activations (skill,question_id,completed,completed_at,notes) "
            "VALUES (?,?,?,?,?)",
            (skill, question_id, int(completed), _now() if completed else None, notes),
        )
        return cur.lastrowid


def log_prediction(question_id, skill, predicted_value, range_low, range_high,
                   reasoning, confidence, surprise_condition=None):
    if not (0 <= confidence <= 1):
        raise ValueError("confidence must be 0..1")
    if not (range_low <= predicted_value <= range_high):
        raise ValueError("predicted_value must be inside [range_low, range_high]")
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO predictions (question_id,skill,predicted_value,range_low,range_high,"
            "reasoning,confidence,surprise_condition) VALUES (?,?,?,?,?,?,?,?)",
            (question_id, skill, predicted_value, range_low, range_high,
             reasoning, confidence, surprise_condition),
        )
        return cur.lastrowid


def log_actual(prediction_id, actual_value, notes=None):
    with connect() as conn:
        row = conn.execute(
            "SELECT predicted_value,range_low,range_high FROM predictions WHERE id=?",
            (prediction_id,),
        ).fetchone()
        if not row:
            raise ValueError(f"prediction {prediction_id} not found")
        delta = actual_value - row["predicted_value"]
        in_range = int(row["range_low"] <= actual_value <= row["range_high"])
        conn.execute(
            "UPDATE predictions SET actual_value=?,delta=?,in_range=?,actual_notes=?,resolved_at=? "
            "WHERE id=?",
            (actual_value, delta, in_range, notes, _now(), prediction_id),
        )
        return {"delta": delta, "in_range": bool(in_range)}


def calibration_summary(min_predictions=5):
    with connect() as conn:
        rows = conn.execute(
            "SELECT confidence,in_range FROM predictions WHERE resolved_at IS NOT NULL"
        ).fetchall()
    if len(rows) < min_predictions:
        return {"n": len(rows), "ready": False,
                "message": f"Need at least {min_predictions} resolved predictions"}
    bins = {0.0: [], 0.2: [], 0.4: [], 0.6: [], 0.8: []}
    for r in rows:
        floor = min(0.8, max(0.0, int(r["confidence"] * 5) / 5))
        bins[floor].append(r["in_range"])
    summary = {}
    for floor, hits in bins.items():
        if hits:
            summary[f"{floor:.1f}-{floor+0.2:.1f}"] = {
                "n": len(hits), "hit_rate": sum(hits) / len(hits),
                "expected": floor + 0.1,
            }
    return {"n": len(rows), "ready": True, "bins": summary}


SLUG_STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "into", "via", "per",
    "vs", "versus",
    "jan", "feb", "mar", "apr", "may", "jun",
    "jul", "aug", "sep", "oct", "nov", "dec",
    "analysis", "question", "report",
})

DECISION_STOPWORDS = SLUG_STOPWORDS | frozenset({
    "are", "was", "were", "been", "being",
    "this", "that", "these", "those", "they", "them", "their",
    "has", "have", "had", "does", "did",
    "will", "would", "should", "could", "can", "may", "might", "must",
    "whether", "then", "than", "between", "about", "over", "under",
    "after", "before", "when", "while", "where", "what", "which", "who", "why", "how",
    "one", "two", "three", "first", "second", "third",
    "just", "also", "only", "still", "now", "here", "there",
    "any", "all", "not", "yes", "another", "other", "such",
    "its", "his", "her",
})


def _tokenize_slug(slug):
    raw = re.split(r"[-_]+", (slug or "").lower())
    return frozenset(
        t for t in raw
        if len(t) >= 3 and not t.isdigit() and t not in SLUG_STOPWORDS
    )


def _tokenize_decision(text):
    raw = re.split(r"[^a-z0-9]+", (text or "").lower())
    return frozenset(
        t for t in raw
        if len(t) >= 3 and not t.isdigit() and t not in DECISION_STOPWORDS
    )


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _parse_dt(s):
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def adjacent_questions(slug, top=5, min_score=1.0, now=None,
                       slug_weight=3.0, decision_weight=2.0,
                       in_flight_weight=1.5, recency_weight=1.0,
                       recency_window_days=90, in_flight_window_days=14):
    """Find questions adjacent to <slug> by slug-token overlap, decision-keyword overlap,
    recency, and in-flight status. Returns list of dicts sorted by score desc; excludes
    <slug> itself. The input slug need not exist in the DB yet (framing-time use case)."""
    if now is None:
        now = datetime.now(timezone.utc)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    input_slug_tokens = _tokenize_slug(slug)
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, slug, decision, created_at FROM questions"
        ).fetchall()
        input_row = next((r for r in rows if r["slug"] == slug), None)
        input_decision_tokens = (
            _tokenize_decision(input_row["decision"]) if input_row else frozenset()
        )
        input_all_tokens = input_slug_tokens | input_decision_tokens
        last_activations = {
            r["question_id"]: r["max_activated"]
            for r in conn.execute(
                "SELECT question_id, MAX(activated_at) AS max_activated "
                "FROM skill_activations WHERE question_id IS NOT NULL "
                "GROUP BY question_id"
            ).fetchall()
        }
    results = []
    for r in rows:
        if r["slug"] == slug:
            continue
        cand_slug_tokens = _tokenize_slug(r["slug"])
        cand_decision_tokens = _tokenize_decision(r["decision"])
        slug_overlap = _jaccard(input_slug_tokens, cand_slug_tokens)
        decision_overlap = _jaccard(input_all_tokens, cand_decision_tokens)
        created = _parse_dt(r["created_at"])
        if created is None:
            recency = 0.0
        else:
            days_old = (now - created).total_seconds() / 86400
            recency = max(0.0, 1.0 - days_old / recency_window_days)
        last_act = _parse_dt(last_activations.get(r["id"]))
        in_flight = 1.0 if (
            last_act and (now - last_act).total_seconds() / 86400 <= in_flight_window_days
        ) else 0.0
        score = (
            slug_weight * slug_overlap
            + decision_weight * decision_overlap
            + in_flight_weight * in_flight
            + recency_weight * recency
        )
        if score >= min_score:
            results.append({
                "slug": r["slug"],
                "score": round(score, 3),
                "shared_slug_tokens": sorted(input_slug_tokens & cand_slug_tokens),
                "created_at": r["created_at"],
                "in_flight": bool(in_flight),
                "components": {
                    "slug_overlap": round(slug_overlap, 3),
                    "decision_overlap": round(decision_overlap, 3),
                    "recency": round(recency, 3),
                    "in_flight": in_flight,
                },
            })
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top]


def log_path_decision(question_id, decision_type, chosen, alternatives, rationale,
                      pre_specified, multiverse_run=False, fragility_note=None):
    alts = json.dumps(list(alternatives or []))
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO path_decisions (question_id,decision_type,chosen,alternatives,"
            "rationale,pre_specified,multiverse_run,fragility_note) VALUES (?,?,?,?,?,?,?,?)",
            (question_id, decision_type, chosen, alts, rationale,
             int(pre_specified), int(multiverse_run), fragility_note),
        )
        return cur.lastrowid


def log_confound(domain, name, description, detection_pattern=None, mitigation=None):
    with connect() as conn:
        existing = conn.execute(
            "SELECT id FROM confound_library WHERE domain=? AND name=?", (domain, name)
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE confound_library SET times_observed=times_observed+1,last_observed=? "
                "WHERE id=?",
                (_now(), existing["id"]),
            )
            return existing["id"]
        cur = conn.execute(
            "INSERT INTO confound_library (domain,name,description,detection_pattern,mitigation) "
            "VALUES (?,?,?,?,?)",
            (domain, name, description, detection_pattern, mitigation),
        )
        return cur.lastrowid


def log_reconciliation(question_id, metric, grain, new_query_value, source_value,
                       variance_explained, passed):
    variance = new_query_value - source_value
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO reconciliations (question_id,metric,grain,new_query_value,"
            "source_value,variance,variance_explained,passed) VALUES (?,?,?,?,?,?,?,?)",
            (question_id, metric, grain, new_query_value, source_value,
             variance, variance_explained, int(passed)),
        )
        return cur.lastrowid


# ---------- CLI commands ----------

def cmd_init(args):
    _ensure_db()
    _emit({"ok": True, "db_path": str(DB_PATH.resolve()),
           "message": "Methodology DB ready."})


def cmd_log_question(args):
    qid = log_question(args.slug, args.stakes, args.decision,
                       args.falsifying or [], args.notes)
    _emit({"ok": True, "question_id": qid, "slug": args.slug})


def cmd_log_skill(args):
    qid = None
    if args.question_slug:
        with connect() as conn:
            row = conn.execute("SELECT id FROM questions WHERE slug=?",
                               (args.question_slug,)).fetchone()
            if row:
                qid = row["id"]
    aid = log_skill_activation(args.skill, qid, args.completed, args.notes)
    _emit({"ok": True, "activation_id": aid, "skill": args.skill,
           "completed": args.completed})


def cmd_log_prediction(args):
    with connect() as conn:
        qid = _resolve_qid(conn, args.question_slug, args.question_id)
    pid = log_prediction(qid, args.skill, args.predicted, args.range_low,
                         args.range_high, args.reasoning, args.confidence,
                         args.surprise)
    _emit({"ok": True, "prediction_id": pid})


def cmd_log_actual(args):
    r = log_actual(args.prediction_id, args.actual, args.notes)
    _emit({"ok": True, "prediction_id": args.prediction_id,
           "delta": r["delta"], "in_range": r["in_range"],
           "verdict": "in_range" if r["in_range"] else "OUT_OF_RANGE — STOP"})


def cmd_log_path(args):
    with connect() as conn:
        qid = _resolve_qid(conn, args.question_slug, args.question_id)
    did = log_path_decision(qid, args.decision_type, args.chosen,
                            args.alternatives or [], args.rationale,
                            args.pre_specified, args.multiverse_run,
                            args.fragility_note)
    _emit({"ok": True, "decision_id": did})


def cmd_log_confound(args):
    cid = log_confound(args.domain, args.name, args.description,
                       args.detection, args.mitigation)
    _emit({"ok": True, "confound_id": cid})


def cmd_log_recon(args):
    with connect() as conn:
        qid = _resolve_qid(conn, args.question_slug, args.question_id)
    rid = log_reconciliation(qid, args.metric, args.grain, args.new_value,
                             args.source_value, args.variance_explained,
                             args.passed)
    _emit({"ok": True, "reconciliation_id": rid})


def cmd_calibration(args):
    _emit(calibration_summary(args.min))


def cmd_adjacent_questions(args):
    results = adjacent_questions(args.slug, top=args.top, min_score=args.min_score)
    _emit({"ok": True, "slug": args.slug, "count": len(results), "results": results})


def cmd_show_question(args):
    with connect() as conn:
        row = conn.execute("SELECT * FROM questions WHERE slug=?",
                           (args.slug,)).fetchone()
    _emit(dict(row) if row else {"ok": False, "message": "Not found"})


def build_parser():
    p = argparse.ArgumentParser(prog="db.py",
                                description="analytics-skills methodology DB")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init"); s.set_defaults(func=cmd_init)

    s = sub.add_parser("log-question")
    s.add_argument("--slug", required=True)
    s.add_argument("--stakes", required=True, choices=["low", "medium", "high"])
    s.add_argument("--decision", required=True)
    s.add_argument("--falsifying", nargs="*", default=[])
    s.add_argument("--notes", default=None)
    s.set_defaults(func=cmd_log_question)

    s = sub.add_parser("log-skill")
    s.add_argument("--skill", required=True)
    s.add_argument("--question-slug", default=None)
    s.add_argument("--completed", action="store_true")
    s.add_argument("--notes", default=None)
    s.set_defaults(func=cmd_log_skill)

    s = sub.add_parser("log-prediction")
    s.add_argument("--question-slug", default=None)
    s.add_argument("--question-id", type=int, default=None)
    s.add_argument("--skill", default="predict-then-query")
    s.add_argument("--predicted", type=float, required=True)
    s.add_argument("--range-low", type=float, required=True)
    s.add_argument("--range-high", type=float, required=True)
    s.add_argument("--reasoning", required=True)
    s.add_argument("--confidence", type=float, required=True)
    s.add_argument("--surprise", default=None)
    s.set_defaults(func=cmd_log_prediction)

    s = sub.add_parser("log-actual")
    s.add_argument("--prediction-id", type=int, required=True)
    s.add_argument("--actual", type=float, required=True)
    s.add_argument("--notes", default=None)
    s.set_defaults(func=cmd_log_actual)

    s = sub.add_parser("log-path")
    s.add_argument("--question-slug", default=None)
    s.add_argument("--question-id", type=int, default=None)
    s.add_argument("--decision-type", required=True)
    s.add_argument("--chosen", required=True)
    s.add_argument("--alternatives", nargs="*", default=[])
    s.add_argument("--rationale", required=True)
    s.add_argument("--pre-specified", action="store_true")
    s.add_argument("--multiverse-run", action="store_true")
    s.add_argument("--fragility-note", default=None)
    s.set_defaults(func=cmd_log_path)

    s = sub.add_parser("log-confound")
    s.add_argument("--domain", required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--description", required=True)
    s.add_argument("--detection", default=None)
    s.add_argument("--mitigation", default=None)
    s.set_defaults(func=cmd_log_confound)

    s = sub.add_parser("log-reconciliation")
    s.add_argument("--question-slug", default=None)
    s.add_argument("--question-id", type=int, default=None)
    s.add_argument("--metric", required=True)
    s.add_argument("--grain", required=True)
    s.add_argument("--new-value", type=float, required=True)
    s.add_argument("--source-value", type=float, required=True)
    s.add_argument("--variance-explained", default=None)
    s.add_argument("--passed", action="store_true")
    s.set_defaults(func=cmd_log_recon)

    s = sub.add_parser("calibration")
    s.add_argument("--min", type=int, default=5)
    s.set_defaults(func=cmd_calibration)

    s = sub.add_parser("show-question")
    s.add_argument("--slug", required=True)
    s.set_defaults(func=cmd_show_question)

    s = sub.add_parser("adjacent-questions")
    s.add_argument("--slug", required=True)
    s.add_argument("--top", type=int, default=5)
    s.add_argument("--min-score", type=float, default=1.0)
    s.set_defaults(func=cmd_adjacent_questions)

    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.func(args)
    except Exception as e:
        _emit({"ok": False, "error": str(e), "type": type(e).__name__})
        sys.exit(1)


if __name__ == "__main__":
    main()
