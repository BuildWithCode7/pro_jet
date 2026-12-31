"""Resume and verify public model downloads, independent of any customer photo."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import time

from filelock import FileLock, Timeout
import requests

ROOT = Path(os.environ["LOCALAPPDATA"]) / "ShopSphere/vton/weights"
FILES = [
    ("fashn-vton-1.5", "model.safetensors", "d6cd38286885bc29fa487ea9383f80ffeb95862e7747c630d42c5d3c05bdd35a"),
    ("DWPose", "dwpose/yolox_l.onnx", "7860ae79de6c89a3c1eb72ae9a2756c0ccfbe04b7791bb5880afabd97855a411"),
    ("DWPose", "dwpose/dw-ll_ucoco_384.onnx", "724f4ff2439ed61afb86fb8a1951ec39c6220682803b4a8bd4f598cd913b1843"),
    ("fashn-human-parser", "parser/model.safetensors", "e43c8c8a9b04f28798f0a4630cf18caa2cdb27a0d454fae43a5716e6f7078244"),
    ("fashn-human-parser", "parser/config.json", "87bd5b66419dbfa7c02cfbeb94e292454863b1606c5df29526b19a6c1de70d9f"),
]


def download(entry):
    repo, name, digest = entry
    target = ROOT / name
    if target.is_file():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(target.suffix + ".part")
    url = f"https://huggingface.co/fashn-ai/{repo}/resolve/main/{target.name}?download=true"
    for attempt in range(10):
        offset = partial.stat().st_size if partial.exists() else 0
        print(f"Intel try-on: downloading {name} from byte {offset}", flush=True)
        try:
            with requests.get(url, stream=True, headers={"Range": f"bytes={offset}-"},
                              timeout=(15, 45)) as response:
                if response.status_code == 416:
                    partial.unlink(missing_ok=True)
                    continue
                response.raise_for_status()
                if response.status_code == 206:
                    if not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
                        raise ValueError("Unexpected byte range")
                else:
                    offset = 0
                with partial.open("ab" if offset else "wb") as output:
                    for chunk in response.iter_content(32768):
                        output.write(chunk)
            with partial.open("rb") as f:
                valid = hashlib.file_digest(f, "sha256").hexdigest() == digest
            if not valid:
                partial.unlink()
                raise ValueError(f"Model checksum mismatch for {name}")
            partial.replace(target)
            print(f"Intel try-on: verified {name}", flush=True)
            return
        except requests.RequestException as exc:
            print(f"Retrying {name}: {type(exc).__name__}", flush=True)
            time.sleep(min(30, 2 ** attempt))
    raise RuntimeError(f"Could not download {name}. Restart the backend to resume.")


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(ROOT / "download.lock", timeout=0), ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(download, FILES))
    except Timeout:
        print("Intel try-on download already in progress.")
