class WardCheck:
    """A hospital's own check, appended in its container."""

    def __init__(self) -> None:
        self.calls = 0

    def check(self, ctx: CheckContext) -> list[Finding]:
        self.calls += 1
        if ctx.weight > q("5", "kg"):
            return [Finding("ward_weight", Severity.WARN, "ward rule")]
        return []



class TestHotSpot:
    def test_appended_check_runs_after_the_mandatory_ones(self, ctx: CheckContext) -> None:
        ward = WardCheck()
        chain = CheckChain()
        chain.append(ward)
        assert isinstance(ward, Check)
        assert [type(c).__name__ for c in chain.checks] == ["UnitCheck", "LimitCheck", "WardCheck"]
