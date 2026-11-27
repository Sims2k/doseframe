"""The protocol office (flow 3): spec Section 8.4, AT-12."""

from __future__ import annotations

from dataclasses import replace

import pytest
from support import (
    ADMIN,
    APPROVER,
    EDITOR,
    EDITOR_2,
    SYRINGE_1ML,
    SYRINGE_2ML,
    adrenaline_content,
    ampicillin_content,
    q,
)
from world import PUMP, World, build_world, medication_id

from doseframe.findings import Severity
from doseframe.protocols import (
    GovernanceError,
    GuardFailedError,
    IllegalTransitionError,
    Limit,
    LimitTarget,
    Operation,
    PermissionDeniedError,
    StateName,
    WeightScope,
)
from doseframe.use_cases import ApprovalReasons, NotFoundError, OpenChangeExistsError


@pytest.fixture
def world() -> World:
    return build_world()


def test_list_protocols(world: World) -> None:
    overview = world.office.list_protocols(APPROVER.user_id)
    assert [o.protocol.name for o in overview] == [
        "Adrenalin < 10 kg",
        "Adrenalin ≥ 10 kg",
        "Ampicillin, divided",
        "Coffeincitrat, divided",
        "Example B, individual",
        "Insulin, two-step",
    ]
    first = overview[0]
    assert first.published is not None
    assert first.published.number == 1
    assert first.published.reviewer == "anna"
    assert first.published.fictitious


def test_admin_and_strangers_cannot_read_the_office(world: World) -> None:
    """AT-12: account administration grants no right over medical content."""
    with pytest.raises(PermissionDeniedError):
        world.office.list_protocols(ADMIN.user_id)
    with pytest.raises(PermissionDeniedError):
        world.office.list_protocols("mallory")


def test_change_review_publish_cycle(world: World) -> None:
    draft = world.office.derive_draft(EDITOR_2.user_id, world.adrenaline_low)
    assert draft.number == 2
    assert draft.based_on == world.adrenaline_low
    new_content = adrenaline_content(notes=("Carrier solution runs in parallel",))
    world.office.edit_draft(EDITOR_2.user_id, draft.id, content=new_content, change_reason="note")
    changes = {c.path: (c.before, c.after) for c in world.office.diff(APPROVER.user_id, draft.id)}
    assert changes
    assert all(path.startswith("notes") for path in changes)
    world.office.submit(EDITOR_2.user_id, draft.id)
    world.office.reject(APPROVER.user_id, draft.id, reason="say which carrier")
    world.office.submit(EDITOR_2.user_id, draft.id)
    approved = world.office.approve(APPROVER.user_id, draft.id, effective_from=world.clock.today())
    assert approved.state is StateName.PUBLISHED
    old = world.office.get_version(APPROVER.user_id, world.adrenaline_low)
    assert old.state is StateName.SUPERSEDED


def test_one_change_at_a_time(world: World) -> None:
    world.office.derive_draft(EDITOR.user_id, world.adrenaline_low)
    with pytest.raises(OpenChangeExistsError):
        world.office.derive_draft(EDITOR_2.user_id, world.adrenaline_low)


def test_failed_transition_changes_nothing(world: World) -> None:
    draft = world.office.derive_draft(EDITOR.user_id, world.adrenaline_low)
    with pytest.raises(GuardFailedError):
        world.office.submit(EDITOR.user_id, draft.id)  # no change reason yet
    assert world.repo.get_version(draft.id).state is StateName.DRAFT


def test_author_cannot_approve(world: World) -> None:
    draft = world.office.derive_draft(EDITOR.user_id, world.adrenaline_low)
    world.office.edit_draft(EDITOR.user_id, draft.id, content=draft.content, change_reason="x")
    world.office.submit(EDITOR.user_id, draft.id)
    with pytest.raises(PermissionDeniedError):
        world.office.approve(EDITOR.user_id, draft.id, effective_from=world.clock.today())
    with pytest.raises(PermissionDeniedError):
        world.office.approve(ADMIN.user_id, draft.id, effective_from=world.clock.today())


def test_withdraw_takes_effect_immediately(world: World) -> None:
    version = world.office.withdraw(
        APPROVER.user_id, world.adrenaline_low, reason="error found", fallback_note="paper"
    )
    assert version.state is StateName.WITHDRAWN
    assert world.match.execute(medication_id(world, "Adrenalin"), q("2.4", "kg")) == []
    with pytest.raises(IllegalTransitionError):
        world.office.derive_draft(EDITOR.user_id, world.adrenaline_low)


def test_evaluate_while_typing(world: World) -> None:
    good = world.office.evaluate(EDITOR.user_id, adrenaline_content())
    assert good.submittable
    assert [c.passed for c in good.cases] == [True, True]
    scheme = replace(adrenaline_content().scheme, drug_amount=q("1.6", "mg"))
    bad = world.office.evaluate(EDITOR.user_id, adrenaline_content(scheme=scheme))
    assert not bad.submittable
    assert {f.code for f in bad.findings} == {"reference_case_failed"}


def test_evaluate_needs_an_office_role(world: World) -> None:
    with pytest.raises(PermissionDeniedError):
        world.office.evaluate(ADMIN.user_id, adrenaline_content())


def test_version_detail(world: World) -> None:
    detail = world.office.version_detail(APPROVER.user_id, world.adrenaline_low)
    assert detail.protocol.name == "Adrenalin < 10 kg"
    assert detail.medication.name == "Adrenalin"
    assert detail.permitted == {Operation.WITHDRAW}
    assert detail.evaluation.submittable
    assert detail.today == world.clock.today()
    assert detail.approval == ApprovalReasons(
        not_author=True, approver_role=True, complete=True, cases_pass=True
    )
    assert world.office.version_detail(EDITOR_2.user_id, world.adrenaline_low).permitted == {
        Operation.DERIVE
    }


def test_version_detail_offers_no_second_change(world: World) -> None:
    draft = world.office.derive_draft(EDITOR.user_id, world.adrenaline_low)
    published = world.office.version_detail(EDITOR_2.user_id, world.adrenaline_low)
    assert Operation.DERIVE not in published.permitted
    mine = world.office.version_detail(EDITOR.user_id, draft.id)
    assert mine.permitted == {Operation.EDIT, Operation.SUBMIT}
    assert not mine.approval.not_author


def test_lists_for_the_office(world: World) -> None:
    assert {m.name for m in world.office.list_medications(APPROVER.user_id)} >= {"Adrenalin"}
    assert world.office.list_device_profiles(EDITOR.user_id) == [
        PUMP,
        SYRINGE_2ML,
        SYRINGE_1ML,
    ]
    with pytest.raises(PermissionDeniedError):
        world.office.list_medications(ADMIN.user_id)
    with pytest.raises(PermissionDeniedError):
        world.office.list_device_profiles(ADMIN.user_id)


def test_create_protocol_validation(world: World) -> None:
    with pytest.raises(GovernanceError):
        world.office.create_medication(EDITOR.user_id, name=" ", active_ingredient="x")
    med = world.office.create_medication(EDITOR.user_id, name="Noradrenalin", active_ingredient="x")
    # The name is generated from the content (V3-12); the typed text is an optional addition.
    unnamed = world.office.create_protocol(
        EDITOR.user_id, medication_id=med.id, name="", content=adrenaline_content()
    )
    assert world.repo.get_protocol(unnamed.protocol_id).name == ""
    with pytest.raises(NotFoundError):
        world.office.create_protocol(
            EDITOR.user_id, medication_id="nope", name="x", content=adrenaline_content()
        )
    with pytest.raises(PermissionDeniedError):
        world.office.create_medication(APPROVER.user_id, name="x", active_ingredient="x")


def test_first_version_diff_lists_everything(world: World) -> None:
    changes = world.office.diff(APPROVER.user_id, world.insulin)
    assert any(c.path == "scheme.kind" and c.after == "two_step_preparation" for c in changes)


def test_device_profiles(world: World) -> None:
    original = replace(PUMP, id="unused-pump")
    world.office.save_device_profile(EDITOR.user_id, original)
    updated = replace(original, low_rate_warning_below=q("0.05", "ml/h"))
    world.office.save_device_profile(EDITOR.user_id, updated)
    assert world.repo.get_device_profile("unused-pump") == updated
    history = world.office.device_profile_history(APPROVER.user_id, "unused-pump")
    assert [(c.profile, c.actor) for c in history] == [
        (original, EDITOR.user_id),
        (updated, EDITOR.user_id),
    ]
    assert history[-1].at == world.clock.now()
    with pytest.raises(GovernanceError):
        world.office.save_device_profile(EDITOR.user_id, replace(PUMP, name=""))
    with pytest.raises(PermissionDeniedError):
        world.office.save_device_profile(ADMIN.user_id, PUMP)


BLOCK_ONLY = Limit(LimitTarget.DOSE, Severity.BLOCK, "x", upper=q("2", "µg/kg/min"))


def test_office_refuses_submission_without_plausibility(world: World) -> None:  # AT-18
    medication = world.office.create_medication(EDITOR.user_id, name="X", active_ingredient="x")
    draft = world.office.create_protocol(
        EDITOR.user_id,
        medication_id=medication.id,
        name="X",
        content=adrenaline_content(limits=(BLOCK_ONLY,)),
    )
    with pytest.raises(GuardFailedError) as refused:
        world.office.submit(EDITOR.user_id, draft.id)
    assert "usual_range_missing" in {f.code for f in refused.value.findings}


def test_office_publishes_single_dose_protocols(world: World) -> None:
    assert world.repo.get_version(world.ampicillin).state.value == "published"
    assert world.repo.get_version(world.caffeine).state.value == "published"


def test_office_blocks_approval_when_the_syringe_profile_is_missing(
    world: World,
) -> None:  # AT-18, P-04
    medication = world.office.create_medication(EDITOR.user_id, name="Y", active_ingredient="y")
    draft = world.office.create_protocol(
        EDITOR.user_id,
        medication_id=medication.id,
        name="Y",
        content=ampicillin_content(device_profile_id="nowhere"),
    )
    with pytest.raises(GuardFailedError) as refused:
        world.office.submit(EDITOR.user_id, draft.id)
    assert "syringe_profile_missing" in {f.code for f in refused.value.findings}


class TestNameDefiningPartsAreFixed:
    """V3-12: strength, carrier, syringe and weight range make up the name; once a version was
    approved they cannot change, so a syringe made up from an older version matches its name."""

    def test_a_new_strength_blocks_submission_and_shows_in_the_live_check(
        self, world: World
    ) -> None:
        draft = world.office.derive_draft(EDITOR.user_id, world.adrenaline_low)
        stronger = replace(
            draft.content, scheme=replace(draft.content.scheme, drug_amount=q("3", "mg"))
        )
        world.office.edit_draft(EDITOR.user_id, draft.id, content=stronger, change_reason="x")
        live = world.office.evaluate(EDITOR.user_id, stronger, draft.protocol_id)
        [finding] = [f for f in live.findings if f.code == "protocol_identity_changed"]
        assert finding.blocks
        assert finding.params["fields"] == "strength"
        with pytest.raises(GuardFailedError):
            world.office.submit(EDITOR.user_id, draft.id)

    def test_a_new_weight_range_is_refused_too(self, world: World) -> None:
        draft = world.office.derive_draft(EDITOR.user_id, world.adrenaline_low)
        wider = adrenaline_content(weight_scope=WeightScope(q("0.3", "kg"), q("12", "kg")))
        live = world.office.evaluate(EDITOR.user_id, wider, draft.protocol_id)
        assert any(
            f.code == "protocol_identity_changed" and f.params["fields"] == "weight"
            for f in live.findings
        )

    def test_limits_and_notes_may_still_change(self, world: World) -> None:
        draft = world.office.derive_draft(EDITOR.user_id, world.adrenaline_low)
        changed = adrenaline_content(notes=("new note",))
        live = world.office.evaluate(EDITOR.user_id, changed, draft.protocol_id)
        assert not [f for f in live.findings if f.code == "protocol_identity_changed"]

    def test_without_the_protocol_the_live_check_does_not_compare(self, world: World) -> None:
        stronger = adrenaline_content(weight_scope=WeightScope(q("0.3", "kg"), q("12", "kg")))
        live = world.office.evaluate(EDITOR.user_id, stronger)
        assert not [f for f in live.findings if f.code == "protocol_identity_changed"]

    def test_the_overview_carries_the_generated_title(self, world: World) -> None:
        overview = world.office.list_protocols(APPROVER.user_id)
        assert overview[0].title.text().startswith("Adrenalin 30 µg/ml · G 5 %")
