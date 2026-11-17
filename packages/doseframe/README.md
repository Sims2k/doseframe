# doseframe

A transparent, unit-safe framework for medication calculation and preparation across clinics,
including perfusors (syringe pumps) and divided daily doses.

The invariant kernel includes explicit units, governed protocol versions, approval and a mandatory
check prefix. Shipped preparation schemes, calculation strategies and rounding policies can be
selected or extended through their contracts. Every `CheckChain()` begins with `UnitCheck` then
`LimitCheck`; a clinic can append checks but cannot replace that prefix through the constructor.
A hospital supplies protocol data, storage and interface wiring.

See `examples/second_clinic.py` in the repository for a fictitious extension example.

> **Not a medical device.** This library is a study project. It has no clinical validation
> or conformity assessment and must not be used to guide the treatment of a patient.

See `docs/spec/implementation-spec.md` in the repository for the design.
