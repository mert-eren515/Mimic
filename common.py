import json

from pynput import keyboard, mouse

RECORDING_FILE = "recording.json"
REVERSE = -1  # Repeat value that plays the recording once, backwards
MIN_REPEAT = REVERSE
MAX_REPEAT = 999
MOVE_INTERVAL = 0.01  # save mouse move events every 10ms, otherwise the file gets huge

# fields every event type needs, besides "time" and "type"
EVENT_FIELDS = {
    "move": ("x", "y"),
    "click": ("x", "y", "button", "pressed"),
    "scroll": ("x", "y", "dx", "dy"),
    "key": ("key", "pressed"),
}


def key_name(key):
    """pynput key object -> plain string"""
    if isinstance(key, keyboard.KeyCode) and key.char is not None:
        return key.char
    return str(key).replace("Key.", "")


def key_object(name):
    """plain string -> pynput key object"""
    if len(name) == 1:
        return name
    if name.startswith("<") and name.endswith(">") and name[1:-1].isdigit():
        # keys without a character (e.g. numpad) are saved as "<virtual key code>"
        return keyboard.KeyCode.from_vk(int(name[1:-1]))
    return getattr(keyboard.Key, name, name)


def save_events(events):
    with open(RECORDING_FILE, "w", encoding="utf-8") as f:
        json.dump(events, f, indent=1)


def load_events():
    with open(RECORDING_FILE, encoding="utf-8") as f:
        return json.load(f)


def check_events(events):
    """Raise ValueError (short message) if this is not a playable recording."""
    if not isinstance(events, list):
        raise ValueError("expected a list of events")
    for i, e in enumerate(events):
        if not isinstance(e, dict) or not isinstance(e.get("time"), (int, float)):
            raise ValueError(f"event {i} has no valid time")
        fields = EVENT_FIELDS.get(e.get("type"))
        if fields is None:
            raise ValueError(f"event {i} has an unknown type")
        missing = [name for name in fields if name not in e]
        if missing:
            raise ValueError(f"event {i} is missing {', '.join(missing)}")
        if e["type"] == "click" and e["button"] not in mouse.Button.__members__:
            raise ValueError(f"event {i} has an unknown button")
        if e["type"] == "key" and not isinstance(e["key"], str):
            raise ValueError(f"event {i} has an invalid key")


def reverse_events(events):
    """Mirror the timeline. press/release is flipped so nothing stays held."""
    total = events[-1]["time"]
    out = []
    for e in reversed(events):
        e = dict(e)
        e["time"] = round(total - e["time"], 4)
        if "pressed" in e:
            e["pressed"] = not e["pressed"]
        out.append(e)
    return out
