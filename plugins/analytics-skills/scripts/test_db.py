"""Tests for db.py focused on the adjacent_questions scoring.

Run with: python -m unittest test_db.py
"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import db


class TokenizeTests(unittest.TestCase):
    def test_slug_basic(self):
        self.assertEqual(
            db._tokenize_slug("2026-05-gold-platinum-cohort-stitching-pilot"),
            frozenset({"gold", "platinum", "cohort", "stitching", "pilot"}),
        )

    def test_slug_strips_short_and_stopwords(self):
        self.assertEqual(
            db._tokenize_slug("apr-vs-may-the-question-analysis"),
            frozenset(),
        )

    def test_slug_keeps_content_with_digits(self):
        # "v2" stripped — too short. "phase3" survives — not pure digit
        self.assertIn("phase3", db._tokenize_slug("phase3-rollout"))
        # "100" stripped — pure digit
        self.assertNotIn("100", db._tokenize_slug("gold-100-tier-impact"))

    def test_slug_empty(self):
        self.assertEqual(db._tokenize_slug(""), frozenset())
        self.assertEqual(db._tokenize_slug(None), frozenset())

    def test_decision_basic(self):
        tokens = db._tokenize_decision(
            "Whether to keep the discount campaign as-is, or modify the threshold."
        )
        self.assertIn("keep", tokens)
        self.assertIn("discount", tokens)
        self.assertIn("threshold", tokens)
        self.assertIn("modify", tokens)
        self.assertNotIn("the", tokens)
        self.assertNotIn("to", tokens)
        self.assertNotIn("or", tokens)


class JaccardTests(unittest.TestCase):
    def test_typical(self):
        self.assertAlmostEqual(
            db._jaccard(frozenset({"a", "b", "c"}), frozenset({"b", "c", "d"})),
            2 / 4,
        )

    def test_identical(self):
        s = frozenset({"a", "b"})
        self.assertEqual(db._jaccard(s, s), 1.0)

    def test_disjoint(self):
        self.assertEqual(
            db._jaccard(frozenset({"a"}), frozenset({"b"})),
            0.0,
        )

    def test_empty(self):
        self.assertEqual(db._jaccard(frozenset(), frozenset({"a"})), 0.0)
        self.assertEqual(db._jaccard(frozenset(), frozenset()), 0.0)


class ParseDtTests(unittest.TestCase):
    def test_sqlite_native(self):
        dt = db._parse_dt("2026-05-27 17:15:30")
        self.assertEqual(dt, datetime(2026, 5, 27, 17, 15, 30, tzinfo=timezone.utc))

    def test_iso_with_offset(self):
        dt = db._parse_dt("2026-05-27T17:15:30+00:00")
        self.assertEqual(dt, datetime(2026, 5, 27, 17, 15, 30, tzinfo=timezone.utc))

    def test_none(self):
        self.assertIsNone(db._parse_dt(None))
        self.assertIsNone(db._parse_dt(""))


class AdjacentQuestionsTests(unittest.TestCase):

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._orig_dir = db.DB_DIR
        self._orig_path = db.DB_PATH
        db.DB_DIR = self.tmp
        db.DB_PATH = self.tmp / "methodology.db"
        db._ensure_db()
        self.now = datetime(2026, 5, 27, 12, 0, 0, tzinfo=timezone.utc)

    def tearDown(self):
        db.DB_DIR = self._orig_dir
        db.DB_PATH = self._orig_path
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _insert_question(self, slug, decision, days_ago=0, stakes="medium"):
        import sqlite3
        created = (self.now - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(db.DB_PATH) as conn:
            cur = conn.execute(
                "INSERT INTO questions (slug, stakes, decision, falsifying, created_at) "
                "VALUES (?, ?, ?, '[]', ?)",
                (slug, stakes, decision, created),
            )
            return cur.lastrowid

    def _insert_activation(self, question_id, days_ago=0):
        import sqlite3
        activated = (self.now - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(db.DB_PATH) as conn:
            conn.execute(
                "INSERT INTO skill_activations (skill, question_id, activated_at) "
                "VALUES (?, ?, ?)",
                ("framing-the-question", question_id, activated),
            )

    def test_empty_db_returns_empty(self):
        self.assertEqual(
            db.adjacent_questions("new-slug", now=self.now),
            [],
        )

    def test_self_exclusion(self):
        self._insert_question("feature-launch-impact", "Whether to keep the launched feature.")
        results = db.adjacent_questions("feature-launch-impact", min_score=0.0, now=self.now)
        self.assertNotIn("feature-launch-impact", [r["slug"] for r in results])

    def test_single_token_overlap_still_surfaces_above_min_score(self):
        # The motivating failure case: a high-overlap recent sibling AND a low-overlap older
        # sibling both surface; the low-overlap one (one shared token, older) is the smoking-gun
        # case the gate exists to catch.
        smoking_gun_id = self._insert_question(
            "2026-04-gold-tier-discount-gate-impact",
            "Whether to keep the discount gate as-is, kill it, or modify the threshold.",
            days_ago=19,
        )
        self._insert_question(
            "2026-05-attribution-anomaly",
            "Which mechanism explains the attribution anomaly.",
            days_ago=1,
        )
        high_overlap_id = self._insert_question(
            "2026-05-platinum-cohort-stitching-pilot",
            "Whether the parent pilot's revised attribution stands.",
            days_ago=0,
        )
        self._insert_activation(high_overlap_id, days_ago=0)

        results = db.adjacent_questions(
            "2026-05-gold-platinum-cohort-stitching-pilot",
            min_score=0.5,
            now=self.now,
        )
        slugs = [r["slug"] for r in results]
        self.assertIn("2026-05-platinum-cohort-stitching-pilot", slugs,
                      f"expected high-overlap sibling in results, got {slugs}")
        self.assertIn("2026-04-gold-tier-discount-gate-impact", slugs,
                      f"expected single-token-overlap sibling (the smoking-gun case) in results, got {slugs}")
        # High-overlap should outrank single-token — more shared slug tokens + in-flight + recency
        self.assertLess(
            slugs.index("2026-05-platinum-cohort-stitching-pilot"),
            slugs.index("2026-04-gold-tier-discount-gate-impact"),
        )

    def test_min_score_filter(self):
        self._insert_question("totally-unrelated-thing", "Some other decision.", days_ago=120)
        results = db.adjacent_questions(
            "my-new-question", min_score=2.0, now=self.now,
        )
        self.assertEqual(results, [])

    def test_top_n_truncation(self):
        for i in range(8):
            self._insert_question(
                f"shared-thing-variant-{i}",
                "A decision about shared things.",
                days_ago=i,
            )
        results = db.adjacent_questions(
            "shared-thing-comparison", top=3, min_score=0.0, now=self.now,
        )
        self.assertEqual(len(results), 3)

    def test_in_flight_boost(self):
        # Two candidates with identical scoring inputs except in-flight status
        self._insert_question("aa-bb-cc", "Decision one.", days_ago=30)
        self._insert_question("aa-bb-cc-dd", "Decision two.", days_ago=30)
        self._insert_activation(1, days_ago=0)  # only id=1 is in-flight
        results = db.adjacent_questions(
            "aa-bb", min_score=0.0, now=self.now,
        )
        # Identify which result is in-flight
        in_flight_score = next(r["score"] for r in results if r["slug"] == "aa-bb-cc")
        cold_score = next(r["score"] for r in results if r["slug"] == "aa-bb-cc-dd")
        # cold candidate has more shared tokens after tokenization but in-flight boost should still order in-flight higher
        # Actually let's just verify the boost was applied
        self.assertEqual(
            next(r["components"]["in_flight"] for r in results if r["slug"] == "aa-bb-cc"),
            1.0,
        )
        self.assertEqual(
            next(r["components"]["in_flight"] for r in results if r["slug"] == "aa-bb-cc-dd"),
            0.0,
        )

    def test_recency_decay(self):
        self._insert_question("fresh-keyword-match", "Decision.", days_ago=0)
        self._insert_question("stale-keyword-match", "Decision.", days_ago=80)
        results = db.adjacent_questions(
            "keyword-match-thing", min_score=0.0, now=self.now,
        )
        fresh = next(r for r in results if r["slug"] == "fresh-keyword-match")
        stale = next(r for r in results if r["slug"] == "stale-keyword-match")
        self.assertGreater(fresh["components"]["recency"], stale["components"]["recency"])

    def test_input_slug_in_db_uses_its_decision(self):
        # Input question is already logged with a decision — its tokens should contribute to decision_overlap
        qid = self._insert_question(
            "input-q",
            "Whether to adopt the cohort-stitching pipeline.",
        )
        self._insert_question(
            "candidate-q",
            "How to evaluate cohort-stitching approaches across the pipeline.",
            days_ago=5,
        )
        results = db.adjacent_questions("input-q", min_score=0.0, now=self.now)
        self.assertEqual(len(results), 1)
        # decision_overlap should be > 0 because both decisions share "cohort", "stitching", "pipeline"
        self.assertGreater(results[0]["components"]["decision_overlap"], 0.0)


if __name__ == "__main__":
    unittest.main()
