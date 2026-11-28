from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

PATH = Path(__file__).with_name("weights.yaml")
UNKNOWN_CODE_WEIGHT = 0.5  # unknown code = lane bug; stay conservative (raises risk, never lowers)


@lru_cache
def load(path: Path = PATH) -> dict[str, Any]:
    return yaml.safe_load(path.read_text())
