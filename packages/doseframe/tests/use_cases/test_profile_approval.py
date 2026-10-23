"""A device edit cannot change doses governed by an existing approval (#7)."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest
from support import APPROVER, EDITOR, SYRINGE_2ML, ampicillin_content, q
from world import World, build_world, medication_id

from doseframe import GovernanceError, SingleDoseRequest, SingleDoseResult


@pytest.fixture
def world() -> World:
    return build_world()


def test_published_syringe_cannot_change_an_approved_dose(world: World) -> None:
    with pytest.raises(GovernanceError, match="new profile"):
        world.office.save_device_profile(
            EDITOR.user_id, replace(SYRINGE_2ML, step_size=q("0.5", "ml"))
        )
    result = world.single_dose.execute(
        SingleDoseRequest(world.ampicillin, q("3.2", "kg"), q("100", "mg/kg/d"))
    )
    assert isinstance(result, SingleDoseResult)
    assert result.rounded == q("110", "mg")
    assert len(world.office.device_profile_history(APPROVER.user_id, "syringe-2")) == 1


def test_scheduled_approval_locks_its_syringe_before_activation(world: World) -> None:
    profile = replace(SYRINGE_2ML, id="scheduled-syringe")
    world.office.save_device_profile(EDITOR.user_id, profile)
    draft = world.office.create_protocol(
        EDITOR.user_id,
        medication_id=medication_id(world, "Ampicillin"),
        name="Scheduled",
        content=ampicillin_content(device_profile_id=profile.id),
    )
    world.office.submit(EDITOR.user_id, draft.id)
    world.office.approve(
        APPROVER.user_id, draft.id, effective_from=world.clock.today() + timedelta(days=1)
    )
    with pytest.raises(GovernanceError, match="new profile"):
        world.office.save_device_profile(EDITOR.user_id, replace(profile, step_size=q("0.5", "ml")))


@pytest.mark.parametrize("state", ["withdrawn", "superseded"])
def test_historical_approval_keeps_its_profile_immutable(world: World, state: str) -> None:
    if state == "withdrawn":
        world.office.withdraw(
            APPROVER.user_id, world.ampicillin, reason="test", fallback_note="paper"
        )
    else:
        draft = world.office.derive_draft(EDITOR.user_id, world.ampicillin)
        world.office.edit_draft(
            EDITOR.user_id, draft.id, content=draft.content, change_reason="test"
        )
        world.office.submit(EDITOR.user_id, draft.id)
        world.office.approve(APPROVER.user_id, draft.id, effective_from=world.clock.today())
    with pytest.raises(GovernanceError, match="new profile"):
        world.office.save_device_profile(
            EDITOR.user_id, replace(SYRINGE_2ML, step_size=q("0.5", "ml"))
        )


def test_identical_save_does_not_add_history_to_a_locked_profile(world: World) -> None:
    world.office.save_device_profile(EDITOR.user_id, SYRINGE_2ML)
    assert len(world.office.device_profile_history(APPROVER.user_id, "syringe-2")) == 1


def test_new_syringe_is_adopted_only_by_a_new_approved_version(world: World) -> None:
    profile = replace(SYRINGE_2ML, id="syringe-half-ml", step_size=q("0.5", "ml"))
    world.office.save_device_profile(EDITOR.user_id, profile)
    draft = world.office.derive_draft(EDITOR.user_id, world.ampicillin)
    case = replace(
        draft.content.reference_cases[0], expected=q("100", "mg"), expected_volume=q("1", "ml")
    )
    content = replace(draft.content, device_profile_id=profile.id, reference_cases=(case,))
    world.office.edit_draft(EDITOR.user_id, draft.id, content=content, change_reason="new syringe")
    world.office.submit(EDITOR.user_id, draft.id)
    world.office.approve(APPROVER.user_id, draft.id, effective_from=world.clock.today())
    result = world.single_dose.execute(
        SingleDoseRequest(draft.id, q("3.2", "kg"), q("100", "mg/kg/d"))
    )
    assert isinstance(result, SingleDoseResult)
    assert result.rounded == q("100", "mg")
    assert result.version.version_id != world.ampicillin
    assert world.repo.get_device_profile("syringe-2") == SYRINGE_2ML
