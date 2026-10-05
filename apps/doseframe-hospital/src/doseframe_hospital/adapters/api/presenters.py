"""From domain results to JSON for the browser. Numbers travel as decimal strings with a unit.

Values are rounded to 12 significant digits here and nowhere earlier; the browser formats them
for display. A result with a blocking finding carries no number at all.
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Context, Decimal
from typing import Any

from doseframe import (
    CalculationResult,
    CaseResult,
    Derivation,
    Finding,
    Preparation,
    ProtocolMatch,
    ProtocolVersion,
    Quantity,
    ReverseCheckResult,
    StockSolution,
    Unavailable,
    VersionRef,
    format_decimal,
)

_WIRE = Context(prec=12, rounding=ROUND_HALF_EVEN)

type JsonObj = dict[str, Any]


def number(value: Decimal) -> str:
    return format_decimal(_WIRE.plus(value))


def quantity(q: Quantity | None) -> JsonObj | None:
    if q is None:
        return None
    return {"value": number(q.value), "unit": q.unit.symbol}


def derivation(d: Derivation | None) -> JsonObj | None:
    if d is None:
        return None
    return {
        "value": quantity(d.value),
        "steps": [
            {
                "key": s.key,
                "operation": s.operation,
                "operands": [quantity(o) for o in s.operands],
                "result": quantity(s.result),
            }
            for s in d.steps
        ],
    }


def finding(f: Finding) -> JsonObj:
    return {
        "code": f.code,
        "severity": f.severity.name.lower(),
        "message": f.message,
        "params": dict(f.params),
    }


def stock(s: StockSolution | None) -> JsonObj | None:
    if s is None:
        return None
    return {"label": s.label, "strength": quantity(s.strength)}


def preparation(p: Preparation | None) -> JsonObj | None:
    if p is None:
        return None
    return {
        "stock": stock(p.stock),
        "drug_amount": quantity(p.drug_amount),
        "final_volume": quantity(p.final_volume),
        "final_concentration": quantity(p.final_concentration),
        "drawn_volume": quantity(p.drawn_volume),
        "intermediate_concentration": quantity(p.intermediate_concentration),
        "shelf_life_note": p.shelf_life_note,
        "steps": [
            {
                "kind": s.kind.value,
                "substance": s.substance,
                "volume": quantity(s.volume),
                "amount": quantity(s.amount),
                "total_volume": quantity(s.total_volume),
                "concentration": quantity(s.concentration),
            }
            for s in p.steps
        ],
    }


def version_ref(v: VersionRef) -> JsonObj:
    return {
        "version_id": v.version_id,
        "protocol_id": v.protocol_id,
        "protocol_name": v.protocol_name,
        "medication_name": v.medication_name,
        "number": v.number,
        "scheme_kind": v.scheme_kind,
        "dose_unit": v.dose_unit.symbol,
        "weight_scope": {
            "lower": quantity(v.weight_scope.lower),
            "upper": quantity(v.weight_scope.upper),
        },
        "stock_solutions": [stock(s) for s in v.stock_solutions],
        "notes": list(v.notes),
        "fictitious": v.fictitious,
        "review_overdue": v.review_overdue,
    }


def match(m: ProtocolMatch) -> JsonObj:
    return {
        "version": version_ref(m.version),
        "concentration": quantity(m.concentration),
        "reference_dose": quantity(m.reference_dose),
    }


def unavailable(u: Unavailable) -> JsonObj:
    return {
        "status": "unavailable",
        "reason": u.reason.value,
        "fallback_note": u.fallback_note,
        "since": u.since.isoformat() if u.since else None,
    }


def blocked(version: VersionRef, findings: tuple[Finding, ...]) -> JsonObj:
    """The answer when a finding blocks: the reasons, and not a single number."""
    return {
        "status": "blocked",
        "version": version_ref(version),
        "findings": [finding(f) for f in findings],
    }


def calculation(result: CalculationResult | Unavailable) -> JsonObj:
    if isinstance(result, Unavailable):
        return unavailable(result)
    if not result.is_usable():
        return blocked(result.version, result.findings)
    return {
        "status": "ok",
        "version": version_ref(result.version),
        "weight": quantity(result.weight),
        "dose": quantity(result.dose),
        "stock": stock(result.stock),
        "preparation": preparation(result.preparation),
        "concentration": derivation(result.concentration),
        "exact_rate": derivation(result.exact_rate),
        "suggested_setting": quantity(result.suggested_setting),
        "suggested_dose": quantity(result.suggested_dose),
        "suggested_deviation_pct": _maybe(result.suggested_deviation_pct),
        "setting": quantity(result.setting),
        "dose_at_setting": derivation(result.dose_at_setting),
        "deviation_pct": _maybe(result.deviation_pct),
        "findings": [finding(f) for f in result.findings],
    }


def reverse_check(result: ReverseCheckResult | Unavailable) -> JsonObj:
    if isinstance(result, Unavailable):
        return unavailable(result)
    if not result.is_usable():
        return blocked(result.version, result.findings)
    return {
        "status": "ok",
        "version": version_ref(result.version),
        "weight": quantity(result.weight),
        "rate": quantity(result.rate),
        "concentration": quantity(result.concentration),
        "concentration_source": result.concentration_source.value,
        "protocol_concentration": quantity(result.protocol_concentration),
        "implied_preparation_weight": quantity(result.implied_preparation_weight),
        "delivered_dose": derivation(result.delivered_dose),
        "prescribed_dose": quantity(result.prescribed_dose),
        "deviation_pct": _maybe(result.deviation_pct),
        "findings": [finding(f) for f in result.findings],
    }


def case_result(r: CaseResult) -> JsonObj:
    return {
        "direction": r.case.direction.value,
        "weight": quantity(r.case.weight),
        "input": quantity(r.case.input),
        "expected": quantity(r.case.expected),
        "computed": quantity(r.computed),
        "passed": r.passed,
        "error": r.error,
    }


def events(version: ProtocolVersion) -> list[JsonObj]:
    return [
        {
            "kind": e.kind.value,
            "at": e.at.isoformat(),
            "actor": e.actor,
            "reason": e.reason,
            "effective_from": e.effective_from.isoformat() if e.effective_from else None,
            "fallback_note": e.fallback_note,
        }
        for e in version.events
    ]


def _maybe(value: Decimal | None) -> str | None:
    return number(value) if value is not None else None
