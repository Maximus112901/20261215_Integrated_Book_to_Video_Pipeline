"""Per-puzzle seeds. Lives in core/ so plugins never decide their own seed."""

import hashlib


def puzzle_seed(book_seed: int, section_index: int, puzzle_index: int) -> int:
    # Hash the tuple instead of adding: a plain sum would give section 0 puzzle 1 and
    # section 1 puzzle 0 the same seed and therefore the same puzzle (ARCHITECTURE section 4).
    material = f"{book_seed}:{section_index}:{puzzle_index}".encode()
    return int.from_bytes(hashlib.sha256(material).digest()[:8], "big")


def video_seed(book_seed: int, puzzle_index: int, size: int, difficulty: str) -> int:
    # Its own stream (ADR 0027), so the extra video grids never move a printed puzzle, and each
    # size and difficulty gets a different grid for the same words.
    material = f"{book_seed}:video:{puzzle_index}:{size}:{difficulty}".encode()
    return int.from_bytes(hashlib.sha256(material).digest()[:8], "big")


def cover_texture_seed(book_seed: int) -> int:
    # Its own stream, so a cover's grain never shifts a puzzle or the ornaments.
    material = f"{book_seed}:cover-texture".encode()
    return int.from_bytes(hashlib.sha256(material).digest()[:8], "big")


def decor_seed(book_seed: int, page_number: int, layer: str) -> int:
    # One stream per page and layer (table, props, pen), so a prop added to one page never moves
    # the table grain or another page's scene.
    material = f"{book_seed}:decor:{page_number}:{layer}".encode()
    return int.from_bytes(hashlib.sha256(material).digest()[:8], "big")


def ornament_seed(book_seed: int) -> int:
    # A separate stream, so adding or changing ornaments never changes a puzzle.
    material = f"{book_seed}:ornament".encode()
    return int.from_bytes(hashlib.sha256(material).digest()[:8], "big")
