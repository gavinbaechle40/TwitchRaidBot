from __future__ import annotations

from datetime import datetime
from pathlib import Path
import json
import threading
import uuid


SESSION_PATH = Path("session.json")
LOCK = threading.RLock()


def empty_session() -> dict:
    return {
        "session_name": "",
        "started_at": None,
        "starting_koen": None,
        "current_koen": None,
        "starting_stash": None,
        "current_stash": None,
        "reds": 0,
        "raids": [],
        "last_message": "Ready",
        "last_error": None,
    }


def load_session() -> dict:
    with LOCK:
        if not SESSION_PATH.exists():
            session = empty_session()
            save_session(session)
            return session
        return json.loads(SESSION_PATH.read_text(encoding="utf-8"))


def save_session(session: dict) -> None:
    with LOCK:
        temp = SESSION_PATH.with_suffix(".tmp")
        temp.write_text(json.dumps(session, indent=2), encoding="utf-8")
        temp.replace(SESSION_PATH)


def start_new_session(
    name: str,
    starting_koen: int | None,
    starting_stash: int | None,
) -> dict:
    session = empty_session()
    session["session_name"] = name.strip() or datetime.now().strftime("%Y-%m-%d Session")
    session["started_at"] = datetime.now().astimezone().isoformat()
    session["starting_koen"] = starting_koen
    session["current_koen"] = starting_koen
    session["starting_stash"] = starting_stash
    session["current_stash"] = starting_stash
    session["last_message"] = "New session started"
    save_session(session)
    return session


def set_money_value(field: str, value: int) -> dict:
    if field not in {"koen", "stash"}:
        raise ValueError("field must be 'koen' or 'stash'")

    session = load_session()
    current_key = f"current_{field}"
    starting_key = f"starting_{field}"

    if session.get(starting_key) is None:
        session[starting_key] = value

    session[current_key] = value
    session["last_message"] = f"{field.title()} updated to {value:,}"
    session["last_error"] = None
    save_session(session)
    return session


def add_raid(result: str, operator_kills: int, confidence: dict | None = None) -> dict:
    if result not in {"extracted", "failed"}:
        raise ValueError("result must be extracted or failed")
    if operator_kills < 0 or operator_kills > 200:
        raise ValueError("operator_kills is outside the accepted range")

    session = load_session()
    session["raids"].append(
        {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now().astimezone().isoformat(),
            "result": result,
            "operator_kills": operator_kills,
            "confidence": confidence or {},
        }
    )
    session["last_message"] = (
        f"Raid recorded: {result}, {operator_kills} operator kills"
    )
    session["last_error"] = None
    save_session(session)
    return session


def undo_last_raid() -> dict:
    session = load_session()
    if session["raids"]:
        removed = session["raids"].pop()
        session["last_message"] = (
            f"Removed last raid: {removed['result']}, "
            f"{removed['operator_kills']} operator kills"
        )
    else:
        session["last_message"] = "No raids to remove"
    save_session(session)
    return session


def update_raid(raid_id: str, result: str, operator_kills: int) -> dict:
    session = load_session()
    found = False

    for raid in session["raids"]:
        if raid["id"] == raid_id:
            raid["result"] = result
            raid["operator_kills"] = operator_kills
            found = True
            break

    if not found:
        raise KeyError("Raid not found")

    session["last_message"] = "Raid corrected"
    save_session(session)
    return session


def delete_raid(raid_id: str) -> dict:
    session = load_session()
    before = len(session["raids"])
    session["raids"] = [r for r in session["raids"] if r["id"] != raid_id]
    if len(session["raids"]) == before:
        raise KeyError("Raid not found")
    session["last_message"] = "Raid deleted"
    save_session(session)
    return session


def change_reds(delta: int) -> dict:
    session = load_session()
    session["reds"] = max(0, int(session.get("reds", 0)) + delta)
    session["last_message"] = f"Reds set to {session['reds']}"
    save_session(session)
    return session


def set_reds(value: int) -> dict:
    session = load_session()
    session["reds"] = max(0, value)
    session["last_message"] = f"Reds set to {session['reds']}"
    save_session(session)
    return session


def set_error(message: str) -> None:
    session = load_session()
    session["last_error"] = message
    save_session(session)


def totals(session: dict | None = None) -> dict:
    session = session or load_session()
    raids = session.get("raids", [])
    extracted = sum(1 for raid in raids if raid.get("result") == "extracted")
    operator_kills = sum(int(raid.get("operator_kills", 0)) for raid in raids)
    total_raids = len(raids)

    starting_koen = session.get("starting_koen")
    current_koen = session.get("current_koen")
    starting_stash = session.get("starting_stash")
    current_stash = session.get("current_stash")

    koen_change = (
        current_koen - starting_koen
        if isinstance(current_koen, int) and isinstance(starting_koen, int)
        else None
    )

    stash_change = (
        current_stash - starting_stash
        if isinstance(current_stash, int) and isinstance(starting_stash, int)
        else None
    )

    return {
        **session,
        "total_raids": total_raids,
        "extracted_raids": extracted,
        "operator_kills": operator_kills,
        "extraction_rate": round((extracted / total_raids * 100), 1)
        if total_raids
        else 0.0,
        "koen_change": koen_change,
        "stash_change": stash_change,
    }
