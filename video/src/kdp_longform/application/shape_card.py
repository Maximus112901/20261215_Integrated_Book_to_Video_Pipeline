"""The one-page shape card of an acts episode: the choices that make it differ (ADR 0027).

It is read from the raw spec, so the card of an earlier episode needs no book pack.
"""

from collections.abc import Sequence


def shape_card(spec: dict) -> dict[str, str]:
    """Choice name to its value as text. Empty for a spec that is not in the acts structure."""
    if spec.get("structure") != "acts":
        return {}
    shape, acts = spec.get("shape", {}), spec.get("acts", {})
    rounds = spec.get("rounds", [])
    order = {item.get("puzzle"): number for number, item in enumerate(rounds, start=1)}
    hunch = spec.get("hunch") or {}
    hints = [key for key in ("hint_1", "hint_2") if key in spec.get("lines", {})]
    return {
        "Hook form": str(shape.get("hook_form", "")),
        "Turn type": str(shape.get("turn_type", "")),
        "Call style": str(shape.get("call_style", "")),
        "Evidence styles": ", ".join(shape.get("evidence_styles", [])),
        "Words per puzzle": " ".join(str(len(item.get("spotlights", []))) for item in rounds),
        "Seconds per word": " ".join(str(item.get("timer_s", 0)) for item in rounds),
        "Mini-games": ", ".join(
            f"{item.get('type')} after {order.get(item.get('after_puzzle'))}"
            for item in spec.get("breaks", [])
        ),
        "Act breaks after": ", ".join(
            str(order.get(check.get("after_puzzle"))) for check in acts.get("checks", [])
        ),
        "Hunch": f"{hunch.get('suspect', '')}, after {order.get(hunch.get('after_puzzle'))}",
        "Hints": str(len(hints)),
    }


def same_share(card: dict[str, str], earlier: dict[str, str]) -> float:
    return sum(earlier.get(key) == value for key, value in card.items()) / len(card)


def card_text(card: dict[str, str], episode: str, minutes: float, order: Sequence[str]) -> str:
    """`order` is the reveal order, which follows the case's own clues."""
    lines = [f"# Shape card: {episode}", ""]
    lines += [f"- **{key}:** {value}" for key, value in card.items()]
    lines += [f"- **Reveal order:** {'; '.join(order)}", f"- **Length:** about {minutes:.0f} min"]
    return "\n".join(lines) + "\n"
