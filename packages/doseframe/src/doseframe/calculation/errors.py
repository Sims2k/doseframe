"""Errors for inputs that cannot describe a real preparation or pump setting."""

from __future__ import annotations

from doseframe.units import DoseframeError


class StructuralError(DoseframeError):
    """A rule that follows from arithmetic was broken. Always blocks, never configurable.

    `code` is stable and becomes the code of the BLOCK finding shown to the user.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
