"""The one decimal context used for all arithmetic.

34 significant digits (decimal128). Invalid operations, division by zero and overflow raise
instead of producing NaN or infinity, so no calculation can quietly return a non-number. The
context is used explicitly, never installed globally, so code that imports the library keeps its
own decimal settings.
"""

from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Context, DivisionByZero, InvalidOperation, Overflow

CONTEXT = Context(
    prec=34,
    rounding=ROUND_HALF_EVEN,
    traps=[InvalidOperation, DivisionByZero, Overflow],
)
