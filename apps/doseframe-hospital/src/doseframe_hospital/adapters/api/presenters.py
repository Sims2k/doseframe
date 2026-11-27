"""From domain results to JSON for the browser. Numbers travel as decimal strings with a unit.

Values are rounded to 12 significant digits here and nowhere earlier; the browser formats them
for display. A result with a blocking finding carries no number at all.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime
from decimal import ROUND_HALF_EVEN, Context, Decimal
from typing import Any

from doseframe import (
    CalculationResult,
    CaseResult,
    Derivation,
    DosePreparation,
    Evaluation,
    Finding,
    InfusedEstimate,
    Operation,
    Preparation,
    ProtocolMatch,
    ProtocolOverview,
    ProtocolTitle,
    ProtocolVersion,
    Quantity,
    Range,
    ReverseCheckResult,
    SingleDoseResult,
    StockSolution,
    Unavailable,
    UnitOptions,
    VersionDetail,
    VersionRef,
    dose_unit_options,
    format_decimal,
)
from doseframe_hospital.hospital import PLAUSIBLE_WEIGHT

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


def title(t: ProtocolTitle) -> JsonObj:
    """The standard name in parts (V3-12), so the browser can render it per language."""
    shown = t.shown_with(PLAUSIBLE_WEIGHT)
    return {
        "text": shown.text(),
        "drug": shown.drug,
        "strength": quantity(shown.strength),
        "carrier": shown.carrier,
        "syringe": quantity(shown.syringe),
        "weight": {"lower": quantity(shown.weight.lower), "upper": quantity(shown.weight.upper)},
        "addition": shown.addition,
    }


def version_ref(v: VersionRef) -> JsonObj:
    shown = title(v.title) if v.title is not None else None
    return {
        "version_id": v.version_id,
        "protocol_id": v.protocol_id,
        "protocol_name": shown["text"] if shown else v.protocol_name,
        "title": shown,
        "number": v.number,
        "medication_name": v.medication_name,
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
        "device_name": v.device_name,
    }


def trace(v: VersionRef) -> JsonObj:
    """Which approved version produced the numbers: shown in details and on paper only (V2-08)."""
    return {"version_id": v.version_id, "version_number": v.number}


def range_(r: Range | None) -> JsonObj | None:
    return None if r is None else {"lower": quantity(r.lower), "upper": quantity(r.upper)}


def unit_options(options: UnitOptions) -> JsonObj:
    return {
        "default": options.default.symbol,
        "usual": [u.symbol for u in options.usual],
        "more": [u.symbol for u in options.more],
    }


def match(m: ProtocolMatch) -> JsonObj:
    return {
        "version": version_ref(m.version),
        "workflow": m.version.workflow.value,
        "units": {
            "dose": unit_options(
                dose_unit_options(m.version.dose_unit, m.version.usual_dose_units)
            ),
            "weight": ["kg", "g"],
        },
        "concentration": quantity(m.concentration),
        "reference_dose": quantity(m.reference_dose),
    }


def unavailable(u: Unavailable) -> JsonObj:
    return {
        "status": "unavailable",
        "reason": u.reason.value,
        "fallback_note": u.fallback_note,
        "since": iso(u.since),
    }


def blocked(version: VersionRef, findings: tuple[Finding, ...]) -> JsonObj:
    """The answer when a finding blocks: the reasons, and not a single number."""
    return {
        "status": "blocked",
        "version": version_ref(version),
        "trace": trace(version),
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
        "trace": trace(result.version),
        "weight": quantity(result.weight),
        "weight_kg": quantity(result.weight.to("kg")),
        "dose_entered": quantity(result.dose_entered),
        "dose": quantity(result.dose),
        "dose_views": [quantity(v) for v in result.dose_views],
        "usual_range": range_(result.usual_range),
        "stock": stock(result.stock),
        "preparation": preparation(result.preparation),
        "concentration": derivation(result.concentration),
        "exact_rate": derivation(result.exact_rate),
        "setting_steps": [
            {
                "setting": quantity(step.setting),
                "delivered_dose": quantity(step.delivered_dose),
                "deviation_pct": _maybe(step.deviation_pct),
                "findings": [finding(f) for f in step.findings],
            }
            for step in result.setting_steps
        ],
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
        "trace": trace(result.version),
        "weight": quantity(result.weight),
        "weight_kg": quantity(result.weight.to("kg")),
        "rate": quantity(result.rate),
        "rate_difference": quantity(result.rate_difference),
        "concentration": quantity(result.concentration),
        "concentration_source": result.concentration_source.value,
        "protocol_concentration": quantity(result.protocol_concentration),
        "implied_preparation_weight": quantity(result.implied_preparation_weight),
        "delivered_dose": derivation(result.delivered_dose),
        "prescribed_dose": quantity(result.prescribed_dose),
        "deviation_pct": _maybe(result.deviation_pct),
        "dose_views": [quantity(v) for v in result.dose_views],
        "usual_range": range_(result.usual_range),
        "infused": _infused(result.infused),
        "findings": [finding(f) for f in result.findings],
    }


def single_dose(result: SingleDoseResult | Unavailable) -> JsonObj:
    if isinstance(result, Unavailable):
        return unavailable(result)
    if not result.is_usable():
        out = blocked(result.version, result.findings)
        if result.offers_choice and result.options and not any(f.blocks for f in result.findings):
            out["fallback_note"] = result.fallback_note
            out["option_findings"] = [
                [finding(f) for f in option.findings] for option in result.options
            ]
        return out
    return {
        "status": "ok",
        "version": version_ref(result.version),
        "trace": trace(result.version),
        "weight": quantity(result.weight),
        "weight_kg": quantity(result.weight.to("kg")),
        "daily_dose_entered": quantity(result.daily_dose_entered),
        "daily_dose": quantity(result.daily_dose),
        "stock": stock(result.stock),
        "exact": derivation(result.exact),
        "exact_volume": quantity(result.exact_volume),
        "rounded": quantity(result.rounded),
        "rounded_volume": quantity(result.rounded_volume),
        "deviation_pct": _maybe(result.deviation_pct),
        "preparation": _dose_preparation(result.preparation),
        "offers_choice": result.offers_choice,
        "options": [
            {
                "amount": quantity(option.amount),
                "volume": quantity(option.volume),
                "deviation_pct": _maybe(option.deviation_pct),
                "delivered_daily_dose": quantity(option.delivered_daily_dose),
                "preparation": _dose_preparation(option.preparation)
                if option.is_usable()
                else None,
                "findings": [finding(f) for f in option.findings],
            }
            for option in result.options
        ],
        "doses_per_day": result.doses_per_day,
        "usual_range": range_(result.usual_range),
        "findings": [finding(f) for f in result.findings],
    }


def _dose_preparation(p: DosePreparation | None) -> JsonObj | None:
    if p is None:
        return None
    return {
        "stock": stock(p.stock),
        "amount": quantity(p.amount),
        "diluent": p.diluent,
        "volume": quantity(p.volume),
        "steps": [
            {"kind": s.kind.value, "substance": s.substance, "volume": quantity(s.volume)}
            for s in p.steps
        ],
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


# --- the protocol office --------------------------------------------------------------------
# People are shown by name: `names` maps account ids to display names. An id missing from it
# (an account that no longer exists) is shown as it is.


def iso(d: date | datetime | None) -> str | None:
    return d.isoformat() if d is not None else None


def evaluation(e: Evaluation) -> JsonObj:
    return {
        "submittable": e.submittable,
        "findings": [finding(f) for f in e.findings],
        "cases": [case_result(c) for c in e.cases],
    }


def events(version: ProtocolVersion, names: Mapping[str, str]) -> list[JsonObj]:
    return [
        {
            "kind": e.kind.value,
            "at": e.at.isoformat(),
            "actor": _person(e.actor, names),
            "reason": e.reason,
            "effective_from": iso(e.effective_from),
            "fallback_note": e.fallback_note,
        }
        for e in version.events
    ]


def protocol_overview(o: ProtocolOverview, names: Mapping[str, str]) -> JsonObj:
    return {
        "protocol": {"id": o.protocol.id, "name": o.protocol.name},
        "title": title(o.title),
        "medication": {"id": o.medication.id, "name": o.medication.name},
        "versions": [
            {
                "version_id": v.version_id,
                "number": v.number,
                "state": v.state.value,
                "author": _person(v.author, names),
                "reviewer": _person(v.reviewer, names),
                "effective_from": iso(v.effective_from),
                "review_due": iso(v.review_due),
                "review_overdue": v.review_overdue,
                "fictitious": v.fictitious,
            }
            for v in o.versions
        ],
    }


def version_detail(d: VersionDetail, content: Any, names: Mapping[str, str]) -> JsonObj:
    """`content` is the version content as the codec encodes it."""
    v = d.version
    return {
        "id": v.id,
        "protocol": {"id": d.protocol.id, "name": d.protocol.name},
        "title": title(d.title),
        "medication": {"id": d.medication.id, "name": d.medication.name},
        "number": v.number,
        "state": v.state.value,
        "author": _person(v.author, names),
        "reviewer": _person(v.reviewer, names),
        "based_on": v.based_on,
        "change_reason": v.change_reason,
        "effective_from": iso(v.effective_from),
        "review_overdue": d.review_overdue,
        "today": iso(d.today),
        "content": content,
        "events": events(v, names),
        "evaluation": evaluation(d.evaluation),
        "may": {op.value: op in d.permitted for op in Operation},
        "approval_reasons": {
            "not_author": d.approval.not_author,
            "approver_role": d.approval.approver_role,
            "complete": d.approval.complete,
            "cases_pass": d.approval.cases_pass,
        },
    }


def people(*details: VersionDetail | ProtocolOverview) -> set[str]:
    """Every account id the given office views mention."""
    ids: list[str | None] = []
    for d in details:
        if isinstance(d, VersionDetail):
            ids += [d.version.author, d.version.reviewer, *(e.actor for e in d.version.events)]
        else:
            ids += [p for v in d.versions for p in (v.author, v.reviewer)]
    return {i for i in ids if i is not None}


def _person(user_id: str | None, names: Mapping[str, str]) -> str | None:
    return names.get(user_id, user_id) if user_id is not None else None


def _infused(i: InfusedEstimate | None) -> JsonObj | None:
    if i is None:
        return None
    return {"volume": quantity(i.volume), "drug_amount": quantity(i.drug_amount), "estimate": True}


def _maybe(value: Decimal | None) -> str | None:
    return number(value) if value is not None else None
