"""Import the shared probe module from the hyphenated scenario workspace."""

import importlib.util
import sys
from pathlib import Path


def load_probe_module():
    module_path = Path(__file__).resolve().parents[1] / "easm_safe_probe.py"
    spec = importlib.util.spec_from_file_location("easm_safe_probe", module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module
