"""
Manages the confidence threshold for autonomous action.
"""


class ConfidenceThreshold:
    DEFAULT = 0.82
    MIN = 0.50
    MAX = 0.99

    def __init__(self, initial: float = DEFAULT):
        self._value = max(self.MIN, min(self.MAX, initial))
        self._history: list[dict] = []

    @property
    def value(self) -> float:
        return self._value

    def update(self, new_value: float) -> float:
        old = self._value
        self._value = max(self.MIN, min(self.MAX, new_value))
        self._history.append({"old": old, "new": self._value})
        return self._value

    def tighten(self, amount: float = 0.02) -> float:
        """Make the agent more conservative (ask more)."""
        return self.update(self._value + amount)

    def loosen(self, amount: float = 0.02) -> float:
        """Make the agent more autonomous (ask less)."""
        return self.update(self._value - amount)