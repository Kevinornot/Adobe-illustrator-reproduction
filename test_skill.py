"""Offline tests for the public adaptation. No Adobe application is started."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import build, launch

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "example.json"


class DrawingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.plan = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.output = self.folder / "Draw.jsx"

    def test_sample_build(self):
        build.build(SAMPLE, self.output)
        code = self.output.read_text(encoding="utf-8-sig")
        self.assertNotIn(build.MARKER, code)
        self.assertIn("IllustratorSaveOptions", code)
        self.assertIn("Check.txt", code)
        self.assertIn('preview(doc, "Original")', code)
        self.assertIn('preview(doc, "Edited")', code)
        self.assertIn('base + ".png"', code)
        self.assertIn(json.dumps(self.plan, ensure_ascii=True, separators=(",", ":")), code)

    def test_rejects_invalid_plans(self):
        for name, value in [("name", "../unsafe"), ("name", "PRN"), ("width", 0),
                            ("width", True), ("height", float("inf")), ("layers", []),
                            ("unknown", "bad key")]:
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                build.validate(dict(self.plan, **{name: value}))
        items = self.plan["layers"][0]["items"]
        for shape in [
            {"kind": "group", "items": []},
            {"kind": "rect", "box": [0, 0, -1, 20], "fill": "#abcdef"},
            {"kind": "ellipse", "box": [0, 0, 1, 1], "fill": "#bad"},
            {"kind": "arrow", "start": [0, 0], "end": [0, 0], "stroke": "#000000"},
            {"kind": "arrow", "start": [1, 2], "end": [4, 6], "head": 6, "stroke": "#000000"},
            {"kind": "text", "at": [1, 2], "value": "x", "align": "other"},
            {"kind": "path", "points": [[1, 2], [2, 3, 4]], "fill": "#000000"},
        ]:
            with self.subTest(kind=shape["kind"]), self.assertRaises(ValueError):
                items[0] = shape
                build.validate(self.plan)

    def test_rejects_duplicate_keys_and_layers(self):
        with self.assertRaises(ValueError):
            json.loads('{"a":1,"a":2}', object_pairs_hook=build.unique_keys)
        self.plan["layers"].append(copy.deepcopy(self.plan["layers"][0]))
        with self.assertRaises(ValueError):
            build.validate(self.plan)

    def test_text_is_data(self):
        name = '含引号 " \\ / \n \u2028 \u2029 中文'
        self.plan["layers"][-1]["items"][0]["value"] = name
        source = self.folder / "多字节 plan.json"
        source.write_text(json.dumps(self.plan, ensure_ascii=False), encoding="utf-8-sig")
        build.build(source, self.output)
        self.assertIn(json.dumps(name), self.output.read_text(encoding="utf-8-sig"))

    def test_protects_existing_outputs(self):
        self.output.write_bytes(b"unchanged")
        with self.assertRaises(FileExistsError):
            build.build(SAMPLE, self.output)
        self.assertEqual(self.output.read_bytes(), b"unchanged")
        path = launch.package(self.output)
        with self.assertRaises(FileExistsError):
            launch.package(self.output)
        self.assertTrue(path.exists())

    def test_cmd_contains_the_full_jsx(self):
        build.build(SAMPLE, self.output)
        cmd = launch.package(self.output).read_text(encoding="utf-8")
        header, script = cmd.split("//--BEGIN-ILLUSTRATOR-JSX--\n", 1)
        self.assertIn("CreateNew", header)
        self.assertIn("exit /b 0", header)
        self.assertEqual(self.output.read_text(encoding="utf-8-sig"), script)

    def test_launch_arguments_without_running_illustrator(self):
        self.output.write_text("// test", encoding="utf-8")
        exe = self.folder / "Illustrator.exe"
        exe.touch()
        with patch("builtins.print"), patch.object(sys, "platform", "win32"), \
             patch.object(sys, "argv", ["launch.py", str(self.output), "--exe", str(exe)]), \
             patch.object(launch.subprocess, "Popen") as spawn:
            launch.main()
        spawn.assert_called_once_with([str(exe.resolve()), str(self.output.resolve())],
                                      cwd=str(self.folder.resolve()))


if __name__ == "__main__":
    unittest.main()
