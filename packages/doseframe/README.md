# doseframe

A transparent, unit-safe framework for medication calculation and preparation across clinics,
including perfusors (syringe pumps) and divided daily doses.

The invariant kernel includes explicit units, governed protocol versions, approval and a mandatory
check prefix. Shipped preparation schemes, calculation strategies and rounding policies can be
selected or extended through their contracts. Every `CheckChain()` begins with `UnitCheck` then
`LimitCheck`; a clinic can append checks but cannot replace that prefix through the constructor.
A hospital supplies protocol data, storage and interface wiring.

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
'0.1.1'
>>> rate = (Quantity.of("0.02", "µg/kg/min") * Quantity.of("2.4", "kg")).to("µg/h")
>>> str(rate / Quantity.of("30", "µg/ml"))
'0.096 ml/h'

```

> **Not a medical device.** This library is a study project. It has no clinical validation
> or conformity assessment and must not be used to guide the treatment of a patient.
