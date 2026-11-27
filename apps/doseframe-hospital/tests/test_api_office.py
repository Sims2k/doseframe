"""The protocol office over HTTP: sign-in, the four-eyes cycle, AT-12, accounts, ward code."""

from __future__ import annotations

import time
from typing import Any

import pytest
from app_support import FakeClock, login, qty, version_for
from fastapi import FastAPI
from fastapi.testclient import TestClient

from doseframe_hospital.infrastructure.app import create_app
from doseframe_hospital.infrastructure.settings import Settings
from doseframe_hospital.seed.loader import load_seed


def protocols(client: TestClient) -> list[dict[str, Any]]:
    response = client.get("/api/protocols")
    assert response.status_code == 200, response.text
    return response.json()


def find(client: TestClient, name: str) -> dict[str, Any]:
    return next(p for p in protocols(client) if p["title"]["text"] == name)


class TestSignIn:
    def test_office_needs_a_login(self, client: TestClient) -> None:
        response = client.get("/api/protocols")
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "not_signed_in"

    def test_wrong_password(self, client: TestClient) -> None:
        response = client.post("/api/auth/login", json={"username": "editor", "password": "nope"})
        assert response.status_code == 401
        assert (
            client.post("/api/auth/login", json={"username": "ghost", "password": "x"}).status_code
            == 401
        )

    def test_login_me_logout(self, client: TestClient) -> None:
        account = login(client, "approver")
        assert account["roles"] == ["approver"]
        assert client.get("/api/auth/me").json()["username"] == "approver"
        client.post("/api/auth/logout")
        assert client.get("/api/auth/me").status_code == 401

    def test_idle_session_expires(
        self, client: TestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        login(client, "editor")
        later = time.time() + 31 * 60
        monkeypatch.setattr(time, "time", lambda: later)
        response = client.get("/api/protocols")
        assert response.json()["error"]["code"] == "session_expired"

    def test_session_cookie_is_strict(self, client: TestClient) -> None:
        response = client.post(
            "/api/auth/login", json={"username": "editor", "password": "dev-editor-password"}
        )
        cookie = response.headers["set-cookie"].lower()
        assert "httponly" in cookie
        assert "samesite=strict" in cookie

    def test_failed_logins_are_limited(self, client: TestClient) -> None:
        for _ in range(5):
            wrong = {"username": "editor", "password": "nope"}
            assert client.post("/api/auth/login", json=wrong).status_code == 401
        right = {"username": "editor", "password": "dev-editor-password"}
        response = client.post("/api/auth/login", json=right)
        assert response.status_code == 429
        assert response.json()["error"]["code"] == "too_many_attempts"

    def test_a_good_login_resets_the_count(self, client: TestClient) -> None:
        for _ in range(4):
            client.post("/api/auth/login", json={"username": "editor", "password": "nope"})
        login(client, "editor")
        for _ in range(4):
            client.post("/api/auth/login", json={"username": "editor", "password": "nope"})
        login(client, "editor")

    def test_logout_ends_every_copy_of_the_cookie(self, app: FastAPI) -> None:
        with TestClient(app) as browser, TestClient(app) as thief:
            login(browser, "editor")
            thief.cookies.update(browser.cookies)
            assert thief.get("/api/auth/me").status_code == 200
            browser.post("/api/auth/logout")
            assert thief.get("/api/auth/me").status_code == 401


class TestProtocolOffice:
    def test_overview(self, client: TestClient) -> None:
        login(client, "editor")
        adrenaline = find(client, "Adrenalin 30 µg/ml · G 5 % · < 10 kg")
        assert [(v["number"], v["state"]) for v in adrenaline["versions"]] == [
            (1, "published"),
            (2, "draft"),
        ]

    def test_full_cycle(self, client: TestClient) -> None:
        login(client, "editor")
        insulin = find(client, "Insulin 0,1 IU/kg/ml · NaCl 0,9 % · alle Gewichte")
        base_id = insulin["versions"][0]["version_id"]
        draft = client.post(f"/api/versions/{base_id}/derive-draft").json()
        assert draft["number"] == 2
        assert draft["may"]["edit"] is True
        content = draft["content"]
        # The weight range is part of the name and fixed (V3-12); the review date is not.
        content["review_due"] = "2027-09-01"
        response = client.put(
            f"/api/versions/{draft['id']}",
            json={"content": content, "change_reason": "earlier review"},
        )
        assert response.status_code == 200, response.text
        assert client.post(f"/api/versions/{draft['id']}/submit").status_code == 200

        login(client, "approver")
        diff = client.get(f"/api/versions/{draft['id']}/diff").json()
        assert diff == [{"path": "review_due", "before": "2027-10-01", "after": "2027-09-01"}]
        detail = client.get(f"/api/versions/{draft['id']}").json()
        assert detail["may"]["review"] is True
        assert detail["approval_reasons"] == {
            "not_author": True,
            "approver_role": True,
            "complete": True,
            "cases_pass": True,
        }
        approved = client.post(
            f"/api/versions/{draft['id']}/approve", json={"effective_from": "2026-10-06"}
        ).json()
        assert approved["state"] == "published"
        # People are shown by name, not by account id.
        assert approved["author"] == "Demo editor"
        assert approved["reviewer"] == "Demo approver (physician)"
        assert {e["actor"] for e in approved["events"]} >= {
            "Demo editor",
            "Demo approver (physician)",
        }
        old = client.get(f"/api/versions/{base_id}").json()
        assert old["state"] == "superseded"
        assert [e["kind"] for e in old["events"]][-1] == "superseded"

    def test_reject_and_validation_errors(self, client: TestClient) -> None:
        login(client, "editor")
        draft_id = find(client, "Adrenalin 30 µg/ml · G 5 % · < 10 kg")["versions"][1]["version_id"]
        detail = client.get(f"/api/versions/{draft_id}").json()
        content = detail["content"]
        content["reference_cases"][0]["expected"] = qty("0.2", "ml/h")
        client.put(f"/api/versions/{draft_id}", json={"content": content, "change_reason": "x"})
        response = client.post(f"/api/versions/{draft_id}/submit")
        assert response.status_code == 409
        assert {f["code"] for f in response.json()["error"]["findings"]} == {
            "reference_case_failed"
        }

    def test_a_new_strength_is_refused_as_a_new_name(self, client: TestClient) -> None:  # V3-12
        login(client, "editor")
        adrenaline = find(client, "Adrenalin 30 µg/ml · G 5 % · < 10 kg")
        draft_id = adrenaline["versions"][1]["version_id"]
        content = client.get(f"/api/versions/{draft_id}").json()["content"]
        content["scheme"]["drug_amount"] = qty("3", "mg")
        live = client.post(
            "/api/versions/evaluate",
            json={"content": content, "protocol_id": adrenaline["protocol"]["id"]},
        ).json()
        assert "protocol_identity_changed" in {f["code"] for f in live["findings"]}
        client.put(f"/api/versions/{draft_id}", json={"content": content, "change_reason": "x"})
        response = client.post(f"/api/versions/{draft_id}/submit")
        assert response.status_code == 409
        codes = {f["code"] for f in response.json()["error"]["findings"]}
        assert codes == {"protocol_identity_changed"}

    def test_evaluate_while_typing(self, client: TestClient) -> None:
        login(client, "editor")
        draft_id = find(client, "Adrenalin 30 µg/ml · G 5 % · < 10 kg")["versions"][1]["version_id"]
        content = client.get(f"/api/versions/{draft_id}").json()["content"]
        result = client.post("/api/versions/evaluate", json={"content": content}).json()
        assert result["submittable"] is True
        assert [c["passed"] for c in result["cases"]] == [True, True]
        content["scheme"]["final_volume"] = {"value": 50, "unit": "ml"}
        response = client.post("/api/versions/evaluate", json={"content": content})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "invalid_content"

    def test_create_medication_and_protocol(self, client: TestClient) -> None:
        login(client, "editor")
        med = client.post(
            "/api/office/medications",
            json={"name": "Noradrenalin (fictitious)", "active_ingredient": "Norepinephrin"},
        ).json()
        source = find(client, "Adrenalin 30 µg/ml · G 5 % · < 10 kg")["versions"][0]["version_id"]
        content = client.get(f"/api/versions/{source}").json()["content"]
        created = client.post(
            "/api/protocols",
            json={"medication_id": med["id"], "name": "Noradrenalin < 10 kg", "content": content},
        ).json()
        assert (created["number"], created["state"]) == (1, "draft")
        names = [m["name"] for m in client.get("/api/office/medications").json()]
        assert "Noradrenalin (fictitious)" in names

    def test_single_dose_draft_survives_saving(self, client: TestClient) -> None:  # AT-32
        login(client, "editor")
        ampicillin = find(client, "Ampicillin 100 mg/ml · 2-ml-Spritze · < 10 kg")
        base_id = ampicillin["versions"][0]["version_id"]
        draft = client.post(f"/api/versions/{base_id}/derive-draft").json()
        response = client.put(
            f"/api/versions/{draft['id']}",
            json={"content": draft["content"], "change_reason": "same content, saved again"},
        )
        assert response.status_code == 200, response.text
        content = client.get(f"/api/versions/{draft['id']}").json()["content"]
        assert content["max_rounding_deviation_pct"] == "15"
        assert content["scheme"]["kind"] == "single_dose"
        [case] = content["reference_cases"]
        assert case["direction"] == "daily_dose_to_administration"
        assert case["expected_volume"] == qty("1.1", "ml")

    def test_device_profiles(self, client: TestClient) -> None:
        login(client, "editor")
        profile = next(
            p for p in client.get("/api/device-profiles").json() if p["id"] == "perfusor-space-50"
        )
        profile["id"] = "unused-pump"
        assert client.put("/api/device-profiles", json={"profile": profile}).status_code == 200
        profile["low_rate_warning_below"] = qty("0.05", "ml/h")
        saved = client.put("/api/device-profiles", json={"profile": profile}).json()
        assert saved["low_rate_warning_below"] == qty("0.05", "ml/h")
        history = client.get(f"/api/device-profiles/{profile['id']}/history").json()
        assert [h["actor"] for h in history] == ["Demo editor", "Demo editor"]
        assert history[-1]["profile"]["low_rate_warning_below"] == qty("0.05", "ml/h")


class TestRestrictedRoles:
    """AT-12: a restricted role cannot approve, publish or withdraw."""

    def submitted_draft(self, client: TestClient) -> str:
        login(client, "editor")
        draft_id = find(client, "Adrenalin 30 µg/ml · G 5 % · < 10 kg")["versions"][1]["version_id"]
        assert client.post(f"/api/versions/{draft_id}/submit").status_code == 200
        return draft_id

    @pytest.mark.parametrize("username", ["editor", "editor2", "admin"])
    def test_cannot_approve(self, client: TestClient, username: str) -> None:
        draft_id = self.submitted_draft(client)
        login(client, username)
        response = client.post(
            f"/api/versions/{draft_id}/approve", json={"effective_from": "2026-10-06"}
        )
        assert response.status_code == 403

    def test_admin_cannot_withdraw_or_read(self, client: TestClient) -> None:
        vid = version_for(client, "Adrenalin", "2.4")
        login(client, "admin")
        response = client.post(
            f"/api/versions/{vid}/withdraw", json={"reason": "x", "fallback_note": ""}
        )
        assert response.status_code == 403
        assert client.get("/api/protocols").status_code == 403

    def test_illegal_transition_is_a_conflict(self, client: TestClient) -> None:
        login(client, "approver")
        draft_id = find(client, "Adrenalin 30 µg/ml · G 5 % · < 10 kg")["versions"][1]["version_id"]
        response = client.post(f"/api/versions/{draft_id}/reject", json={"reason": "x"})
        assert response.status_code == 409


class TestAccounts:
    def test_admin_manages_accounts(self, client: TestClient) -> None:
        login(client, "admin")
        created = client.post(
            "/api/users",
            json={
                "username": "nurse.lead",
                "display_name": "Ward lead",
                "password": "a-long-enough-password",
                "roles": ["editor"],
            },
        ).json()
        assert created["roles"] == ["editor"]
        changed = client.patch(
            f"/api/users/{created['id']}", json={"roles": ["editor", "approver"]}
        ).json()
        assert changed["roles"] == ["approver", "editor"]
        client.patch(f"/api/users/{created['id']}", json={"active": False})
        response = client.post(
            "/api/auth/login",
            json={"username": "nurse.lead", "password": "a-long-enough-password"},
        )
        assert response.status_code == 401
        assert len(client.get("/api/users").json()) == 5

    def test_account_rules(self, client: TestClient) -> None:
        me = login(client, "admin")
        short = client.post(
            "/api/users",
            json={"username": "x", "display_name": "x", "password": "short", "roles": []},
        )
        assert short.status_code == 422
        taken = client.post(
            "/api/users",
            json={
                "username": "editor",
                "display_name": "x",
                "password": "a-long-enough-password",
                "roles": [],
            },
        )
        assert taken.status_code == 422
        bad_role = client.post(
            "/api/users",
            json={
                "username": "y",
                "display_name": "y",
                "password": "a-long-enough-password",
                "roles": ["god"],
            },
        )
        assert bad_role.status_code == 422
        assert bad_role.json()["error"]["code"] == "invalid_account"
        own = client.patch(f"/api/users/{me['id']}", json={"active": False})
        assert own.status_code == 409
        assert own.json()["error"]["code"] == "own_account"
        demoted = client.patch(f"/api/users/{me['id']}", json={"roles": ["editor"]})
        assert demoted.status_code == 409
        assert client.get("/api/auth/me").json()["roles"] == ["admin"]

    def test_only_admins(self, client: TestClient) -> None:
        login(client, "approver")
        assert client.get("/api/users").status_code == 403


class TestWardAccess:
    @pytest.fixture
    def locked(self, settings: Settings, clock: FakeClock) -> FastAPI:
        from dataclasses import replace  # noqa: PLC0415

        app = create_app(replace(settings, ward_access_token="ward-7-code"), clock)
        load_seed(app.state.container)
        return app

    def test_calculator_needs_the_ward_code(self, locked: FastAPI) -> None:
        with TestClient(locked) as client:
            assert client.get("/api/auth/ward").json() == {"required": True, "unlocked": False}
            assert client.get("/api/medications").status_code == 401
            wrong = client.post("/api/auth/ward", json={"token": "guess"})
            assert wrong.status_code == 401
            assert client.post("/api/auth/ward", json={"token": "ward-7-code"}).status_code == 200
            assert client.get("/api/medications").status_code == 200

    def test_wrong_ward_codes_are_limited(self, locked: FastAPI) -> None:
        with TestClient(locked) as client:
            for _ in range(5):
                assert client.post("/api/auth/ward", json={"token": "guess"}).status_code == 401
            response = client.post("/api/auth/ward", json={"token": "ward-7-code"})
            assert response.status_code == 429

    def test_open_by_default(self, client: TestClient) -> None:
        assert client.get("/api/auth/ward").json() == {"required": False, "unlocked": True}


def test_unit_options_for_a_draft_dose_unit(client: TestClient) -> None:
    login(client, "editor")
    out = client.get("/api/office/unit-options", params={"dose_unit": "mg/kg/h"}).json()
    assert out["default"] == "mg/kg/h"
    assert "µg/kg/min" in out["more"]
    assert (
        client.get("/api/office/unit-options", params={"dose_unit": "nonsense"}).status_code == 422
    )


def test_approved_syringe_edit_is_refused_without_changing_the_dose(client: TestClient) -> None:
    vid = version_for(client, "Ampicillin", "3.2")
    body = {"version_id": vid, "weight": qty("3.2", "kg"), "daily_dose": qty("100", "mg/kg/d")}
    before = client.post("/api/single-dose-calculations", json=body).json()
    assert before["offers_choice"] is True
    assert [option["amount"] for option in before["options"]] == [
        qty("100", "mg"),
        qty("110", "mg"),
    ]
    login(client, "editor")
    profile = next(p for p in client.get("/api/device-profiles").json() if p["id"] == "syringe-2")
    history = client.get("/api/device-profiles/syringe-2/history").json()
    # An unchanged PUT is harmless; changing a scale requires a new profile and approval.
    assert client.put("/api/device-profiles", json={"profile": profile}).status_code == 200
    profile["step_size"] = qty("0.5", "ml")
    response = client.put("/api/device-profiles", json={"profile": profile})
    assert response.status_code == 409
    assert response.json()["error"]["findings"][0]["code"] == "device_profile_in_use"
    assert client.get("/api/device-profiles/syringe-2/history").json() == history
    after = client.post("/api/single-dose-calculations", json=body).json()
    assert after["options"] == before["options"]
    assert after["trace"] == before["trace"]
