"""Hand-set positions (cm, class centres) of the class-diagram views."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Point = tuple[float, float]


@dataclass(frozen=True)
class View:
    key: str
    title: str
    members: dict[str, Point]
    ghosts: dict[str, Point] = field(default_factory=dict)
    routes: dict[str, tuple[Point, ...]] = field(default_factory=dict)
    patterns: dict[str, Point] = field(default_factory=dict)
    detail: Literal["full", "names"] = "full"
    notes: dict[str, tuple[float, float, float, str, str]] = field(default_factory=dict)
    """UML notes: key -> (x, y, text width in cm, LaTeX text, attached class)."""
    omit: frozenset[str] = frozenset()
    lanes: tuple[tuple[float, ...], tuple[float, ...]] | None = None
    """Vertical and horizontal gap lines that long routes may follow (full view only)."""
    """Relations shown in another view, left out here although both ends are visible."""


VIEWS: tuple[View, ...] = ()


GOVERNANCE = View(
    "governance", "Governance: protocols, versions and their lifecycle",
    members={
        "Medication": (-4.0, 0.0), "Protocol": (1.0, 0.0),
        "ProtocolVersion": (1.0, -5.4), "LifecycleState": (1.0, -12.0),
        "Draft": (-5.0, -16.8), "InReview": (-2.8, -16.8), "Approved": (-0.6, -16.8),
        "Published": (1.6, -16.8), "Superseded": (3.9, -16.8), "Withdrawn": (6.2, -16.8),
    },
    ghosts={"VersionContent": (8.0, -5.4)},
    notes={"guard": (7.6, -12.0, 3.4, r"Approve only if the reviewer is not the author and every reference case passes; "
                     r"publish on the start date; withdraw from any state after approval.", "LifecycleState")},
)

VERSION_CONTENT = View(
    "version-content", "Governance: what one protocol version holds",
    members={
        "VersionContent": (0.0, -5.0), "WeightScope": (-5.6, -1.6), "ProtocolTitle": (-5.6, -7.6),
        "DeviceProfile": (5.6, -1.6), "Limit": (-1.2, -12.0), "ReferenceCase": (5.0, -12.0),
    },
    ghosts={"ProtocolVersion": (0.0, 0.0), "PreparationScheme": (-6.4, -16.5)},
)

INFUSION = View(
    "infusion-calculation", "Calculation: preparation schemes create their infusion strategy",
    members={
        "PreparationScheme": (-1.5, 0.0), "InfusionScheme": (-1.5, -4.6),
        "StandardConcentrationScheme": (-5.6, -9.4), "IndividualPreparationScheme": (0.0, -9.4),
        "TwoStepPreparationScheme": (5.6, -9.4),
        "StandardConcentrationStrategy": (-5.6, -14.0), "IndividualPreparationStrategy": (0.0, -14.0),
        "TwoStepPreparationStrategy": (5.6, -14.0), "CalculationStrategy": (0.0, -18.8),
    },
    ghosts={"SingleDoseScheme": (5.6, -4.6)},
    notes={
        "fm": (-6.6, -2.2, 3.2, r"\textbf{Factory Method} decides \emph{which} object: each scheme overrides "
               r"create\_calculation(). \textbf{Strategy} decides \emph{how} it calculates: the use case only calls "
               r"CalculationStrategy. One to one today; dosing basis (body surface, age) is the second axis.",
               "InfusionScheme"),
        "formula": (6.2, -18.8, 3.6, r"Standard concentration: rate [ml/h] = dose [\textmu g/kg/min] $\times$ "
                    r"weight [kg] $\times$ 60 / concentration [\textmu g/ml]; 0.02 $\times$ 2.4 $\times$ 60 / 30 = "
                    r"0.096\,ml/h.", "CalculationStrategy"),
    },
)

SINGLE_DOSE = View(
    "single-dose-calculation", "Calculation: the divided daily dose and the exact values",
    members={
        "SingleDoseScheme": (-3.5, -4.0), "DividedDailyDoseStrategy": (-3.5, -8.5),
        "SingleDoseStrategy": (-3.5, -13.0), "Derivation": (4.5, -8.5), "Quantity": (4.5, -13.0),
        "Unit": (4.5, -17.5),
    },
    ghosts={"PreparationScheme": (-3.5, 0.0), "CalculationStrategy": (4.5, -4.0)},
)

ROUNDING_CHECKS = View(
    "rounding-checks", "Rounding policies and the check chain",
    members={
        "RoundingPolicyRegistry": (-4.5, 0.0), "RoundingPolicy": (-4.5, -4.2),
        "NoAutoRounding": (-6.4, -8.4), "NearestStepRounding": (-1.4, -8.4), "ChooseStep": (-6.4, -12.2),
        "CheckChain": (-4.5, -14.4), "Check": (-4.5, -17.8), "UnitCheck": (-7.0, -21.2),
        "LimitCheck": (-1.6, -21.2), "Finding": (3.5, -17.8),
    },
    ghosts={"DeviceProfile": (3.5, -4.2), "CalculateRateUseCase": (4.2, 0.0)},
    notes={
        "null": (3.4, -10.0, 3.4, r"Perfusor protocols never round: NoAutoRounding is the default and does nothing "
                 r"on purpose.", "NoAutoRounding"),
        "chain": (3.4, -14.2, 3.6, r"UnitCheck, then LimitCheck, always first; a hospital only appends. run() stops "
                  r"at the first blocking finding.", "CheckChain"),
    },
)

USE_CASES = View(
    "use-cases-ports", "Use cases and the ports they depend on",
    members={
        "MatchProtocolsUseCase": (-4.4, 0.0), "CalculateRateUseCase": (3.4, 0.0),
        "CheckRunningPerfusorUseCase": (-4.4, -3.2), "CalculateSingleDoseUseCase": (3.4, -3.2),
        "AvailabilityGate": (-3.0, -7.6), "ProtocolOffice": (4.4, -7.6),
        "ProtocolRepository": (-4.4, -12.4), "Clock": (1.4, -12.4), "UserDirectory": (5.8, -12.4),
    },
    ghosts={"InfusionScheme": (1.4, 3.4), "SingleDoseScheme": (6.6, 3.4), "ProtocolVersion": (-4.4, -16.4)},
)

RESULTS = View(
    "results", "Results the use cases return",
    members={
        "CalculationResult": (-5.0, -4.4), "SingleDoseResult": (0.0, -4.4), "ReverseCheckResult": (5.0, -4.4),
        "SettingStep": (-5.0, -10.0), "DoseOption": (0.0, -10.0), "VersionRef": (5.0, -10.0),
    },
    ghosts={"CalculateRateUseCase": (-5.0, 0.0), "CalculateSingleDoseUseCase": (0.0, 0.0),
            "CheckRunningPerfusorUseCase": (5.0, 0.0), "Finding": (-5.0, -14.4), "ProtocolTitle": (5.0, -14.4)},
)

HOSPITAL_PYTHON = View(
    "hospital-python", "Hospital instance: Python adapters and composition root",
    members={
        "SqlProtocolRepository": (-4.6, -4.0), "SqlUserDirectory": (2.0, -4.0),
        "ContentCodec": (-4.6, -8.0), "AccountAdministration": (2.0, -8.0),
        "SystemClock": (6.6, -12.6), "DoseframeContainer": (-4.0, -12.6), "Settings": (2.2, -12.6),
        "ApiServices": (-1.0, -17.4), "SessionRegistry": (5.2, -16.4), "AttemptLimiter": (5.2, -21.4),
    },
    ghosts={"ProtocolRepository": (-4.6, 0.0), "UserDirectory": (2.0, 0.0), "Clock": (6.6, -8.0),
            "CalculateRateUseCase": (-5.2, -21.6), "ProtocolOffice": (-0.2, -21.6)},
    omit=frozenset({"ProtocolOffice-dependency-ProtocolRepository", "ProtocolOffice-dependency-UserDirectory",
                  "ProtocolOffice-dependency-Clock"}),
)

HOSPITAL_WEB = View(
    "hospital-web", "Hospital instance: web pages, components and hooks (Next.js)",
    members={
        "WardGate": (-6.6, 0.0), "UsersPage": (-3.9, 0.0), "CalculatePage": (-0.6, 0.0),
        "CrossCheckPage": (4.2, 0.0), "LanguageMenu": (6.9, 0.0),
        "FlowHeader": (-6.6, -4.0), "PatientStep": (-4.0, -4.0), "ProtocolStep": (-1.4, -4.0),
        "SingleDosePanel": (1.2, -4.0), "PrintSyringeLabel": (6.6, -4.0),
        "Stepper": (-6.6, -8.0), "useStepFlow": (-4.0, -8.0), "ProtocolName": (-1.4, -8.0),
        "CalculationPath": (1.2, -8.0), "useLiveResult": (4.0, -8.0), "ApiError": (6.8, -8.0),
        "VersionBadge": (-1.4, -11.4), "OfficePage": (4.0, -11.4),
        "VersionPage": (0.0, -13.4), "ProtocolForm": (-3.0, -16.6), "ChangesView": (0.0, -16.6),
        "ReviewPanel": (3.0, -16.6),
    },
)

VIEWS = (GOVERNANCE, VERSION_CONTENT, INFUSION, SINGLE_DOSE, ROUNDING_CHECKS, USE_CASES, RESULTS,
         HOSPITAL_PYTHON, HOSPITAL_WEB)


# The fully interconnected diagram: every package view placed on one sheet, every relation drawn.
FULL_LAYOUT = (
    (GOVERNANCE, 0, 0), (VERSION_CONTENT, 1, 0), (ROUNDING_CHECKS, 2, 0),
    (SINGLE_DOSE, 0, 1), (INFUSION, 1, 1), (USE_CASES, 2, 1),
    (HOSPITAL_WEB, 0, 2), (RESULTS, 1, 2), (HOSPITAL_PYTHON, 2, 2),
)
COL, ROW = 21.0, -30.0


def _full() -> View:
    members: dict[str, Point] = {}
    notes: dict[str, tuple[float, float, float, str, str]] = {}
    for view, col, row in FULL_LAYOUT:
        dx, dy = col * COL, row * ROW
        members.update({n: (x + dx, y + dy) for n, (x, y) in view.members.items()})
        notes.update({f"{view.key}{k}": (x + dx, y + dy, w, t, c) for k, (x, y, w, t, c) in view.notes.items()})
    xs = (-10.5, 10.5, 31.5, 52.5)
    ys = (4.0, -26.0, -56.0, -86.0)
    routes = {"CalculateSingleDoseUseCase-dependency-SingleDoseResult":
              ((43.0, -40.0), (31.2, -40.0), (31.2, -56.3), (21.0, -56.3))}
    return View("full", "The complete class diagram", members, notes=notes, routes=routes, lanes=(xs, ys))


FULL = _full()
ALL_VIEWS = (*VIEWS, FULL)
