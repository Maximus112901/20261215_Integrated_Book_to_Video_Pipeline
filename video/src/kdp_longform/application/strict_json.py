"""Strict reading of untrusted JSON. Shared by every parser of an untrusted document.

Python's `json` accepts duplicate keys (the last wins) and `NaN`. Both would repair the input
silently, so both are errors here.
"""

import json
import math
import re
from typing import Any

from kdp_longform.domain.errors import PackError


def loads_strict(text: str) -> Any:
    def reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        keys = [key for key, _ in pairs]
        for key in keys:
            if keys.count(key) > 1:
                raise PackError("$", f"duplicate key {key!r}")
        return dict(pairs)

    def reject_constant(name: str) -> Any:
        raise PackError("$", f"{name} is not valid JSON")

    try:
        return json.loads(text, object_pairs_hook=reject_duplicates, parse_constant=reject_constant)
    except json.JSONDecodeError as error:
        raise PackError(
            "$", f"invalid JSON at line {error.lineno}, column {error.colno}"
        ) from error
    except RecursionError as error:
        raise PackError("$", "JSON is nested too deeply") from error
    except PackError:
        raise
    except ValueError as error:  # Python refuses to convert a number of several thousand digits
        raise PackError("$", "a number is too long") from error


class ObjectReader:
    """Reads typed fields from one JSON object.

    `finish()` rejects any key that was not read. If a `warnings` list is given, `finish()`
    appends to it instead, and child readers share it. Only the video pack uses that, because
    its format may gain fields before this tool does (ADR 0002). Every other document stays strict.
    """

    def __init__(self, value: Any, path: str, warnings: list[str] | None = None) -> None:
        if not isinstance(value, dict):
            raise PackError(path, "expected an object")
        self._value: dict[str, Any] = value
        self.path = path
        self._warnings = warnings
        self._read: set[str] = set()

    def _take(self, key: str) -> Any:
        if key not in self._value:
            raise PackError(f"{self.path}.{key}", "required field is missing")
        self._read.add(key)
        return self._value[key]

    def text(
        self, key: str, *, allow_empty: bool = False, pattern: re.Pattern[str] | None = None
    ) -> str:
        value = self._take(key)
        where = f"{self.path}.{key}"
        if not isinstance(value, str):
            raise PackError(where, "expected a string")
        if not value and not allow_empty:
            raise PackError(where, "must not be empty")
        if pattern is not None and pattern.fullmatch(value) is None:
            raise PackError(where, f"does not match {pattern.pattern}")
        return value

    def integer(self, key: str, *, minimum: int | None = None, maximum: int | None = None) -> int:
        value = self._take(key)
        where = f"{self.path}.{key}"
        if isinstance(value, bool) or not isinstance(value, int):
            raise PackError(where, "expected an integer")
        if minimum is not None and value < minimum:
            raise PackError(where, f"must be at least {minimum}")
        if maximum is not None and value > maximum:
            raise PackError(where, f"must be at most {maximum}")
        return value

    def number(self, key: str, *, minimum: float, maximum: float) -> float:
        """A finite number from `minimum` to `maximum`. A bool is not a number."""
        value = self._take(key)
        where = f"{self.path}.{key}"
        if (
            isinstance(value, bool)
            or not isinstance(value, int | float)
            or not math.isfinite(value)
        ):
            raise PackError(where, "expected a number")
        if not minimum <= value <= maximum:
            raise PackError(where, f"must be from {minimum:g} to {maximum:g}")
        return float(value)

    def is_object(self, key: str) -> bool:
        """True if the key is present and holds a JSON object. Reading it is still required."""
        return isinstance(self._value.get(key), dict)

    def boolean(self, key: str) -> bool:
        value = self._take(key)
        if not isinstance(value, bool):
            raise PackError(f"{self.path}.{key}", "expected true or false")
        return value

    def numbers(self, key: str, count: int) -> list[float]:
        """An array of exactly `count` finite numbers. A bool is not a number."""
        items = self._array(key)
        where = f"{self.path}.{key}"
        if len(items) != count:
            raise PackError(where, f"expected {count} numbers, found {len(items)}")
        for i, item in enumerate(items):
            if isinstance(item, bool) or not isinstance(item, (int, float)):
                raise PackError(f"{where}[{i}]", "expected a number")
            if not math.isfinite(item):  # `1e999` parses to infinity
                raise PackError(f"{where}[{i}]", "number is out of range")
        return items

    def nullable_text(self, key: str) -> str | None:
        """A non-empty string, or JSON null. A missing key is still an error."""
        return None if self.is_null_required(key) else self.text(key)

    def choice(self, key: str, allowed: tuple[str, ...]) -> str:
        value = self.text(key)
        if value not in allowed:
            raise PackError(f"{self.path}.{key}", f"must be one of {', '.join(allowed)}")
        return value

    def texts(self, key: str, *, allow_empty_items: bool = False) -> list[str]:
        items = self._array(key)
        for i, item in enumerate(items):
            if not isinstance(item, str):
                raise PackError(f"{self.path}.{key}[{i}]", "expected a string")
            if not item and not allow_empty_items:
                raise PackError(f"{self.path}.{key}[{i}]", "must not be empty")
        return items

    def objects(self, key: str) -> list["ObjectReader"]:
        return [
            ObjectReader(item, f"{self.path}.{key}[{i}]", self._warnings)
            for i, item in enumerate(self._array(key))
        ]

    def optional_objects(self, key: str) -> list["ObjectReader"]:
        return self.objects(key) if key in self._value else []

    def object(self, key: str) -> "ObjectReader":
        return ObjectReader(self._take(key), f"{self.path}.{key}", self._warnings)

    def has(self, key: str) -> bool:
        return key in self._value

    def is_null(self, key: str) -> bool:
        """True if the key holds JSON null, which then counts as read. A missing key is False."""
        if key not in self._value or self._value[key] is not None:
            return False
        self._read.add(key)
        return True

    def is_null_required(self, key: str) -> bool:
        if key not in self._value:
            raise PackError(f"{self.path}.{key}", "required field is missing")
        return self.is_null(key)

    def warn(self, key: str, message: str) -> None:
        """Add a warning about `key`. Only a reader that was given a warnings list can warn."""
        assert self._warnings is not None
        self._warnings.append(f"{self.path}.{key}: {message}")

    def optional_reader(self, key: str) -> "ObjectReader | None":
        return self.object(key) if key in self._value else None

    def optional_text(self, key: str) -> str | None:
        return self.text(key) if key in self._value else None

    def _array(self, key: str) -> list[Any]:
        value = self._take(key)
        if not isinstance(value, list):
            raise PackError(f"{self.path}.{key}", "expected an array")
        return value

    def names(self) -> list[str]:
        """The keys of the object, for a table whose names are data."""
        return list(self._value)

    def integers(self, key: str, *, minimum: int) -> list[int]:
        items = self._array(key)
        for i, item in enumerate(items):
            if type(item) is not int or item < minimum:
                raise PackError(
                    f"{self.path}.{key}[{i}]", f"expected an integer, {minimum} or more"
                )
        return items

    def array_of_text_lists(self, key: str) -> tuple[tuple[str, ...], ...]:
        items = self._array(key)
        for i, item in enumerate(items):
            if not isinstance(item, list) or not all(isinstance(word, str) for word in item):
                raise PackError(f"{self.path}.{key}[{i}]", "expected an array of strings")
        return tuple(tuple(item) for item in items)

    def finish(self) -> None:
        unknown = sorted(set(self._value) - self._read)
        for key in unknown:
            if self._warnings is None:
                raise PackError(self.path, f"unknown key {key!r}")
            self._warnings.append(f"{self.path}: unknown key {key!r} was ignored")
