# Keybind Panel

Two slide-in panels for KDE Plasma that show your keyboard shortcuts, so you can look one up without leaving what you're doing.

- **Meta+/** opens your system shortcuts
- **Ctrl+/** opens your terminal shortcuts (Konsole)

Meta is the Windows key on most keyboards.

<img src="screenshot.png" width="300" alt="Both keybind panels open on the right side of the screen">

## What it does

- Each panel slides in from the right side of the screen. Press the same keys again to close it.
- If you open both, the first one moves to the top half and the second one takes the bottom half. When you close one, the other goes back to the middle.
- The panels stay on top of everything, including fullscreen windows, and you can keep typing in your other window while they're open.
- The shortcuts come from your real KDE and Konsole settings. If you change one, the panel shows the new key the next time you open it.
- You choose which shortcuts show up, what they're called, and how they're grouped.

The panels only display shortcuts. Clicking one doesn't run it.

## What you need

- KDE Plasma 6 on Wayland
- Konsole, if you want the terminal panel
- Python 3.11 or newer
- PyQt6
- layer-shell-qt, which keeps the panels on top

To check that you're on Wayland, run this. It should print `wayland`.

```bash
echo $XDG_SESSION_TYPE
```

## Install

**1. Install the requirements.**

Arch, EndeavourOS and other Arch-based systems:

```bash
sudo pacman -Syu --needed git python-pyqt6 layer-shell-qt
```

Ubuntu-based systems with Plasma 6 (the package names are from Ubuntu 26.04):

```bash
sudo apt install git python3-pyqt6 python3-pyqt6.qtquick qml6-module-org-kde-layershell qml6-module-qtquick-controls
```

On other systems, search your package manager for PyQt6 and layer-shell-qt.

**2. Download this project and run the installer.**

```bash
git clone https://github.com/YOUR-USERNAME/keybind-panel.git
cd keybind-panel
bash install.sh
```

It's a good idea to read `install.sh` before you run it, like any script from the internet. It installs for your user only and will not run with `sudo`.

**3. Press Meta+/ or Ctrl+/.** If nothing happens, log out and back in once.

## Change what the panels show

Your settings are in two files:

| File | What it controls |
|---|---|
| `~/.config/keybind-panel/config.toml` | The system panel, plus the colors and size of both panels |
| `~/.config/keybind-panel/terminal.toml` | The terminal panel |

Edit these two files, not the copies in this folder. After you save, close and reopen the panel to see the change. If there's a mistake in the file, the panel tells you which line it's on.

### Add, rename or move a shortcut

Each line has an ID on the left and the text you want to see on the right:

```toml
[groups.Windows]
"kwin/Window Close" = "Close window"
```

You don't type the key itself. The panel looks it up.

- **Rename it:** change the text on the right.
- **Move it:** cut the line and paste it under a different `[groups.Name]` heading.
- **Remove it:** delete the line.
- **Make a new group:** add a heading like `[groups.Media]`. If the name has a space, put it in quotes: `[groups."My Group"]`. Use each heading only once.

To see every ID you can use:

```bash
python3 -I ~/.local/share/keybind-panel/keybind-panel.py --list
python3 -I ~/.local/share/keybind-panel/keybind-panel.py --list terminal
```

You can paste a line from that list straight into the file.

### Add something the panel can't look up

Start the left side with `text:` and type whatever you want shown:

```toml
"text:Ctrl+L" = "Clear screen"
```

These lines don't update on their own.

### The "Other" group

Shortcuts you've changed yourself show up under "Other" until you put them in a group. Set `unlisted = "none"` to turn that off. To hide only one, add its ID to the `hide` list.

### Change the look

These go under `[panel]` in `config.toml`:

| Setting | What it does |
|---|---|
| `width`, `height` | Size as a share of the screen. `0.5` is half. |
| `opacity` | How solid the background is. `1.0` is fully solid. |
| `background`, `key_color`, `text_color` | Colors, written like `"#f5a55c"` |
| `font_size` | Text size |
| `slide_ms` | How long the slide takes, in milliseconds |
| `italic` | Orange text to show in italics, like `["Ctrl+L"]` |
| `show_alternates` | `true` shows every key for a shortcut instead of one. Each file has its own. |

## Change the keys that open the panels

Go to System Settings > Keyboard > Shortcuts and look for "System Keybinds" and "Terminal Keybinds".

**Ctrl+/ works everywhere once this is installed, so other apps can't use it.** Many code editors use that key to comment out a line. If you need it, pick a different key here.

## Update

```bash
cd keybind-panel
git pull
bash install.sh
```

Your settings are kept.

## Uninstall

```bash
bash install.sh --remove
```

This leaves your settings in `~/.config/keybind-panel`. Delete that folder too if you don't want them.

## Privacy and security

- It doesn't record what you type.
- It doesn't use the network.
- It doesn't change your shortcuts.
- It doesn't run anything from the settings files.
- Nothing runs in the background while the panels are closed.

## Known limits

- It only works with KDE Plasma on Wayland, and the terminal panel only reads Konsole.
- Konsole's default shortcuts are built into Konsole, so this project keeps a copy of them from version 25.12 in `konsole-defaults.toml`. If a newer version changes a default, the panel could show the old one. Shortcuts you changed yourself are always read from your settings.
- With both panels open, the bottom one covers the right end of the taskbar.

## Files

| File | What it is |
|---|---|
| `keybind-panel.py` | Reads the shortcuts and opens the panels |
| `Panel.qml` | How the panels look and move |
| `config.toml`, `terminal.toml` | Starting settings, copied to your `~/.config` folder on the first install |
| `konsole-defaults.toml` | Konsole's built-in shortcuts |
| `install.sh` | Installs, updates and removes everything |
