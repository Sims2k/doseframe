"""JSON codec for protocol content: dataclasses to plain JSON and back, driven by type hints.

Quantities are stored as ``{"value": "0.096", "unit": "ml/h"}`` with the value as a decimal
string, never a JSON number. A preparation scheme carries its ``kind`` and is rebuilt through the
scheme registry, so no code branches on the kind of scheme.
"""

from __future__ import annotations

import dataclasses
import re
import types
import typing
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Union, get_args, get_origin, get_type_hints

from doseframe import (
    DoseframeError,
    PreparationScheme,
    Quantity,
    SchemeRegistry,
    Unit,
    VersionContent,
    default_schemes,
    format_decimal,
    parse_unit,
)

type Json = dict[str, Any] | list[Any] | str | int | bool | None

_DECIMAL = re.compile(r"-?\d+(\.\d+)?")


class CodecError(DoseframeError):
    """Stored or submitted protocol content does not have the expected shape."""


class ContentCodec:
    def __init__(self, schemes: SchemeRegistry | None = None) -> None:
        self._schemes = schemes or default_schemes()

    # --- encoding ---------------------------------------------------------------------------

    def encode(self, value: object) -> Json:  # noqa: PLR0911
        match value:
            case None | bool() | int() | str():
                return value
            case Quantity():
                return {"value": format_decimal(value.value), "unit": value.unit.symbol}
            case Decimal():
                return format_decimal(value)
            case Unit():
                return value.symbol
            case Enum():
                return value.value
            case date():
                return value.isoformat()
            case tuple() | list():
                return [self.encode(item) for item in value]
            case _ if dataclasses.is_dataclass(value) and not isinstance(value, type):
                encoded: dict[str, Any] = {}
                if isinstance(value, PreparationScheme):
                    encoded["kind"] = value.key
                for field in dataclasses.fields(value):
                    encoded[field.name] = self.encode(getattr(value, field.name))
                return encoded
            case _:
                raise CodecError(f"cannot encode {type(value).__name__}")

    # --- decoding ---------------------------------------------------------------------------

    def decode_content(self, data: Json) -> VersionContent:
        return self.decode(VersionContent, data, "content")

    def decode[T](self, tp: type[T], data: Json, path: str = "") -> T:
        return typing.cast("T", self._decode(tp, data, path))

    def _decode(self, tp: Any, data: Json, path: str) -> object:  # noqa: PLR0911
        origin = get_origin(tp)
        if origin in (Union, types.UnionType):
            options = [a for a in get_args(tp) if a is not type(None)]
            if data is None:
                return None
            return self._decode(options[0], data, path)
        if origin is tuple:
            item_type = get_args(tp)[0]
            items = _expect(data, list, path)
            return tuple(
                self._decode(item_type, item, f"{path}[{i}]") for i, item in enumerate(items)
            )
        if tp is Quantity:
            return self._quantity(data, path)
        if tp is Decimal:
            text = _expect(data, str, path)
            if not _DECIMAL.fullmatch(text):
                raise CodecError(f"{path}: a decimal is written as a string like '15' or '0.5'")
            return Decimal(text)
        if tp is Unit:
            return _guard(path, lambda: parse_unit(_expect(data, str, path)))
        if tp is date:
            return _guard(path, lambda: date.fromisoformat(_expect(data, str, path)))
        if tp in (str, bool, int):
            return _expect(data, tp, path)
        if isinstance(tp, type) and issubclass(tp, Enum):
            return _guard(path, lambda: tp(data))
        if tp is PreparationScheme:
            obj = _expect(data, dict, path)
            kind = _guard(f"{path}.kind", lambda: self._schemes.get(str(obj.get("kind"))))
            return self._dataclass(kind, {k: v for k, v in obj.items() if k != "kind"}, path)
        if dataclasses.is_dataclass(tp):
            return self._dataclass(tp, _expect(data, dict, path), path)
        raise CodecError(f"{path}: unsupported type {tp!r}")

    def _dataclass(self, cls: Any, data: dict[str, Any], path: str) -> object:
        hints = get_type_hints(cls)
        known = {f.name: f for f in dataclasses.fields(cls) if f.init}
        unknown = set(data) - set(known)
        if unknown:
            raise CodecError(f"{path}: unknown fields {sorted(unknown)}")
        kwargs: dict[str, object] = {}
        for name, field in known.items():
            if name not in data:
                has_default = (
                    field.default is not dataclasses.MISSING
                    or field.default_factory is not dataclasses.MISSING
                )
                if has_default:
                    continue
                raise CodecError(f"{path}.{name}: missing")
            kwargs[name] = self._decode(hints[name], data[name], f"{path}.{name}")
        try:
            return cls(**kwargs)
        except (TypeError, DoseframeError) as exc:
            raise CodecError(f"{path}: {exc}") from exc

    def _quantity(self, data: Json, path: str) -> Quantity:
        obj = _expect(data, dict, path)
        value, symbol = obj.get("value"), obj.get("unit")
        if not isinstance(value, str) or not isinstance(symbol, str):
            raise CodecError(f"{path}: a quantity is {{'value': '<decimal>', 'unit': '<unit>'}}")
        return _guard(path, lambda: Quantity.of(value, symbol))


def _expect(data: Json, kind: type, path: str) -> Any:
    if kind is int and isinstance(data, bool):
        raise CodecError(f"{path}: expected int")
    if not isinstance(data, kind):
        raise CodecError(f"{path}: expected {kind.__name__}, got {type(data).__name__}")
    return data


def _guard[T](path: str, build: typing.Callable[[], T]) -> T:
    try:
        return build()
    except (DoseframeError, ValueError, TypeError) as exc:
        raise CodecError(f"{path}: {exc}") from exc
