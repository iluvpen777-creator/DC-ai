from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.training_service import run_training


if __name__ == "__main__":
    result = run_training(force=False)
    print(result["message"])
    print(result["model_report"]["best_model"])
