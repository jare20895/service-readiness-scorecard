from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from service_readiness_scorecard.cli import main
from service_readiness_scorecard.core import DEFAULT_POLICY, score_repo


class ServiceReadinessScorecardTests(unittest.TestCase):
    def test_scores_missing_repo_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            results = score_repo(root, DEFAULT_POLICY)
            docs = next(item for item in results if item.name == "docs")
            self.assertEqual(docs.score, 0)

    def test_cli_runs_against_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "README.md").write_text("sample", encoding="utf-8")
            (root / ".env.example").write_text("PORT=8080", encoding="utf-8")
            (root / "app.py").write_text(
                "import logging\nready=True\n", encoding="utf-8"
            )
            (root / "CHANGELOG.md").write_text("log", encoding="utf-8")
            workflow_dir = root / ".github" / "workflows"
            workflow_dir.mkdir(parents=True)
            (workflow_dir / "ci.yml").write_text("name: ci", encoding="utf-8")
            exit_code = main([str(root), "--format", "json"])
            self.assertEqual(exit_code, 0)


if __name__ == "__main__":
    unittest.main()
