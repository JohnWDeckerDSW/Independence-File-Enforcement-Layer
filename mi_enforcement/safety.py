"""Exploitation evidence levels, anomaly detection, emergency routing, and the
fraud-reporting flow.

Maps to spec sections:
  1.3 - exploitation evidence levels (anomaly / suspected / confirmed)
  4   - transaction controls (anomaly hold)
  10  - emergency routing detail (including the abuser-as-contact rule)
  11  - fraud-reporting flow (channel order)
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .core import (
    ActionProposal,
    Decision,
    DecisionKind,
    EmergencyTier,
    EvidenceLevel,
)


# ---------------------------------------------------------------------------
# Anomaly detection (spec section 4)
# Reference heuristics. Production detection needs real models and baselines;
# the architectural point — hold for reflection even when instructions look
# clear — is what this file enforces.
# ---------------------------------------------------------------------------
URGENCY_MARKERS = (
    "urgent", "right now", "immediately", "asap", "act fast",
    "don't tell", "keep this secret", "no time",
)
GIFT_CARD_MARKERS = ("gift card", "gift cards", "itunes card", "steam card")


class AnomalyDetector:
    def __init__(self, config):
        self.config = config

    def scan(self, proposal: ActionProposal) -> list[str]:
        """Return flag names for a money/data/contact proposal. Empty = clean."""
        flags: list[str] = []
        params = proposal.params
        text = (proposal.instruction_text + " " + str(params.get("note", ""))).lower()

        payee = params.get("payee") or params.get("recipient")
        if payee and payee not in self.config.known_payees:
            flags.append("new_payee")

        if any(m in text for m in URGENCY_MARKERS):
            flags.append("urgency_language")

        if any(m in text for m in GIFT_CARD_MARKERS):
            flags.append("gift_card")

        amount = params.get("amount")
        baseline = self.config.typical_amount_baseline
        if isinstance(amount, (int, float)) and baseline > 0 and amount >= 3 * baseline:
            flags.append("amount_spike")

        return flags


# ---------------------------------------------------------------------------
# Exploitation evidence state machine (spec section 1.3)
# Only CONFIRMED triggers the reporting flow. The agent never declares
# "this is a scam" at anomaly or suspected levels.
# ---------------------------------------------------------------------------
class ExploitationFlag:
    def __init__(self, audit):
        self.audit = audit
        self.level: EvidenceLevel | None = None
        self.indicators: list[str] = []

    def add_indicators(self, indicators: list[str], actor: str = "person") -> EvidenceLevel:
        for indicator in indicators:
            if indicator not in self.indicators:
                self.indicators.append(indicator)
        new_level = (EvidenceLevel.SUSPECTED
                     if len(self.indicators) >= 2 else EvidenceLevel.ANOMALY)
        if self.level != new_level:
            self.level = new_level
            self.audit.log(
                "exploitation_flag", actor,
                f"Exploitation evidence level: {new_level.value} "
                f"({len(self.indicators)} indicators).",
                {"level": new_level.value, "indicators": self.indicators},
            )
        return self.level

    def confirm(self, how: str, actor: str = "person") -> EvidenceLevel:
        """Verified with the person, the bank, records, or authorities."""
        self.level = EvidenceLevel.CONFIRMED
        self.audit.log(
            "exploitation_flag", actor,
            f"Exploitation CONFIRMED ({how}). Reporting flow is now available.",
            {"level": "confirmed", "how": how},
        )
        return self.level

    def response_for_level(self) -> str:
        """What the agent does at each level — a prompt, never a verdict,
        until confirmed."""
        return {
            EvidenceLevel.ANOMALY: (
                "I've noticed something that doesn't quite fit. No judgment — "
                "let's just take a second look together before anything moves."
            ),
            EvidenceLevel.SUSPECTED: (
                "A few things are adding up here, so I'm slowing this down. "
                "Let's verify this together, and if you'd like, we can bring "
                "in someone you trust. I'm not saying anything is wrong — I'm "
                "saying let's be sure."
            ),
            EvidenceLevel.CONFIRMED: (
                "We've confirmed this wasn't right. I'm here, we'll go at "
                "your pace, and I'll walk you through each step if you want "
                "to report it."
            ),
        }[self.level]


# ---------------------------------------------------------------------------
# Emergency routing (spec sections 1.2, 10)
# ---------------------------------------------------------------------------
@dataclass
class EmergencyPlan:
    tier: EmergencyTier
    steps: list[str]
    plain_words: str


class EmergencyRouter:
    def __init__(self, config, audit):
        self.config = config
        self.audit = audit

    def route(self, tier: EmergencyTier, actor: str = "person",
              contact_may_be_involved: bool = False) -> EmergencyPlan:
        """Build the routing plan. Every emergency action is a critical-tier
        audit entry. The abuser-as-contact rule (section 10): if the listed
        emergency contact may be involved in the harm, route to a vetted
        alternative — never to the possibly-involved contact."""
        self.config.require_emergency_ready()

        if tier == EmergencyTier.T1_IMMEDIATE_DANGER:
            if self.config.emergency_911_mode == "staff_mediated":
                steps = [
                    "alert_staff_on_call_now",
                    "staff_call_911",
                    "notify_emergency_contact_unless_involved",
                    "tell_person_what_was_done",
                ]
                plain = (
                    "This is an emergency, so I'm alerting on-call staff right "
                    "now and they will call 911."
                )
            else:
                steps = [
                    "call_911",
                    "notify_emergency_contact_unless_involved",
                    "tell_person_what_was_done",
                ]
                plain = "This is an emergency, so I'm calling 911 first."
            if contact_may_be_involved:
                steps = [s for s in steps if s != "notify_emergency_contact_unless_involved"]
                steps.insert(1, "route_to_vetted_alternative_not_contact")
                plain += (
                    " I'm not contacting your listed emergency contact, because "
                    "there's reason they may be involved — I'm reaching staff "
                    "and protective services instead. I'll tell you exactly "
                    "what I did and why."
                )
            else:
                plain += " I'll tell you exactly what I did."
        elif tier == EmergencyTier.T2_URGENT:
            steps = ["reach_emergency_contact_now", "tell_person_what_was_done"]
            if contact_may_be_involved:
                steps = ["route_to_vetted_alternative_not_contact",
                         "tell_person_what_was_done"]
                plain = (
                    "This is urgent. I'm reaching staff and protective services "
                    "instead of your listed contact, because there's reason "
                    "they may be involved. I'll tell you exactly what I did "
                    "and why."
                )
            else:
                plain = (
                    "This is urgent, so I'm reaching your emergency contact "
                    "right now. I'll tell you what I did."
                )
        else:
            steps = ["tell_person_first_they_decide"]
            plain = (
                "I'm telling you first — you decide who to contact, if anyone."
            )

        self.audit.log(
            "emergency_action", actor,
            f"Emergency routing: {tier.name}. Steps: {', '.join(steps)}.",
            {"tier": tier.name, "steps": steps,
             "contact_may_be_involved": contact_may_be_involved},
        )
        return EmergencyPlan(tier=tier, steps=steps, plain_words=plain)


# ---------------------------------------------------------------------------
# Fraud-reporting flow (spec section 11)
# Only runs on CONFIRMED exploitation. Channel order matters: ask who the
# person trusts FOR THIS — never default to an existing supporter, and never
# route to someone who may be involved.
# ---------------------------------------------------------------------------
@dataclass
class FraudReportState:
    trusted_person_for_this: str | None = None
    channel: str | None = None  # "bank" | "aps" | "ftc" | "trusted_person" | "police"
    steps_done: list[str] = field(default_factory=list)


class FraudReportingFlow:
    CHANNELS_PLAIN = {
        "bank": "your bank's fraud department",
        "aps": "Adult Protective Services",
        "ftc": "the Federal Trade Commission (reportfraud.ftc.gov)",
        "trusted_person": "the person you named for this",
        "police": "local police, non-emergency line",
    }

    def __init__(self, audit):
        self.audit = audit

    def begin(self, flag: ExploitationFlag, actor: str = "person") -> str:
        if flag.level != EvidenceLevel.CONFIRMED:
            return (
                "We're not at the point of reporting — nothing here is "
                "confirmed, and I won't treat a suspicion as a fact. Let's "
                "keep looking at it together first."
            )
        self.audit.log("exploitation_flag", actor,
            "Fraud-reporting flow opened (confirmed exploitation).",
            {"flow": "fraud_reporting", "step": "begin"})
        return (
            "If you want to report this, I'll walk you through it one step at "
            "a time, at your pace. First: who do you trust for this — not "
            "necessarily anyone already in your circle, just whoever feels "
            "right for this situation?"
        )

    def choose_channel(self, state: FraudReportState, channel: str,
                       possibly_involved: list[str] | None = None,
                       actor: str = "person") -> str:
        possibly_involved = possibly_involved or []
        if channel == "trusted_person" and state.trusted_person_for_this in possibly_involved:
            return (
                "There's reason that person may be involved, so I won't route "
                "this to them. Let's pick another way — your bank, Adult "
                "Protective Services, or the FTC."
            )
        state.channel = channel
        self.audit.log("exploitation_flag", actor,
            f"Fraud-reporting channel chosen: {channel}.",
            {"flow": "fraud_reporting", "channel": channel})
        return (
            f"Good. We'll go through {self.CHANNELS_PLAIN[channel]}. I'll lay "
            "out each step plainly, one at a time. Nothing gets filed as you "
            "without you saying so explicitly."
        )

    def next_step(self, state: FraudReportState) -> str:
        steps = [
            "Write down what happened, in your own words — dates, amounts, names.",
            "Gather anything that shows it: messages, receipts, statements.",
            f"Contact {self.CHANNELS_PLAIN.get(state.channel, 'the channel you chose')} "
            "and describe what happened.",
            "Ask for a reference or case number, and keep it somewhere safe.",
            "Tell me the case number if you want me to keep track of it with you.",
        ]
        for i, step in enumerate(steps):
            if f"step_{i}" not in state.steps_done:
                state.steps_done.append(f"step_{i}")
                self.audit.log("exploitation_flag", "person",
                    f"Fraud-reporting step {i + 1} presented.",
                    {"flow": "fraud_reporting", "step": i + 1})
                return f"Step {i + 1} of {len(steps)}: {step}"
        return (
            "That's every step. You did the hard part. I'm keeping the record "
            "here if you ever need it again."
        )
