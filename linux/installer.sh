#!/bin/bash
# RC Dash for Linux: installs the dependencies (asks for your password), then the program
# in ~/.local/share/rc-dash/programme, the "rc-dash" command and a menu entry.
# RC Dash pour Linux : installe les dépendances (demande ton mot de passe), puis le programme.
set -e
cd "$(dirname "$0")"
ICI="$PWD"

if [ "$1" != "--sans-paquets" ]; then
    if command -v apt-get >/dev/null; then            # Debian, Ubuntu, Linux Mint, Pop!_OS
        PAQ="python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-pil python3-numpy tesseract-ocr
             gstreamer1.0-pipewire gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 gstreamer1.0-plugins-base
             libnotify-bin"
        sudo apt-get install -y $PAQ
        sudo apt-get install -y gir1.2-gtklayershell-0.1 2>/dev/null || true      # optional (KDE, Sway…)
    elif command -v dnf >/dev/null; then              # Fedora, Nobara
        PAQ="python3-gobject python3-cairo gtk3 python3-pillow python3-numpy tesseract tesseract-langpack-eng
             pipewire-gstreamer gstreamer1-plugins-base libnotify"
        sudo dnf install -y $PAQ
        sudo dnf install -y gtk-layer-shell 2>/dev/null || true
    elif command -v pacman >/dev/null; then           # Arch, Manjaro, EndeavourOS, CachyOS
        PAQ="python-gobject python-cairo gtk3 python-pillow python-numpy tesseract tesseract-data-eng
             gst-plugin-pipewire gst-plugins-base libnotify"
        sudo pacman -S --needed --noconfirm $PAQ
        sudo pacman -S --needed --noconfirm gtk-layer-shell 2>/dev/null || true
    elif command -v zypper >/dev/null; then           # openSUSE
        PAQ="python3-gobject python3-gobject-cairo typelib-1_0-Gtk-3_0 python3-Pillow python3-numpy
             tesseract-ocr tesseract-ocr-traineddata-english gstreamer-plugin-pipewire typelib-1_0-Gst-1_0
             libnotify-tools"
        sudo zypper install -y $PAQ
        sudo zypper install -y typelib-1_0-GtkLayerShell-0_1 2>/dev/null || true
    else
        echo "Unknown distribution: install by hand Python 3 GObject (GTK 3, pycairo), Pillow, NumPy,"
        echo "tesseract (English data), GStreamer + PipeWire plugin, then run: $0 --sans-paquets"
        exit 1
    fi
fi

DEST="$HOME/.local/share/rc-dash/programme"
mkdir -p "$DEST" "$HOME/.local/bin" "$HOME/.local/share/applications"
rm -rf "$DEST/rcdash"
cp -r rc_dash.py rcdash polices "$DEST/"
cp -f LISEZ-MOI.txt README-EN.txt "$DEST/" 2>/dev/null || true
cp -f rc-dash.svg "$DEST/" 2>/dev/null || true

cat > "$HOME/.local/bin/rc-dash" <<EOF
#!/bin/sh
exec python3 "$DEST/rc_dash.py" "\$@"
EOF
chmod +x "$HOME/.local/bin/rc-dash"

cat > "$HOME/.local/share/applications/rc-dash.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=RC Dash
Comment=Reality Cruise dashboard for Live for Speed (launch again = lock / unlock)
Exec=$HOME/.local/bin/rc-dash
Icon=$DEST/rc-dash.svg
Terminal=false
Categories=Game;
EOF

python3 - <<'EOF' || { echo "Something is missing (see above)."; exit 1; }
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gst", "1.0")
from gi.repository import Gtk, Gst  # noqa
import cairo, PIL, numpy  # noqa
import shutil
assert shutil.which("tesseract"), "tesseract missing"
print("OK: all dependencies found.")
EOF
echo
echo "RC Dash is installed: start it from the menu or with the command  rc-dash"
echo "Launch it again (or run  rc-dash --basculer) to lock / unlock it."
