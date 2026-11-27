"""Request bodies. Clinical numbers arrive as decimal strings; a JSON number is refused."""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictStr

from doseframe import DoseframeError, Quantity, Role
from doseframe_hospital.adapters.api.errors import ApiError

DECIMAL = r"^-?\d+(\.\d+)?$"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class QuantityIn(Strict):
    value: StrictStr = Field(pattern=DECIMAL, max_length=32)
    unit: StrictStr = Field(max_length=32)

    def to_quantity(self, name: str, role: Role | None = None) -> Quantity:
        """A quantity, or a 422 that names the field and never repeats the value."""
        try:
            return Quantity.of(self.value, self.unit, role)
        except DoseframeError:
            raise ApiError(422, "invalid_quantity", f"{name}: unit not allowed here") from None


REQUEST_ID = Field(default=None, max_length=64)


class MatchIn(Strict):
    medication_id: StrictStr
    weight: QuantityIn
    request_id: StrictStr | None = REQUEST_ID


class CalculationIn(Strict):
    version_id: StrictStr
    weight: QuantityIn
    dose: QuantityIn
    stock_label: StrictStr | None = None
    setting: QuantityIn | None = None
    request_id: StrictStr | None = REQUEST_ID


class LabelAmountConversionIn(Strict):
    amount: QuantityIn
    target_unit: StrictStr = Field(max_length=32)
    request_id: StrictStr | None = REQUEST_ID


class ReverseCheckIn(Strict):
    version_id: StrictStr
    weight: QuantityIn
    rate: QuantityIn
    label_drug_amount: QuantityIn | None = None
    label_final_volume: QuantityIn | None = None
    prescribed_dose: QuantityIn | None = None
    running_for: QuantityIn | None = None
    comparison_rate: QuantityIn | None = None
    request_id: StrictStr | None = REQUEST_ID


class SingleDoseIn(Strict):
    version_id: StrictStr
    weight: QuantityIn
    daily_dose: QuantityIn
    stock_label: StrictStr | None = None
    request_id: StrictStr | None = REQUEST_ID


class LoginIn(Strict):
    username: StrictStr = Field(max_length=100)
    password: StrictStr = Field(max_length=200)


class WardUnlockIn(Strict):
    token: StrictStr = Field(max_length=200)


class MedicationIn(Strict):
    name: StrictStr
    active_ingredient: StrictStr
    trade_names: tuple[StrictStr, ...] = ()


class ProtocolIn(Strict):
    medication_id: StrictStr
    name: StrictStr
    content: dict[str, Any]


class EditIn(Strict):
    content: dict[str, Any]
    change_reason: StrictStr = ""


class EvaluateIn(Strict):
    content: dict[str, Any]
    protocol_id: StrictStr | None = None


class ReasonIn(Strict):
    reason: StrictStr


class ApproveIn(Strict):
    effective_from: date


class WithdrawIn(Strict):
    reason: StrictStr
    fallback_note: StrictStr = ""


class DeviceProfileIn(Strict):
    profile: dict[str, Any]


class UserIn(Strict):
    username: StrictStr
    display_name: StrictStr
    password: StrictStr
    roles: tuple[StrictStr, ...]


class UserChangeIn(Strict):
    roles: tuple[StrictStr, ...] | None = None
    active: bool | None = None
    password: StrictStr | None = None
