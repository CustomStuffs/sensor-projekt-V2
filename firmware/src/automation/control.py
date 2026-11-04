"""Relay control: apply a server command, then the schedule, then the sensor rules.

Priority per relay: manual server command > time schedule > sensor threshold rules.
A command for one relay does not stop the automation of the other relay.
Commands, slots and rules carry an optional "relay": 1 | 2 (default 1).

The always-online loop in main.py calls run_command / run_schedule / run_rules on their
own (commands as they arrive, the schedule every loop, rules after each reading);
handle_relays runs all three once per cycle for the battery (sleep) loop.
"""

from automation.rules import evaluate, evaluate_schedule, relay_of
from automation import remote

RELAY_ACTIONS = ("relay_on", "relay_off")


def run_command(cmd, relays, hw, cfg):
    """Carry out one server command. Returns the result dict sent back with the ack."""
    action = cmd.get("action")
    if action not in RELAY_ACTIONS:
        return remote.run(cmd, hw, cfg)
    n = relay_of(cmd)
    relay = relays.get(n)
    if relay is None:
        print("command for unknown relay", n, "- ignored, acked")
        return {"ok": False, "error": "unknown relay %s" % n}
    if action == "relay_on":
        relay.on(cmd.get("duration_s") or 60)
    else:
        relay.off()
    return {"ok": True}


def run_schedule(relays, reading, cfg, current_ts, skip=()):
    """Switch on every relay whose schedule slot is due. Returns the set of relays switched."""
    scheduled = set()
    for hit in evaluate_schedule(cfg.get("relay_schedule", []), reading, current_ts,
                                 cfg.get("utc_offset_s", 0)):
        n = hit["relay"]
        if n in relays and n not in skip:
            relays[n].on(hit["duration_s"])
            scheduled.add(n)
    return scheduled


def run_rules(relays, reading, cfg, skip=()):
    """Sensor threshold rules — relay_off checked first inside evaluate()."""
    for n, relay in relays.items():
        if n in skip:
            continue
        rule = evaluate(cfg.get("relay_rules", []), reading, relay=n)
        if rule:
            if rule["action"] == "relay_on":
                relay.on(rule["duration_s"])
            elif rule["action"] == "relay_off":
                relay.off()


def handle_relays(commands, relays, reading, cfg, hw=None):
    """
    relays: {relay number: Relay}. Returns (command id, result) for the executed command
    (to ack on the next upload), or (None, None) if no server command ran this cycle.
    """
    ack_id = result = None
    commanded = set()

    # Manual override from the server (one command per cycle, acked next cycle)
    if commands:
        cmd = commands[0]
        ack_id = cmd.get("id")
        result = run_command(cmd, relays, hw, cfg)
        if cmd.get("action") in RELAY_ACTIONS and relay_of(cmd) in relays:
            commanded.add(relay_of(cmd))

    scheduled = run_schedule(relays, reading, cfg, reading.get("ts", 0), skip=commanded)
    run_rules(relays, reading, cfg, skip=commanded | scheduled)
    return ack_id, result
