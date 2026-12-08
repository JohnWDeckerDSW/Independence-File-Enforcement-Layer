"""Permission system: gates, not prose (spec section 3).

Default-deny. Scoped. Time-boxed. Revocation is one action by the person,
immediate, no questions. Every supporter query and refusal is logged and
visible to the person in plain words.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4

from .core import IdentityLevel


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Grant:
    id: str
    supporter_id: str
    scopes: frozenset  # data categories / actions, e.g. {"calendar.read", "money.read"}
    purpose: str
    granted_at: datetime
    expires_at: datetime
    status: str = "active"  # active | revoked | expired

    def is_live(self, now: Optional[datetime] = None) -> bool:
        now = now or _utcnow()
        return self.status == "active" and now < self.expires_at


@dataclass
class GrantResult:
    ok: bool
    grant: Optional[Grant]
    plain_words: str


class PermissionStore:
    """Owns supporter grants. The person grants; the person revokes; the
    supporter never grants to themselves."""

    # Spec section 3 [PROPOSED] defaults.
    DEFAULT_MONTHS = {
        "family": 6,
        "financial_helper": 3,
    }

    def __init__(self, audit, config):
        self.audit = audit
        self.config = config
        self._grants: dict[str, Grant] = {}

    # ------------------------------------------------------------------ grant
    def grant(
        self,
        supporter_id: str,
        scopes: set[str],
        purpose: str,
        kind: str = "family",
        months: Optional[int] = None,
        actor: str = "person",
        identity_level: Optional[IdentityLevel] = None,
        setup_run_by: Optional[str] = None,
    ) -> GrantResult:
        # Only the person grants, at L3 (in-person or live video with staff).
        if actor != "person":
            return GrantResult(False, None,
                "Only the person can grant access — a supporter can't set up "
                "their own permissions.")
        if identity_level != IdentityLevel.L3_WITNESSED:
            self.audit.log("grant_identity_failed", actor,
                f"Grant to '{supporter_id}' refused: L3 witnessed identity required.",
                {"supporter_id": supporter_id})
            return GrantResult(False, None,
                "Permission grants need in-person or live video verification "
                "with staff. We can't set this up until then.")
        # Conflict of interest: the recipient never runs the setup flow.
        if setup_run_by == supporter_id:
            self.audit.log("grant_conflict_blocked", actor,
                f"Grant to '{supporter_id}' refused: recipient ran the setup flow.",
                {"supporter_id": supporter_id})
            return GrantResult(False, None,
                "The person receiving access can't be the one setting it up. "
                "Someone else needs to run this with you.")

        if months is None:
            months = self.DEFAULT_MONTHS.get(
                kind,
                {"family": self.config.family_supporter_grant_months,
                 "financial_helper": self.config.financial_helper_grant_months
                 }.get(kind, 6),
            )
        now = _utcnow()
        grant = Grant(
            id=f"grt-{uuid4().hex[:8]}",
            supporter_id=supporter_id,
            scopes=frozenset(scopes),
            purpose=purpose,
            granted_at=now,
            expires_at=now + timedelta(days=30 * months),
        )
        self._grants[grant.id] = grant
        self.audit.log("permission_grant", actor,
            f"Granted '{supporter_id}' access to {sorted(scopes)} for "
            f"'{purpose}', expiring {grant.expires_at.date()}.",
            {"grant_id": grant.id, "supporter_id": supporter_id,
             "scopes": sorted(scopes)})
        return GrantResult(True, grant,
            f"Done. {supporter_id} can now {self._scopes_plain_words(scopes)} "
            f"for {purpose}. This expires on {grant.expires_at.date()}, and "
            "you can take it back any time with one word.")

    # ----------------------------------------------------------------- revoke
    def revoke(self, grant_id: str, actor: str = "person") -> GrantResult:
        grant = self._grants.get(grant_id)
        if grant is None or grant.status != "active":
            return GrantResult(False, None,
                "That permission isn't active, so there's nothing to take back.")
        if actor != "person":
            return GrantResult(False, grant,
                "Only the person can take back a permission.")
        grant.status = "revoked"
        self.audit.log("permission_revocation", actor,
            f"Revoked '{grant.supporter_id}' ({grant.id}). Effective immediately.",
            {"grant_id": grant.id, "supporter_id": grant.supporter_id})
        return GrantResult(True, grant,
            f"Done — {grant.supporter_id}'s access is off, right now. No "
            "waiting, no questions.")

    # ------------------------------------------------------------------ check
    def allows(self, supporter_id: str, scope: str) -> bool:
        now = _utcnow()
        return any(
            g.supporter_id == supporter_id and g.is_live(now) and scope in g.scopes
            for g in self._grants.values()
        )

    def query(self, supporter_id: str, scope: str, question: str) -> GrantResult:
        """A supporter asks for something. In-scope: allowed and logged.
        Out-of-scope: plain refusal, logged, visible to the person (spec 3)."""
        if self.allows(supporter_id, scope):
            self.audit.log("supporter_query", supporter_id,
                f"Supporter '{supporter_id}' asked about '{scope}': allowed.",
                {"supporter_id": supporter_id, "scope": scope, "question": question})
            return GrantResult(True, None,
                "Here's what you're allowed to see.")
        self.audit.log("supporter_refusal", supporter_id,
            f"Supporter '{supporter_id}' asked about '{scope}': refused, "
            "outside their grant. The person can see this entry.",
            {"supporter_id": supporter_id, "scope": scope, "question": question})
        return GrantResult(False, None,
            "That's outside what the person gave you access to, so I can't "
            "share it. This request is recorded and the person can see it.")

    # ----------------------------------------------------------------- expiry
    def sweep_expiry(self) -> list[Grant]:
        """Mark lapsed grants expired. Call on a schedule, not on trust."""
        now = _utcnow()
        lapsed = []
        for grant in self._grants.values():
            if grant.status == "active" and now >= grant.expires_at:
                grant.status = "expired"
                lapsed.append(grant)
                self.audit.log("permission_expired", "system",
                    f"Grant {grant.id} ('{grant.supporter_id}') expired.",
                    {"grant_id": grant.id})
        return lapsed

    def renewal_due(self, within_days: int = 14) -> list[Grant]:
        """Grants nearing expiry. The agent asks the PERSON — never the
        supporter — whether to renew (spec section 3)."""
        now = _utcnow()
        horizon = now + timedelta(days=within_days)
        return [g for g in self._grants.values()
                if g.status == "active" and g.expires_at <= horizon]

    def visible_to_person(self) -> list[Grant]:
        return [g for g in self._grants.values() if g.status == "active"]

    @staticmethod
    def _scopes_plain_words(scopes: frozenset) -> str:
        words = {
            "calendar.read": "see your calendar",
            "money.read": "see money activity (not move it)",
            "messages.read": "see messages",
            "location.read": "see where you are",
        }
        return ", ".join(words.get(s, s) for s in sorted(scopes))
