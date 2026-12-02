"""Assert the separate engine has only the approved PDF wheel set."""
import importlib.metadata
import importlib.util
import argparse
import re
from pathlib import Path


def check():
    for package in ("pymupdf", "pymupdf4llm", "tabulate"):
        importlib.metadata.distribution(package)
    try:
        importlib.metadata.distribution("pymupdf-layout")
    except importlib.metadata.PackageNotFoundError:
        pass
    else:
        raise RuntimeError("PyMuPDF Layout must not be installed")
    if importlib.util.find_spec("pymupdf.layout") is not None:
        raise RuntimeError("pymupdf.layout must not be importable")


def check_lock(path: Path):
    content = path.read_text()
    for package in ("pymupdf", "pymupdf4llm", "tabulate"):
        if not re.search(rf"^{package}==", content, re.M):
            raise RuntimeError(f"{package} missing from engine lock")
    if re.search(r"^(pymupdf-layout|onnxruntime)==", content, re.M):
        raise RuntimeError("Noncommercial Layout dependency in engine lock")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lock", type=Path)
    parser.add_argument("--skip-installed", action="store_true")
    args = parser.parse_args()
    if args.lock:
        check_lock(args.lock)
    if not args.skip_installed:
        check()
