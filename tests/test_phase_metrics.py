from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import phase_metrics as metrics  # noqa: E402 (checkout scripts)


class PhaseAttribution(unittest.TestCase):
    def test_native_boundaries_are_inside_every_possible_alignment(self):
        windows, method = metrics.bounded_intervals(0., 1., None, False, 650., 250., True)
        self.assertEqual(method, "native_timing_bounds")
        for lead in (0., .05, .1):
            for gap in (0., .1-lead):
                actual = {"prefill": (lead, lead+.65), "decode": (lead+.65+gap, lead+.9+gap)}
                for phase, lo, hi in windows:
                    self.assertGreaterEqual(lo + 1e-10, actual[phase][0])
                    self.assertLessEqual(hi - 1e-10, actual[phase][1])

    def test_unknown_or_impossible_native_clocks_remain_unsplit(self):
        for p, d, serial in ((800., 400., True), (200., 300., False), (None, 300., True)):
            self.assertEqual(metrics.bounded_intervals(0., 1., None, False, p, d, serial),
                             ([], "unsplit_request"))

    @unittest.skipUnless(sys.platform == "linux", "requires Linux procfs and UNIX sockets")
    def test_child_receipt_filters_requests_and_keeps_delivery_counts_separate(self):
        child = """
import phase_metrics
m = phase_metrics.current()
m.request_start('scored', streaming=True)
for count in (1, 2, 1, 1, None):
    m.stream_event(count)
m.request_end({'predicted_ms': 4.}, output_n=6)
"""
        with tempfile.TemporaryDirectory() as tmp:
            with metrics.observe("test",ram=tmp) as m:
                m.request_start("warmup")
                m.request_end()
                env = m.child_env()
                env["PYTHONPATH"] = str(SCRIPTS)
                subprocess.run([sys.executable, "-c", child], env=env, check=True)
            ref = m.receipt_ref()
            whole = metrics.lookup_ref(ref,tmp)
            self.assertEqual(whole["status"],"complete")
            self.assertEqual(whole["requests"]["count"],2)
            result = metrics.lookup_ref(ref,tmp,["scored"])["requests"]
            self.assertEqual(result["count"],1)
            self.assertEqual(result["first_token_observed"],1)
            self.assertEqual(result["latency_ms"]["stream_chunk_gap"]["samples"],4)
            self.assertEqual(result["latency_ms"]["single_token_delivery_gap"]["samples"],1)
            self.assertNotIn("ttft_observed",metrics.lookup_ref(ref,tmp,["warmup"])["requests"]["latency_ms"])
            self.assertIsNone(metrics.lookup_ref(ref,tmp,["missing"]))
            with self.assertRaises(ValueError):
                metrics.lookup_ref(dict(ref,sha256="0"*64),tmp)

    def test_gaps_have_bounded_histograms(self):
        histograms = {}
        for gap in range(12000):
            metrics.latency_observation(histograms,"delivery",gap)
        bins = histograms["delivery"]
        self.assertEqual(sum(bins),12000)
        self.assertEqual(len(bins),len(metrics.LATENCY_BOUNDS)+1)
        self.assertGreaterEqual(metrics.quantile_bound(bins,.95),.95*12000)


if __name__ == "__main__":
    unittest.main()
