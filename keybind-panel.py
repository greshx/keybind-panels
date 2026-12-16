#!/usr/bin/python3 -I
"""Keybind panels: slide-in, read-only lists of your KDE and Konsole shortcuts.

  keybind-panel.py [system]         open or close the system panel
  keybind-panel.py terminal         open or close the terminal panel
  keybind-panel.py --list           print every assigned KDE shortcut and its ID
  keybind-panel.py --list terminal  the same for Konsole

System keys come from KDE's own shortcut service. Terminal keys come from
Konsole's built-in defaults plus the files where it saves your changes.
This never reads keystrokes, changes a shortcut, runs a command from a config
file, or uses the network.
"""
import configparser
import fcntl
import json
import os
import re
import socket
import subprocess
import sys
import threading
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
DATA_HOME = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
PANELS = {"system": "config.toml", "terminal": "terminal.toml"}

# name: (default, lowest, highest)
NUMBERS = {
    "width": (0.22, 0.1, 0.9),
    "height": (0.5, 0.1, 1.0),
    "opacity": (0.8, 0.1, 1.0),
    "slide_ms": (150, 0, 2000),
    "font_size": (14, 8, 40),
}
COLORS = {"background": "#0f1217", "key_color": "#f5a55c", "text_color": "#ffffff"}


# ---------- System shortcuts, from KDE ----------

def busctl(path, interface, method):
    """Call one read-only method on KDE's shortcut service."""
    done = subprocess.run(
        ["/usr/bin/busctl", "--user", "--json=short", "--timeout=3", "call",
         "org.kde.kglobalaccel", path, interface, method],
        capture_output=True, text=True, timeout=5)
    if done.returncode:
        raise RuntimeError(done.stderr.strip() or "KDE's shortcut service did not answer")
    return json.loads(done.stdout)["data"][0]


def read_system():
    """Return {id: {label, keys, changed}} for every KDE shortcut that has a key."""
    paths = busctl("/kglobalaccel", "org.kde.KGlobalAccel", "allComponents")
    with ThreadPoolExecutor(8) as pool:
        parts = list(pool.map(
            lambda p: busctl(p, "org.kde.kglobalaccel.Component", "allShortcutInfos"), paths))
    found = {}
    for action, label, component, component_label, _, _, keys, defaults in (s for p in parts for s in p):
        keys = [k for k in keys if k]
        if not keys:
            continue
        if action == "_launch":
            label = f"Open {label or component_label}"
        found[f"{component}/{action}"] = {
            "label": label or action,
            "keys": key_names(keys),
            "changed": keys != [k for k in defaults if k],
        }
    return found


def key_names(codes):
    """Turn KDE's key numbers into text, Meta combinations first."""
    from PyQt6.QtGui import QKeySequence
    portable = QKeySequence.SequenceFormat.PortableText
    names = [QKeySequence(code).toString(portable) for code in codes]
    names = [re.sub(r"\+Backtab$", "+Tab", name) for name in names if name]
    return sorted(names, key=lambda name: not name.startswith("Meta"))


# ---------- Terminal shortcuts, from Konsole ----------

def konsole_defaults():
    """Konsole's built-in keys. They live inside the program, so they are copied here."""
    with open(HERE / "konsole-defaults.toml", "rb") as file:
        return {i: (label, split_keys(keys)) for i, (label, keys) in tomllib.load(file).items()}


def split_keys(text):
    return [key.strip() for key in text.split("; ") if key.strip() and key.strip() != "none"]


def ini_value(path, section, name, fallback):
    ini = configparser.ConfigParser(interpolation=None, strict=False, delimiters=("=",))
    ini.optionxform = str
    try:
        ini.read(path, encoding="utf-8")
    except configparser.Error:
        return fallback
    return ini.get(section, name, fallback=fallback)


def saved_keys(path, scheme):
    """Return {id: keys} from one of KDE's shortcut files, or {} if there is none."""
    if not path.is_file():
        return {}
    def is_tag(element, name):
        return element.tag.rsplit("}", 1)[-1].lower() == name
    for block in ElementTree.parse(path).getroot():
        if is_tag(block, "actionproperties") and block.get("scheme", "Default") == scheme:
            return {a.get("name"): split_keys(a.get("shortcut")) for a in block
                    if is_tag(a, "action") and a.get("name") and a.get("shortcut") is not None}
    return {}


def read_terminal():
    """Return {id: {label, keys, changed}} for every Konsole shortcut that has a key."""
    defaults = konsole_defaults()
    keys = {i: list(k) for i, (_, k) in defaults.items()}
    scheme = ini_value(CONFIG_HOME / "konsolerc", "Shortcut Schemes", "Current Scheme", "Default")
    if scheme != "Default" and "/" not in scheme:
        # A named scheme replaces the defaults instead of adding to them.
        for folder in (DATA_HOME, Path("/usr/local/share"), Path("/usr/share")):
            path = folder / "konsole/shortcuts" / scheme
            if path.is_file():
                keys = saved_keys(path, "Default")
                break
    for name in ("sessionui.rc", "konsoleui.rc"):
        keys |= saved_keys(DATA_HOME / "kxmlgui5/konsole" / name, scheme)
    found = {}
    for ident, names in keys.items():
        label, default = defaults.get(ident, (re.sub(r"[-_]", " ", ident).capitalize(), []))
        if names:
            found[ident] = {"label": label, "keys": names, "changed": names != default}
    return found


READERS = {"system": read_system, "terminal": read_terminal}


# ---------- Config ----------

def read_toml(name):
    path = CONFIG_HOME / "keybind-panel" / name
    try:
        with open(path if path.exists() else HERE / name, "rb") as file:
            return tomllib.load(file)
    except ValueError as error:
        raise ValueError(f"There is a problem in {name}:\n{error}") from None


def load_look():
    """The look of both panels, from [panel] in config.toml."""
    config = read_toml("config.toml")
    panel = config.get("panel", {})
    look = {}
    for name, (default, low, high) in NUMBERS.items():
        value = panel.get(name, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a number")
        look[name] = min(max(value, low), high)
    for name, default in COLORS.items():
        value = panel.get(name, default)
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(value)):
            raise ValueError(f'{name} must look like "#f5a55c"')
        look[name] = value
    italic = panel.get("italic", [])
    if not isinstance(italic, list):
        raise ValueError('italic must be a list, like ["editkeys"]')
    return look | {"italic": [str(text) for text in italic]}


def load_choices(name):
    """Which shortcuts to show, from the panel's own file."""
    config = read_toml(name)
    panel = config.get("panel", {})
    unlisted = panel.get("unlisted", "changed")
    if unlisted not in ("changed", "all", "none"):
        raise ValueError('unlisted must be "changed", "all" or "none"')
    groups = config.get("groups", {})
    for heading, entries in groups.items():
        if not isinstance(entries, dict) or not all(isinstance(b, str) for b in entries.values()):
            raise ValueError(f'every line in the "{heading}" group must be "id" = "blurb"')
    return unlisted, bool(panel.get("show_alternates", False)), groups, panel.get("hide", [])


def build_rows(shortcuts, unlisted, alternates, groups, hide):
    rows, used = [], set(hide)

    def add(heading, lines):
        if lines:
            rows.append({"heading": heading, "keys": "", "blurb": ""})
            rows.extend({"heading": "", "keys": k, "blurb": b} for k, b in lines)

    def keys_for(item):
        return "  or  ".join(item["keys"] if alternates else item["keys"][:1])

    for heading, entries in groups.items():
        lines = []
        for ident, blurb in entries.items():
            if ident.startswith("text:"):
                lines.append((ident[5:], blurb))
            elif ident in shortcuts and ident not in used:
                used.add(ident)
                lines.append((keys_for(shortcuts[ident]), blurb or shortcuts[ident]["label"]))
        add(heading, lines)

    if unlisted != "none":
        rest = [s for i, s in shortcuts.items()
                if i not in used and (unlisted == "all" or s["changed"])]
        add("Other", sorted(((keys_for(s), s["label"]) for s in rest), key=lambda r: r[1].lower()))
    return rows


def panel_data(name):
    """Everything one panel needs. Problems are shown in the panel itself."""
    look = {key: limits[0] for key, limits in NUMBERS.items()} | COLORS | {"italic": []}
    rows, message = [], ""
    try:
        look = load_look()
        choices = load_choices(PANELS[name])
        rows = build_rows(READERS[name](), *choices)
        if not rows:
            message = f"No assigned shortcuts match {PANELS[name]}."
    except (OSError, RuntimeError, ValueError, KeyError, IndexError,
            ElementTree.ParseError, subprocess.SubprocessError) as error:
        message = f"Could not load this panel.\n\n{error}"
    return look, {"rows": rows, "message": message}


# ---------- Open and close ----------

def runtime_dir():
    path = os.environ.get("XDG_RUNTIME_DIR", "")
    if not path or os.stat(path).st_uid != os.getuid():
        sys.exit("XDG_RUNTIME_DIR is not set to your own runtime folder.")
    return Path(path)


def print_list(name):
    for ident, item in sorted(READERS[name]().items()):
        mark = "  (changed)" if item["changed"] else ""
        print(f'"{ident}" = "{item["label"]}"   # {", ".join(item["keys"])}{mark}')


def main():
    args = sys.argv[1:]
    listing = args[:1] == ["--list"]
    name = (args[1:] if listing else args) or ["system"]
    if len(name) != 1 or name[0] not in PANELS:
        sys.exit(__doc__)
    name = name[0]
    if listing:
        return print_list(name)

    # If a panel is already on screen, pass the request to it and stop here.
    address = str(runtime_dir() / "keybind-panel.sock")
    with socket.socket(socket.AF_UNIX) as client:
        try:
            client.connect(address)
            client.sendall(name.encode())
            return
        except OSError:
            pass

    lock = open(runtime_dir() / "keybind-panel.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return  # another copy is starting at this moment

    # Listen right away, so a key pressed while this starts is not lost.
    Path(address).unlink(missing_ok=True)
    server = socket.socket(socket.AF_UNIX)
    server.bind(address)
    os.chmod(address, 0o600)
    server.listen(4)
    server.setblocking(False)

    first = {}
    from PyQt6.QtGui import QGuiApplication, QRegion
    reader = threading.Thread(target=lambda: first.update(data=panel_data(name)))
    reader.start()
    from PyQt6.QtCore import QSocketNotifier, QUrl
    from PyQt6.QtQml import QQmlApplicationEngine

    os.environ["QT_QPA_PLATFORM"] = "wayland"
    os.environ["QT_WAYLAND_SHELL_INTEGRATION"] = "layer-shell"
    app = QGuiApplication(["keybind-panel"])
    app.setDesktopFileName("keybind-panel")
    reader.join()

    look, data = first["data"]
    contents = {name: data}
    order = [name]  # open panels, oldest first

    engine = QQmlApplicationEngine()
    engine.setInitialProperties({"look": look, "contents": contents, "order": order})
    engine.load(QUrl.fromLocalFile(str(HERE / "Panel.qml")))
    if not engine.rootObjects():
        Path(address).unlink(missing_ok=True)
        sys.exit("The panel window could not be loaded.")
    window = engine.rootObjects()[0]

    def let_clicks_through():
        """Only the panels take the mouse. The rest of the strip is click-through."""
        region = QRegion(0, 0, 1, 1)  # an empty region would mean "everywhere"
        for area in window.property("areas").toVariant():
            region += QRegion(0, int(area["y"]), window.width(), int(area["height"]))
        window.setMask(region)

    window.areasChanged.connect(let_clicks_through)
    let_clicks_through()

    def toggle():
        try:
            client, _ = server.accept()
            with client:
                client.settimeout(0.5)
                wanted = client.recv(16).decode(errors="replace")
        except OSError:
            return
        if wanted not in PANELS:
            return
        if wanted in order:
            order.remove(wanted)
        else:
            new_look, contents[wanted] = panel_data(wanted)
            window.setProperty("look", new_look)
            window.setProperty("contents", dict(contents))
            order.append(wanted)
        window.setProperty("order", list(order))

    notifier = QSocketNotifier(server.fileno(), QSocketNotifier.Type.Read)
    notifier.activated.connect(toggle)
    code = app.exec()
    Path(address).unlink(missing_ok=True)
    del engine
    sys.exit(code)


if __name__ == "__main__":
    main()
