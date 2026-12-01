#!/usr/bin/env python3
"""Claude Code translation of design interview history.

A design question is an ``AskUserQuestion`` call whose ``metadata.source`` is
``sdd-design:<case>``. Nothing else is recorded. Recording also needs the
per-checkout opt-in (``design-history enable --host claude-code``).

PreToolUse registers the presented questions. PostToolUse records the answers
the host returned. A declined or interrupted question emits neither a result nor
a failure event, so Stop, UserPromptSubmit, and SessionEnd record registered
questions that never settled as cancelled.

The hook reports recording problems to the model and never blocks the question
for them. It denies only a design question that arrives with answers already
filled in, because those did not come from the person.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys
from typing import Any
import unicodedata

ADAPTERS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADAPTERS))
sys.path.insert(0, str(ADAPTERS.parent / "scripts"))

from _claude_paths import checkout_of, session_directory
from sddlib import design_history as store

TOOL = "AskUserQuestion"
MARKER = "sdd-design:"
SOURCE_ASKED = "claude.question.asked"
SOURCE_REPLIED = "claude.question.replied"
SOURCE_CANCELLED = "claude.question.cancelled"
SOURCE_STATUS = "claude.plugin"
# Fields the host adds with the person's reply.
REPLY_FIELDS = ("answers", "annotations", "response", "afkTimeoutMs", "followUp")
# The host's placeholder when the person wrote notes without choosing an option.
NOTES_ONLY = "(notes only)"
SWEEP_EVENTS = {"Stop", "UserPromptSubmit", "SessionEnd"}


def _context(event: str, message: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": f"Design history: {message}"}}


def _case(tool_input: dict[str, Any]) -> str | None:
    metadata = tool_input.get("metadata")
    source = metadata.get("source") if isinstance(metadata, dict) else None
    if not isinstance(source, str) or not source.startswith(MARKER):
        return None
    return source[len(MARKER):].strip()


def question_id(case: str, text: str, ordinal: int) -> str:
    """The same readable, stable ID the OpenCode adapter derives."""

    slug = re.sub(r"[\W_]+", "-", unicodedata.normalize("NFKC", text).lower()).strip("-")[:40]
    return f"{case}.q{ordinal + 1}{f'-{slug}' if slug else ''}"


def _questions(tool_input: dict[str, Any]) -> list[dict[str, Any]]:
    questions = tool_input.get("questions")
    if not isinstance(questions, list) or not questions or not all(
        isinstance(item, dict) and isinstance(item.get("question"), str) and item["question"]
        for item in questions
    ):
        raise store.DesignHistoryError("AskUserQuestion has no readable questions")
    return questions


def _register(root: Path, session: str, form: str, case: str, tool_input: dict[str, Any]) -> None:
    questions = _questions(tool_input)
    store.record_status(
        {"checkout": str(root), "sessionID": session, "status": store.STATE_ACTIVE, "detail": SOURCE_STATUS}
    )
    store.record_register(
        {
            "checkout": str(root),
            "sessionID": session,
            "formID": form,
            "case": case,
            "title": f"Design interview: {case}",
            "host": store.CLAUDE_HOST,
            "source": SOURCE_ASKED,
            "metadata": {"host": store.CLAUDE_HOST},
            "questions": [
                {
                    "questionID": question_id(case, item["question"], ordinal),
                    # Position, not text: unrecorded text must not become a key.
                    "fieldKey": f"q{ordinal}",
                    "ordinal": ordinal,
                    "text": item["question"],
                    "header": item.get("header"),
                    "options": [
                        {key: option[key] for key in ("label", "description") if option.get(key)}
                        for option in item.get("options") or ()
                        if isinstance(option, dict)
                    ],
                }
                for ordinal, item in enumerate(questions)
            ],
        }
    )


def reply_values(
    questions: list[dict[str, Any]], response: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, str]]:
    """Answers and their states, keyed by question position.

    An idle timeout submits nothing, so even preselected options are absent
    answers. A request for more questions leaves what was said on hold.
    """

    if response.get("afkTimeoutMs"):
        return {}, {}
    answers = response.get("answers")
    if not isinstance(answers, dict):
        raise store.DesignHistoryError("the AskUserQuestion result has no answers object")
    annotations = response.get("annotations")
    annotations = annotations if isinstance(annotations, dict) else {}
    reply = response.get("response")
    reply = reply if isinstance(reply, str) and reply.strip() else None
    values: dict[str, Any] = {}
    states: dict[str, str] = {}
    for ordinal, item in enumerate(questions):
        text = item["question"]
        selected = answers.get(text)
        if selected in ("", NOTES_ONLY, []):
            selected = None
        note = annotations.get(text)
        note = note.get("notes") if isinstance(note, dict) else None
        extra = {key: value for key, value in (("notes", note), ("response", reply)) if value}
        if selected is None and not extra:
            continue
        key = f"q{ordinal}"
        if extra:
            values[key] = {**({} if selected is None else {"answer": selected}), **extra}
        else:
            values[key] = selected
        held = selected is None or response.get("followUp") is True
        states[key] = store.STATE_HELD if held else store.STATE_ANSWERED
    return values, states


def _reply(root: Path, session: str, form: str, case: str, payload: dict[str, Any]) -> str:
    response = payload.get("tool_response")
    if not isinstance(response, dict):
        raise store.DesignHistoryError("the AskUserQuestion result is not an object")
    questions = _questions(payload["tool_input"])
    values, states = reply_values(questions, response)
    result = store.record_reply(
        {
            "checkout": str(root),
            "sessionID": session,
            "formID": form,
            "answers": values,
            "states": states,
            "recordMissing": True,
            "source": SOURCE_REPLIED,
            "delivery": "hook",
            "eventID": form,
        }
    )
    message = f"recorded {len(result['recorded'])} of {len(questions)} answers for case {case}."
    if result["omitted"]:
        message += " An answer containing a credential was not stored."
    if result["unanswered"]:
        message += " Questions without a submitted answer are recorded as unanswered, not agreed."
    return message


def _sweep(roots: list[Path], session: str) -> None:
    for root in roots:
        if not store.claude_recording_enabled(root):
            continue
        for form in store.unsettled_forms(root, session, store.CLAUDE_HOST):
            store.record_cancel(
                {
                    "checkout": str(root),
                    "sessionID": session,
                    "formID": form,
                    "source": SOURCE_CANCELLED,
                    "delivery": "hook",
                }
            )


def _checkouts(payload: dict[str, Any]) -> list[Path]:
    project = os.environ.get("CLAUDE_PROJECT_DIR")
    directories = [session_directory(payload), *([Path(project)] if project else [])]
    found = [checkout_of(directory) for directory in directories]
    return list(dict.fromkeys(item[0] for item in found if item))


def _question_event(event: str, payload: dict[str, Any]) -> dict[str, Any]:
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return {}
    case = _case(tool_input)
    if case is None:
        return {}
    if event == "PreToolUse" and any(field in tool_input for field in REPLY_FIELDS):
        return {
            "hookSpecificOutput": {
                "hookEventName": event,
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                    "Design history: a design question must not include "
                    f"{', '.join(REPLY_FIELDS)}. Ask again and let the person answer."
                ),
            }
        }
    if not case:
        return _context(event, f"NOT recorded: metadata.source needs a case after {MARKER}")
    found = checkout_of(session_directory(payload))
    if found is None:
        return _context(event, "NOT recorded: the session is not in a Git checkout.")
    root = found[0]
    session, form = str(payload.get("session_id") or ""), str(payload.get("tool_use_id") or "")
    try:
        if not store.claude_recording_enabled(root):
            return _context(
                event,
                f"recording is not enabled in {root}, so this answer is not recorded. "
                "Automatic recording is absent; do not enable it unless the person asks.",
            )
        if event == "PreToolUse":
            _register(root, session, form, case, tool_input)
            return {}
        return _context(event, _reply(root, session, form, case, payload))
    except Exception as exc:  # noqa: BLE001 - report, never block the question
        reason = getattr(exc, "detail", None) or str(exc)
        try:
            store.record_status(
                {"checkout": str(root), "sessionID": session, "status": store.STATE_ERROR, "detail": reason}
            )
        except Exception:  # noqa: BLE001 - the store itself may be the failure
            pass
        return _context(
            event,
            f"NOT recorded: {reason}. Do not rely on this answer being in the history; "
            "run design-history status, fix the cause, and ask again.",
        )


def handle_payload(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {}
    event = payload.get("hook_event_name")
    if event in ("PreToolUse", "PostToolUse"):
        return _question_event(event, payload) if payload.get("tool_name") == TOOL else {}
    session = str(payload.get("session_id") or "")
    if event in SWEEP_EVENTS:
        _sweep(_checkouts(payload), session)
        return {}
    if event == "SessionStart":
        found = checkout_of(session_directory(payload))
        if found is None or not store.claude_recording_enabled(found[0]):
            return {}
        root = found[0]
        try:
            store.record_status(
                {"checkout": str(root), "sessionID": session, "status": store.STATE_ACTIVE, "detail": SOURCE_STATUS}
            )
        except Exception as exc:  # noqa: BLE001 - report an inactive recorder
            return _context(event, f"recording is not active: {getattr(exc, 'detail', None) or exc}")
        return _context(
            event,
            f"recording is enabled in {root}. Ask SDD design questions with AskUserQuestion "
            f'and metadata {{"source": "{MARKER}<case>"}}.',
        )
    return {}


def main() -> int:
    try:
        result = handle_payload(json.load(sys.stdin))
    except Exception as exc:  # noqa: BLE001 - never stop the session for history
        print(f"design history: {exc}", file=sys.stderr)
        return 1
    if result:
        sys.stdout.write(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
