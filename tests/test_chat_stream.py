"""Check which turns a local OpenAI-compatible chat server receives."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.error import URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import grtx_chat


def reply(text, *, complete=True):
    event = json.dumps({"choices": [{"delta": {"content": text}}]})
    stream = f": heartbeat\n\ndata: {event}\n\n"
    if complete:
        stream += "data: [DONE]\n"
    return io.BytesIO(stream.encode())


class LocalChat(unittest.TestCase):
    def test_only_completed_turns_reach_history_and_new_clears_it(self):
        for failure in ("truncated", "disconnect", "server"):
            with self.subTest(failure=failure):
                interrupted = {
                    "truncated": reply("unfinished", complete=False),
                    "disconnect": URLError("connection lost"),
                    "server": io.BytesIO(b'data: {"error":{"message":"context full"}}\n'),
                }[failure]
                responses = [reply("one"), interrupted, reply("two"), reply("fresh")]
                prompts = ["first", "failed", "retry", "/new", "start over", "/quit"]
                with patch("builtins.input", side_effect=prompts), redirect_stdout(io.StringIO()), \
                     patch.object(grtx_chat, "urlopen", side_effect=responses) as server:
                    grtx_chat.conversation("http://localhost", "local-model")
                messages = [json.loads(call.args[0].data)["messages"] for call in server.call_args_list]
                self.assertEqual([[turn["content"] for turn in history] for history in messages],
                                 [["first"], ["first", "one", "failed"], ["first", "one", "retry"], ["start over"]])
