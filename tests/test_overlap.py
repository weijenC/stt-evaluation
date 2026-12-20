import unittest

from overlap import compare, demo_rows, route_cases


class OverlapTests(unittest.TestCase):
    def setUp(self):
        self.cases = [dict(case_id=str(i), reference_text=f"case {i}", wav=f"wav{i}", flac=f"flac{i}")
                      for i in range(4)]
        self.evaluation, self.training = demo_rows(self.cases, "clean", "wav")

    def test_clean_and_text_only(self):
        self.assertEqual(compare(self.evaluation, self.training)["decision"], "PASS")
        evaluation, inventory = demo_rows(self.cases, "review", "wav")
        report = compare(evaluation, inventory)
        self.assertEqual(report["decision"], "REVIEW")
        self.assertEqual(report["findings"][0]["rule"], "SAME_TEXT")

    def test_mixed_counts_cases_once(self):
        evaluation, inventory = demo_rows(self.cases, "mixed", "flac")
        self.assertEqual(evaluation[0]["audio_sha256"], "flac0")
        report = compare(evaluation, inventory)
        self.assertEqual(report["decision"], "BLOCK")
        self.assertEqual(report["affected_cases"], 3)
        self.assertEqual([(f["case_id"], f["item_id"], f["rule"]) for f in report["findings"]], [
            ("0", "T01", "EXACT_AUDIO"), ("1", "T02", "SAME_TEXT"),
            ("2", "V01", "PARENT_AUDIO"), ("2", "V01", "SAME_FAMILY")])

    def test_both_partitions_and_parent_directions(self):
        for split in ["TRAIN", "VALIDATION"]:
            for changes in [{"audio_sha256": "wav0"}, {"parent_audio_sha256": "wav0"}]:
                item = dict(self.training[0], split=split, **changes)
                self.assertEqual(compare(self.evaluation, [item])["decision"], "BLOCK")
        self.evaluation[0]["parent_audio_sha256"] = self.training[0]["audio_sha256"]
        self.assertEqual(compare(self.evaluation, self.training)["decision"], "BLOCK")

    def test_intervals(self):
        left = dict(self.evaluation[0], start_ms=0, end_ms=100)
        right = dict(self.training[0], source_system=left["source_system"], source_id=left["source_id"])
        self.assertEqual(compare([left], [right])["decision"], "REVIEW")
        for start, expected in [(100, "REVIEW"), (99, "BLOCK")]:
            right.update(start_ms=start, end_ms=200)
            self.assertEqual(compare([left], [right])["decision"], expected)

    def test_four_outcomes_and_precedence(self):
        cases, inventory = demo_rows(self.cases, "per_case", "wav")
        report = compare(cases, inventory)
        self.assertEqual(route_cases(cases, report["findings"]),
                         {"0": "BLOCK", "1": "REVIEW", "2": "UNKNOWN", "3": "PASS"})
        cases[2]["audio_sha256"] = inventory[0]["audio_sha256"]
        self.assertEqual(route_cases(cases, compare(cases, inventory)["findings"])["2"], "BLOCK")
