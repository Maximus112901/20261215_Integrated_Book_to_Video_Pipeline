"""Keeps one snapshot per niche in Niche.signals (ADR 0014, 0011): no new table, no migration."""

import json

from sqlmodel import Session, select

from puzzlebook.core.models import Niche
from puzzlebook.research.snapshot import Snapshot, keyword_key


def save_snapshot(session: Session, snapshot: Snapshot) -> tuple[Niche, bool]:
    """Store a checked snapshot. A second import for the same keyword replaces the first: the
    snapshot is a reading of one day, and the older one is not kept. Returns the niche and
    whether it replaced an earlier snapshot."""
    key = keyword_key(snapshot.keyword)
    niche = session.exec(select(Niche).where(Niche.keyword_key == key)).first()
    replaced = niche is not None and niche.signals is not None
    if niche is None:
        niche = Niche(keyword=" ".join(snapshot.keyword.split()), keyword_key=key)
    # A new dict, not an edit in place, so SQLAlchemy sees the JSON column change.
    niche.signals = snapshot.model_dump(mode="json")
    session.add(niche)
    session.commit()
    session.refresh(niche)
    return niche, replaced


def find_niche(session: Session, keyword: str) -> Niche:
    """The stored niche for a keyword. A book links only to a niche that was researched, so an
    unknown keyword is an error that names the way to add it."""
    niche = session.exec(select(Niche).where(Niche.keyword_key == keyword_key(keyword))).first()
    if niche is None:
        raise ValueError(
            f"No researched niche {keyword!r}. Run `research import` for it first "
            "(`research report` lists the stored keywords)."
        )
    return niche


def stored_snapshots(session: Session) -> list[Snapshot]:
    """Every niche that has a snapshot, re-checked on the way out so a row edited by hand cannot
    slip a field past the schema."""
    snapshots = []
    for niche in session.exec(select(Niche).order_by(Niche.id)):
        if niche.signals is None:
            continue
        try:
            snapshots.append(Snapshot.model_validate_json(json.dumps(niche.signals), strict=True))
        except ValueError as error:
            raise ValueError(
                f"the stored snapshot for niche {niche.keyword!r} no longer passes the schema: "
                f"{error.__class__.__name__}"
            ) from error
    return snapshots
