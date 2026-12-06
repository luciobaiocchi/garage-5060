import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import bench_qwen4_focus as bench
import ninfer_shared_runtime as shared


class FocusedQwen(unittest.TestCase):
    def test_exact_native_counts_and_output_ids(self):
        target = [4, 5, 6]
        output = [7] * 128
        proof = {"documents": [{"seed": s, "rows": 2, "input_ids_sha256": bench.ids_digest(target),
                                "output_ids_sha256": bench.ids_digest(output)} for s in (6138, 6139)]}
        def document(endpoint, context, seed, workload, index, rows):
            self.assertEqual((seed, index), (6137 + index, index))
            return "text", target, rows, lambda content: content == "found"
        def post(url, data):
            if url.endswith("/tokenize"):
                return {"tokens": [1]}
            self.assertFalse(data["cache_prompt"])
            return {"content": "found", "tokens": output, "timings": {"prompt_n": 3, "predicted_n": 128, "cache_n": 0,
                    "draft_n": 140, "draft_n_accepted": 80, "prompt_ms": 1.5, "predicted_ms": 1270}}
        with patch.object(bench, "prepare_document", document), patch.object(bench, "post", post):
            r = bench.measure("http://unused", proof)
            self.assertEqual((r["prefill_tps_p50"], r["decode_tps_p50"]), (2000, 100))
            wrong = copy.deepcopy(proof)
            wrong["documents"][1]["output_ids_sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                bench.measure("http://unused", wrong)

    def test_unchanged_launcher_does_not_authorize_another_backend(self):
        recipe = json.loads(bench.RECIPE.read_text())
        spec = copy.deepcopy(recipe["quantizations"]["UD-IQ1_S"]["profiles"][0]["configuration"]["source_build"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / shared.RUNTIME).parent.mkdir(parents=True)
            data = {"ninfer-serve": b"launcher", shared.RUNTIME: b"backend", shared.ARCH: b"120a\n", shared.PROFILE: b"profile"}
            for path, content in data.items():
                (root / path).write_bytes(content)
            (root / "ninfer-serve").chmod(0o700)
            name = "libcudart.so.13"
            dep = root / shared.RUNTIME.parent / name
            dep.write_bytes(b"cuda")
            spec.update(shared_dependencies={name: shared.digest(dep)}, tested_binary_sha256=shared.digest(root / "ninfer-serve"),
                        tested_runtime_sha256=shared.digest(root / shared.RUNTIME), application_profile_sha256=shared.digest(root / shared.PROFILE))
            spec.pop("recipe_sha256")
            spec["recipe_sha256"] = shared.checksum(spec)
            exe = str(root / "ninfer-serve")
            self.assertEqual(shared.verified_executable(spec, exe), exe)
            (root / shared.RUNTIME).write_bytes(b"changed")
            with self.assertRaises(ValueError):
                shared.verified_executable(spec, exe)
