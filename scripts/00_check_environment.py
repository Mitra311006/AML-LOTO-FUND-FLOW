"""Phase 0: check that Python and the required libraries are installed correctly."""
import importlib
import sys

REQUIRED = ["numpy", "pandas", "pyarrow", "sklearn", "lightgbm",
            "matplotlib", "yaml", "tqdm", "pytest"]

print("Python version:", sys.version.split()[0])
if sys.version_info < (3, 10):
    print("WARNING: Python 3.10 or newer is recommended.")

failed = []
for name in REQUIRED:
    try:
        module = importlib.import_module(name)
        print(f"OK   {name:12s} {getattr(module, '__version__', '')}")
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL {name:12s} {exc}")
        failed.append(name)

if failed:
    print("\nSome libraries are missing:", failed)
    print("Fix: make sure the virtual environment is active, then run: pip install -r requirements.txt")
    sys.exit(1)
print("\nAll good. Environment is ready.")
