"""Sample entity. Replace with your project's first real entity."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Note:
    title: str
    body: str = ""

    def __post_init__(self) -> None:
        # A business rule that holds whatever the UI or storage is.
        if not self.title.strip():
            raise ValueError("A note needs a title.")
