"""Build step: download the built-in AI model that echo_app/ai/engines.py names in LOCAL_MODEL, so the installer can bundle it."""
import re
from pathlib import Path
from huggingface_hub import hf_hub_download

src = (Path(__file__).resolve().parent.parent / "echo_app" / "ai" / "engines.py").read_text(encoding="utf-8")
name, repo, file = re.search(r'LOCAL_MODEL = \(\s*"([^"]*)",\s*"([^"]+)",\s*"([^"]+)",?\s*\)', src).groups()
print(f"Bundling {name}: {repo}/{file}")
hf_hub_download(repo, file, local_dir="models/qwen")
