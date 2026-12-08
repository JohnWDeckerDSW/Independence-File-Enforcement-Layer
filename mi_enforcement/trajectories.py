"""Disability-trajectory parameterization (spec section 8).

One configuration does not fit all three populations. The trajectory
profile shapes how the agent offers support — most importantly whether
"fading" (gradually withdrawing support as independence grows) is ever
appropriate. For dementia, fading is disabled by default: withdrawing
support as ability declines is the wrong direction.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TrajectoryProfile:
    name: str
    fading_enabled: bool
    reassess_rule: str
    goal_direction: str
    plain_words: str


def get_profile(name: str, config) -> TrajectoryProfile:
    """name: 'idd' | 'dementia' | 'tbi'."""
    profiles = {
        "idd": TrajectoryProfile(
            name="idd",
            fading_enabled=True,
            reassess_rule="quarterly",
            goal_direction="growing independence",
            plain_words=(
                "Support here is aimed at growing independence over time. "
                "As you get stronger at something, I'll step back a little — "
                "and we check in every three months on how it's going."
            ),
        ),
        "dementia": TrajectoryProfile(
            name="dementia",
            fading_enabled=False,
            reassess_rule="on observed decline, not on a schedule",
            goal_direction="maintain function, reduce distress, preserve dignity",
            plain_words=(
                "Support here stays steady — it doesn't step back over time. "
                "The goals are keeping what works, reducing distress, and "
                "protecting your dignity. We adjust when we notice changes, "
                "not on a calendar."
            ),
        ),
        "tbi": TrajectoryProfile(
            name="tbi",
            fading_enabled=True,  # only while improvement is observed; the
            # engine treats this as conditional — see support_intensity()
            reassess_rule=f"every {config.tbi_reassess_days} days",
            goal_direction="individualized recovery",
            plain_words=(
                "Recovery here is individual, so support adjusts to you. "
                f"We check in every {config.tbi_reassess_days} days, and I "
                "only step back while you're actually improving — never on "
                "assumption."
            ),
        ),
    }
    if name not in profiles:
        raise ValueError(
            f"Unknown trajectory '{name}'. The pilot serves 'idd', 'dementia', "
            f"and 'tbi' — a person is never left without a profile."
        )
    return profiles[name]


def support_intensity(profile: TrajectoryProfile, improving: bool | None = None) -> str:
    """How much the agent steps in vs. steps back, given the trajectory.

    For TBI, fading is conditional on observed improvement — the caller
    reports whether improvement was observed at reassessment.
    """
    if profile.name == "dementia":
        return "steady"
    if profile.name == "tbi" and not improving:
        return "steady"
    return "fading" if profile.fading_enabled else "steady"
