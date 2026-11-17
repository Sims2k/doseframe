# Second-clinic framework example

This is an executable **engineering example**, not another web deployment or evidence that a second hospital uses Doseframe. All values, names and rules are fictitious.

From the repository root, with Python 3.13 or the project's environment:

```sh
PYTHONPATH=packages/doseframe/src python3 examples/second_clinic.py
```

Clinic A selects the existing `none` policy. Clinic B registers an alternative policy through `RoundingPolicy`, then selects it without changing the framework calculation code. For the fictitious 0.096 ml/h value and a 0.01 ml/h step, it produces 0.10 ml/h. This shows the policy's effect, not clinical acceptance of rounding upward.

Clinic B also appends a `Check` that reports that this is a training configuration. `UnitCheck` and `LimitCheck` remain first and cannot be replaced through the constructor. An invalid weight still blocks before the additional checks run, covered by `packages/doseframe/tests/test_second_clinic.py`.

The example intentionally stops at plug-in selection and check execution. It does not approve a protocol, create a usable medication recommendation, or alter the hosted clinical test instance.
