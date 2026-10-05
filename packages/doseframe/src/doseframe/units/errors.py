"""Errors raised by the framework.

`DoseframeError` is the base of every error the library raises on purpose. Code that calls the
library can rely on it: a calculation either returns a value with a unit or raises one of these.
"""

from __future__ import annotations


class DoseframeError(Exception):
    """Base class for every error the framework raises on purpose."""


class UnitError(DoseframeError):
    """A unit is unknown, used in the wrong place, or cannot be converted."""


class UnknownUnitError(UnitError):
    """A unit symbol is not in the catalog."""


class IncompatibleUnitError(UnitError):
    """Two quantities of different dimensions were combined or converted."""


class UnitRoleError(UnitError):
    """A unit is valid but not allowed for the role a value plays, such as mg/kg as a dose."""
