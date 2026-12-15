"""Errors of the video side. A fault in a pack is `pack_contract.errors.PackError`."""


class PlanError(ValueError):
    """The planner cannot build a draft from this book and profile."""
