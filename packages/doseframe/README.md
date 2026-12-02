# doseframe

A transparent, unit-safe framework for medication calculation and preparation across clinics,
including perfusors (syringe pumps) and divided daily doses.

The invariant kernel includes explicit units, governed protocol versions, approval and a mandatory
check prefix. Shipped preparation schemes, calculation strategies and rounding policies can be
selected or extended through their contracts. Every `CheckChain()` begins with `UnitCheck` then
`LimitCheck`; a clinic can append checks but cannot replace that prefix through the constructor.
A hospital supplies protocol data, storage and interface wiring.

What it ships:

- **Infusion schemes:** standard concentration, individual preparation and two-step preparation,
  plus a reverse check of a running pump that changes one unit per step.
- **Single doses:** a divided daily dose, split into a fixed number of administrations.
- **Rounding policies:** `NoAutoRounding` (the default), `NearestStepRounding`, and `ChooseStep`,
  which offers the neighbouring device or syringe steps and leaves the choice to a person.
- **Governance:** draft, review, approval and withdrawal, with four-eyes approval, reference
  cases that must pass before approval, and versions that are never overwritten.
- **Standard protocol names:** `ProtocolTitle` builds a name from the content, in the order drug
  and strength, carrier or syringe, weight range.

Extend the abstract `RoundingPolicy` to add a rounding plug-in. Implement `round()`; the base
policy gives you `offers_choice = False` and a `candidates()` method that returns zero or one
suggestions. Override the latter only if your policy offers explicit choices. Existing plug-ins
that supply only `round()` can still be registered.

## Installation

Doseframe requires Python 3.13 or newer and has no runtime dependencies.

```sh
python -m pip install doseframe
```

## Quickstart

This fictitious example converts a weight-based rate to a volume per hour.

```pycon
>>> from doseframe import Quantity, __version__
>>> __version__
'0.2.0'
>>> rate = (Quantity.of("0.02", "µg/kg/min") * Quantity.of("2.4", "kg")).to("µg/h")
>>> str(rate / Quantity.of("30", "µg/ml"))
'0.096 ml/h'

```

A pump can only be set in steps. `ChooseStep` offers the two settable values next to the exact
rate and does not pick one:

```pycon
>>> from doseframe import ChooseStep, DeviceProfile
>>> pump = DeviceProfile(id="demo", name="Demo pump", step_size=Quantity.of("0.01", "ml/h"))
>>> [str(q) for q in ChooseStep().candidates(Quantity.of("0.096", "ml/h"), pump)]
['0.09 ml/h', '0.1 ml/h']

```

## Changes

- **0.2.0:** `ChooseStep` rounding with per-option findings for single doses; settable pump steps
  next to the exact rate; one unit per step in the reverse calculation; a syringe label of any
  compatible unit; `MatchProtocolsUseCase.label_required()`; generated protocol names
  (`ProtocolTitle`); fields in the name fixed after approval.
- **0.1.x:** first package build (staged on TestPyPI only).

> **Not a medical device.** This library is a study project. It has no clinical validation
> or conformity assessment and must not be used to guide the treatment of a patient.
