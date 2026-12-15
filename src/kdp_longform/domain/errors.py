"""Errors that name the place in an input document where the fault is."""


class PackError(ValueError):
    """An untrusted document is invalid. `path` is a JSON path such as `$.puzzles[0].grids[1]`."""

    def __init__(self, path: str, message: str, grid_id: str | None = None) -> None:
        where = f" (grid_id {grid_id})" if grid_id is not None else ""
        super().__init__(f"{path}: {message}{where}")
        self.path = path
        self.message = message
        self.grid_id = grid_id

    def in_grid(self, grid_id: str) -> "PackError":
        """The same fault, tagged with the grid it was found in. Keeps the first tag."""
        if self.grid_id is not None:
            return self
        return PackError(self.path, self.message, grid_id)


class PackErrors(PackError):
    """Several faults found in one pack. Reported together so the owner fixes them in one pass."""

    def __init__(self, errors: list[PackError]) -> None:
        super().__init__("$", f"{len(errors)} errors")
        self.errors = tuple(errors)
        # Replace the short text with one line per fault.
        self.args = ("\n".join(f"  {error}" for error in errors),)


class PlanError(ValueError):
    """The planner cannot build a draft from this book and profile."""
