"""Offline reference for one conversation. Run with Python 3.9+."""
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class State:
    rev: int = 0
    uid: str = ""
    owner: str = ""
    phase: str = "idle"
    position_ms: int = 0
    gesture: str = "idle"


def step(s, uid, event, *, owner="", ms=None, gesture=""):
    if event == "start":
        if uid == s.uid or not owner:
            return s
        return State(s.rev + 1, uid, owner, "playing")
    if uid != s.uid or s.phase != "playing":
        return s
    if event == "clock" and owner == s.owner and ms is not None and ms > s.position_ms:
        return replace(s, rev=s.rev + 1, position_ms=ms)
    if event == "gesture" and gesture in {"wave", "idle"} and gesture != s.gesture:
        return replace(s, rev=s.rev + 1, gesture=gesture)
    if event == "cancel" or (event == "ended" and owner == s.owner):
        return State(s.rev + 1, uid)
    return s


def receive(local, snapshot):
    # A snapshot replaces the entire state, so revision gaps are safe.
    return snapshot if snapshot.rev > local.rev else local


def audible(s, device):
    return s.owner == device and s.phase == "playing"


def main():
    state = State()
    seen = set()

    def send(command_id, uid, event, **args):
        nonlocal state
        if command_id not in seen:
            seen.add(command_id)
            state = step(state, uid, event, **args)
        return state

    first = send("1", "u1", "start", owner="mac")
    assert audible(first, "mac") and not audible(first, "phone")
    assert send("1", "u1", "start", owner="mac") == first
    assert send("2", "u1", "clock", owner="phone", ms=900) == first
    ticking = send("3", "u1", "clock", owner="mac", ms=400)
    waving = send("4", "u1", "gesture", gesture="wave")
    assert waving.gesture == "wave" and waving.position_ms == 400
    assert audible(waving, "mac") and receive(waving, ticking) == waving
    assert send("5", "u1", "clock", owner="mac", ms=200) == waving
    stopped = send("6", "u1", "cancel")
    assert not audible(stopped, "mac") and stopped.gesture == "idle"
    assert send("1", "u1", "start", owner="mac") == stopped
    assert receive(stopped, waving) == stopped
    new = send("7", "u2", "start", owner="phone")
    assert send("8", "u1", "ended", owner="mac") == new
    assert receive(first, new) == new and audible(new, "phone")
    assert not audible(new, "mac")
    print("PASS | single owner, retry, clock, gesture, cancel, late event, reconnect")


if __name__ == "__main__":
    main()
