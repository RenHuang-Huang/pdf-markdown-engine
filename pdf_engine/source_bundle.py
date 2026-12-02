"""Fetch and verify the exact upstream source archives included in engine images."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent


def verify_or_fetch(*, fetch: bool = False) -> None:
    manifest = json.loads((ROOT / "source-manifest.json").read_text())
    target = ROOT / "source-bundle"
    if fetch:
        target.mkdir(exist_ok=True)
    for item in manifest["archives"]:
        name = item["filename"]
        if Path(name).name != name or not name.endswith(".tar.gz"):
            raise ValueError("Unsafe source archive name")
        path = target / name
        if not path.exists() and fetch:
            pending = path.with_suffix(path.suffix + ".part")
            digest = hashlib.sha256()
            try:
                with urlopen(item["url"], timeout=60) as src, pending.open("wb") as dst:
                    for block in iter(lambda: src.read(1024 * 1024), b""):
                        digest.update(block)
                        dst.write(block)
                if digest.hexdigest() != item["sha256"]:
                    raise ValueError(f"Source hash mismatch: {name}")
                pending.replace(path)
            finally:
                pending.unlink(missing_ok=True)
        if not path.exists():
            raise FileNotFoundError(f"Run source_bundle.py --fetch before building: {name}")
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != item["sha256"]:
            raise ValueError(f"Source hash mismatch: {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    verify_or_fetch(fetch=args.fetch)
