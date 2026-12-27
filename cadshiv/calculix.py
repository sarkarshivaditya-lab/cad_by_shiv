"""CalculiX executable discovery and guarded run helper."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def find_calculix() -> str | None:
    return shutil.which("ccx")

def run_calculix(input_file: str | Path, timeout_seconds: int = 900) -> subprocess.CompletedProcess[str]:
    executable = find_calculix()
    if not executable:
        raise RuntimeError("CalculiX 'ccx' was not found on PATH. Install a compatible build and verify with ccx -v.")
    source = Path(input_file).resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if timeout_seconds <= 0:
        raise ValueError("Timeout must be positive.")
    result = subprocess.run([executable, "-i", source.stem], cwd=source.parent, capture_output=True, text=True, timeout=timeout_seconds, check=False)
    if result.returncode:
        raise RuntimeError(f"CalculiX returned {result.returncode}.\n{result.stdout[-3000:]}\n{result.stderr[-3000:]}")
    return result
