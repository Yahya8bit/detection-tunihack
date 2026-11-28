from dataclasses import dataclass, field
from typing import Any


@dataclass
class Context:
    """Shared read-only state for detectors (store handle, policy, fitted models...). Lanes extend."""
    offline: bool = True
    extras: dict[str, Any] = field(default_factory=dict)
