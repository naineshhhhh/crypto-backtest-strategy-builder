from dataclasses import dataclass
from typing import Optional


@dataclass
class Signal:
    direction: str
    stop: Optional[float] = None
    target: Optional[float] = None

    def __post_init__(self):
        if self.direction not in ("long", "short"):
            raise ValueError(f"direction must be 'long' or 'short', got {self.direction!r}")


class Strategy:
    name = "unnamed"
    variant = "base"

    def on_bar(self, context) -> Optional[Signal]:
        raise NotImplementedError
