"""Matching protocols by weight (ST-03, AT-04) and activation through the read path."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import cast

import pytest
from support import (
    AMPICILLIN_100,
    APPROVER,
    EDITOR,
    EDITOR_2,
    adrenaline_content,
    q,
)
from world import World, build_world, medication_id

from doseframe.protocols import InfusionScheme, StateName, Workflow
from doseframe.units import unit
from doseframe.use_cases import CalculationRequest, Unavailable, UnusableReason
from doseframe.use_cases.gate import require_workflow


@pytest.fixture
def world() -> World:
    return build_world()


def names(world: World, weight: str) -> list[str]:
    matches = world.match.execute(medication_id(world, "Adrenalin"), q(weight, "kg"))
    # The world names each protocol; that text is the addition after the generated name.
    return [m.version.title.addition for m in matches if m.version.title]


@pytest.mark.parametrize(
    ("weight", "expected"),
    [
        ("9.99", ["Adrenalin < 10 kg"]),
        ("10", ["Adrenalin ≥ 10 kg"]),
        ("10.0", ["Adrenalin ≥ 10 kg"]),
        ("10.01", ["Adrenalin ≥ 10 kg"]),
        ("0.5", ["Adrenalin < 10 kg"]),
    ],
)
def test_weight_boundaries(world: World, weight: str, expected: list[str]) -> None:
    """AT-04: below, on and above the 10 kg boundary."""
    assert names(world, weight) == expected


def test_invalid_weight_matches_nothing(world: World) -> None:
    assert names(world, "0") == []
    assert world.match.execute(medication_id(world, "Adrenalin"), q("2400", "g")) == []


def test_match_shows_concentration_and_reference_dose(world: World) -> None:
    [low] = world.match.execute(medication_id(world, "Adrenalin"), q("2.4", "kg"))
    assert low.concentration == q("30", "µg/ml")
    assert low.reference_dose is None
    [individual] = world.match.execute(medication_id(world, "Example drug B"), q("3", "kg"))
    assert individual.concentration == q("18", "µg/ml")
    reference = individual.reference_dose
    assert reference is not None
    assert reference == q("0.1", "µg/kg/min")
    assert str(reference.unit) == "µg/kg/min"


def test_matches_report_their_workflow(world: World) -> None:
    matches = world.match.execute(medication_id(world, "Adrenalin"), q("2.4", "kg"))
    assert {m.version.workflow for m in matches} == {Workflow.INFUSION}


def test_workflow_guard_refuses_a_version_of_another_workflow(world: World) -> None:
    version = world.repo.get_version(world.adrenaline_low)
    assert require_workflow(version, Workflow.INFUSION, "use the paper protocol") is None
    refused = require_workflow(version, Workflow.SINGLE_DOSE, "use the paper protocol")
    assert refused == Unavailable(UnusableReason.WRONG_WORKFLOW, "use the paper protocol")


def test_only_published_versions_match(world: World) -> None:
    draft = world.office.derive_draft(EDITOR_2.user_id, world.adrenaline_low)
    assert draft.state is StateName.DRAFT
    assert names(world, "2.4") == ["Adrenalin < 10 kg"]


def test_scheduled_version_takes_over_on_its_date(world: World) -> None:
    """D-07 and DA-06: a confirmed screen never switches silently to the new version."""
    old = world.adrenaline_low
    draft = world.office.derive_draft(EDITOR.user_id, old)
    world.office.edit_draft(
        EDITOR.user_id, draft.id, content=draft.content, change_reason="new review date"
    )
    world.office.submit(EDITOR.user_id, draft.id)
    tomorrow = world.clock.today() + timedelta(days=1)
    world.office.approve(APPROVER.user_id, draft.id, effective_from=tomorrow)

    [match] = world.match.execute(medication_id(world, "Adrenalin"), q("2.4", "kg"))
    assert match.version.version_id == old

    world.clock.advance(1)
    result = world.calculate.execute(
        CalculationRequest(old, q("2.4", "kg"), q("0.02", "µg/kg/min"))
    )
    assert isinstance(result, Unavailable)
    assert result.reason is UnusableReason.SUPERSEDED
    [match] = world.match.execute(medication_id(world, "Adrenalin"), q("2.4", "kg"))
    assert (match.version.version_id, match.version.number) == (draft.id, 2)


def test_review_overdue_is_flagged_but_still_calculates(world: World) -> None:
    """D-10: an overdue review is a warning, not a withdrawal."""
    world.clock.advance(400)
    [match] = world.match.execute(medication_id(world, "Adrenalin"), q("2.4", "kg"))
    assert match.version.review_overdue
    result = world.calculate.execute(
        CalculationRequest(world.adrenaline_low, q("2.4", "kg"), q("0.02", "µg/kg/min"))
    )
    assert not isinstance(result, Unavailable)
    assert result.is_usable()
    assert "review_overdue" in [f.code for f in result.findings]


def test_medications_in_use(world: World) -> None:
    assert [m.name for m in world.match.medications_in_use()] == [
        "Adrenalin",
        "Ampicillin",
        "Coffeincitrat",
        "Example drug B",
        "Insulin",
    ]
    world.office.withdraw(APPROVER.user_id, world.insulin, reason="x", fallback_note="")
    assert "Insulin" not in [m.name for m in world.match.medications_in_use()]


def test_single_dose_protocol_is_matched(world: World) -> None:  # P-06
    matches = world.match.execute(medication_id(world, "Ampicillin"), q("3.2", "kg"))
    assert [m.version.workflow for m in matches] == [Workflow.SINGLE_DOSE]
    assert matches[0].concentration is None
    assert matches[0].reference_dose is None


def test_a_medication_with_both_workflows(world: World) -> None:
    medication = medication_id(world, "Ampicillin")
    infusion = adrenaline_content(
        scheme=replace(
            cast(InfusionScheme, adrenaline_content().scheme), stock_solutions=(AMPICILLIN_100,)
        ),
        dose_unit=unit("mg/kg/h"),
        reference_cases=(),
        limits=(),
    )
    # an infusion protocol on the same medication is out of scope for the seed: matching only
    world.repo.add_protocol_for_test(medication, "Ampicillin infusion", infusion)
    workflows = {m.version.workflow for m in world.match.execute(medication, q("3.2", "kg"))}
    assert workflows == {Workflow.SINGLE_DOSE, Workflow.INFUSION}
