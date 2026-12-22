"""Move a scene's absolute times onto the scene's own clock, so its clip does not depend on what
came before it. It imports nothing, so a test can load it without the engine's packages.

A storyboard key that holds an absolute time must be listed here, or the scene renders wrongly on
its own.
"""

NEVER = 1e8  # a default "until" that no rebase may touch
TIMES = ('at', 'until', 'kick', 'from', 'tick_at', 'new_at', 'cross')   # a drawing's `cross` is [x, y], not a time


def shifted(value, start):
    return value if value >= NEVER else round(value - start, 3)


def rebase(node, start):
    """Every absolute time in a live effect, shake, grid, hold or overlay, `start` seconds earlier."""
    if isinstance(node, list):
        return [rebase(item, start) for item in node]
    if not isinstance(node, dict):
        return node
    out = {}
    for key, value in node.items():
        if key in TIMES and isinstance(value, (int, float)):
            out[key] = shifted(value, start)
        elif key in ('off', 'slide', 'lines') and isinstance(value, list):
            # off: [from, to] pairs; slide and lines: [time, value] pairs
            out[key] = [[shifted(a, start), shifted(b, start) if key == 'off' else b] for a, b in value]
        elif key == 'lift':
            out[key] = [shifted(item, start) for item in value]
        else:
            out[key] = rebase(value, start)
    return out
