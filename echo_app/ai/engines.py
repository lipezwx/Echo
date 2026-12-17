"""The AIs Echo can talk to: the built-in one, Ollama, LM Studio, NVIDIA, and your Claude, ChatGPT or Gemini plan."""

import json, math, os, re, shutil, sys, threading, time, urllib.request, urllib.error
from pathlib import Path
from echo_app.ai.prompts import SCHEMA, SYS, cards_sys
from echo_app.config import DATA, HERE, S, cfg, log
from echo_app.i18n import tr

# ---------- smart cards: a built-in AI on this computer, or a bigger one on NVIDIA ----------
LOCAL_MODEL = (
    "Qwen3 1.7B",
    "unsloth/Qwen3-1.7B-GGUF",
    "Qwen3-1.7B-Q4_K_M.gguf",
)  # newer and smarter than Qwen 2.5, same size
NV_MODELS = [
    ("DeepSeek V3.1", "deepseek-ai/deepseek-v3.1"),
    ("Qwen3 Next 80B", "qwen/qwen3-next-80b-a3b-instruct"),
    ("Llama 3.3 70B", "meta/llama-3.3-70b-instruct"),
]
NV_DEFAULT, NV_BASE = NV_MODELS[0][1], "https://integrate.api.nvidia.com/v1"

_local, _llock = None, threading.Lock()


def local_file():
    for p in (HERE / "models" / "qwen" / LOCAL_MODEL[2], DATA / "models" / LOCAL_MODEL[2]):
        if p.exists():
            return p
    return None


def fetch_local():
    """Only when run from source: the installer already includes the model."""
    dest = DATA / "models" / LOCAL_MODEL[2]
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(".part")
    with (
        urllib.request.urlopen(
            f"https://huggingface.co/{LOCAL_MODEL[1]}/resolve/main/{LOCAL_MODEL[2]}", timeout=60
        ) as r,
        open(part, "wb") as f,
    ):
        shutil.copyfileobj(r, f, 1 << 20)
    part.replace(dest)
    return dest


def local_llm():
    global _local
    with _llock:
        if _local is None:
            from llama_cpp import Llama

            cores = os.cpu_count() or 4
            kw = dict(
                model_path=str(local_file() or fetch_local()),
                n_ctx=3072,
                n_batch=512,
                verbose=False,
                use_mmap=True,
                chat_format=(
                    "chatml" if "qwen" in LOCAL_MODEL[2].lower() else None
                ),  # Qwen's own plain format: no template surprises
                n_threads=max(2, min(12, cores // 2 if cores > 4 else cores)),
                n_threads_batch=max(2, min(16, cores)),
            )
            # No prompt-lookup draft model: in llama-cpp-python it switches on per-token logits without making room for them,
            # so any answer longer than n_batch tokens crashes ("could not broadcast ... into shape (0,)").
            try:
                _local = Llama(flash_attn=True, **kw)  # faster where the CPU build supports it
            except Exception:
                _local = Llama(**kw)
            try:
                from llama_cpp import LlamaRAMCache

                _local.set_cache(LlamaRAMCache(capacity_bytes=256 << 20))  # the long instructions are only read once
            except Exception as e:
                log(f"no prompt cache: {e}")
    return _local


def ask_local(text, sys_=SYS, schema=SCHEMA, tokens=560):
    """The built-in AI. With a schema the answer is held to valid JSON as it's written; without one it's plain text."""
    m = local_llm()
    user = text + (
        "\n/no_think" if "qwen3" in LOCAL_MODEL[2].lower() else ""
    )  # Qwen3: answer directly, no long thinking
    msgs = [{"role": "system", "content": sys_}, {"role": "user", "content": user}]
    fmt = {"response_format": {"type": "json_object", "schema": schema}} if schema else {}
    with _llock:  # one request at a time on the same model
        ask = lambda: m.create_chat_completion(messages=msgs, temperature=0.2, top_p=0.9, max_tokens=tokens, **fmt)
        try:
            r = ask()
        except Exception as e:
            if getattr(m, "cache", None) is None:
                raise
            log(f"prompt cache off: {e}")
            m.set_cache(None)  # if the saved instructions ever trip it up, carry on without them
            r = ask()
    return r["choices"][0]["message"]["content"]


def prime_local():
    """Load the built-in AI and read its long instructions once, so the first real card is as quick as the rest."""
    m = local_llm()
    with _llock:
        m.create_chat_completion(
            messages=[{"role": "system", "content": cards_sys()}, {"role": "user", "content": "ok"}], max_tokens=1
        )
    return True


def ask_nvidia(text, sys_=SYS, schema=None, tokens=900):
    body = json.dumps(
        {
            "model": cfg("llm", NV_DEFAULT),
            "temperature": 0.3,
            "max_tokens": tokens,
            "messages": [{"role": "system", "content": sys_}, {"role": "user", "content": text}],
        }
    ).encode()
    r = urllib.request.Request(
        cfg("base", NV_BASE).rstrip("/") + "/chat/completions",
        body,
        {"Content-Type": "application/json", "Authorization": "Bearer " + cfg("key")},
    )
    return json.load(urllib.request.urlopen(r, timeout=60))["choices"][0]["message"]["content"]


# ---------- AI apps already on this computer: Ollama and LM Studio (Windows, macOS and Linux) ----------
AGENT_APPS = {
    "ollama": ("Ollama", "http://127.0.0.1:11434", "https://ollama.com/download"),
    "lmstudio": ("LM Studio", "http://127.0.0.1:1234", "https://lmstudio.ai"),
}
PREFER = [
    r"qwen3",
    r"qwen2\.5",
    r"gemma[-_ ]?3",
    r"llama[-_ ]?3\.[123]",
    r"mistral",
    r"phi[-_ ]?4",
    r"granite",
    r"llama",
]
LOCALNET = urllib.request.build_opener(
    urllib.request.ProxyHandler({})
)  # talk to this computer directly, never via a proxy


def model_rank(name):
    """Higher is better for making cards: a known good family, around 4 to 14 billion parameters."""
    n = name.lower()
    if any(x in n for x in ("embed", "rerank", "whisper", "tts", "clip")):
        return -1
    fam = next((len(PREFER) - i for i, pat in enumerate(PREFER) if re.search(pat, n)), 0)
    m = re.search(r"(\d+(?:\.\d+)?)\s*b\b", re.sub(r"[:_-]", " ", n))
    size = float(m.group(1)) if m else 4.0
    return fam * 10 + 6 - abs(math.log2(max(0.5, size) / 7)) - (4 if size > 20 else 0) - (25 if size < 2 else 0)


_AG = {"found": {}, "at": 0.0}


def find_agents(force=False):
    """Which local AI apps are running right now, and their models, best first. Takes a moment; remembered for a minute."""
    if not force and time.time() - _AG["at"] < 60:
        return _AG["found"]
    found = {}
    for key, (_, base, _) in AGENT_APPS.items():
        try:
            d = json.load(LOCALNET.open(base + ("/api/tags" if key == "ollama" else "/v1/models"), timeout=0.8))
            ms = [m["name"] for m in d.get("models", [])] if key == "ollama" else [m["id"] for m in d.get("data", [])]
            ms = sorted((m for m in ms if model_rank(m) >= 0), key=model_rank, reverse=True)
            if ms:
                found[key] = ms
        except Exception:
            pass
    _AG.update(found=found, at=time.time())
    return found


def agent_model(key):
    ms = find_agents().get(key, [])
    pick = str(cfg(f"{key}_model") or "")
    return pick if pick in ms else (ms[0] if ms else "")


def ask_ollama(text, sys_=SYS, schema=SCHEMA, tokens=700):
    m = agent_model("ollama")
    body = {
        "model": m,
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": 0.2, "num_predict": tokens},
        "messages": [{"role": "system", "content": sys_}, {"role": "user", "content": text}],
    }
    if schema:
        body["format"] = schema  # held to the card's shape as it's written
    if "qwen3" in m.lower():
        body["think"] = False  # straight to the answer, no long thinking
    r = urllib.request.Request(
        AGENT_APPS["ollama"][1] + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    return json.load(LOCALNET.open(r, timeout=120))["message"]["content"]


def ask_lmstudio(text, sys_=SYS, schema=SCHEMA, tokens=700):
    body = {
        "model": agent_model("lmstudio"),
        "temperature": 0.2,
        "max_tokens": tokens,
        "messages": [{"role": "system", "content": sys_}, {"role": "user", "content": text}],
    }
    if schema:
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "echo", "strict": True, "schema": schema},
        }
    r = urllib.request.Request(
        AGENT_APPS["lmstudio"][1] + "/v1/chat/completions",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    return json.load(LOCALNET.open(r, timeout=120))["choices"][0]["message"]["content"]


# ---------- your AI subscription: Claude, ChatGPT or Gemini ----------
# Pro / Plus / Gemini plans don't come with API keys, but each company's own app (Claude Code, Codex, Gemini CLI)
# signs in with your subscription account. Echo talks to that app. Without it, an API key works too.
CLOUD = {  # key: (name, app command, sign-in command, install page, API key page)
    "claude": (
        "Claude",
        "claude",
        "claude",
        "https://claude.com/claude-code",
        "https://console.anthropic.com/settings/keys",
    ),
    "chatgpt": (
        "ChatGPT",
        "codex",
        "codex login",
        "https://developers.openai.com/codex/cli",
        "https://platform.openai.com/api-keys",
    ),
    "gemini": ("Gemini", "gemini", "gemini", "https://geminicli.com", "https://aistudio.google.com/apikey"),
}
NOWIN = 0x08000000 if os.name == "nt" else 0  # no console window flashing on Windows


def app_dirs():
    """Where these apps usually live; a desktop app doesn't always get the same PATH as a terminal."""
    h = Path.home()
    ds = [
        h / ".local/bin",
        h / ".claude/local",
        h / ".npm-global/bin",
        h / ".bun/bin",
        h / ".volta/bin",
        h / ".cargo/bin",
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
        Path("/usr/bin"),
    ]
    if os.name == "nt":
        ds += [Path(os.environ.get("APPDATA", "")) / "npm", h / "AppData/Local/Programs/claude", h / ".claude/local"]
    return [str(d) for d in ds if d.is_dir()]


def app_env():
    e = dict(os.environ)
    e["PATH"] = os.pathsep.join([e.get("PATH", "")] + app_dirs())
    e.pop("CLAUDECODE", None)
    return e


def find_app(cmd):
    return shutil.which(cmd, path=app_env()["PATH"])


def run_app(key, prompt, timeout=180):
    """Ask the provider's own app (signed in with your subscription). The whole request goes in on stdin."""
    import subprocess, tempfile

    exe = find_app(CLOUD[key][1])
    if not exe:
        raise RuntimeError(f"{CLOUD[key][1]} isn't installed")
    with tempfile.TemporaryDirectory() as tmp:  # an empty folder: nothing of yours to read
        out = Path(tmp) / "answer.txt"
        args = {
            "claude": ["-p", "--output-format", "json", "--max-turns", "1"],
            "chatgpt": ["exec", "--skip-git-repo-check", "--sandbox", "read-only", "--ephemeral", "-o", str(out), "-"],
            "gemini": ["-p", "Follow the instructions in the input exactly.", "--output-format", "json"],
        }[key]
        cmd = (
            [os.environ.get("COMSPEC", "cmd"), "/c", exe] if exe.lower().endswith((".cmd", ".bat")) else [exe]
        ) + args
        r = subprocess.run(
            cmd,
            input=prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=timeout,
            cwd=tmp,
            env=app_env(),
            creationflags=NOWIN,
        )
        if key == "chatgpt":
            txt = out.read_text(encoding="utf-8") if out.exists() else r.stdout
        else:
            try:
                d = json.loads(r.stdout)
                txt = d.get("result") if key == "claude" else d.get("response")
            except Exception:
                txt = None
        if r.returncode != 0 or not txt:
            raise RuntimeError((r.stderr or r.stdout or "no answer").strip()[-300:])
        return txt


def http_json(url, body=None, headers=None, timeout=90):
    r = urllib.request.Request(
        url,
        json.dumps(body).encode() if body is not None else None,
        {"Content-Type": "application/json", **(headers or {})},
    )
    return json.load(urllib.request.urlopen(r, timeout=timeout))


def key_models(key, k):
    """The models this API key can use, best for flashcards first."""
    if key == "claude":
        ids = [
            m["id"]
            for m in http_json(
                "https://api.anthropic.com/v1/models",
                headers={"x-api-key": k, "anthropic-version": "2023-06-01"},
                timeout=20,
            )["data"]
        ]
        return sorted(
            ids, key=lambda m: ("sonnet" not in m, "haiku" not in m)
        )  # newest first already; Sonnet, then Haiku
    if key == "chatgpt":
        ids = [
            m["id"]
            for m in http_json(
                "https://api.openai.com/v1/models", headers={"Authorization": "Bearer " + k}, timeout=20
            )["data"]
        ]
        ids = [
            m
            for m in ids
            if re.match(r"gpt-\d", m)
            and not re.search(r"audio|realtime|transcribe|tts|image|search|instruct|codex|nano|\d{4}-\d\d-\d\d", m)
        ]
        ver = lambda m: tuple(float(x) for x in re.findall(r"\d+(?:\.\d+)?", m)[:1] or [0])
        return sorted(ids, key=lambda m: (ver(m), "mini" in m), reverse=True)
    ms = http_json(f"https://generativelanguage.googleapis.com/v1beta/models?key={k}", timeout=20)["models"]
    ids = [
        m["name"].split("/")[-1]
        for m in ms
        if "generateContent" in m.get("supportedGenerationMethods", []) and "gemini" in m["name"]
    ]
    ids = [m for m in ids if not re.search(r"tts|image|embedding|live|audio|exp", m)]
    ver = lambda m: float((re.findall(r"gemini-(\d+(?:\.\d+)?)", m) or ["0"])[0])
    return sorted(ids, key=lambda m: (ver(m), "flash" in m and "lite" not in m, "preview" not in m), reverse=True)


def ask_key(key, sys_, text, tokens, as_json=True):
    k, m = str(cfg(f"{key}_key")), str(cfg(f"{key}_model"))
    if key == "claude":
        d = http_json(
            "https://api.anthropic.com/v1/messages",
            {"model": m, "max_tokens": tokens * 2, "system": sys_, "messages": [{"role": "user", "content": text}]},
            {"x-api-key": k, "anthropic-version": "2023-06-01"},
            timeout=60,
        )
        return "".join(b.get("text", "") for b in d["content"])
    if key == "chatgpt":
        body = {
            "model": m,
            "max_completion_tokens": tokens * 4,
            "messages": [{"role": "system", "content": sys_}, {"role": "user", "content": text}],
        }
        if as_json:
            body["response_format"] = {"type": "json_object"}
        if re.match(r"(gpt-5|o\d)", m):
            body["reasoning_effort"] = "low"  # a flashcard needs little thinking: much quicker
        try:
            d = http_json(
                "https://api.openai.com/v1/chat/completions", body, {"Authorization": "Bearer " + k}, timeout=60
            )
        except urllib.error.HTTPError as e:
            if e.code != 400 or "reasoning_effort" not in body:
                raise
            body.pop("reasoning_effort")
            d = http_json(
                "https://api.openai.com/v1/chat/completions", body, {"Authorization": "Bearer " + k}, timeout=60
            )
        return d["choices"][0]["message"]["content"]
    gen = {"temperature": 0.2, **({"responseMimeType": "application/json"} if as_json else {})}
    d = http_json(
        f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={k}",
        {
            "systemInstruction": {"parts": [{"text": sys_}]},
            "contents": [{"role": "user", "parts": [{"text": text}]}],
            "generationConfig": gen,
        },
        timeout=60,
    )
    return "".join(p_.get("text", "") for p_ in d["candidates"][0]["content"]["parts"])


def cloud_asker(key):
    def ask(text, sys_=SYS, schema=SCHEMA, tokens=700):
        if cfg(f"{key}_via") == "key":
            return ask_key(key, sys_, text, tokens, as_json=bool(schema))
        return run_app(
            key,
            f"{sys_}\n\n" + ("Reply with the JSON only.\n\n" if schema else "") + f"The user said:\n{text}",
            timeout=120,
        )

    return ask


def connect_cloud(key, api_key=""):
    """One step: with a key, check it and pick the best model; otherwise make sure the signed-in app answers."""
    if api_key:
        ms = key_models(key, api_key.strip())
        if not ms:
            raise RuntimeError("no models for this key")
        S.setValue(f"{key}_key", api_key.strip())
        S.setValue(f"{key}_model", ms[0])
        S.setValue(f"{key}_via", "key")
        return f"{CLOUD[key][0]} · {ms[0]}"
    if not find_app(CLOUD[key][1]):
        raise FileNotFoundError(CLOUD[key][1])
    ans = run_app(key, 'Reply with exactly this JSON and nothing else: {"ok": true}', timeout=120)
    if "ok" not in ans:
        raise RuntimeError(ans[:200])
    S.setValue(f"{key}_via", "app")
    return CLOUD[key][0]


def open_sign_in(key):
    """Open a terminal running the app's own sign-in, which then opens your browser to sign in with your subscription."""
    import subprocess, shlex

    parts = CLOUD[key][2].split()
    exe = find_app(parts[0]) or parts[0]
    if os.name == "nt":
        subprocess.Popen(f'start "Echo sign-in" cmd /k ""{exe}" {" ".join(parts[1:])}"', shell=True, env=app_env())
        return True
    line = " ".join([shlex.quote(exe)] + parts[1:])
    if sys.platform == "darwin":
        subprocess.Popen(
            [
                "osascript",
                "-e",
                f'tell application "Terminal" to do script "{line}"',
                "-e",
                'tell application "Terminal" to activate',
            ]
        )
        return True
    for term in (
        ["x-terminal-emulator", "-e"],
        ["gnome-terminal", "--"],
        ["konsole", "-e"],
        ["xfce4-terminal", "-x"],
        ["xterm", "-e"],
    ):
        if shutil.which(term[0]):
            subprocess.Popen(term + ["sh", "-c", line + '; exec "${SHELL:-sh}"'], env=app_env())
            return True
    return False


ASK = {"ollama": ask_ollama, "lmstudio": ask_lmstudio, **{k: cloud_asker(k) for k in CLOUD}}


def engine():
    """The AI you picked. The built-in one unless you chose another; the old 'Automatic' means built-in too."""
    e = str(cfg("engine", "local"))
    return "local" if e == "auto" else e


def engines():
    """Which AIs to try, in order: the one you picked (if it's ready), and always the built-in AI after it."""
    e, out = engine(), []
    if e == "nvidia" and cfg("key"):
        out.append(("nvidia", ask_nvidia))
    if e in CLOUD and cfg(f"{e}_via"):
        out.append((e, ASK[e]))
    if e in AGENT_APPS and e in find_agents():
        out.append((e, ASK[e]))
    return out + [("local", ask_local)]


def engine_name(key):
    if key in CLOUD:
        return CLOUD[key][0] + (
            f" · {cfg(f'{key}_model')}" if cfg(f"{key}_via") == "key" else f" · {tr('your subscription')}"
        )
    return {"local": f"{LOCAL_MODEL[0]} (built-in)", "nvidia": "NVIDIA"}.get(
        key
    ) or f"{AGENT_APPS[key][0]} · {agent_model(key)}"
