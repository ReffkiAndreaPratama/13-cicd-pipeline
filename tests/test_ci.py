"""Tests for the local CI pipeline runner (ci.py).

Builds throwaway projects in temp dirs and runs the real pipeline against
them: a healthy project must pass compile+test+package and produce a
checksummed artifact; a broken test must fail the pipeline with a report.
Run: python -m unittest discover -s tests -v
"""

import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import ci  # noqa: E402


def make_project(base: Path) -> Path:
    project = base / "proj"
    (project / "tinystats").mkdir(parents=True)
    (project / "tests").mkdir()
    shutil.copy(ROOT / "tinystats" / "__init__.py", project / "tinystats" / "__init__.py")
    shutil.copy(ROOT / "tinystats" / "core.py", project / "tinystats" / "core.py")
    shutil.copy(ROOT / "pyproject.toml", project / "pyproject.toml")
    (project / "tests" / "test_ok.py").write_text(
        "import unittest\n"
        "from tinystats import mean\n\n"
        "class T(unittest.TestCase):\n"
        "    def test_mean(self):\n"
        "        self.assertEqual(mean([1, 2, 3]), 2.0)\n",
        encoding="utf-8",
    )
    return project


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_healthy_project_passes_and_packages(self):
        project = make_project(Path(self.tmp.name))
        code, report = ci.run_pipeline(project)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["status"], "passed")
        self.assertEqual([s["name"] for s in report["steps"]], ["compile", "test", "package"])

        artifact = project / "dist" / "tinystats-1.2.0.zip"
        self.assertTrue(artifact.exists())
        self.assertTrue((project / "dist" / "tinystats-1.2.0.zip.sha256").exists())
        with zipfile.ZipFile(artifact) as zf:
            names = zf.namelist()
        self.assertIn("tinystats/core.py", names)
        self.assertIn("pyproject.toml", names)

    def test_failing_test_fails_pipeline(self):
        project = make_project(Path(self.tmp.name))
        (project / "tests" / "test_broken.py").write_text(
            "import unittest\n\n"
            "class T(unittest.TestCase):\n"
            "    def test_nope(self):\n"
            "        self.assertEqual(1, 2)\n",
            encoding="utf-8",
        )
        code, report = ci.run_pipeline(project)
        self.assertEqual(code, 1)
        self.assertEqual(report["status"], "failed")
        test_step = next(s for s in report["steps"] if s["name"] == "test")
        self.assertEqual(test_step["status"], "failed")

    def test_syntax_error_fails_compile_step(self):
        project = make_project(Path(self.tmp.name))
        (project / "tinystats" / "broken.py").write_text("def nope(:\n", encoding="utf-8")
        code, report = ci.run_pipeline(project, do_package=False)
        self.assertEqual(code, 1)
        compile_step = report["steps"][0]
        self.assertEqual(compile_step["name"], "compile")
        self.assertEqual(compile_step["status"], "failed")
        self.assertIn("broken.py", compile_step["detail"])

    def test_skip_package(self):
        project = make_project(Path(self.tmp.name))
        code, report = ci.run_pipeline(project, do_package=False)
        self.assertEqual(code, 0)
        self.assertNotIn("package", [s["name"] for s in report["steps"]])
        self.assertFalse((project / "dist").exists())


if __name__ == "__main__":
    unittest.main()
