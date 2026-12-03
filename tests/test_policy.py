from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from service_readiness_scorecard.cli import main
from service_readiness_scorecard.core import (
    DEFAULT_POLICY,
    PolicyError,
    load_policy,
    mentions,
    score_repo,
)

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample-service"


def write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


class MentionTests(unittest.TestCase):
    def test_a_term_must_be_a_whole_word(self) -> None:
        self.assertFalse(mentions("the cache is already warm", ["ready"]))
        self.assertTrue(mentions("service is ready", ["ready"]))

    def test_a_term_matches_case_insensitively_and_at_word_edges(self) -> None:
        self.assertTrue(mentions("see /Health/live", ["health"]))
        self.assertFalse(mentions("healthcare notes", ["health"]))


class PolicyTests(unittest.TestCase):
    def test_no_file_gives_the_defaults(self) -> None:
        self.assertEqual(load_policy(None), DEFAULT_POLICY)

    def test_an_override_replaces_only_the_named_category(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            policy = load_policy(
                write(
                    Path(tmp) / "p.json",
                    json.dumps({"categories": {"health": ["healthz"]}}),
                )
            )
        self.assertEqual(policy["categories"]["health"], ["healthz"])
        self.assertEqual(
            policy["categories"]["logging"], DEFAULT_POLICY["categories"]["logging"]
        )

    def test_malformed_policies_are_refused_with_a_reason(self) -> None:
        cases = {
            "[]": "policy must be a JSON object",
            '{"categories": []}': "policy must be a JSON object",
            '{"categories": {"healthy": ["x"]}}': (
                "unknown category 'healthy'; expected one of health, logging, config$"
            ),
            '{"categories": {"health": "ready"}}': "must be a non-empty list",
            '{"categories": {"health": [""]}}': "must be a non-empty list",
            '{"categories": {"health": []}}': "must be a non-empty list",
            '{"categories": {"config": []}}': "must be a non-empty list",
            '{"categories": {"docs": ["index.md"]}}': "docs cannot be overridden",
            '{"categories": {"release": ["HISTORY.md"]}}': "release cannot be overridden",
            "{not json": "cannot read policy",
        }
        with tempfile.TemporaryDirectory() as tmp:
            for i, (text, reason) in enumerate(cases.items()):
                with (
                    self.subTest(text=text),
                    self.assertRaisesRegex(PolicyError, reason),
                ):
                    load_policy(write(Path(tmp) / f"p{i}.json", text))

    def test_the_cli_exits_two_on_a_bad_policy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = write(Path(tmp) / "p.json", '{"categories": {"healthy": ["x"]}}')
            err = io.StringIO()
            with (
                contextlib.redirect_stderr(err),
                self.assertRaises(SystemExit) as caught,
            ):
                main([str(EXAMPLE), "--policy", str(bad)])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("unknown category", err.getvalue())

    def test_the_cli_exits_two_on_a_docs_or_release_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = write(Path(tmp) / "p.json", '{"categories": {"docs": ["index.md"]}}')
            err = io.StringIO()
            with (
                contextlib.redirect_stderr(err),
                self.assertRaises(SystemExit) as caught,
            ):
                main([str(EXAMPLE), "--policy", str(bad)])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("docs cannot be overridden", err.getvalue())

    def test_a_repo_with_already_in_its_text_fails_health(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "README.md", "The cache is already warm.\n")
            health = next(
                r for r in score_repo(root, load_policy(None)) if r.name == "health"
            )
        self.assertEqual(health.score, 0)


if __name__ == "__main__":
    unittest.main()
