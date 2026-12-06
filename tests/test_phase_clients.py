import io
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import bench_fresh_tokens as fresh
import bench_local_chat as chat
import phase_metrics as metrics


@unittest.skipUnless(sys.platform == "linux", "requires Linux telemetry")
class BenchmarkClients(unittest.TestCase):
    def test_buffered_native_response_preserves_counts_and_ttft_provenance(self):
        def completion(url, body):
            self.assertFalse(body["stream"])
            self.assertFalse(body["cache_prompt"])
            time.sleep(.02)
            return {"content":"correct","timings":{"prompt_n":64,"predicted_n":3,"prompt_ms":12,
                                                  "predicted_ms":7,"cache_n":0}}
        with tempfile.TemporaryDirectory() as root:
            with metrics.observe("buffered-client",ram=root) as m:
                with patch.object(fresh,"post",side_effect=completion), patch.object(
                    fresh,"prepare_document",return_value=("prompt",list(range(64)),10,lambda t:t=="correct")
                ):
                    result=fresh.measure("http://local",64,3,7,repeat=2,meter=m,native_serial=True)
            self.assertEqual(result["output_n"],3)
            r=metrics.lookup_ref(m.ref(),root,["scored-2"])["requests"]
            self.assertEqual(r["native_serial_count"],1)
            self.assertEqual(r["first_token_observed"],0)
            self.assertEqual(r["latency_ms"]["tpot_native"]["mean"],3.5)

    def test_chat_ignores_stream_metadata_and_retains_chunk_gaps(self):
        chunks = [
            {"choices":[{"delta":{"role":"assistant"}}]},
            {"choices":[{"delta":{"reasoning_content":"think"}}]},
            {"choices":[{"delta":{"content":"4"}}]},
            {"choices":[{"delta":{"content":"2"}}]},
            {"choices":[],"usage":{"completion_tokens":3}},
        ]
        data=b"".join(b"data: "+json.dumps(c).encode()+b"\n" for c in chunks)+b"data: [DONE]\n"
        with tempfile.TemporaryDirectory() as root:
            with metrics.observe("streamed-client",ram=root) as m:
                with patch.object(chat,"urlopen",return_value=io.BytesIO(data)):
                    result=chat.run("http://local","fixture","question",meter=m,label="scored")
            self.assertEqual(result["answer"],"42")
            r=metrics.lookup_ref(m.ref(),root,["scored"])["requests"]
            self.assertEqual(r["first_token_observed"],1)
            self.assertEqual(r["latency_ms"]["stream_chunk_gap"]["samples"],2)
            self.assertNotIn("single_token_delivery_gap",r["latency_ms"])


if __name__=="__main__":
    unittest.main()
