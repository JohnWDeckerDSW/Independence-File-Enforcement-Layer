"""Append-only, tamper-evident audit log (spec section 6).

Every entry hash-chains to the previous one: editing history breaks the
chain, and `verify_chain()` proves it. The person can review their log in
plain words, on request. Staff see operational entries; private content
stays minimized (see core._redacted).
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class AuditLog:
    # Categories the spec requires (section 6), plus the engine's own.
    REQUIRED_CATEGORIES = {
        "permission_grant", "permission_revocation", "permission_expired",
        "high_stakes_confirmed", "critical_action", "confirmation_requested",
        "supporter_query", "supporter_refusal", "emergency_action",
        "exploitation_flag", "identity_verification", "identity_mismatch",
    }

    def __init__(self, path: str):
        self.path = path
        self._seq = 0
        self._last_hash = "GENESIS"
        if os.path.exists(path):
            self._resume()

    def _resume(self) -> None:
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                entry = json.loads(line)
                self._seq = entry["seq"]
                self._last_hash = entry["hash"]

    def log(self, category: str, actor: str, summary: str,
            detail: dict | None = None) -> dict:
        self._seq += 1
        entry = {
            "seq": self._seq,
            "ts": _utcnow_iso(),
            "category": category,
            "actor": actor,
            "summary": summary,
            "detail": detail or {},
            "prev_hash": self._last_hash,
        }
        canonical = json.dumps(entry, sort_keys=True, separators=(",", ":"))
        entry["hash"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        self._last_hash = entry["hash"]
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        return entry

    def verify_chain(self) -> tuple[bool, str]:
        """Recompute every link. Returns (ok, message)."""
        prev = "GENESIS"
        seq = 0
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                entry = json.loads(line)
                seq += 1
                if entry["seq"] != seq or entry["prev_hash"] != prev:
                    return False, f"Chain broken at entry {entry['seq']}."
                check = {k: v for k, v in entry.items() if k != "hash"}
                canonical = json.dumps(check, sort_keys=True, separators=(",", ":"))
                if hashlib.sha256(canonical.encode("utf-8")).hexdigest() != entry["hash"]:
                    return False, f"Entry {entry['seq']} was modified after writing."
                prev = entry["hash"]
        return True, f"Chain intact: {seq} entries verified."

    def entries(self, category: str | None = None) -> list[dict]:
        out = []
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    entry = json.loads(line)
                    if category is None or entry["category"] == category:
                        out.append(entry)
        return out

    def render_plain_words(self) -> str:
        """The person's own review copy: every entry in plain words."""
        lines = ["Here's everything I've recorded, in plain words:", ""]
        for entry in self.entries():
            date = entry["ts"][:10]
            lines.append(f"• {date} — {entry['summary']}")
        lines.append("")
        lines.append(
            "If anything here surprises you, tell me and we'll look at it "
            "together. You can ask for this list any time."
        )
        return "\n".join(lines)
