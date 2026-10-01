import sys
from pathlib import Path

_root = Path(__file__).parents[2]
# Needed for `import backend.*` (e.g. backend.app, backend.scripts)
sys.path.insert(0, str(_root))
# Needed for `from app.* import ...` used internally by backend/app
sys.path.insert(0, str(_root / "backend"))
