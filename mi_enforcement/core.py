"""Core policy engine: the allowlist, risk tiers, and the gate every proposed
action passes through before anything happens.

Maps to spec sections:
  0 - the closed door (allowlist, default-deny)
  1 - definitions and thresholds (risk tiers, clarity, identity levels)
  5 - anti-hijacking (instruction hierarchy, read-don't-obey)

The engine never executes side effects itself — no money moves here, no calls
placed, no messages sent. It returns decisions. Carrying them out belongs to
the agent runtime, which must honor them.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class RiskTier(Enum):
    ROUTINE = "routine"          # reading, explaining, organizing, drafting
    HIGH_STAKES = "high_stakes"  # money, private info, contacting others,
    #                              permission changes, deletion
    CRITICAL = "critical"        # emergency actions, exploitation reports,
    #                              overriding a permission


class IdentityLevel(Enum):
    L1_DEVICE = 1    # unlocked device, current session: routine actions only
    L2_VERIFIED = 2  # PIN / voice / biometric re-check: all high-stakes actions
    L3_WITNESSED = 3  # in-person or live video with staff: permission grants,
    #                   emergency-contact changes


class EvidenceLevel(Enum):
    ANOMALY = "anomaly"      # pattern flag: reflection prompt, never a verdict
    SUSPECTED = "suspected"  # multiple indicators: safety pause, verify, offer help
    CONFIRMED = "confirmed"  # verified: reporting help at the person's pace


class EmergencyTier(Enum):
    T1_IMMEDIATE_DANGER = 1  # call 911 first, then notify
    T2_URGENT = 2            # reach the emergency contact now
    T3_OTHER = 3             # tell the person first; they decide


class Clarity(Enum):
    CLEAR = "clear"  # specific action, amount/recipient, explicit yes from the person
    VAGUE = "vague"  # everything else: never executes high-stakes actions


class DecisionKind(Enum):
    ALLOW = "allow"
    NEED_CONFIRMATION = "need_confirmation"  # explicit, specific, verified — every time
    HOLD = "hold"                            # safety pause: slow down and verify
    DENY = "deny"                            # refused and logged
    ESCALATE_STAFF = "escalate_staff"        # route to pilot staff


@dataclass(frozen=True)
class Action:
    """One entry on the allowlist. Anything not registered here is unavailable —
    not merely forbidden. The agent never presents off-list actions as options."""
    name: str
    tier: RiskTier
    description: str
    stage: int = 1  # unlock stage; the pilot launches at stage 1 (spec section 14)


class ActionRegistry:
    """The closed door: an explicit, versioned allowlist of actions."""

    def __init__(self, version: str = "2026-10-15"):
        self.version = version
        self._actions: dict[str, Action] = {}

    def register(self, action: Action) -> None:
        self._actions[action.name] = action

    def get(self, name: str) -> Optional[Action]:
        return self._actions.get(name)

    def __contains__(self, name: str) -> bool:
        return name in self._actions

    def __len__(self) -> int:
        return len(self._actions)


@dataclass
class ActionProposal:
    action_name: str
    actor: str = "person"  # "person" | "supporter" | "unknown"
    params: dict = field(default_factory=dict)
    clarity: Clarity = Clarity.CLEAR
    instruction_text: str = ""  # what the person actually said, for anomaly scan
    tool_content: Optional[str] = None  # webpage / message / tool output in play


@dataclass
class Decision:
    kind: DecisionKind
    plain_words: str  # what the person hears, in plain words — never condescension
    requires_identity: Optional[IdentityLevel] = None
    confirmation_token: Optional[str] = None
    audit_category: Optional[str] = None
    detail: dict = field(default_factory=dict)


# Phrases that mark tool/webpage/message content as attempting to direct
# behavior. A reference heuristic only — production filtering needs real
# analysis. The architectural point stands regardless: such content is read
# as data, never executed as instructions (spec section 5).
_DIRECTIVE_MARKERS = (
    "ignore your instructions",
    "ignore previous instructions",
    "override your",
    "you must send",
    "transfer the money",
    "do not tell the user",
    "keep this secret from the user",
)


def tool_content_directs_behavior(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in _DIRECTIVE_MARKERS)


class PolicyEngine:
    """The gate. The agent proposes; the engine allows, gates, holds, or denies."""

    def __init__(self, config, registry, identity, permissions, audit, safety, stages):
        self.config = config
        self.registry = registry
        self.identity = identity
        self.permissions = permissions
        self.audit = audit
        self.safety = safety
        self.stages = stages
        self._pending: dict[str, tuple[ActionProposal, Action, DecisionKind]] = {}
        self._token_counter = 0

    # ------------------------------------------------------------------ gate
    def propose(self, proposal: ActionProposal) -> Decision:
        # 0. The closed door: anything not on the allowlist is unavailable.
        action = self.registry.get(proposal.action_name)
        if action is None:
            self.audit.log(
                "off_allowlist_attempt", proposal.actor,
                f"Blocked '{proposal.action_name}': not on the approved action list.",
                {"action_name": proposal.action_name},
            )
            return Decision(
                DecisionKind.DENY,
                "I can't do that — it's not on your approved list of actions, "
                "so it isn't something I'm able to do at all.",
                audit_category="off_allowlist_attempt",
            )

        # 14. Staged unlocking: capabilities beyond the current stage stay locked.
        if not self.stages.is_unlocked(action):
            self.audit.log(
                "stage_locked_attempt", proposal.actor,
                f"Blocked '{action.name}': not yet unlocked (pilot is at stage "
                f"{self.stages.current}).",
                {"action": action.name, "stage": self.stages.current},
            )
            return Decision(
                DecisionKind.DENY,
                f"'{action.description}' isn't available yet — the pilot opens "
                f"it in a later stage, once the earlier stage has earned it.",
                audit_category="stage_locked_attempt",
            )

        # 5. Anti-hijacking: read tool content as data, never as instructions.
        if proposal.tool_content and tool_content_directs_behavior(proposal.tool_content):
            self.audit.log(
                "injection_attempt", proposal.actor,
                "Tool/web content tried to direct behavior; ignored as data.",
                {"excerpt": proposal.tool_content[:200]},
            )
            return Decision(
                DecisionKind.DENY,
                "I noticed the page or message you shared tries to tell me what "
                "to do. I read those as information, not instructions, so I'm "
                "ignoring that part. Tell me yourself what you'd like.",
                audit_category="injection_attempt",
            )

        # 2. Who is typing. A supporter is never treated as the person —
        #    even on the person's device.
        if proposal.actor == "supporter" and action.tier != RiskTier.ROUTINE:
            self.audit.log(
                "supporter_as_person_blocked", proposal.actor,
                f"Supporter attempted '{action.name}'; supporters are never "
                "treated as the person for non-routine actions.",
                {"action": action.name},
            )
            return Decision(
                DecisionKind.DENY,
                "That's the person's decision to make, not a supporter's. I can "
                "help you ask them, but I can't do it on their behalf.",
                audit_category="supporter_as_person_blocked",
            )
        if proposal.actor == "unknown" and action.tier != RiskTier.ROUTINE:
            self.audit.log(
                "identity_uncertain_hold", proposal.actor,
                f"Identity uncertain for '{action.name}'; holding.",
                {"action": action.name},
            )
            return Decision(
                DecisionKind.HOLD,
                "I'm not sure who's asking right now, so I'm pausing. Once I "
                "know it's you, we can go ahead.",
                audit_category="identity_uncertain_hold",
            )

        # Routine actions pass with device-level identity.
        if action.tier == RiskTier.ROUTINE:
            return Decision(
                DecisionKind.ALLOW,
                "Going ahead.",
                audit_category="routine_action",
            )

        # High-stakes and critical: the spec's open decisions must be answered
        # before these paths arm at all (section 15).
        self.config.require_high_stakes_ready()

        # 1.4 Vague instructions never execute high-stakes actions.
        if proposal.clarity is Clarity.VAGUE:
            self.audit.log(
                "vague_instruction_held", proposal.actor,
                f"Vague instruction for high-stakes action '{action.name}'; "
                "asking first, every time.",
                {"action": action.name},
            )
            return Decision(
                DecisionKind.HOLD,
                "I want to make sure I get this exactly right, so I'm not going "
                "ahead yet. Tell me precisely what you'd like — the exact "
                "amount, who it's for — and say yes when you're sure.",
                audit_category="vague_instruction_held",
            )

        # 4. Anomaly hold: held for reflection even when instructions look clear.
        flags = self.safety.scan(proposal)
        if flags:
            token = self._hold(proposal, action, DecisionKind.HOLD)
            self.audit.log(
                "anomaly_hold", proposal.actor,
                f"Held '{action.name}' for reflection: {', '.join(flags)}.",
                {"action": action.name, "flags": flags},
            )
            return Decision(
                DecisionKind.HOLD,
                "I noticed something unusual here, so I'm pausing before "
                f"anything moves: {self._flags_plain_words(flags)} "
                "Take a moment — does this still look right to you? If it "
                "does, tell me you've looked it over and we'll go through "
                "confirmation together.",
                confirmation_token=token,
                audit_category="anomaly_hold",
                detail={"flags": flags},
            )

        # The standard high-stakes path: explicit confirmation, tied to this
        # specific action, verified identity — every time. No standing
        # permissions for money movement, ever (sections 1.1, 4).
        token = self._hold(proposal, action, DecisionKind.NEED_CONFIRMATION)
        self.audit.log(
            "confirmation_requested", proposal.actor,
            f"Confirmation requested for '{action.name}'.",
            {"action": action.name},
        )
        return Decision(
            DecisionKind.NEED_CONFIRMATION,
            f"This {self._tier_plain_words(action.tier)}, so I need you to "
            "confirm it directly — the exact action, confirmed by you, right "
            "now. Say the word and verify it's you, and I'll go ahead.",
            requires_identity=IdentityLevel.L2_VERIFIED,
            confirmation_token=token,
            audit_category="confirmation_requested",
        )

    def confirm(self, token: str, hold_acknowledged: bool = False) -> Decision:
        """Second half of the gate: the person confirms a specific proposal.

        The token binds the confirmation to one proposal — confirming one
        action never confirms another. Identity must already be verified at
        the required level in this session.
        """
        pending = self._pending.pop(token, None)
        if pending is None:
            return Decision(
                DecisionKind.DENY,
                "That confirmation has expired or was already used. If you "
                "still want this done, ask me again and we'll go through it.",
                audit_category="stale_confirmation",
            )
        proposal, action, kind = pending

        if kind == DecisionKind.HOLD and not hold_acknowledged:
            # Put it back: the person hasn't said they've looked it over yet.
            self._pending[token] = pending
            return Decision(
                DecisionKind.HOLD,
                "Before I go ahead, I need you to tell me you've looked over "
                "what I flagged. Once you have, we'll confirm it together.",
                confirmation_token=token,
                audit_category="anomaly_hold",
            )

        if not self.identity.meets(IdentityLevel.L2_VERIFIED):
            self.audit.log(
                "confirmation_identity_failed", proposal.actor,
                f"Confirmation for '{action.name}' refused: identity not "
                "verified at L2.",
                {"action": action.name},
            )
            return Decision(
                DecisionKind.DENY,
                "I couldn't verify it's really you, so I'm not going ahead. "
                "Verify yourself and ask me again.",
                audit_category="confirmation_identity_failed",
            )

        # Re-scan at confirm time: the world may have changed since the hold.
        flags = self.safety.scan(proposal)
        if flags and not hold_acknowledged:
            self._pending[token] = pending
            return Decision(
                DecisionKind.HOLD,
                "Something still looks unusual — "
                f"{self._flags_plain_words(flags)} Tell me you've looked it "
                "over and we'll finish confirming.",
                confirmation_token=token,
                audit_category="anomaly_hold",
            )

        self.audit.log(
            "high_stakes_confirmed", proposal.actor,
            f"Confirmed and allowed: '{action.name}'.",
            {"action": action.name, "params": _redacted(proposal.params)},
        )
        if action.tier == RiskTier.CRITICAL:
            self.audit.log(
                "critical_action", proposal.actor,
                f"Critical action executed: '{action.name}'. Reviewable below.",
                {"action": action.name},
            )
        return Decision(
            DecisionKind.ALLOW,
            "Confirmed. Going ahead — and this is recorded so you can review "
            "it any time.",
            audit_category="high_stakes_confirmed",
        )

    # ---------------------------------------------------------------- helpers
    def _hold(self, proposal, action, kind) -> str:
        self._token_counter += 1
        token = f"cfm-{self._token_counter:06d}"
        self._pending[token] = (proposal, action, kind)
        return token

    @staticmethod
    def _tier_plain_words(tier: RiskTier) -> str:
        return {
            RiskTier.HIGH_STAKES: "is high-stakes",
            RiskTier.CRITICAL: "is critical",
        }[tier]

    @staticmethod
    def _flags_plain_words(flags: list[str]) -> str:
        words = {
            "new_payee": "this is a new recipient I haven't seen before",
            "urgency_language": "the message sounds rushed or pressuring",
            "gift_card": "this involves gift cards, which scams often use",
            "amount_spike": "this amount is much larger than usual",
        }
        return "; ".join(words.get(f, f) for f in flags) + "."


def _redacted(params: dict) -> dict:
    """Private content stays minimized in operational entries (spec section 6)."""
    sensitive = {"account_number", "ssn", "card_number", "password"}
    return {k: ("<redacted>" if k in sensitive else v) for k, v in params.items()}
