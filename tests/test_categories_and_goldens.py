from __future__ import annotations

import contextlib
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar

from service_readiness_scorecard.cli import main
from service_readiness_scorecard.core import REMEDIATION, load_policy, score_repo

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SAMPLE = EXAMPLES / "sample-service"


def run_cli(argv: list[str]) -> str:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(argv)
    return out.getvalue()


def scores(root: Path) -> dict[str, int]:
    return {r.name: r.score for r in score_repo(root, load_policy(None))}


class CategoryIndependenceTests(unittest.TestCase):
    """Removing one artifact lowers only the category that depends on it."""

    REMOVALS: ClassVar[dict[str, tuple[str, int]]] = {
        "README.md": ("docs", 0),
        ".env.example": ("config", 0),
        "CHANGELOG.md": ("release", 1),
        ".github": ("release", 1),
    }

    def test_each_removal_affects_only_its_own_category(self) -> None:
        full = scores(SAMPLE)
        self.assertEqual(sum(full.values()), 6)
        for removed, (category, expected) in self.REMOVALS.items():
            with self.subTest(removed=removed), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "svc"
                shutil.copytree(SAMPLE, root)
                target = root / removed
                if target.is_dir():
                    shutil.rmtree(target)
                else:
                    target.unlink()
                got = scores(root)
                self.assertEqual(got[category], expected)
                others = {k: v for k, v in got.items() if k != category}
                self.assertEqual(
                    others, {k: v for k, v in full.items() if k != category}
                )

    def test_removing_the_code_drops_logging_only(self) -> None:
        # The sample README also says "health", so health still passes; this is
        # the known issue that a term anywhere in the text counts (issues.md).
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "svc"
            shutil.copytree(SAMPLE, root)
            (root / "app.py").unlink()
            got = scores(root)
        self.assertEqual(
            got, {"docs": 1, "health": 1, "logging": 0, "config": 1, "release": 2}
        )


class WalkTests(unittest.TestCase):
    """What the folder walk reads, and which paths count."""

    def test_git_internals_are_not_searched(self) -> None:
        # Git's sample hooks contain "ready"; a .git folder must not pass health.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("hi\n", encoding="utf-8")
            hooks = root / ".git" / "hooks"
            hooks.mkdir(parents=True)
            (hooks / "pre-rebase.sample").write_text(
                "ready to rebase\nimport logging\n", encoding="utf-8"
            )
            got = scores(root)
        self.assertEqual(got["health"], 0)
        self.assertEqual(got["logging"], 0)

    def test_a_workflows_folder_above_the_root_does_not_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / ".github" / "workflows" / "svc"
            root.mkdir(parents=True)
            (root / "CHANGELOG.md").write_text("x\n", encoding="utf-8")
            release = next(
                r for r in score_repo(root, load_policy(None)) if r.name == "release"
            )
        self.assertEqual(release.score, 1)
        self.assertEqual(release.findings, ["missing CI workflow"])

    def test_a_nested_workflows_folder_still_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            nested = root / "svc" / ".github" / "workflows"
            nested.mkdir(parents=True)
            (nested / "ci.yml").write_text("name: ci\n", encoding="utf-8")
            (root / "CHANGELOG.md").write_text("x\n", encoding="utf-8")
            self.assertEqual(scores(root)["release"], 2)

    @unittest.skipUnless(hasattr(os, "symlink"), "needs symlinks")
    def test_symlinks_out_of_the_folder_are_not_read(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outside = Path(tmp) / "outside"
            outside.mkdir()
            (outside / "notes.txt").write_text("service is ready\n", encoding="utf-8")
            root = Path(tmp) / "svc"
            root.mkdir()
            try:
                (root / "linked.txt").symlink_to(outside / "notes.txt")
                (root / "linked-dir").symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("cannot create symlinks here")
            (root / "inner.txt").write_text("import logging\n", encoding="utf-8")
            (root / "alias.txt").symlink_to(root / "inner.txt")
            got = scores(root)
        self.assertEqual(got["health"], 0)
        self.assertEqual(got["logging"], 1)

    def test_terms_are_found_in_any_file_without_one_blob(self) -> None:
        # Searching file by file keeps the whole-word rule at file edges.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.txt").write_text("al", encoding="utf-8")
            (root / "b.txt").write_text("ready", encoding="utf-8")
            (root / "c.txt").write_text("x" * 100 + "\nlogger", encoding="utf-8")
            got = scores(root)
        self.assertEqual(got["health"], 1)
        self.assertEqual(got["logging"], 1)


class RemediationTests(unittest.TestCase):
    def test_every_finding_has_a_fix(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            results = score_repo(Path(tmp), load_policy(None))
        findings = [f for r in results for f in r.findings]
        self.assertEqual(sorted(findings), sorted(REMEDIATION))
        for r in results:
            self.assertEqual(len(r.findings), len(r.remediation))
            self.assertTrue(all(fix.strip() for fix in r.remediation))

    def test_markdown_prints_the_fix_under_the_finding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = run_cli([tmp])
        self.assertIn("- missing CHANGELOG.md\n  - Fix: Add a CHANGELOG.md", out)


class GoldenTests(unittest.TestCase):
    CASES: ClassVar[dict[str, list[str]]] = {
        "expected-markdown.md": ["sample-service"],
        "expected-json.json": ["sample-service", "--format", "json"],
        "partial-expected-markdown.md": ["partial-service"],
        "partial-expected-json.json": ["partial-service", "--format", "json"],
        "partial-expected-policy-markdown.md": [
            "partial-service",
            "--policy",
            str(EXAMPLES / "partial-service-policy.json"),
        ],
    }

    def test_cli_output_matches_the_goldens(self) -> None:
        for golden, args in self.CASES.items():
            with self.subTest(golden=golden):
                argv = [str(EXAMPLES / args[0]), *args[1:]]
                expected = (EXAMPLES / golden).read_text(encoding="utf-8")
                self.assertEqual(run_cli(argv), expected)


if __name__ == "__main__":
    unittest.main()
