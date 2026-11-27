"""The standard protocol name, built from the version's content (V3-12).

A name is never typed. It is drug, final strength, carrier (or, for a single dose, the syringe)
and weight range in a fixed order, always with all parts:

    Adrenalin 30 µg/ml · G 5 % · < 10 kg
    Insulin 0.1 IU/kg/ml · NaCl 0.9 % · alle Gewichte
    Ampicillin 100 mg/ml · 1-ml-Spritze · < 1 kg

An optional addition typed in the office ("Arterienperfusor") follows the generated part and
never replaces it. The parts that tell two protocols apart (`identity`) may not change once a
protocol has an approved version: a different strength, carrier, syringe or weight range is a
new protocol, so a syringe made up from an older version always matches its name.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from doseframe.protocols.device import DeviceProfile
from doseframe.protocols.limits import WeightScope
from doseframe.protocols.schemes import PreparationScheme
from doseframe.units import Quantity
from doseframe.units.unit import Dimension

SEPARATOR = " · "


@dataclass(frozen=True, slots=True)
class ProtocolTitle:
    """The parts of a standard protocol name. A part the content does not define is None."""

    drug: str
    strength: Quantity | None
    carrier: str | None
    syringe: Quantity | None
    weight: WeightScope
    addition: str = ""

    @property
    def identity(self) -> tuple[object, ...]:
        """What tells this protocol apart from its siblings; fixed after the first approval."""
        return (self.strength, self.carrier, self.syringe, self.weight)

    def shown_with(self, plausible: WeightScope | None) -> ProtocolTitle:
        """The title with bounds that equal the plausible weight range shown as open.

        The stored bounds stay in the protocol (they keep an implausible weight out); only the
        name drops them, so "0.3 to < 10 kg" reads "< 10 kg".
        """
        if plausible is None:
            return self
        lower = None if _same(self.weight.lower, plausible.lower) else self.weight.lower
        upper = None if _same(self.weight.upper, plausible.upper) else self.weight.upper
        return replace(self, weight=WeightScope(lower, upper))

    def text(self) -> str:
        """The canonical German text; the web renders the same parts per language."""
        head = self.drug if self.strength is None else f"{self.drug} {_de(self.strength)}"
        parts = [head]
        if self.carrier:
            parts.append(self.carrier)
        if self.syringe is not None:
            parts.append(f"{_de_number(self.syringe)}-{self.syringe.unit.symbol}-Spritze")
        parts.append(describe_weight(self.weight))
        name = SEPARATOR.join(parts)
        return f"{name}{SEPARATOR}{self.addition}" if self.addition else name


def title_of(
    drug: str,
    scheme: PreparationScheme,
    weight: WeightScope,
    device: DeviceProfile | None,
    addition: str = "",
) -> ProtocolTitle:
    """The title of a version from its scheme, weight range and pump or syringe profile."""
    return ProtocolTitle(
        drug=drug,
        strength=scheme.named_strength(),
        carrier=scheme.named_carrier(),
        syringe=_syringe_volume(device) if scheme.names_syringe else None,
        weight=weight,
        addition=addition.strip(),
    )


def describe_weight(weight: WeightScope) -> str:
    """The half-open range in words: lower included, upper excluded (`WeightScope`)."""
    lower, upper = weight.lower, weight.upper
    if lower is None and upper is None:
        return "alle Gewichte"
    if lower is None:
        assert upper is not None
        return f"< {_de(upper)}"
    if upper is None:
        return f"≥ {_de(lower)}"
    if lower.unit == upper.unit:
        return f"{_de_number(lower)} bis < {_de(upper)}"
    return f"{_de(lower)} bis < {_de(upper)}"


def _syringe_volume(device: DeviceProfile | None) -> Quantity | None:
    """The syringe's capacity: the most its profile lets one draw."""
    if device is None:
        return None
    ranges = (device.settable_range, device.approved_range)
    upper = next((r.upper for r in ranges if r is not None and r.upper is not None), None)
    if upper is None or dict(upper.unit.dimensions) != {Dimension.VOLUME: 1}:
        return None
    return upper


def _same(a: Quantity | None, b: Quantity | None) -> bool:
    if a is None or b is None:
        return a is b
    return a.unit.is_compatible(b.unit) and a == b


def _de_number(q: Quantity) -> str:
    text = format(q.value.normalize(), "f")
    return text.replace(".", ",")


def _de(q: Quantity) -> str:
    return f"{_de_number(q)} {q.unit.symbol}"
