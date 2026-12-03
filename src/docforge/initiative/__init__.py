"""Initiative packages: one version for a set of documents that travel together."""

from __future__ import annotations

from docforge.initiative.manifest import (
    DEFAULT_ASSUMPTIONS,
    DEFAULT_CHANGELOG,
    load_initiative,
    load_manifest,
)
from docforge.initiative.models import (
    Assumption,
    Initiative,
    InitiativeError,
    Issue,
    Member,
    MemberStatus,
    RunReport,
    StatusReport,
)
from docforge.initiative.publish import PublishReport, publish_initiative
from docforge.initiative.workflow import (
    build_initiative,
    bump_initiative,
    create_initiative,
    status_initiative,
    validate_initiative,
)

__all__ = [
    "ASSUMPTION_STATUSES",
    "Assumption",
    "DEFAULT_ASSUMPTIONS",
    "DEFAULT_CHANGELOG",
    "Initiative",
    "InitiativeError",
    "Issue",
    "Member",
    "MemberStatus",
    "PublishReport",
    "RunReport",
    "StatusReport",
    "build_initiative",
    "bump_initiative",
    "create_initiative",
    "load_initiative",
    "load_manifest",
    "publish_initiative",
    "status_initiative",
    "validate_initiative",
]

ASSUMPTION_STATUSES = ("assumed", "confirmed", "corrected", "retired")
