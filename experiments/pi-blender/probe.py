"""Probe streamed tool calling on a running local Garage chat server."""
import json
import secrets
from urllib.request import Request, urlopen

URL = "http://127.0.0.1:18636/v1"
QUESTION = "Call inspect_shot with shot pond_01. Its result has a receipt. Reply with that exact receipt."
SCHEMA = {"type": "object", "properties": {"shot": {"type": "string"}}, "required": ["shot"]}
TOOL = {"type": "function", "function": {"name": "inspect_shot", "description": "Read a local shot and return its receipt.", "parameters": SCHEMA}}


def completion(messages, tools):
    payload = dict(model="garage-qwen", messages=messages, tools=tools, stream=True,
                   temperature=0, max_tokens=512, cache_prompt=False, chat_template_kwargs={"enable_thinking": False})
    req = Request(URL + "/chat/completions", json.dumps(payload).encode(), {"Content-Type": "application/json"})
    calls = {}
    content = ""
    with urlopen(req, timeout=180) as response:
        for line in response:
            if not line.startswith(b"data: "):
                continue
            body = line[6:].strip()
            if body == b"[DONE]":
                break
            choice = json.loads(body)["choices"]
            if not choice:
                continue
            delta = choice[0]["delta"]
            content += delta.get("content") or ""
            for part in delta.get("tool_calls", []):
                call = calls.setdefault(part["index"], {"id": "", "type": "function", "function": {"name": "", "arguments": ""}})
                if part.get("id"):
                    call["id"] = part["id"]
                for key in ("name", "arguments"):
                    call["function"][key] += part.get("function", {}).get(key) or ""
    return content, list(calls.values())


def main():
    messages = [{"role": "user", "content": QUESTION}]
    content, calls = completion(messages, [TOOL])
    if len(calls) != 1:
        raise ValueError(f"Expected one native tool call, received {len(calls)}")
    call = calls[0]
    if not call["id"] or call["function"]["name"] != "inspect_shot" or json.loads(call["function"]["arguments"]) != {"shot": "pond_01"}:
        raise ValueError("Invalid tool request")
    receipt = secrets.token_hex(8)
    messages.extend([{"role": "assistant", "content": content, "tool_calls": calls},
                     {"role": "tool", "tool_call_id": call["id"], "content": json.dumps({"receipt": receipt})}])
    reply, extra = completion(messages, [TOOL])
    if extra or reply.strip() != receipt:
        raise ValueError(f"Tool response was not returned exactly: {reply!r}")
    print("PASS: native inspect_shot call, validated arguments, exact fresh receipt")


if __name__ == "__main__":
    main()
