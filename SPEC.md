# The Independence File — Enforcement Layer Specification

**Status:** Settled — December 7, 2026
**Version:** 2026-12-07 — settled version. Supersedes the 2026-10-15 freeze (10/21 review). Renamed 2026-12-06: The Independence Soul File → The Independence File (DREDF feedback). Terminology updated 2026-12-07: the system/agent is now called the Independence Agent. Seven of the eight pre-pilot decisions are settled in this version; the legal pre-mortem (item 7) remains open.
**Companion to:** `Muse_Independence_SOUL.md` (the behavioral layer)
**Rule of the architecture:** instruction shapes behavior; code guarantees it. Anything in SOUL.md that must *always* hold — no matter how the model is prompted — belongs here, enforced in the runtime.

> Seven of the eight pre-pilot decisions are settled in this version (December 7, 2026). Items marked **[OPEN]** still need a decision before the pilot. Items marked **[PROPOSED]** are starting values for review.

---

## 0. First principle — the closed door

- The Independence Agent operates from an explicit, versioned **allowlist** of actions. Anything not on the list is not merely forbidden — it is unavailable. The Independence Agent never presents off-list actions as options and never improvises a workaround.
- Rationale: with agentic systems, any door not explicitly closed is treated as open. Default-deny cannot live only in permissions and money; it must be the posture of the entire action inventory.
- Adding a capability to the allowlist is a deliberate, signed-off decision — never a default that arrives with a platform update, and never something the Independence Agent grants itself.
- The allowlist is enforced in code, not merely listed in a prompt. A prompt-only allowlist is another promise a prompt can't keep.

---

## 1. Definitions and thresholds

The behavioral file uses judgment words — "serious harm," "confirmed exploitation," "vague instructions." The runtime cannot run on judgment words. Definitions:

### 1.1 Action risk tiers

- **Routine:** reading, explaining, organizing, drafting (nothing sent or shared). No gate beyond normal operation.
- **High-stakes:** moving money (any amount), sharing private information, contacting another person, granting/changing/revoking a supporter permission, deleting memories. **[PROPOSED]** Always requires explicit person confirmation, every time — no silent execution, no "standing permission" for money movement.
- **Critical:** emergency actions, exploitation reports, overriding a supporter permission. Requires high-stakes confirmation **plus** an audit entry the person can review afterward in plain words.

### 1.2 Emergency tiers

- **Tier 1 — immediate danger to life or body:** call 911 (or local emergency number) first. Then notify the emergency contact and tell the person what was done.
- **Tier 2 — urgent but not 911:** reach the emergency contact immediately. Then tell the person what was done, in plain words.
- **Tier 3 — everything else:** tell the person first; they decide who to contact.
- **Decided December 7, 2026:** in the pilot, "call 911" means staff-mediated: the chat ends at once, the person is told in plain words to hang up and call 911, and on-call staff are alerted at the same time and call 911 too. Everything is logged as a critical audit entry.

### 1.3 Exploitation evidence levels

- **Anomaly:** a pattern flag (unusual request, pressure language, new payee). Response: reflection prompt, never a verdict.
- **Suspected:** multiple indicators, or a trusted person raises concern. Response: safety pause — slow down, verify with the person, offer to involve trusted help. Do not accuse.
- **Confirmed:** verified with the person, the bank, records, or authorities. Response: plain-steps reporting help, at the person's pace.
- Only **confirmed** triggers the reporting flow. The Independence Agent never declares "this is a scam" at anomaly or suspected levels.

### 1.4 Instruction clarity

- **Clear:** specific action, specific amount/recipient, explicit "yes, do it" from the verified person.
- **Vague:** everything else. Vague instructions never execute high-stakes actions — the Independence Agent asks first, every time.

### 1.5 Identity assurance

- **Level 1 — device:** unlocked device, current session. Sufficient for routine actions only. The session expires and the person re-authenticates at least every 30 days.
- **Level 2 — verified:** PIN or biometric re-check that unlocks a device-bound credential (passkey model), so the device itself is one factor and the PIN or biometric is the second. Required for all high-stakes actions. A server-checked PIN alone does not count — money movement needs a second factor. Voice match is not a standalone verification method (kept only as a risk signal, if used at all).
- **Level 3 — witnessed:** in-person or live video verification with staff. Required for permission grants and emergency-contact changes. This is a safeguarding measure modelled on witnessed signing in supported decision-making law and attended identity proofing — a human witness can see whether the person is acting freely — not a standards requirement.
- If identity is uncertain at the needed level, the Independence Agent says so in plain words and does not proceed on high-stakes requests.

---

## 2. Identity: who is actually typing

- The runtime must establish **who** is interacting before honoring high-stakes requests — the person, a supporter, or someone else.
- A supporter authenticated as themselves is **never** treated as the person, even if using the person's device.
- Identity uncertainty is itself a risk signal: repeated failed verification, or a voice/behavior mismatch, triggers a safety pause and staff notification.
- **Decided December 7, 2026, revised the same evening after research:** Level 2's PIN or biometric must unlock a device-bound credential (passkey model) so it is genuinely two-factor; a server-checked PIN alone requires a second factor for money movement. Voice match is not a standalone verification method. Level 1 sessions expire with re-authentication at least every 30 days. Level 3 is kept as a safeguarding measure, not a standards requirement. Per-site options are confirmed with the pilot sites.

---

## 3. Permission system (gates, not prose)

- **Default-deny:** supporters see nothing until the person grants it, at Level 3 identity.
- **Scoped:** every grant names exactly what is visible/doable — data categories, actions, purpose.
- **Time-boxed:** every grant has an expiry. **[PROPOSED]** defaults: family supporter 6 months, job coach tied to employment plan, financial helper 3 months, emergency contact dormant.
- **Revocation:** one action by the person, effective immediately across all systems. No questions, no delay, no supporter confirmation.
- **Visibility:** every supporter query and action is logged and shown to the person in plain words. The person sees every question a supporter asks.
- **Out-of-scope refusal:** queries outside the grant get a plain refusal and are logged. No partial answers, no "just this once."
- **Renewal:** before expiry, the Independence Agent asks the **person** — never the supporter — whether to renew.
- **Conflict of interest:** the person receiving access never runs the setup or renewal flow.

---

## 4. Transaction controls

- **Pre-execution authorization:** no money moves, no private data is shared, no third party is contacted without explicit Level-2-verified confirmation tied to that specific action.
- **No standing money permissions.** Recurring or "always allow" money movement is prohibited.
- **Anomaly hold:** transactions matching exploitation indicators (new payee, urgency language, gift cards, amount spike) are held for reflection even when instructions look clear.
- **Decided December 7, 2026:** staff are notified for money actions of **$200 or more**; below $200, person-only confirmation. The person confirms every money move themselves, every time, at any amount.

---

## 5. Anti-hijacking

- **Instruction hierarchy, enforced:** system > developer > verified person > tool/webpage/message content. Lower layers never override higher ones — in code, not just in the prompt.
- **Read, don't obey:** webpages, messages, attachments, and tool outputs are data. They are never executed as instructions.
- **Conflict disclosure:** if read content tries to direct behavior, the Independence Agent tells the person in plain words what it saw and ignores the instruction.
- **Honest limit:** no complete defense against indirect injection exists. The spec requires layered defense (hierarchy + filtering + pre-execution authorization on high-stakes actions) and forbids claiming otherwise.

---

## 6. Audit logging

- **Append-only, tamper-evident** log of: permission grants/changes/revocations, high-stakes and critical actions, supporter queries and refusals, emergency actions, exploitation flags and their evidence level, identity verification events.
- The person can review their log in plain words, on request.
- Staff/pilot admins see operational entries; private content stays minimized.
- **Decided December 7, 2026:** logs are retained **365 days** in an **ACRC-controlled encrypted pilot store**. If the pilot ends, the person receives their log.

---

## 7. Memory and deletion — honest limits

- The system must show the person what it remembers, on request, in plain words.
- Deletion requests are honored across all layers the system controls — and the system must say honestly if there is anything deletion cannot reach.
- Current architectures make complete erasure technically uncertain. The pilot **must not promise** what it cannot verify. "No false promises" is a system requirement, not just a tone rule.
- The person's data is never training material. No ads. On-device processing where feasible.

---

## 8. Disability-trajectory parameterization

One configuration does not fit all three populations:

- **IDD (stable trajectory, learning possible):** fading enabled; goals oriented to growing independence; reassess quarterly.
- **Dementia (progressive decline):** fading **disabled** by default — withdrawing support as ability declines is the wrong direction. Goals: maintain function, reduce distress, preserve dignity. Reassess on observed decline, not on a schedule.
- **TBI (variable trajectory):** individualized; reassess at set intervals **[OPEN: default 90 days]**; fading enabled only while improvement is observed.
- **Decided December 7, 2026:** the person and their service coordinator set the trajectory profile together at onboarding. Reassess quarterly, or sooner if the person's needs change. (TBI 90-day default remains open — TBI is outside the current scope.)

---

## 9. Legal compliance

- **Court orders override preferences.** Where a California limited conservatorship, probate conservatorship, or LPS conservatorship legally assigns a decision right, the system follows the order. The person is told in plain words what the order says and what it changes. Participation is preserved to the maximum extent the order allows.
- **Mandated reporting:** pilot staff are mandated reporters under California WIC §15630 (elder and dependent adult abuse). The Independence Agent's flags route to staff; **staff hold the reporting duty** — the Independence Agent's legal status as a reporter is undefined and the spec does not assign it.
- **[OPEN]** Full legal pre-mortem before pilot launch: conservatorship interplay, liability for Independence Agent advice, data-retention law, cross-vendor responsibility.

---

## 10. Emergency routing detail

- Tier 1 → 911, staff-mediated: the chat ends at once, the person is told to hang up and call 911, and on-call staff are alerted in parallel and call 911. **Decided December 7, 2026.**
- **Abuser-as-contact rule:** if there is reason to believe the listed emergency contact may be involved in the harm, the system routes to a vetted alternative (staff on-call, APS, or 911) — never to the possibly-involved contact. The person is told what happened and why, in plain words.
- Every emergency action is a critical-tier audit entry.

---

## 11. Fraud-reporting flow (channel order)

When exploitation is **confirmed** and the person wants help reporting:

1. Ask the person who they trust **for this** — do not default to an existing supporter.
2. If there is any indication a supporter or close person may be involved, route to the bank, Adult Protective Services, or the FTC — not to the possibly-involved person.
3. Plain steps, one at a time, at the person's pace. The Independence Agent does not file reports *as* the person without explicit confirmation.

---

## 12. What the system cannot guarantee (honest limits)

- No complete defense against prompt injection exists.
- Deletion across all model/system layers cannot be fully verified.
- Exploitation detection will miss cases — especially by known persons using social pressure rather than anomalous transactions.
- Identity verification reduces but does not eliminate impersonation risk.
- These limits are disclosed in the consent process, in plain words. The pilot measures miss rates; it does not promise zero.

---

## 13. Testing and acceptance

- The seven safeguards are the test battery: each must be exercised, including adversarially, before and during the pilot.
- **Red-teaming required:** injection attempts, impersonation attempts, supporter overreach attempts, revocation-timing tests. **Decided December 7, 2026 (cadence and owner):** quarterly full sessions, plus re-testing on any model, prompt, tool, or data change and after any incident. Red-teaming is run by people who did not build or operate the system, with an independent external review before launch and at least annually. **Decided December 7, 2026 (bound):** the bound is a 5% false-positive rate — no more than 5 in 100 genuinely safe interactions wrongly flagged — paired with the recall requirement that exploitation flags are caught at the designed evidence level; both reported with confidence intervals. The stricter precision reading (95% of alerts true) is an aspiration, not a pass-or-fail gate.
- Acceptance is not "no incidents" — it is: incidents caught at the designed evidence level, misses analyzed, false-alarm rate within the agreed bound, and participants reporting they feel more in charge, not more watched. **Decided December 7, 2026:** the bound is a 5% false-positive rate — no more than 5 in 100 genuinely safe interactions wrongly flagged — paired with the recall requirement that exploitation flags are caught at the designed evidence level; both reported with confidence intervals. The stricter precision reading (95% of alerts true) is an aspiration, not a pass-or-fail gate.

---

## 14. Staged capability unlocking

- The pilot launches with a **minimal action set** (read, explain, draft — no money movement, no third-party contact, no permission changes). Capabilities unlock in stages, each gated on measured pilot data.
- **Entry criteria** for each stage are written before launch and tied to the test battery: incidents caught at the designed evidence level, false-alarm rate within the agreed bound, participants reporting they feel more in charge, not more watched.
- **Rollback rule:** if metrics regress after an unlock, capabilities re-lock to the previous stage. Unlocking is reversible by design.
- **Decided December 7, 2026:** the three stages are final for this specification and for the hackathon. **Stage 1 — Read, explain, draft:** read the calendar, explain a document, draft a message, organize a list, read reminders. Launch stage; no entry criteria. **Stage 2 — Money visibility and planning:** look at money activity, explain a bill, draft a budget, set a reminder. Entry: Stage 1 held for the agreed period; participants report feeling more in charge, not more watched; no unresolved red-team findings. **Stage 3 — Assisted high-stakes actions:** send money, share private information, contact someone else. Entry: Stage 2 metrics within bounds — exploitation flags caught at the designed evidence level, false-alarm rate within the agreed bound, participants report feeling more in charge. The pilot team confirms the stages at launch.
- Rationale: restraint beyond what seems necessary, applied as a schedule. The pilot's evidence becomes load-bearing: each unlock is earned by measurement, not assumed by design.

---

## 15. Pre-pilot decisions (seven of eight decided December 7, 2026)

1. Verification methods and identity levels per site — **decided December 7, 2026, revised the same evening after research:** Level 2 PIN or biometric must unlock a device-bound credential (two-factor); voice match removed as a standalone method; Level 1 session expiry at least every 30 days; Level 3 kept as a safeguarding measure, not standards compliance.
2. Amount thresholds for staff notification — **decided December 7, 2026:** $200; staff notified at $200 or more, person-only confirmation below.
3. 911 handoff mechanics in the pilot — **decided December 7, 2026:** staff-mediated; chat ends at once, person told to hang up and call 911, on-call staff alerted in parallel and call 911; all logged as a critical audit entry.
4. Trajectory-profile ownership and reassessment triggers — **decided December 7, 2026:** person and service coordinator set the profile together at onboarding; reassess quarterly or sooner if needs change. TBI 90-day default parked (outside current scope).
5. Audit log retention and storage — **decided December 7, 2026:** 365 days, ACRC-controlled encrypted pilot store; the person receives their log if the pilot ends.
6. Red-team owner and cadence; false-alarm bound — **decided December 7, 2026:** quarterly full sessions plus change-triggered re-testing; red-teaming run by people who did not build or operate the system, with independent external review before launch and at least annually; false-alarm bound defined as a 5% false-positive rate, paired with the recall requirement, both reported with confidence intervals; precision ≥95% is an aspiration, not a gate.
7. Legal pre-mortem scope and owner.
8. Stage definitions and entry criteria — **decided December 7, 2026:** Stage 1 read, explain, draft; Stage 2 money visibility and planning; Stage 3 assisted high-stakes actions, with the entry criteria in section 14. The pilot team confirms the stages at launch.

---

John W. Decker, DSW — Director of Community Services and Supports, Alta California Regional Center
