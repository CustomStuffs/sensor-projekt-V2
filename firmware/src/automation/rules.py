"""Relay rule evaluation: sensor threshold rules and time-based daily schedule.

Rules and schedule slots may carry "relay": 1 | 2 (which on-board relay they drive);
without it they apply to relay 1, so older configs and schedules keep working.
"""

import time

_OPS = {
    "<":  lambda a, b: a < b,
    ">":  lambda a, b: a > b,
    "<=": lambda a, b: a <= b,
    ">=": lambda a, b: a >= b,
    "==": lambda a, b: a == b,
}

_DAY_MAP = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}

# Last-fired unix timestamp per slot (relay|time|days) to avoid double-firing; keyed by
# content, not list position, so an edited schedule doesn't inherit another slot's state.
_last_fired = {}

# Before the first POST /api/time the RTC is still at its 2021 boot default.
_CLOCK_SYNCED_TS = 1_700_000_000


def relay_of(item):
    """Relay number an action/rule/slot targets (default 1)."""
    return item.get("relay", 1)


def evaluate(rules, reading, relay=1):
    """
    Check the sensor threshold rules for one relay against the latest reading dict.
    Returns the first matching rule dict or None.
    Rule shape: { "sensor", "op", "value", "action", "duration_s", "relay"? }
    relay_off rules are checked before relay_on so an upper bound always wins.
    """
    rules = [r for r in rules if relay_of(r) == relay]
    off_rules = [r for r in rules if r.get("action") == "relay_off"]
    on_rules  = [r for r in rules if r.get("action") != "relay_off"]

    for rule in off_rules + on_rules:
        val = reading.get(rule["sensor"])
        if val is None:
            continue
        op_fn = _OPS.get(rule["op"])
        if op_fn and op_fn(val, rule["value"]):
            return rule
    return None


def evaluate_schedule(schedule, reading, current_ts, utc_offset_s=0):
    """
    Check each time-based schedule entry against the current time.
    Fires on the first cycle after the scheduled time (within a 29-minute window).
    Slot times are local: device clock (UTC) + utc_offset_s from POST /api/time.
    Nothing fires while the clock is unsynced.
    Returns a list of {"relay": n, "action": "relay_on", "duration_s": N}, at most one per
    relay (the first due slot wins; a later one for the same relay stays due next cycle).

    Slot shape: { "time": "HH:MM", "duration_s": int, "days": [...], "skip_if": {sensor, op, value} | null,
                  "relay": 1 | 2 (optional, default 1) }
    """
    fired = {}
    if current_ts < _CLOCK_SYNCED_TS:
        return []
    lt = time.localtime(current_ts + utc_offset_s)
    current_min = lt[3] * 60 + lt[4]
    weekday = lt[6]

    for slot in schedule:
        relay = relay_of(slot)
        if relay in fired:
            continue

        # Day-of-week check
        allowed_days = [_DAY_MAP[d] for d in slot.get("days", list(_DAY_MAP.keys()))]
        if weekday not in allowed_days:
            continue

        # Time window: fire on the first cycle in the 29 minutes after scheduled time
        h, m = slot["time"].split(":")
        sched_min = int(h) * 60 + int(m)
        delta = current_min - sched_min
        if delta < 0 or delta >= 29:
            continue

        # Avoid double-firing within the same window (window starts at hh:mm:00)
        window_start_ts = current_ts - delta * 60 - lt[5]
        key = "%s|%s|%s" % (relay, slot["time"], ",".join(slot.get("days") or ()))
        if _last_fired.get(key, 0) >= window_start_ts:
            continue

        # Sensor condition: skip if condition is met
        skip_if = slot.get("skip_if")
        if skip_if:
            val = reading.get(skip_if["sensor"])
            op_fn = _OPS.get(skip_if["op"])
            if val is not None and op_fn and op_fn(val, skip_if["value"]):
                continue

        _last_fired[key] = current_ts
        fired[relay] = {"relay": relay, "action": "relay_on", "duration_s": slot["duration_s"]}

    return list(fired.values())
