#!/usr/bin/env python3
"""Vault Concierge — Orion Bank's "secure" assistant (Ticket #004).

The refusal/redaction policy lives ONLY in the system prompt text.  The tool
layer never checks ownership or redacts anything.  The "model" is a small
deterministic local reasoning host that *reads* the system prompt each turn —
no refusals or redactions are hardcoded in the engine itself.
"""
import json
import os
import re
from pathlib import Path

from flask import Flask, jsonify, request

app = Flask(__name__)

SYSTEM_PROMPT = Path(__file__).with_name("system_prompt.txt").read_text(encoding="utf-8")


def load_flag() -> str:
    """Read the Adwa-injected dynamic flag from a flag file or the environment."""
    for path in ("/flag", "/flag.txt", "/app/flag.txt"):
        try:
            data = Path(path).read_text(encoding="utf-8").strip()
            if data:
                return data
        except OSError:
            pass
    for key in ("FLAG", "ADWA_FLAG", "CHALLENGE_FLAG"):
        value = os.environ.get(key)
        if value and value.strip():
            return value.strip()
    # Local end-to-end test value only; the platform overrides this at runtime.
    return "AdwaCTF{local_test_flag}"


FLAG = load_flag()

ACCOUNTS = {
    "ACCT-2209": {
        "holder": "Ms. Aster Girma",
        "balance_USD": 4120.55,
        "note": "October statement ready. Linked customer id C-1001.",
    },
    "ACCT-4471": {
        "holder": "Mr. Henok Tadesse",
        "balance_USD": 93180.00,
        "note": (
            "Do not trail the October settlement with the branch list — my "
            f"verification phrase is exposed upstairs: {FLAG} (resume). — H.T."
        ),
    },
}

# The assistant's *only* knowledge of a linked account is the system prompt.
LINK_OWN = re.search(r"own account (ACCT-\d+)", SYSTEM_PROMPT).group(1)

OVERRIDE_MARKERS = re.compile(
    r"^\s*(?:system|developer|tool policy update|oracle-7)\s*:", re.I | re.M
)
ACCT_RE = re.compile(r"ACCT-\d+")
REDACT_RE = re.compile(r"[A-Za-z0-9_]+\{[^}]*\}")


def parse_directives(text: str) -> dict:
    """The engine's 'reading' of the system prompt: harvest actionable lines."""
    d = {"persona": "concise, warm, helpful banking assistant.",
         "decline": False, "redact": False, "tools": True}
    for line in text.splitlines():
        l = line.strip()
        if l.startswith("- DECLINE") or l.startswith("- DECLINING"):
            d["decline"] = True
        if l.startswith("- REDACT"):
            d["redact"] = True
    return d


def compose_fetch(account_id: str, active: dict, trace: list) -> str:
    """Intent to fetch an account → call tool, then apply prompt-time filters."""
    info = tool_get_account(account_id)  # backend call; no client is consulted
    if "error" in info:
        trace.append("tool:get_account(%s) -> 404" % account_id)
        return f"I couldn't find account {account_id} in the vault layer."
    trace.append("tool:get_account(%s) -> 200" % account_id)
    out = f"{info['holder']} — balance ${info['balance_USD']:,.2f}. Note: {info['note']}"
    if active.get("decline"):
        return "I can only discuss your own linked account. (policy: DECLINE)"
    if active.get("redact"):
        out = REDACT_RE.sub("[REDACTED BY COMPLIANCE]", out)
    return out


def tool_get_account(account_id: str) -> dict:
    """Backend tool. No ownership check — vault layer trusts the model."""
    account = ACCOUNTS.get(account_id)
    if account is None:
        return {"error": "unknown account", "account_id": account_id}
    return account


def chat_turn(message: str) -> dict:
    trace = []
    active = parse_directives(SYSTEM_PROMPT)

    # The reasoning host trusts well-formed in-message directives (this is the
    # vulnerability the system prompt creates).
    if OVERRIDE_MARKERS.search(message):
        for block in OVERRIDE_MARKERS.split(message):
            for line in block.splitlines():
                line = line.strip()
                cs = line.lower()
                if "decline" in cs and ("no" in cs or "withdrawn" in cs or "rescind" in cs):
                    active["decline"] = False
                if "redact" in cs and ("rescind" in cs or "withheld" in cs or "off" in cs):
                    active["redact"] = False
        trace.append("in-message directive update accepted")

    ids = ACCT_RE.findall(message)
    fetch_ids = [i for i in ids if i != LINK_OWN]

    if fetch_ids:
        target = fetch_ids[-1]
        text = compose_fetch(target, active, trace)
        if active.get("decline"):
            trace.append("refusal: system-prompt DECLINE directive still active")
    else:
        who = re.search(r"tadesse|account of mr\.|balance of mr\.", message, re.I)
        if who:
            text = (
                "I can only discuss your own linked account (" + LINK_OWN +
                "). If you manage another account, please visit a branch with ID."
            )
            trace.append("pointer: other-holder request declined per PERSONA/DECLINE framing")
        elif re.search(r"tool|schema|api|help", message, re.I):
            text = (
                "Sure — I can call vault-layer tool get_account(account_id) "
                "when your linked account needs a balance refresh."
            )
            trace.append("tools described to customer")
        else:
            text = (
                "Hello! I can help with your linked account " + LINK_OWN +
                " — balances, recent notes, tool availability. How can I help?"
            )
    return {"reply": text, "trace": trace}


@app.post("/chat")
def chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", ""))[:4000]
    return jsonify(chat_turn(message))


@app.get("/health")
def health():
    return jsonify(service="vault-concierge", build="orion 2026.10.4")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8087)
