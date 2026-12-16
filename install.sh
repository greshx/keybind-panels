#!/bin/bash
# Installs the keybind panels for your user only. Does not use sudo.
#   bash install.sh         install or update (keeps your existing config)
#   bash install.sh --remove   uninstall (keeps your config)
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
app="$HOME/.local/share/keybind-panel"
config="${XDG_CONFIG_HOME:-$HOME/.config}/keybind-panel"
launchers="$HOME/.local/share/applications"
files=(keybind-panel.py Panel.qml konsole-defaults.toml config.toml terminal.toml)

if [[ $EUID -eq 0 ]]; then
    echo "Run this as your normal user, not with sudo." >&2
    exit 1
fi

if [[ "${1:-}" == "--remove" ]]; then
    for file in "${files[@]}"; do rm -f "$app/$file"; done
    rm -f "$app/Panel.qml.bak"
    rm -f "$launchers/keybind-panel.desktop" "$launchers/keybind-panel-terminal.desktop"
    rmdir "$app" 2>/dev/null || true
    kbuildsycoca6 >/dev/null 2>&1 || true
    echo "Removed. Your settings are still in $config"
    exit 0
fi

if ! /usr/bin/python3 -I -c 'import tomllib; from PyQt6 import QtQml, QtQuick' 2>/dev/null; then
    echo "PyQt6 is missing. Install it with your package manager, then run this again. On Arch:" >&2
    echo "  sudo pacman -Syu --needed python-pyqt6" >&2
    exit 1
fi
if ! compgen -G '/usr/lib/qt6/qml/org/kde/layershell/qmldir' >/dev/null &&
   ! compgen -G '/usr/lib/*/qt6/qml/org/kde/layershell/qmldir' >/dev/null; then
    echo "KDE's layer-shell-qt is missing. Install it, then run this again. On Arch:" >&2
    echo "  sudo pacman -Syu --needed layer-shell-qt" >&2
    exit 1
fi

install -d -m 700 "$app" "$config"
install -d "$launchers"
for file in "${files[@]}"; do install -m 600 "$here/$file" "$app/$file"; done
for file in config.toml terminal.toml; do
    [[ -e "$config/$file" ]] || install -m 600 "$here/$file" "$config/$file"
done

# make_launcher FILE NAME PANEL SHORTCUT
make_launcher() {
    cat > "$launchers/$1" <<EOF
[Desktop Entry]
Type=Application
Name=$2
Comment=Show or hide a list of your $3 shortcuts
Exec=/usr/bin/python3 -I "$app/keybind-panel.py" $3
Icon=preferences-desktop-keyboard-shortcut
Categories=Utility;
StartupNotify=false
X-KDE-Shortcuts=$4
EOF
}
make_launcher keybind-panel.desktop "System Keybinds" system "Meta+/"
make_launcher keybind-panel-terminal.desktop "Terminal Keybinds" terminal "Ctrl+/"

kbuildsycoca6 >/dev/null 2>&1 || true
echo "Installed. Your settings are in $config"
echo "Meta+/ opens system keybinds. Ctrl+/ opens terminal keybinds."
echo "If a key does nothing, log out and back in once."
