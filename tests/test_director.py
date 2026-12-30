import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "director.py"
SPEC = importlib.util.spec_from_file_location("director", SCRIPT)
director = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(director)
RULES = json.loads((ROOT / "references" / "director-rules.json").read_text(encoding="utf-8"))


class DirectorUnitTests(unittest.TestCase):
    def make_plan(self, mode="action", hud=False):
        rules = copy.deepcopy(RULES)
        return director.make_plan("主角在废墟反杀一群敌人", mode, 3, rules, "over_shoulder", hud, "16:9")

    def test_action_plan_is_valid(self):
        plan = self.make_plan()
        self.assertEqual([], director.validate(plan))
        self.assertEqual([4.0, 5.0, 4.0], [s["duration_sec"] for s in plan["shots"]])
        self.assertEqual(1, plan["execution"]["max_parallel"])
        self.assertTrue(all(b["pose_anchor"] for s in plan["shots"] for b in s["action_beats"]))

    def test_game_plan_and_forbidden_camera(self):
        plan = self.make_plan(mode="game", hud=True)
        self.assertEqual([], director.validate(plan))
        self.assertTrue(plan["post_production"]["hud_allowed"])
        plan["shots"][0]["camera"]["move"] = "希区柯克变焦"
        self.assertTrue(any("禁用电影语言" in error for error in director.validate(plan)))

    def test_seven_second_action_is_rejected(self):
        plan = self.make_plan()
        plan["shots"][0]["duration_sec"] = 7
        self.assertTrue(any("3–6秒" in error for error in director.validate(plan)))


class DirectorCliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), *map(str, args)],
            check=True, capture_output=True, text=True, encoding="utf-8",
        )

    def test_plan_repair_and_emit_requests(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plan = root / "nested" / "action.json"
            self.run_cli("plan", "--wish", "废墟反杀", "--shots", 3, "--out", plan)
            repaired = root / "new-parent" / "action-r2.json"
            result = self.run_cli("repair", plan, "--shot", "S002", "--note", "只修物理链", "--out", repaired)
            self.assertEqual(["S003"], json.loads(result.stdout)["invalidated_downstream"])
            requests = root / "requests"
            emitted = self.run_cli("emit-requests", repaired, "--requests-dir", requests)
            self.assertEqual(6, json.loads(emitted.stdout)["requests"])
            self.assertEqual(6, len(list(requests.glob("*.json"))))
            validated = self.run_cli("validate", repaired)
            self.assertTrue(json.loads(validated.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
