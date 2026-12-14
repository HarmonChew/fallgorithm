"""Fast checks for the release artifacts, without playing new games."""
import hashlib
import json
import unittest
from unittest.mock import patch

import fallgorithm as f


class ReleaseTests(unittest.TestCase):
    def test_weight_provenance(self):
        sweeps = json.loads((f.ROOT / "training/sweeps.json").read_text())
        files = {name for cfg in f.AGENTS.values() for name in cfg["weights"].values()}
        self.assertEqual(len(files), 5)
        for name in files:
            sha = hashlib.sha256((f.ROOT / "weights" / name).read_bytes()).hexdigest()
            self.assertEqual(sha, sweeps[name[:-4]]["weights"]["sha256"])

    def test_public_artifacts_match_the_two_agent_settings(self):
        self.assertEqual(set(f.AGENTS), {"20hz", "30hz"})
        expected = {name for spec in f.AGENTS.values() for name in spec["weights"].values()}
        self.assertEqual({path.name for path in (f.ROOT / "weights").glob("*.bin")}, expected)
        data = f.ROOT / "docs/static/data"
        games = json.loads((data / "games.json").read_text())["games"]
        self.assertEqual(len(games), 2)
        self.assertEqual({game["seed"] for game in games}, {58643})
        self.assertEqual({game["tap_hz"] for game in games}, {20, 30})
        figures = json.loads((data / "summary.json").read_text())
        self.assertEqual(set(figures), {"comparison", "betatetris_source"})
        for game in games:
            hz = str(game["tap_hz"])
            name = f"Fallgorithm {hz}Hz"
            self.assertEqual(game["agent"], name)
            self.assertEqual(figures["comparison"][hz]["agent"], name)

    def test_seed_lists(self):
        for dataset, count in [("heldout", 1000), ("comparison", 2000)]:
            one, two = [f.records(agent, dataset) for agent in f.AGENTS]
            seeds = [r["seed"] for r in one]
            self.assertEqual(len(seeds), count)
            self.assertEqual(len(set(seeds)), count)
            self.assertEqual(seeds, [r["seed"] for r in two])
        self.assertTrue(all("inputs_sha256" in g for g in f.records("20hz", "heldout")))
        self.assertFalse(any("inputs_sha256" in g for g in f.records("30hz", "heldout")))

    def test_timers_are_independent(self):
        f.check_taps(bytes([1, 8, 0, 2]), 3)
        with self.assertRaises(ValueError):
            f.check_taps(bytes([1, 0, 2]), 3)

    def test_every_record_field_checked(self):
        row = f.records("30hz", "heldout")[0]
        for key in row:
            self.assertIn(key, f.differences(row, row | {key: "changed"}))

    def test_native_arguments(self):
        for agent, interval in (("20hz", 3), ("30hz", 2)):
            with patch.object(f.native, "play_game", return_value=({"inputs": b""}, None)) as call:
                f.play(agent, 7)
                args = call.call_args.kwargs
                self.assertEqual(args["limits"].tap_interval, interval)
                self.assertEqual(args["limits"].reaction_frames, 18)
                self.assertEqual(args["deep3"], [29, 1000, 2, 2, 2])
                self.assertEqual(args["mid_from_lines"], 230)
                self.assertEqual(args["late_from_lines"], 320)
                self.assertEqual(args["line_cap"], 430)

    def test_release_check_matches_the_first_28_seeds(self):
        report = json.loads((f.ROOT / "bench/verification.json").read_text())
        for agent in f.AGENTS:
            results = report["outcomes"][agent]
            self.assertEqual(len(results), 28)
            for expected, actual in zip(f.records(agent, "heldout")[:28], results):
                self.assertEqual(actual["agent"], agent)
                self.assertEqual(f.differences(expected, actual), {})
