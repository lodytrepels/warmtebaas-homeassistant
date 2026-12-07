"""Expliciete mapping van WarmteBaas-toestand naar Home Assistant-begrippen (zonder HA-imports, dus los testbaar).

Afspraak (zie docs/BEHEER.md (Home Assistant)):
* De systeemmodus (verwarmen/koelen) is CENTRAAL en wordt alleen via de modus-voorkeur-entiteit bediend. Een ruimte-climate kan hem niet wisselen:
  `hvac_modes` toont alleen de huidige effectieve modus (en 'off' tijdens pauze); `set_hvac_mode` wordt geweigerd.
* Doel instellen = tijdelijk ruimtedoel in WarmteBaas (tot het volgende programmablok of 23:00); 'Hervat programma' is een aparte knop.
* Geen tweede thermostaatregeling in HA: deze integratie stuurt nooit direct naar Dingtian, MQTT of DeWarmte.
"""

from __future__ import annotations

from typing import Any

PREFERENCES = ["auto", "heat", "cool"]
BAD_TEMPERATURE = ("lost", "missing")


def paused(system: dict) -> bool:
    """'Gepauzeerd' pas als WarmteBaas dat bevestigt; tijdens afbouw ('pausing') blijft de modus zichtbaar."""
    return system["pause"]["status"] == "paused"


def hvac_modes(system: dict) -> list[str]:
    modes = [system["effective_mode"]]
    if paused(system):
        modes.append("off")
    return modes


def hvac_mode(system: dict) -> str:
    return "off" if paused(system) else system["effective_mode"]


def hvac_action(system: dict, room: dict) -> str:
    if paused(system):
        return "off"
    if room["demand"]["active"] and room["relay_state"]["confirmed"] is True:
        if system["effective_mode"] == "heat":
            return "heating"
        return "cooling" if (system.get("cooling") or {}).get("production", "on") == "on" else "idle"      # koelen alleen bij bevestigde productie; onbekend is niet 'koelt'
    
    return "idle"


def current_temperature(room: dict) -> float | None:
    t = room["temperature"]
    return None if t["quality"] in BAD_TEMPERATURE else t["value"]


def target_temperature(room: dict) -> float | None:
    return room["target"]["value"]


def room_attributes(system: dict, room: dict) -> dict[str, Any]:
    ov = room["overrides"]
    return {
        "warmtebaas_room_id": room["room_id"],
        "target_source": room["target"]["source"],
        "target_valid_until": room["target"]["valid_until"],
        "temporary_target": ov["target"]["value"] if ov["target"] else None,
        "temporary_power": (ov["power"]["on"] if ov["power"] else None),
        "temperature_quality": room["temperature"]["quality"],
        "demand_reason": room["demand"]["reason"],
        "relay_confirmed": room["relay_state"]["confirmed"],
        "valve_state_estimated": room["valve"]["state"],
        "valve_remaining_s_estimated": room["valve"]["remaining_s"],
        "simulation": True,
    }


def system_attributes(overview: dict) -> dict[str, Any]:
    s = overview["system"]
    return {"preference": s["preference"], "effective_mode": s["effective_mode"], "pending_mode": s["pending_mode"],
            "pause_status": s["pause"]["status"], "pause_waiting_for": s["pause"]["waiting_for"], "blocked_reason": s["blocked_reason"],
            "cooling_available": (s.get("cooling") or {}).get("available"), "cooling_production": (s.get("cooling") or {}).get("production"),
            "cooling_requested": (s.get("cooling") or {}).get("requested"), "cooling_blockers": (s.get("cooling") or {}).get("blockers"),
            "simulation": overview["simulation"], "sim_time": overview["sim_time"]}
