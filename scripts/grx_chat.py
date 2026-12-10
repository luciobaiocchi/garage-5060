"""Start the selected replay server and stream a local terminal conversation."""
from http.client import IncompleteRead
import json
import os
import re
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from assist_weights import assist, file_size
from chat_catalog import ROOT
from grx import setting
from replay_recommendation import required_artifacts, select


def launch_config(profile, assets_override, executable_override, *, interactive=False):
    recipe = ROOT / profile["path"]
    doc = json.loads(recipe.read_text())
    cfg = select(doc, profile["quant"], profile["objective"])["configuration"]
    engine = cfg["engine"]
    directory = assets_override or setting(f"{engine.upper()}_ASSETS") or setting("MODELS")
    if not directory:
        directory = ROOT / "models" if (ROOT / "models").is_dir() else Path.cwd() / "models"
    assets = Path(directory).expanduser().resolve()
    files = {name: item for name, item in required_artifacts(cfg, doc["artifacts"]).items()
             if not name.endswith(".tar.gz")}
    nested = assets / "iq4" / profile["quant"]
    if any((nested / name).is_file() for name in files) and not any((assets / name).is_file() for name in files):
        assets = nested
    while not all(file_size(assets / name) == item["bytes"] for name, item in files.items()):
        if not interactive:
            raise ValueError(f"Missing or incomplete weights in {assets}. Set --assets to their folder.")
        print(f"Model folder: {assets}")
        choice = input("[D] Review download, [F] choose folder, [Enter] back: ").strip().lower()
        if choice == "f":
            folder = input("Weights folder: ").strip()
            if folder:
                assets = Path(folder).expanduser().resolve()
        elif choice == "d":
            if not assist(files, assets, (nested,)):
                return None
        else:
            return None
    name = "ninfer-serve" if engine == "ninfer" else "llama-server"
    default = ROOT / ("qwen4-sm120a" if engine == "ninfer" else "models/llama-runtime") / name
    if not default.is_file():
        default = Path.cwd() / default.relative_to(ROOT)
    binary = executable_override or setting(f"{engine.upper()}_BIN") or (str(default) if default.is_file() else name)
    executable = shutil.which(os.path.expanduser(binary))
    if not executable:
        raise ValueError(f"Cannot find {binary}. Set --executable to the prepared {name}.")
    flags = cfg["args"]
    port = int(flags[flags.index("--port")+1])
    return assets, Path(executable).resolve(), port


def read_reply(response):
    """Display streamed tokens and return a reply only after the server finishes."""
    answer = []
    for raw in response:
        if not raw.startswith(b"data:"):
            continue
        data = raw[5:].strip()
        if data == b"[DONE]":
            return "".join(answer)
        event = json.loads(data)
        if "error" in event:
            details = event["error"]
            message = details.get("message") if isinstance(details, dict) else details
            raise ValueError(message or "Generation failed")
        for choice in event.get("choices", []):
            piece = choice.get("delta", {}).get("content") or ""
            answer.append(piece)
            print("".join(c for c in piece if c.isprintable() or c in "\n\t"), end="", flush=True)
    raise ValueError("The reply was interrupted")


def conversation(endpoint, model):
    print("Chat is ready. /new clears the conversation. /quit closes the server.")
    history = []
    while True:
        message = input("\nYou › ").strip()
        if message == "/quit":
            return
        if message == "/new":
            history.clear()
            print("New conversation.")
            continue
        if not message:
            continue
        turn = {"role": "user", "content": message}
        payload = dict(model=model, messages=[*history, turn], stream=True,
                       chat_template_kwargs={"enable_thinking": False}, max_tokens=1024)
        request = Request(endpoint + "/v1/chat/completions", json.dumps(payload).encode(),
                          {"Content-Type": "application/json"})
        print("Assistant › ", end="", flush=True)
        try:
            with urlopen(request, timeout=600) as response:
                answer = read_reply(response)
        except HTTPError as error:
            print(f"Request failed (HTTP {error.code}). Use /new to start a fresh context.")
            continue
        except (URLError, ConnectionError, TimeoutError, IncompleteRead, ValueError) as error:
            print(f"\n{error}. You can resend your message.")
            continue
        print()
        if answer:
            history.extend([turn, {"role": "assistant", "content": answer}])


def pi_conversation(binary, endpoint, model, context):
    with tempfile.TemporaryDirectory(prefix="garage-pi-") as directory:
        provider = {"baseUrl": endpoint + "/v1", "api": "openai-completions",
                    "apiKey": "local", "models": [{"id": model, "input": ["text"],
                                                   "contextWindow": context, "maxTokens": 1024}]}
        (Path(directory) / "models.json").write_text(json.dumps({"providers": {"garage": provider}}))
        result = subprocess.run([binary, "--agent-dir", directory, "--model", "garage/" + model,
                                 "--thinking", "off", "--offline", "--no-session", "--no-extensions",
                                 "--no-mcp", "--no-skills", "--no-builtin-tools", "--no-context-files",
                                 "--system-prompt", "You are a helpful local chat assistant."])
        if result.returncode:
            raise RuntimeError(f"Pi exited with status {result.returncode}.")


def chat(profile, assets, binary, port, *, pi=None):
    endpoint = f"http://127.0.0.1:{port}"
    with socket.socket() as check:
        if check.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError(f"Port {port} is already in use.")
    cmd = [sys.executable, str(ROOT / "scripts/replay_recommendation.py"), "serve",
           str(ROOT / profile["path"]), "--quant", profile["quant"], "--objective", profile["objective"],
           "--assets", str(assets), "--executable", str(binary)]
    env = os.environ.copy()
    if profile["engine_id"] == "llama":
        env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, [str(binary.parent), env.get("LD_LIBRARY_PATH")]))
        listing = subprocess.run([binary, "--list-devices"], env=env, capture_output=True, text=True, timeout=30)
        if listing.returncode or not re.search(r"^\s*CUDA\d+:", listing.stdout + listing.stderr, re.MULTILINE):
            raise RuntimeError("llama.cpp could not list a CUDA device. Check the CUDA runtime library path.")
    print(f"Starting {profile['model']} · {profile['quant']} on {endpoint}. Verifying weights and loading…", flush=True)
    with tempfile.TemporaryFile() as log:
        proc = subprocess.Popen(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            deadline = time.monotonic() + 600
            models = []
            while proc.poll() is None:
                try:
                    with urlopen(endpoint + "/health", timeout=2) as health:
                        ready = json.load(health).get("status") == "ok"
                    if ready:
                        with urlopen(endpoint + "/v1/models", timeout=2) as response:
                            models = json.load(response)["data"]
                        if models:
                            break
                except (URLError, TimeoutError):
                    pass
                if time.monotonic() >= deadline:
                    break
                time.sleep(.5)
            if proc.poll() is None and models:
                if pi:
                    pi_conversation(pi, endpoint, models[0]["id"], profile["input"])
                else:
                    conversation(endpoint, models[0]["id"])
                return
            log.seek(max(0, log.seek(0, 2) - 2000))
            raise RuntimeError("Server startup failed or timed out.\n" + log.read().decode(errors="replace"))
        finally:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            except ProcessLookupError:
                proc.wait()
