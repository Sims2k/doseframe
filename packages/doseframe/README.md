# doseframe

A transparent, unit-safe dose calculation framework for perfusors (syringe pumps).

The framework holds what is the same in every hospital: values with explicit units, the
preparation schemes and their formulas, rounding rules, a mandatory check chain, and a governed
protocol lifecycle with four-eyes approval. A hospital supplies its own protocol data,
storage, and interface.

> **Not a medical device.** This library is a study project. It has no clinical validation
> or conformity assessment and must not be used to guide the treatment of a patient.

See `docs/spec/implementation-spec.md` in the repository for the design.
