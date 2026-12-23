#!/bin/bash
# Fabrique « RC Dash » pour Linux → dist/RC-Dash-Linux.tar.gz (sources + installer.sh). 23/12/2026.
set -e
cd "$(dirname "$0")"
D=dist/RC-Dash-Linux
rm -rf "$D" dist/RC-Dash-Linux.tar.gz
mkdir -p "$D"
cp -r rc_dash.py polices LISEZ-MOI.txt README-EN.txt linux/installer.sh linux/rc-dash.svg "$D/"
mkdir -p "$D/rcdash"
cp rcdash/*.py "$D/rcdash/"
chmod +x "$D/installer.sh"
(cd dist && tar czf RC-Dash-Linux.tar.gz RC-Dash-Linux)
ls -la dist/RC-Dash-Linux.tar.gz
