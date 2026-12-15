"""Runs render jobs in parallel under one CPU-slot budget. Engine-neutral.

A Pillow segment costs 1 slot. A HyperFrames segment will cost its worker count, so both engines
can share the same budget (ADR 0007). The executor comes from the composition root, which keeps
this module free of process and library details.
"""

from collections.abc import Sequence
from concurrent.futures import FIRST_COMPLETED, Executor, Future, wait
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol


class RenderError(RuntimeError):
    pass


@dataclass(frozen=True)
class RenderJob:
    key: str  # names the segment in errors and in its file name
    cost: int  # CPU slots the job uses while it runs
    payload: Any


class SegmentRenderer(Protocol):
    def render(self, job: RenderJob) -> Path: ...


def run_jobs(
    jobs: Sequence[RenderJob], renderer: SegmentRenderer, executor: Executor, max_slots: int
) -> list[Path]:
    """Return one clip path per job, in the order of `jobs`.

    Costly jobs start first so the longest one does not begin last. A job dearer than the whole
    budget runs alone. The first failure stops new work and names the segment.
    """
    if max_slots < 1:
        raise ValueError("max_slots must be at least 1")
    waiting = sorted(range(len(jobs)), key=lambda i: (-jobs[i].cost, i))
    results: dict[int, Path] = {}
    running: dict[Future, tuple[int, int]] = {}
    used = 0
    try:
        while waiting or running:
            while waiting:
                index = waiting[0]
                cost = min(jobs[index].cost, max_slots)
                if running and used + cost > max_slots:
                    break
                waiting.pop(0)
                running[executor.submit(renderer.render, jobs[index])] = (index, cost)
                used += cost
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            for future in done:
                index, cost = running.pop(future)
                used -= cost
                try:
                    results[index] = future.result()
                except Exception as error:
                    raise RenderError(f"segment {jobs[index].key} failed: {error}") from error
    except BaseException:
        for future in running:
            future.cancel()
        raise
    return [results[i] for i in range(len(jobs))]
