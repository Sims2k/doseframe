# Doseframe: Implementation Specification

**Version:** 1.1 · **Date:** 5 October 2026 · **Status:** implemented (M0 to M9, see Section 17)
**Reads with:** `docs/documentation/doseframe-documentation.tex` (design), `docs/research/specification/PerfusKlar-Fachliche-Spezifikation.md` (clinical requirements, IDs such as ST-01, RP-02, AT-05)

This document turns the design documentation into buildable work. Where it is more precise than the design documents, this document wins for the implementation; Section 15 lists every place where it deliberately differs, so the LaTeX documents can be updated afterwards.

Nothing built from this specification is a medical device. All protocol data in the repository is fictitious and marked as such (Section 11).

---

This is the historical V1 implementation baseline. For the current first MVP, V2 supersedes its fixed-unit input rule and adds divided daily doses; it does not imply that those changes were present in V1. The current supported reuse domain is medication calculation and preparation across hospitals.

## 1. Decisions taken in the brainstorming of 5 October 2026

| ID | Topic | Decision |
|---|---|---|
| D-01 | Order of work | Framework core first, with worked examples A–D as passing tests. Then the FastAPI app, then the Next.js frontend. |
| D-02 | Repositories | One repository, a uv workspace: `packages/doseframe` (public library, rings 1–2) and `apps/doseframe-hospital` (instance, rings 3–4). The ring boundary is enforced by import-linter. A split into two repositories is possible later without code changes. |
| D-03 | Generality | Perfusor-specific names as in the class diagrams. Historical V1 scope: another hospital doing perfusor calculations. The current MVP broadens this to medication calculation and preparation, including divided daily doses; arbitrary clinical domains are not claimed. |
| D-04 | Weight range | `WeightScope` belongs to `ProtocolVersion`, not to `Protocol`. A new version may change the range. |
| D-05 | Drug strengths | Each preparation scheme lists one or more approved stock solutions (`StockSolution`). The user picks one; it stays visible; withdrawal and fill-up volumes follow from it. |
| D-06 | Reverse check of an individual syringe | The user enters the label values (drug amount, final volume). The tool compares them with what the protocol would give and shows the preparation weight they imply. |
| D-07 | Publication | The approver sets `effective_from` when approving. The version becomes `Published` automatically on that date; the previous version becomes `Superseded` at the same moment. Activation is evaluated on each request, no background job. |
| D-08 | Warnings | WARN findings are shown together with the numbers, with cause and what to check. No acknowledge click. BLOCK findings suppress all numbers. |
| D-09 | Low rates | `DeviceProfile` holds a warning threshold (here 0.1 ml/h). The mandatory `LimitCheck` reads it. Hot-spot 4 is proven by a test plug-in. |
| D-10 | Review date | In-app only. Overdue versions are marked in the protocol office; a calculation on an overdue version carries a WARN finding. No email. |
| D-11 | Two-step preparation | Step 1 dilutes the product into a stock solution at a fixed ratio. Step 2 draws a per-kg amount of that stock and fills up to the final volume. Shelf life is approved display text only. |
| D-12 | Seed data | Fictitious only, every record flagged: adrenaline (standard concentration, first protocol), insulin (two-step), one individual-preparation example. Examples A–D are reference cases. |
| D-13 | Access and frontend | Local user table with roles (editor, approver, admin) and password login for the protocol office only. The calculator uses shared ward access. No demo existed before the implementation: the real Next.js frontend is built against the API, and a demo deployment runs with the seed data (hosting still open, Section 16). |

Already decided in the design documents and kept: Clean Architecture rings, four hot-spots, default plug-ins, `NoAutoRounding` as default, half-open weight ranges (10.0 kg belongs to "from 10 kg"), no storage or logging of case data, shared ward access for calculating, physicians approve, paper table as fallback, interface in English and German, Python with uv, Ruff and ty.

---

## 2. Repository layout

```
doseframe/
├── pyproject.toml            # uv workspace root; dev tools (ruff, ty, pytest, hypothesis, import-linter, coverage)
├── uv.lock                   # committed
├── .python-version           # 3.13
├── Makefile
├── .importlinter             # layer and independence contracts
├── .github/workflows/ci.yml
├── packages/
│   └── doseframe/            # PUBLIC LIBRARY, rings 1-2, zero runtime dependencies
│       ├── pyproject.toml
│       ├── README.md         # incl. "not a medical device" notice
│       ├── src/doseframe/
│       │   ├── __init__.py   # the public API (semantic versioning applies to it)
│       │   ├── py.typed
│       │   ├── units/        # Unit, Quantity, unit catalog and parser
│       │   ├── calculation/  # CalculationStrategy, default strategies, Derivation, CalculationResult
│       │   ├── protocols/    # Medication, Protocol, ProtocolVersion, lifecycle, schemes, limits, device, reference cases
│       │   ├── rounding/     # RoundingPolicy, NoAutoRounding, NearestPumpStepRounding, RoundingPolicyRegistry
│       │   ├── findings/     # Finding, Severity (below protocols, so schemes can report findings)
│       │   ├── checks/       # Check, CheckChain, CheckContext, UnitCheck, LimitCheck
│       │   └── use_cases/    # interactors, AvailabilityGate, ports
│       └── tests/            # mirrors src/doseframe/
├── apps/
│   └── doseframe-hospital/   # INSTANCE, rings 3-4
│       ├── pyproject.toml    # depends on doseframe (workspace), fastapi, uvicorn, sqlalchemy, argon2-cffi
│       ├── src/doseframe_hospital/
│       │   ├── adapters/
│       │   │   ├── api/          # routers (controllers), request/response models
│       │   │   └── persistence/  # SqlProtocolRepository, SqlUserDirectory, AccountAdministration, codec
│       │   ├── infrastructure/
│       │   │   ├── app.py        # FastAPI app factory
│       │   │   ├── container.py  # DoseframeContainer (composition root)
│       │   │   ├── cli.py        # serve, seed, create-user
│       │   │   ├── database.py   # engine and schema
│       │   │   └── settings.py   # environment configuration
│       │   └── seed/             # fictitious protocol data (JSON) and loader
│       ├── tests/
│       └── web/                  # Next.js app (ring 4), pnpm
└── docs/
```

The library imports nothing from the app. The app may import only `doseframe`'s public API (`from doseframe import ...`), not its internal modules; an import-linter contract checks this.

---

## 3. Units and quantities (`doseframe.units`)

Unit errors are the hospital's "biggest risk". The unit model therefore makes them impossible to express, not merely unlikely.

### 3.1 Dimensions

A `Unit` is a value object: a frozen mapping of five base dimensions to integer exponents, plus an exact `Decimal` scale factor relative to the base unit.

| Base dimension | Base unit | Why separate |
|---|---|---|
| `DRUG_MASS` | g | drug amounts in ng, µg, mg, g |
| `DRUG_ACTIVITY` | IU | insulin and heparin; **no conversion to mass exists** (IS-01, AT-03) |
| `VOLUME` | ml | syringe, stock, rates |
| `BODY_MASS` | kg | patient weight; kept apart from drug mass so that mg/kg never cancels to a dimensionless ratio |
| `TIME` | min | per-minute, per-hour, per-day doses |

Consequences: `µg/kg/min` and `µg/kg/h` have the same dimension and convert exactly (factor 60). `IU/kg/h` and `mg/kg/h` have different dimensions and never convert. `mg/kg` (preparation factor) and `mg/kg/h` (dose) differ in the time exponent, so they can never be confused (IN-02).

### 3.2 Catalog and parser

Units are parsed only from a closed catalog of symbols, never from free text:

| Atom | Dimension, scale | Aliases accepted on input |
|---|---|---|
| `ng`, `µg`, `mg`, `g` | DRUG_MASS 1e-9, 1e-6, 1e-3, 1 | `ug`, `mcg` for µg |
| `IU` | DRUG_ACTIVITY 1 | `IE`, `I.E.` |
| `ml` | VOLUME 1 | `mL` |
| `kg` | BODY_MASS 1 | – |
| `min`, `h`, `d` | TIME 1, 60, 1440 | `Tag` for d |

Grammar: `atom ("/" atom)*`. Every atom after a slash divides. `kg` is always body mass; drug amounts are never written in kg. The canonical display symbol uses `µg` and `IU`.

Each quantity in the model has a **role**, and each role allows only a fixed set of units:

| Role | Allowed units |
|---|---|
| weight | kg |
| dose, weight-based | {ng, µg, mg, IU} / kg / {min, h, d} |
| dose, absolute | {ng, µg, mg, IU} / {min, h, d} |
| concentration | {ng, µg, mg, IU} / ml |
| preparation factor | {µg, mg, IU} / kg |
| drug amount | ng, µg, mg, g, IU |
| volume | ml |
| pump rate and setting | ml/h |

### 3.3 Quantity

`Quantity(value: Decimal, unit: Unit)` is immutable.

- The constructor rejects `float` and `int`-from-float with `TypeError`; values come from `Decimal` or decimal strings only.
- `*` and `/` combine units and dimensions; `+`, `-` and comparisons require the same dimension and raise `IncompatibleUnitError` otherwise.
- `to(unit)` converts exactly within one dimension and raises `IncompatibleUnitError` across dimensions.
- Arithmetic runs in a local decimal context with 34 significant digits (decimal128). Results are never rounded inside the library; rounding is a presentation concern (Section 9.4) or an explicit `RoundingPolicy`.

### 3.4 Acceptance

- AT-02: 1000 µg/kg/min equals 1 mg/kg/min; 60 µg/kg/h equals 1 µg/kg/min; `µg/kg/min` to `ml/h` raises.
- AT-03: any conversion between `IU` and a mass unit raises; the parser rejects `IU/mg` as a dose.
- Unknown symbols, `mg/kg` used as a dose, and floats are rejected with a typed error.
- Property test (hypothesis): `q.to(u).to(q.unit) == q` for all catalog units of the same dimension.

---

## 4. Calculation (`doseframe.calculation`)

### 4.1 One formula, three preparations

All three schemes share the same dimensional relation between dose and rate. They differ in how the syringe is prepared and therefore in its final concentration `C`.

```
weight-based dose:  rate = dose × weight / C        dose = rate × C / weight
absolute dose:      rate = dose / C                 dose = rate × C
```

The relation is evaluated with `Quantity` arithmetic and converted to `ml/h` (rate) or to the protocol's dose unit (dose). Whether the weight enters follows from the dose unit's `BODY_MASS` exponent, never from a flag or a medication name. Example D (absolute mg/h) therefore needs no special code. If the result cannot be converted to `ml/h`, the strategy raises `IncompatibleUnitError`.

### 4.2 `CalculationStrategy` (hot-spot 1, Strategy)

```python
class CalculationStrategy(Protocol):
    def concentration_for(self, weight: Quantity) -> Derivation: ...
    def dose_to_rate(self, dose: Quantity, weight: Quantity,
                     concentration: Quantity | None = None) -> Derivation: ...
    def rate_to_dose(self, rate: Quantity, weight: Quantity, dose_unit: Unit,
                     concentration: Quantity | None = None) -> Derivation: ...
```

- `concentration_for(weight)` is the final concentration the protocol prescribes for this weight. It is fixed for a standard scheme and weight-dependent for the others.
- `concentration` overrides it for the reverse check with label values (D-06).
- A `Derivation` is a `Quantity` plus the ordered list of `CalculationStep`s that produced it (`label_key`, operands, result). This list is the visible calculation path on screen (UX-11), for example the three steps 0.02 µg/kg/min × 2.4 kg = 0.048 µg/min; × 60 = 2.88 µg/h; ÷ 30 µg/ml = 0.096 ml/h.
- Liskov rule: every implementation either returns a dimensionally valid `Derivation` or raises a `DoseframeError` subclass. It never returns a bare number, `None`, `NaN` or a negative value.

### 4.3 Default schemes and strategies (hot-spot 3, Factory Method)

`PreparationScheme` is an abstract frozen dataclass with:
- `final_volume: Quantity`, `diluent: str` (approved text, for example "G 5 %"), `stock_solutions: tuple[StockSolution, ...]` (at least one), `concentration_unit` (optional approved display unit, for example µg/ml for 1.5 mg in 50 ml);
- `create_strategy() -> CalculationStrategy` (factory method);
- `prepare(weight: Quantity, stock: StockSolution) -> Preparation`;
- `validate() -> list[Finding]` (required fields and structural consistency, used by guard G1 and by the live check in the editor).

`StockSolution` is a value object: `label` (approved text such as "Suprarenin 1 mg/ml"), `strength: Quantity` (concentration role), `form` (solution, or powder with a defined reconstitution volume).

`Preparation` is a value object: `drug_amount`, `final_concentration`, ordered `steps` (draw X ml of a named solution; add Y ml diluent; dilute), `final_volume`, and `shelf_life_note` where applicable. Volumes are exact. The hospital's convention "ad 50 ml" means fill up **to** 50 ml (UX-04, ZU-01).

| Scheme | Approved fields | Derived |
|---|---|---|
| `StandardConcentrationScheme` | `drug_amount`, `final_volume`, `diluent`, `stock_solutions` | `final_concentration = drug_amount / final_volume` (DA-02: derived, not stored twice) |
| `IndividualPreparationScheme` | `preparation_factor` (amount/kg), `final_volume`, `diluent`, `stock_solutions`, `reference_rate` (ml/h, optional) | `drug_amount = factor × weight`; `C = drug_amount / final_volume`; reference dose at the reference rate `= factor × reference_rate / final_volume` (weight-independent, IN-03) |
| `TwoStepPreparationScheme` | step 1: `stock_solutions` (product), `dilution_product_volume`, `dilution_diluent_volume`, `intermediate_diluent`, `shelf_life_note`; step 2: `preparation_factor`, `final_volume`, `diluent`, `reference_rate` (optional) | `intermediate_concentration = strength × product_volume / (product_volume + diluent_volume)`; `drug_amount = factor × weight`; intermediate volume to draw `= drug_amount / intermediate_concentration`; `C = drug_amount / final_volume` |

Withdrawal from a stock: `volume = drug_amount / strength`; fill-up `= final_volume − sum of drawn volumes` (ZU-01, ZU-02). Editors may enter an individual scheme by reference dose and reference rate instead of a factor; the editor converts it to the factor before saving, so only one of the two is ever stored (IN-03).

### 4.4 Structural rules (always BLOCK, never configurable)

Raised as `StructuralError` by `prepare()` or the strategy and turned into BLOCK findings by the use case:
- drawn volume(s) greater than the final volume (exactly equal is an undiluted, "pur" syringe and allowed);
- concentration, strength, final volume, factor, weight, dose, rate or setting not strictly positive;
- a quantity whose unit is not allowed for its role (Section 3.2).

A dose of zero is a therapy stop, not a calculation (PU-03), and is rejected.

### 4.5 Worked examples (acceptance tests, all fictitious)

| Ex. | Input | Expected |
|---|---|---|
| A | standard, C = 30 µg/ml, 2.4 kg, 0.02 µg/kg/min | rate 0.096 ml/h; at setting 0.10 ml/h: 0.0208333… µg/kg/min, deviation +4.1666…% |
| B | individual, 0.3 mg/kg, 50 ml, 3 kg | 0.9 mg; C = 0.018 mg/ml = 18 µg/ml; at 1 ml/h: 0.1 µg/kg/min. At 30 kg: 9 mg, again 0.1 µg/kg/min at 1 ml/h |
| C | 2 mg needed, stock 1 mg/ml, ad 50 ml | draw 2 ml, add 48 ml, total 50 ml |
| D | C = 2 mg/ml, absolute 1 mg/h | 0.5 ml/h; weight does not enter |
| E | two-step: U100 insulin 100 IU/ml, 1 ml + 9 ml → 10 IU/ml; 5 IU/kg ad 50 ml; 3 kg | 15 IU = 1.5 ml stock + 48.5 ml diluent; C = 0.3 IU/ml; at 1 ml/h: 0.1 IU/kg/h |

The earlier wrong value 0.24 ml/h for example A must not appear anywhere.

Additional property tests: `rate_to_dose(dose_to_rate(d)) == d` for every strategy; standard: rate scales linearly with weight; individual: the dose at the reference rate is the same for every weight.

---

## 5. Rounding (`doseframe.rounding`, hot-spot 2)

```python
class RoundingPolicy(Protocol):
    def round(self, value: Quantity, device: DeviceProfile | None) -> Quantity | None: ...
```

| Plug-in | Behaviour |
|---|---|
| `NoAutoRounding` (default, Null Object) | always `None`: no setting is suggested |
| `NearestPumpStepRounding` | nearest multiple of `device.step_size` (ROUND_HALF_EVEN); `None` if no device or no step size |
| `VialSizeRounding` | planned, not built in v1 |

`RoundingPolicyRegistry` maps `rounding_policy_key` (protocol data) to a registered policy. An unknown key is a validation error of the version (cannot be approved), never a silent fallback. The key `"none"` maps to `NoAutoRounding`.

Whenever a setting exists, either suggested by a policy or entered by the user, the result shows the exact rate, the setting, the dose at the setting, and the deviation. If the user enters a setting, that setting is used; a suggested setting is shown separately and labelled as a suggestion. This hospital's protocols use `"none"`.

`deviation_pct = (dose_at_setting − prescribed_dose) / prescribed_dose × 100`.

---

## 6. Checks (`doseframe.checks`, hot-spot 4)

### 6.1 Findings

`Finding(code, severity, cause_key, check_hint_key, params)` is a value object. `severity ∈ {INFO, WARN, BLOCK}`. Text keys are translated in the frontend; `params` carry quantities for the message. A finding never carries case data into logs (Section 10).

### 6.2 Chain

```python
class Check(Protocol):
    def check(self, ctx: CheckContext) -> list[Finding]: ...

class CheckChain:
    def __init__(self, mandatory: Sequence[Check] = (UnitCheck(), LimitCheck())): ...
    def append(self, check: Check) -> None: ...      # instance checks go after the mandatory ones
    def run(self, ctx: CheckContext) -> list[Finding]: ...   # stops after the first check that returns a BLOCK
```

The list cannot be reordered or shortened through the public API. `CheckContext` holds the pinned version, the inputs with their units, and the computed values (which are `None` where the computation was impossible).

### 6.3 `UnitCheck`

BLOCK when an input's unit differs from the unit the protocol expects for it. **The entered dose must have exactly the protocol's `dose_unit`**: µg/kg/h against a protocol in µg/kg/min is blocked with a message naming both units, not silently converted. This is the factor-60 error the hospital fears most (UX-04: no silent conversion). Also BLOCK when a computation raised `IncompatibleUnitError`.

### 6.4 `LimitCheck`

Evaluates in this order:
1. Structural findings collected by the use case (Section 4.4): BLOCK.
2. Weight outside the version's `WeightScope`: BLOCK (PR-01).
3. `Limit`s of the version. `Limit(target, lower?, upper?, severity, justification)` with `target ∈ {DOSE, RATE, WITHDRAWAL_VOLUME, SETTING}`. A value below `lower` or above `upper` gives a finding with the limit's severity, showing the value, the bound and the justification (PR-02).
4. Device profile: setting outside `settable_range`: BLOCK; rate or setting outside `approved_range`: WARN; rate or setting below `low_rate_warning_below` (0.1 ml/h here, D-09): WARN; no device profile: INFO "device suitability not checked" (PU-01).
5. Review date passed (`review_due < today`): WARN naming the date (D-10).

### 6.5 Reverse check and limits

In the reverse check the pump is already running. Hiding the dose it delivers would hide the most important fact. Dose and rate limits therefore report as WARN in the reverse check, whatever their configured severity, and the numbers stay visible. Unit, structural, scope and availability problems still suppress the numbers. (Design decision S-1, to be confirmed with the clinicians.)

### 6.6 Hot-spot proof

Tests define a `TestWardLimitCheck`, append it in a test container, and show that it runs after the mandatory checks and cannot run before them. The hospital app adds no check in v1.

---

## 7. Protocol governance (`doseframe.protocols`)

### 7.1 Model

- `Medication(id, name, active_ingredient, trade_names)`.
- `Protocol(id, medication_id, name)`: identity only (D-04).
- `ProtocolVersion` (aggregate root) holds `number`, `based_on`, `author`, `reviewer`, `state`, `weight_scope: WeightScope`, `dose_unit`, `scheme: PreparationScheme`, `limits`, `reference_cases` (at least one), `device_profile_id` (optional), `rounding_policy_key`, `notes` (approved display text: carrier, filter, line, syringe change; ZU-05), `source` (where the content comes from), `change_reason`, `effective_from`, `review_due`, `events` (lifecycle history), `fictitious: bool`.
- `WeightScope(lower, upper)`: half-open, `lower ≤ w < upper`; either bound may be open.
- `DeviceProfile(id, name, step_size?, settable_range?, approved_range?, low_rate_warning_below?)`: unknown properties are `None` and shown as "not on file", never as confirmed.
- `ReferenceCase(direction, weight, input, expected, stock_label?)` with `direction ∈ {DOSE_TO_RATE, RATE_TO_DOSE}`. A case passes when the computed value, rounded to the number of decimal places written in `expected`, equals `expected` (so 0.020833 matches 0.0208333…).

### 7.2 Lifecycle (State pattern)

States: `Draft`, `InReview`, `Approved`, `Published`, `Superseded`, `Withdrawn`. Each is a class; an operation not allowed in a state raises `IllegalTransitionError`. Every transition appends a `LifecycleEvent(kind, actor, at, reason?)`.

| Operation | From → To | Rule |
|---|---|---|
| `create_first_draft(author)` | – → Draft | a new protocol's first version, `based_on = None` |
| `derive_draft(author)` | Published → new Draft | copies all content, `number + 1`, `based_on` set (Prototype). At most one open Draft or InReview version per protocol. |
| `edit(...)` | Draft → Draft | author only; content is immutable in every other state |
| `submit(actor)` | Draft → InReview | author only; `validate()` must return no BLOCK; `change_reason` required for derived drafts |
| `reject(reviewer, reason)` | InReview → Draft | reason required |
| `approve(reviewer, effective_from)` | InReview → Approved | **G1**: reviewer ≠ author, reviewer has role APPROVER, `validate()` clean, every reference case passes. `effective_from ≥ today` |
| `publish(today)` | Approved → Published | **G2**: `today ≥ effective_from`. Called automatically by activation (7.3), never by a user |
| `supersede()` | Published → Superseded | called by activation when the next version is published |
| `withdraw(actor, reason, fallback_note)` | Approved, Published, Superseded → Withdrawn | APPROVER; reason required; takes effect immediately |

`Withdrawn` is final. Withdrawing the published version leaves the protocol without a usable version until a corrected one is published; earlier superseded versions are **not** revived (DA-03).

### 7.3 Activation (D-07)

`activate_due(protocol, today)`: among the protocol's `Approved` versions with `effective_from ≤ today`, the one with the latest `effective_from` (then highest number) is published, the previously published version is superseded, and any older approved-and-due versions are superseded too. Every read path used by the calculator and the protocol office runs activation first, inside the same repository transaction. At most one version per protocol is ever `Published`.

### 7.4 Review date

`review_due` is a flag, not an expiry (DA-04). Overdue versions keep working, carry the WARN of Section 6.4, and are listed as overdue in the protocol office (D-10).

---

## 8. Use cases and ports (`doseframe.use_cases`)

### 8.1 Ports

- `ProtocolRepository`: `transaction()` (unit of work), `new_id()`, `list_medications()`, `get_medication(id)`, `add_medication(m)`, `list_protocols(medication_id?)`, `get_protocol(id)`, `add_protocol(p)`, `versions_of(protocol_id)`, `get_version(id)`, `save_version(version)`, `get_device_profile(id)`, `list_device_profiles()`, `save_device_profile(change)`, `device_profile_history(id)`; `RepositoryUnavailableError` when storage fails. Matching by weight is done by the use case over the published versions, not by the repository.
- `UserDirectory`: `get_actor(user_id) -> Actor(user_id, roles)`; an unknown or deactivated account raises `NotFoundError`.
- `Clock`: `today()`, `now()` (injected, so activation and review dates are testable).

### 8.2 `AvailabilityGate`

`ensure_usable(version_id) -> ProtocolVersion` reloads the version on every call, runs activation, and returns it only if it is `Published`. Otherwise it raises `VersionUnusableError` carrying an `Unavailable(reason, fallback_note, since)`, where `reason ∈ {WITHDRAWN, SUPERSEDED, NOT_PUBLISHED, NOT_FOUND, STORAGE_UNAVAILABLE}`. A superseded version is refused so that the user re-confirms the new one; the calculation never switches silently (DA-06).

### 8.3 Clinical interactors

| Interactor | Input | Output |
|---|---|---|
| `MatchProtocolsUseCase` | medication, weight | published versions whose scope contains the weight; never chooses one (ST-03) |
| `CalculateRateUseCase` (Facade) | version_id, weight, dose, stock_label, setting? | `CalculationResult` |
| `CheckRunningPerfusorUseCase` | version_id, weight, rate, label (drug amount, final volume)?, prescribed dose? | `ReverseCheckResult` |

`CalculateRateUseCase.execute()` runs: gate → `scheme.prepare()` → `scheme.create_strategy()` → `dose_to_rate` → registry lookup and `round()` → `rate_to_dose` at the setting → deviation → `CheckChain.run()`.

`CalculationResult`: `version` reference (id, protocol name, number, scheme kind, concentration), echoed inputs, `preparation`, `exact_rate` (Derivation), `suggested_setting?`, `setting?`, `dose_at_setting?`, `deviation_pct?`, `findings`. `is_usable()` is false when any finding is BLOCK, and then the API sends no numbers at all (Section 9.3).

`ReverseCheckResult`: `delivered_dose` (Derivation) at the entered rate; comparison with the prescribed dose (deviation) if given; the concentration used and its source (label or protocol). For a standard scheme, a label concentration that differs from the protocol gives a WARN naming both values (a factor of ten shows here). For individual and two-step schemes, the result shows the **implied preparation weight** `= label drug amount / preparation factor`, so a syringe prepared for a different weight is visible (RP-02, AT-06). The same use case serves the cross-check: the second person's independently read rate is sent as another reverse check, and the screen compares the two.

### 8.4 Governance interactors

Implemented as one class `ProtocolOffice` with one method per use case, because they share all collaborators: `create_medication`, `create_protocol`, `derive_draft` (refused while the protocol has a Draft, InReview or scheduled Approved version), `edit_draft`, `evaluate` (validation plus reference cases, no state change, for the live check while typing), `submit`, `reject`, `approve` (runs activation, so a start date of today publishes at once), `withdraw`, `diff` (against `based_on`, field by field), `list_protocols` (with state, published version and overdue flag), `get_version`, `version_detail`, `list_medications`, `list_device_profiles`, `save_device_profile`, `device_profile_history`. Each resolves the actor's roles through `UserDirectory`; the domain enforces G1 a second time.

`version_detail` is the office's view of one version: content, the live evaluation, the operations the reader may perform now (`ProtocolVersion.permitted(actor)`, derived from the same state classes and role checks the operations use, minus `derive` while the protocol has an open change) and the reasons behind G1 for the approve button. The interface therefore never offers an action the domain would refuse. Overdue (`is_review_overdue`) only applies to the version in force.

Device profiles are not versioned as protocol content in v1. Every save is kept as a `DeviceProfileChange(profile, at, actor)`, so a change to pump limits can be traced.

---

## 9. Hospital app backend (`apps/doseframe-hospital`)

### 9.1 Composition root

`DoseframeContainer.build(settings) -> DoseframeContainer` creates the engine and repositories, registers `NoAutoRounding` as `"none"` and `NearestPumpStepRounding` as `"nearest_pump_step"`, assembles the `CheckChain` with no extra checks, and builds all interactors. `create_app(settings)` builds the container, hands the routers only the `ApiServices` they need (use cases, user directory, account administration, codec; no repository), and mounts them. The container is the only module that imports concrete classes from all rings.

### 9.2 Persistence

SQLite through SQLAlchemy 2.0 Core (portable to PostgreSQL). Tables: `medications`, `protocols`, `protocol_versions` (indexed columns: protocol id, state, effective_from, review_due; unique protocol id and number; `content` JSON for scheme, limits, cases and notes, including the weight scope; `revision` for optimistic locking: a version is saved only over the revision it was read at, otherwise 409 `changed_meanwhile`), `lifecycle_events`, `device_profiles`, `device_profile_changes`, `users`. Matching reads the versions of one protocol, so the scope bounds need no index. Schemes are encoded through a `SchemeRegistry` (key → class) and a generic dataclass codec; `Quantity` is stored as `{"value": "0.096", "unit": "ml/h"}`. The adapter refuses to update `content` of a version that is not a Draft. Tables hold protocol content and accounts only, never case data.

### 9.3 API

All numbers travel as decimal strings with a unit: `{"value": "2.4", "unit": "kg"}`. JSON numbers for clinical values are rejected. Case data travels only in POST bodies, never in URLs (the weight is not a query parameter).

Calculator (shared ward access; optional `WARD_ACCESS_TOKEN`, see 9.5):

| Method and path | Purpose |
|---|---|
| `GET /api/medications` | medications that have at least one published version |
| `POST /api/protocol-matches` | `{medication_id, weight}` → matching published versions with summary; `requires_label_concentration` when they differ in concentration (V3) |
| `POST /api/calculations` | flow 1 |
| `POST /api/reverse-checks` | flow 2; blocks with `label_concentration_required` when approved concentrations differ and no label is entered (V3) |
| `POST /api/counterchecks` | the cross-check of a calculation just made: same as reverse checks, the concentration comes from the calculated version, and `comparison_rate` returns `rate_difference` (V3) |
| `POST /api/label-amount-conversions` | converts a label amount to the stock unit for display; incompatible units give 422 (V3) |
| `POST /api/single-dose-calculations` | divided daily dose; with `choose_step` returns `options` and `offers_choice` (V3) |
| `GET /api/health` | liveness and storage status (`ok`, or `degraded` with `storage: unavailable`) |
| `GET /api/auth/ward`, `POST /api/auth/ward` | whether a ward code is needed and entered; enter it (kept in the session) |

Responses of calculations and reverse checks are a tagged union: `{"status": "ok", ...numbers, findings}`, `{"status": "blocked", findings}` with no numeric fields, or `{"status": "unavailable", reason, since, fallback_note}` with no numeric fields. The schema makes "numbers despite a BLOCK" unrepresentable.

Protocol office (personal login; session cookie, `HttpOnly`, `SameSite=Strict`):

| Method and path | Role |
|---|---|
| `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` | any |
| `GET /api/protocols`, `GET /api/versions/{id}`, `GET /api/versions/{id}/diff` | editor, approver |
| `GET /api/office/medications` | editor, approver |
| `POST /api/office/medications` (new medication) | editor |
| `POST /api/protocols` (new protocol with first draft) | editor |
| `POST /api/versions/{id}/derive-draft`, `PUT /api/versions/{id}`, `POST /api/versions/{id}/submit` | editor (author for edit and submit) |
| `POST /api/versions/evaluate` (content in the body, not yet saved) | editor, approver |
| `POST /api/versions/{id}/reject`, `POST /api/versions/{id}/approve` | approver, not the author |
| `POST /api/versions/{id}/withdraw` | approver (the author too, if an approver: withdrawing only stops a version) |
| `GET/POST/PATCH /api/users` | admin (accounts only; admin alone grants no approval right; an admin cannot deactivate themselves or drop their own admin role) |
| `GET/PUT /api/device-profiles`, `GET /api/device-profiles/{id}/history` | editor for changes, editor and approver for reading (v1: saved at once, each change recorded with person and time; versioning as protocol content comes later) |

A version returned by the office carries `may` (edit, submit, review, withdraw, derive) and `approval_reasons`, and shows people by display name. Errors carry a stable `code` (for example `permission_denied`, `not_allowed`, `guard_failed`, `changed_meanwhile`, `own_account`); the interface translates the code and never shows the English message.

### 9.4 Number presentation contract

The backend serialises values with up to 12 significant digits, unrounded beyond that. The frontend formats: rates and doses with up to 4 significant digits, deviations with 2 decimal places and an explicit sign, always a leading zero (0,096 and never ,096), trailing zeros removed, unit always attached (UX-01, UX-04).

### 9.5 Access and accounts

- Office: users with argon2 password hashes, roles `EDITOR`, `APPROVER`, `ADMIN` (a person may hold several). Session timeout configurable (default 30 minutes idle). `doseframe-hospital create-user --username … --display-name … --roles admin` creates the first admin (password from `DOSEFRAME_NEW_PASSWORD` or a prompt).
- Calculator: open within the deployment by default; if `WARD_ACCESS_TOKEN` is set, a shared ward password is required (OF-09 is answered with "shared access"). The bedside screens then show a ward-code card first; the code is kept in the session cookie, and a `ward_locked` answer brings the card back without losing the typed values.

### 9.6 Privacy (BE-03, AT-11)

- No request bodies in logs. uvicorn's access log is switched off; the app logs method, path, status and duration only (no query string, no client address).
- Exception handlers return generic errors and never echo inputs; no external error or analytics service.
- No caching of calculation responses (`Cache-Control: no-store`).
- Test AT-11: run every calculator endpoint with marker values (for example weight 2.4321 kg) under log capture, then assert that no marker appears in logs, in the database file, or in any URL.

---

## 10. Frontend (`apps/doseframe-hospital/web`)

Next.js (App Router, TypeScript), shadcn/ui, Tailwind CSS, react-i18next with `en` and `de` files, pnpm.

**Rules (UX-01 to UX-12):**
- The frontend never calculates. It parses input, calls the API and displays.
- Number input: the locale's decimal separator and a point are both accepted as the decimal separator; any value with a grouping separator or more than one separator is rejected with an explanation (UX-03). Values are kept as strings; no JavaScript float is ever sent.
- No case data in `localStorage`, `sessionStorage`, cookies or URLs. "New calculation" clears everything; a reload starts empty (UX-06). `localStorage` holds only the interface language and, if the person opts in, their username.
- Changing medication, version, weight, stock, dose or setting clears the result immediately (UX-05).
- A banner on every screen: "Demo – nicht für die klinische Anwendung" / "Demo – not for clinical use".
- Colour never carries meaning alone; findings show cause and what to check (UX-08); no green "safe" message (UX-09); keyboard operable with visible focus (UX-10).
- Unit symbols are never translated; protocol content is shown as approved, untranslated.

**Screens:**
1. Calculate (flow 1): medication and weight → matching versions, user confirms one → context bar (medication, version, weight, concentration, stock) → dose entry with the protocol's unit fixed → the dose shown large for read-back → preparation, exact rate, calculation path, findings → optional setting with dose at setting and deviation → button to the cross-check.
2. Blocked and unavailable states: no numbers, the reason, what to check, and the fallback.
3. Check a running perfusor (flow 2): version, weight, rate, label values, optional prescribed dose → delivered dose, comparison, label check, implied preparation weight.
4. Cross-check view: all values in checking order; the second person types the rate read from the pump; the tool compares.
5. Protocol office (flow 3): protocol list with states and overdue marks; version view; derive draft; edit with highlighted changes and live reference cases; submit; review with diff, reference cases and "why you may approve"; approve with start date; reject; withdraw with reason and fallback.
6. Login on its own page (`/login`, based on the shadcn login-03 block): show/hide password, an optional "remember my username on this device" (the username only, never the password), and a return to the page that asked for it. The idle-timeout message replaces a silent bounce. User administration for admins.

**Interface conventions (interview of 5 October 2026):**
- Explanations sit behind a (?) next to the term and open as a popover on click, tap or keyboard, never on hover only, so they work on ward tablets. Topics: clinical terms, safety rules, and office/governance terms (`src/lib/hints.ts`; a test checks that every topic has text in both languages).
- The signed-in person appears as an avatar with initials in the header; its menu holds name, roles, the office links and sign-out. Authentication stays in the backend (argon2, signed session cookie); no third-party auth service is introduced, because roles and the four-eyes rule are enforced there.
- Confirmations ("saved", "approved", account changes) appear as toasts; errors and findings stay inline, because they must remain readable.
- The office overview is split into tabs: to review, drafts, in use, all, with counts; the default tab follows the person's role.
- Bedside flows: Enter moves to the next step, Esc steps back without losing the input. The result can be copied as plain text in checking order, or printed without navigation and details.
- Dialogs are responsive: a centred dialog on wider screens, a bottom sheet (shadcn Drawer) on phones. Withdrawing a version asks for confirmation (AlertDialog). Loading states use skeletons.
- The version page has a breadcrumb, the people involved, the lifecycle, and tabs for content, changes and history. Content is shown in sections (scope, preparation, limits, reference cases with their live result, pump and rounding, notes and source); a published version reads as values, a draft shows typed controls (selects for direction, severity, pump profile and rounding rule; a date field; a switch). While editing, save and submit stay in a bar at the bottom with the submit status.
- A new protocol is created in the office as a draft copied from an existing protocol (optionally with a new medication); it then follows the normal review. History and versions show people by name.

---

## 11. Seed data (all fictitious, D-12)

Loaded by `make seed`. Every version has `fictitious = true`, a source text "Fictitious example for development – not a clinical protocol", and the UI shows a "fictitious" badge.

| Protocol (generated name, V3-12) | Scheme | Content | Reference cases |
|---|---|---|---|
| Adrenalin 30 µg/ml · G 5 % · < 10 kg | standard | 1.5 mg ad 50 ml G 5 % → 30 µg/ml; stock "1 mg/ml"; dose unit µg/kg/min; scope [0.3, 10) kg | example A |
| Adrenalin 30 µg/ml · NaCl 0,9 % · < 10 kg | standard | carrier variant of the line above (V3-04) | example A |
| Adrenalin 300 µg/ml · G 5 % · ≥ 10 kg | standard | 15 mg ad 50 ml → 300 µg/ml; scope [10, 150) kg | 20 kg, 0.05 µg/kg/min → 0.2 ml/h; 10.0 kg falls into this scope |
| Example drug B 6 µg/kg/ml · NaCl 0,9 % · alle Gewichte | individual | 0.3 mg/kg ad 50 ml, reference rate 1 ml/h, dose unit µg/kg/min | example B |
| Insulin 0,1 IU/kg/ml · NaCl 0,9 % · alle Gewichte | two-step | 100 IU/ml, 1 ml + 9 ml → 10 IU/ml; 5 IU/kg ad 50 ml; dose unit IU/kg/h | example E |
| Midazolam 1 mg/ml and 2 mg/ml · NaCl 0,9 % · < 10 kg | standard | concentration variants (V3-04) | one each |
| Ampicillin 100 mg/ml · 2-ml-Spritze · < 10 kg, · 1-ml-Spritze · < 1 kg; Coffeincitrat 20 mg/ml · 1-ml-Spritze · < 10 kg | divided daily dose | `choose_step` rounding (V3-06) | expected amount and volume |
| Noradrenalin, Morphin, Sufentanil, Furosemid (< 10 kg / ≥ 10 kg pairs); Dobutamin, Dopamin, Clonidin, Esketamin, Vecuronium, Theophyllin (all weights); Prostaglandin E1 (< 10 kg) | standard | fictitious demo infusions after the hospital's "Perfusoren bis 10 kg / ab 10 kg" tables (V3-12), no trade names | one each |

Names are generated from the content (`doseframe.protocols.naming`): drug, final strength, carrier or syringe, weight range. A bound equal to the hospital's plausible weight range (0.3–150 kg) is shown open.

Plus one device profile "Demo syringe pump 50 ml" (step 0.01 ml/h, settable 0.01–999.99 ml/h, low-rate warning below 0.1 ml/h), fictitious limits with the justification "fictitious", users `editor`, `editor2`, `approver` and `admin` with development passwords (`editor2` lets the four-eyes cycle run with two authors), and adrenaline with a published v1 and a draft v2 to show the office flows.

---

## 12. Tooling, quality gates and CI

- `make install` (`uv sync` and `pnpm install`), `make lint` (Ruff check and format check, ESLint), `make typecheck` (ty, `tsc --noEmit`), `make test` (pytest with coverage, Vitest), `make format` (Ruff fixes), `make arch` (import-linter and the dispatch rule), `make check` (lint, typecheck, arch, test), `make run` (API on :8000), `make run-web` (web on :3000), `make seed`, `make e2e` (Playwright).
- Ruff and ty with zero findings. ty is pinned in `uv.lock`.
- Library line coverage at least 95 %; every strategy, rounding rule and check has a known-result test.
- import-linter contracts: (1) the library layers, from top to bottom: `use_cases` → `checks` | `rounding` → `protocols` → `calculation` → `findings` → `units`; (2) the library never imports `doseframe_hospital`, `fastapi`, `sqlalchemy` or `sqlite3`; (3) the app imports only the public `doseframe` API; (4) the app's rings: `infrastructure` → `seed` → `adapters`, never the reverse.
- Dispatch rule: a test walks the AST of both packages and fails on `isinstance` checks against scheme, strategy or policy classes, and on comparisons with scheme or policy keys, outside the registry modules.
- CI on every push and pull request: Python job, web job, and the e2e smoke test in English and German (the same case shows 0.096 and 0,096).

---

## 13. Milestones

Each milestone ends with all quality gates green and one commit series; protocol data and engine code are committed separately (development rule).

| # | Milestone | Content | Acceptance |
|---|---|---|---|
| M0 | Scaffolding | workspace, Makefile, tool configuration, import-linter, CI, empty packages | `make lint typecheck test arch` green locally and in CI |
| M1 | Units | `Unit`, `Quantity`, catalog, parser, errors | AT-02, AT-03, property tests |
| M2 | Calculation | three schemes, stock solutions, `Preparation`, strategies, `Derivation`, structural rules | examples A–E, inverse property tests, IN-02, AT-07 (structural part), AT-09 |
| M3 | Rounding and checks | `RoundingPolicy`, registry, two default policies, `Finding`, `CheckChain`, `UnitCheck`, `LimitCheck` | deviation for A, dose-unit mismatch blocked, low-rate WARN, hot-spot 2 and 4 tests with a second implementation |
| M4 | Governance | protocol model, `WeightScope`, lifecycle states, events, G1, G2, activation, diff, review flag | AT-04 (below, on and above 10 kg), AT-12 (domain level), illegal transitions, self-approval refused |
| M5 | Use cases | ports, in-memory repository, gate, clinical and governance interactors | AT-05, AT-06, AT-08, DA-06 (no silent switch) |
| M6 | Backend | SQLite repository, codecs, FastAPI routers, auth, container, seed, privacy | contract tests, AT-11, AT-12 over HTTP, library tagged 0.1.0 |
| M7 | Frontend: bedside | flows 1 and 2, cross-check, blocked and unavailable states, i18n, number parsing | AT-10, UX rules, Vitest for parsing and formatting |
| M8 | Frontend: protocol office | flow 3, login, user admin | every lifecycle transition through the UI |
| M9 | End-to-end and demo | Playwright smoke in EN and DE, demo deployment, documentation update (Section 15) | AT-01 through the UI; the demo reachable by link |

---

## 14. Traceability of the acceptance tests (spec Section 16)

| AT | Where tested |
|---|---|
| AT-01 examples A–D | M2 (library), M6 (API), M9 (UI) |
| AT-02 equivalent units | M1 |
| AT-03 IU never mg | M1, M2 (example E) |
| AT-04 weight boundaries | M4, M5 |
| AT-05 change invalidates result | M7 (UI); backend is stateless |
| AT-06 individual syringe, other weight | M5 (implied preparation weight) |
| AT-07 small volume, overdraw, rate limits | M2, M3 |
| AT-08 withdrawn, storage down | M5, M6 |
| AT-09 different stock strengths | M2 |
| AT-10 new calculation, reload, interruption | M7 |
| AT-11 no transfer or storage of case values | M6 |
| AT-12 restricted role cannot publish | M4, M6 |

---

## 15. Changes to the design documents

To be carried into the LaTeX sources (team documentation first, then assignment and clinic document) once implemented:

1. `WeightScope` moves from `Protocol` to `ProtocolVersion` (class-governance diagram, D-04).
2. New value objects `StockSolution` and `Preparation`; `PreparationScheme` gains `stock_solutions`, `diluent` and `validate()` (D-05).
3. `CalculationStrategy` gains `concentration_for(weight)` and an optional `concentration` parameter; methods return a `Derivation` with the calculation steps.
4. `Unit` becomes a dimension vector with five base dimensions instead of the boolean fields `per_weight` and `per_volume`.
5. Further use cases besides `CalculateRateUseCase`: `MatchProtocolsUseCase`, `CheckRunningPerfusorUseCase`, and the governance interactors.
6. Lifecycle: `approve(reviewer, effective_from)`; `publish(today)` and `supersede()` run automatically through activation (D-07).
7. `DeviceProfile` gains `low_rate_warning_below` (D-09); `LimitCheck` also checks the review date (D-10) and the device profile.
8. `UnitCheck` blocks a dose unit that differs from the protocol's dose unit, instead of converting it.
9. The reverse check reports dose limit violations as WARN and keeps the numbers visible (S-1, to be confirmed by clinicians).
10. Protocol matching is a POST request so that the weight never appears in a URL.
11. The glossary entry "Hot-spot" says three hot-spots; it should say four.
12. `Finding` and `Severity` live in a small `findings` package below `protocols`, so schemes can report findings about their own data.
13. A `SchemeRegistry` maps a stored scheme kind to its class; the governance interactors are one class, `ProtocolOffice`.
14. The schema of the database belongs to the gateway (`adapters/persistence/tables.py`); routers depend on an `ApiServices` object, not on the container, so no adapter imports the infrastructure.

---

## 16. Still open (not blocking the implementation)

| Question | Who | Effect until answered |
|---|---|---|
| Insulin: does 0.01 IU/kg refer to an hour, and what is the current scheme? | diabetes team | insulin stays fictitious seed data only |
| Smallest reliable rate: 0.01 or 0.1 ml/h; which pumps and syringes? | head of neonatology, pharmacy | 0.1 ml/h as WARN threshold in the demo profile |
| Warning and hard limits | MetaVision physician, pharmacy | fictitious limits only |
| S-1: limit severity in the reverse check | senior physicians | as in Section 6.5 |
| Where the backend demo is hosted (Vercel hosts only the frontend) | Simon | decided in M9 |
| Is the PyPI name `doseframe` free; is publishing needed? | Simon | the library is used from the workspace; no publication in v1 |
| Portuguese interface and reviewers of the interface texts | Simon, course | EN and DE only |

Version 2 open questions and decisions: see `docs/spec/version-2-design.md` (design, section 9 for what is deferred), `docs/spec/version-2-design-review.md` and `docs/spec/version-2-plan-review.md` (the two reviews) and `docs/spec/version-2-plan.md` (the implementation plan).

---

## 17. Implementation status (5 October 2026)

All milestones M0 to M9 are implemented on the branch `claude/hopeful-faraday-8djx8s`, except the hosted demo deployment, which waits for the hosting decision in Section 16.

| Milestone | State | Evidence |
|---|---|---|
| M0 Scaffolding | done | `make check` runs Ruff, ty, ESLint, tsc, four import contracts, pytest, Vitest; GitHub Actions has Python, web and e2e jobs |
| M1 Units | done | `packages/doseframe/tests/units` (AT-02, AT-03, round-trip property) |
| M2 Calculation | done | worked examples A to E, inverse properties, structural rules, AT-09 |
| M3 Rounding and checks | done | hot-spot 2 and 4 tests with second implementations; dose unit mismatch blocked |
| M4 Governance | done | lifecycle, G1, G2, activation, diff, AT-04, AT-12 (domain) |
| M5 Use cases | done | gate, calculation, reverse check, office; AT-05 (backend), AT-06, AT-08, DA-06 |
| M6 Backend | done | SQLite repository, codec, API, accounts, seed; AT-11 privacy test, AT-12 over HTTP; the `0.1.0` tag is set when this branch is merged (until then `0.1.0.dev0`) |
| M7 Bedside interface | done | flows 1 and 2, cross-check, blocked and unavailable states, EN and DE |
| M8 Protocol office | done | list, editor with live reference cases, diff, review, approval, withdrawal, accounts |
| M9 End to end | done except hosting | Playwright: example A in DE (0,096 ml/h, +4,17 %) and EN, blocked dose, ambiguous input, AT-05, AT-10, the four-eyes cycle, hints, the Enter/Esc keyboard flow, the remembered username, a new protocol from a template |

Found during implementation and handled:
- Units are scaled by exact fractions, because 1/1440 (per day in minutes) has no finite decimal; conversions divide once, at the end.
- An undiluted ("pur") syringe draws exactly the final volume and is allowed; only more than the final volume blocks.
- FastAPI's default validation error echoes the submitted input; Doseframe's handler names fields only, and unexpected errors are logged by type only.
- SQLite drops time zones from timestamps; a UTC column type restores them.
- Numbers inside warning texts are localized in the interface, so a German screen never shows 0.096 next to 0,096.
- The shadcn/ui website was not reachable from the build environment; the official component sources were taken from the shadcn/ui repository instead.
- A review before merging moved rules that had crept into the API routers back where they belong: what a person may do with a version (`ProtocolVersion.permitted`, `ProtocolOffice.version_detail`), account rules (`AccountAdministration`, which also stops an admin from locking themselves out), and name resolution (one query per response instead of one per person). It also added optimistic locking, the device-profile change history, the ward-code screen, and an access log without addresses.

Not built in v1, by decision: `VialSizeRounding`, the Portuguese interface, email reminders, and offline operation.

Version 2 (October 2026) is specified in `docs/spec/version-2-design.md`, reviewed in `docs/spec/version-2-design-review.md` and `docs/spec/version-2-plan-review.md`, and built following `docs/spec/version-2-plan.md`. It refines the existing prepare and check perfusor flows and adds unit conversion, the infused estimate, the usual range, divided daily doses, office fields, hints, the English interface and the hosted deployment configuration. Deferred: age-dependent limits, doses per administration, one-off and loading doses, storing a running perfusor per bed, database migrations, and automated deployments.

