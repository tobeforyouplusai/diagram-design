#!/usr/bin/env python3
"""Acceptance & calibration test suite for score_layout.py (SPEC §5.2)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import score_layout  # noqa: E402

DENSITY_DIR = HERE / "density-2026-12-09"
CALIB_DIR = HERE / "score-checker-calibration"
REPO_ASSETS = HERE.parent.parent / "skills" / "diagram-design" / "assets"


class CalibrationAcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        files = {
            "A": DENSITY_DIR / "fig-density-a.html",
            "B": DENSITY_DIR / "fig-density-b.html",
            "C": DENSITY_DIR / "fig-density-c.html",
            "C2": DENSITY_DIR / "fig-density-c2.html",
            "d1": CALIB_DIR / "d1-entry-middle.html",
            "d2": CALIB_DIR / "d2-store-scatter.html",
            "d3": CALIB_DIR / "d3-jitter15.html",
            "d4": CALIB_DIR / "d4-jitter40.html",
            "d5": CALIB_DIR / "d5-box150.html",
            "d6": CALIB_DIR / "d6-box200.html",
            "d7": CALIB_DIR / "d7-stretch160.html",
        }
        cls.pure = {k: score_layout.evaluate_diagram(p, with_geometry=False) for k, p in files.items()}
        cls.gated = {k: score_layout.evaluate_diagram(p, with_geometry=True) for k, p in files.items()}

    def test_1_pairwise_overall_ordering(self) -> None:
        """SPEC §5.2-1: Good reference C2 strictly beats C, d1, d2, d7, and A."""
        c2 = self.gated["C2"]["overall_score"]
        for key in ("C", "d1", "d2", "d7", "A"):
            other = self.gated[key]["overall_score"]
            self.assertGreater(c2, other, f"Expected C2 ({c2}) > {key} ({other})")

    def test_2_monotonic_degradation_response(self) -> None:
        """SPEC §5.2-2: Alignment (d3 -> d4) and Box Fill (d5 -> d6) degrade monotonically."""
        p4_c2 = self.pure["C2"]["pillars"]["alignment"]["score"]
        p4_d3 = self.pure["d3"]["pillars"]["alignment"]["score"]
        p4_d4 = self.pure["d4"]["pillars"]["alignment"]["score"]
        self.assertGreater(p4_c2, p4_d3)
        self.assertGreater(p4_d3, p4_d4)
        # Pure layout check: d3 (15px jitter) stays Yellow, d4 (40px jitter) drops to Red
        self.assertEqual(self.pure["d3"]["band"], "Yellow")
        self.assertEqual(self.pure["d4"]["band"], "Red")

        p3_c2 = self.pure["C2"]["pillars"]["box_fill"]["score"]
        p3_d5 = self.pure["d5"]["pillars"]["box_fill"]["score"]
        p3_d6 = self.pure["d6"]["pillars"]["box_fill"]["score"]
        self.assertGreater(p3_c2, p3_d5)
        self.assertGreater(p3_d5, p3_d6)
        # Canvas overflow forces d5 and d6 into Red band even without external verify_geometry
        self.assertEqual(self.pure["d5"]["band"], "Red")
        self.assertEqual(self.pure["d6"]["band"], "Red")

    def test_3_c2_green_and_column_width_protection(self) -> None:
        """SPEC §5.2-3a: C2 is Green across all pillars; aligned short labels are not penalized."""
        c2 = self.gated["C2"]
        self.assertEqual(c2["band"], "Green")
        self.assertEqual(len(c2["advices"]), 0)
        for p_name, p_data in c2["pillars"].items():
            self.assertEqual(p_data["band"], "Green", f"Expected C2 {p_name} to be Green")
        self.assertGreaterEqual(c2["pillars"]["box_fill"]["score"], 95.0)
        self.assertIsNotNone(c2["keep_good"])

    def test_4_root_cause_pillar_and_target_identification(self) -> None:
        """SPEC §5.2-3b/c/d: Lowest pillar and advice targets match human-identified defects."""
        # d1: entry floated to middle -> Pillar 1 or Pillar 2 is lowest, targets include AIエージェント / MCP 入口
        d1 = self.gated["d1"]
        self.assertEqual(d1["band"], "Yellow")
        d1_scores = {k: v["score"] for k, v in d1["pillars"].items()}
        lowest_d1 = min(d1_scores, key=d1_scores.__getitem__)
        self.assertIn(lowest_d1, {"flow_coherence", "whitespace_packing"})
        d1_targets = {lbl for adv in d1["advices"] for lbl in adv["target_labels"]}
        self.assertTrue({"AIエージェント", "MCP 入口"} & d1_targets, f"Missing entry targets in {d1_targets}")

        # d2: PostgreSQL store scattered upward -> Pillar 1 drops, PostgreSQL named in advice
        d2 = self.gated["d2"]
        self.assertEqual(d2["band"], "Yellow")
        self.assertLess(
            d2["pillars"]["flow_coherence"]["score"],
            self.gated["C2"]["pillars"]["flow_coherence"]["score"] - 15.0,
        )
        d2_targets = {lbl for adv in d2["advices"] for lbl in adv["target_labels"]}
        self.assertIn("PostgreSQL", d2_targets)

        # d7: stretched 1.6x -> whitespace_packing is lowest pillar
        d7 = self.gated["d7"]
        d7_scores = {k: v["score"] for k, v in d7["pillars"].items()}
        lowest_d7 = min(d7_scores, key=d7_scores.__getitem__)
        self.assertEqual(lowest_d7, "whitespace_packing")

        # A: sparse & oversized boxes -> box_fill is lowest pillar and oversized_boxes advice emitted
        a_res = self.gated["A"]
        a_scores = {k: v["score"] for k, v in a_res["pillars"].items()}
        self.assertEqual(min(a_scores, key=a_scores.__getitem__), "box_fill")
        a_cats = {adv["category"] for adv in a_res["advices"]}
        self.assertIn("oversized_boxes", a_cats)

    def test_5_container_separation_and_scope_filtering(self) -> None:
        """SPEC §1.2 & §2.1: Containers are separated from nodes; non-target chart types return N/A."""
        if REPO_ASSETS.exists():
            for non_target in ("example-quadrant.html", "example-radar.html", "example-venn.html"):
                f = REPO_ASSETS / non_target
                if f.exists():
                    res = score_layout.evaluate_diagram(f)
                    self.assertFalse(res["applicable"], f"Expected {non_target} to be N/A")

            arch = REPO_ASSETS / "example-architecture.html"
            if arch.exists():
                res = score_layout.evaluate_diagram(arch)
                self.assertTrue(res["applicable"])
                self.assertGreaterEqual(res["node_count"], 3)

        # Synthetic container + 2 inner nodes check
        svg = """<svg viewBox="0 0 600 300" xmlns="http://www.w3.org/2000/svg">
          <defs><marker id="a" viewBox="0 0 10 10"><path d="M0,0 L10,5 L0,10 z"/></marker></defs>
          <rect x="20" y="20" width="520" height="220" rx="8" fill="#eaeaea" stroke="#b3b3b3" stroke-width="1"/>
          <text x="36" y="40" font-size="8">ZONE A</text>
          <path d="M 180 120 L 260 120" stroke="#222" stroke-width="1" marker-end="url(#a)"/>
          <rect x="40" y="100" width="140" height="40" rx="6" fill="#fff" stroke="#222" stroke-width="1"/>
          <text x="52" y="124" font-size="12">入力受付</text>
          <rect x="260" y="100" width="140" height="40" rx="6" fill="#ececec" stroke="#222" stroke-width="1"/>
          <text x="272" y="124" font-size="12">注文DB</text>
        </svg>"""
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "zoned.svg"
            p.write_text(svg, encoding="utf-8")
            res = score_layout.evaluate_diagram(p)
            self.assertTrue(res["applicable"])
            self.assertEqual(res["container_count"], 1)
            self.assertEqual(res["node_count"], 2)

    def test_6_cli_json_and_strict_red_exit_code(self) -> None:
        """SPEC §4.4: CLI emits valid JSON and respects --strict-red exit codes."""
        c2_path = str(DENSITY_DIR / "fig-density-c2.html")
        d6_path = str(CALIB_DIR / "d6-box200.html")

        proc_ok = subprocess.run(
            [sys.executable, str(HERE / "score_layout.py"), "--format", "json", "--strict-red", c2_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc_ok.returncode, 0)
        data = json.loads(proc_ok.stdout)
        self.assertEqual(data["band"], "Green")

        proc_red = subprocess.run(
            [sys.executable, str(HERE / "score_layout.py"), "--strict-red", d6_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(proc_red.returncode, 1)


if __name__ == "__main__":
    unittest.main()
