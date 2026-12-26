"""Environment diagnostics."""
from __future__ import annotations

import importlib
import shutil
import sys


def doctor() -> int:
    modules = ["gmsh", "numpy", "scipy", "meshio", "pyvista", "vtk", "streamlit"]
    failed = False
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")
    for name in modules:
        try:
            module = importlib.import_module(name)
            print(f"[OK] {name}: {getattr(module, '__version__', 'imported')}")
        # Native extensions can fail with exceptions other than ImportError;
        # diagnostics must report the broken module and continue checking.
        except Exception as exc:  # noqa: BLE001
            failed = True
            print(f"[MISSING] {name}: {exc}")
    ccx = shutil.which("ccx")
    if ccx:
        print(f"[OK] CalculiX: {ccx}")
    else:
        failed = True
        print("[MISSING] CalculiX executable 'ccx' not found on PATH")
    return 1 if failed else 0


def main() -> None:
    raise SystemExit(doctor())


if __name__ == "__main__":
    main()
