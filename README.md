# RC Dash

Dashboard overlay for **Live for Speed** on the **[RC] Reality Cruise** server (Windows and Linux).
Tableau de bord par-dessus **Live for Speed** pour le serveur **[RC] Reality Cruise** (Windows et Linux).

![RC Dash](capture-v1.4.png)

## ⬇️ Download / Télécharger

**Windows:** go to **[Releases](../../releases/latest)**, download `RC-Dash-Windows.zip`, unzip it and run `RC Dash.exe`.
**Windows :** dans **[Releases](../../releases/latest)**, téléchargez `RC-Dash-Windows.zip`, décompressez et lancez `RC Dash.exe`.

**Linux (native):** download `RC-Dash-Linux.tar.gz`, then:
```
tar xf RC-Dash-Linux.tar.gz && ./RC-Dash-Linux/installer.sh
rc-dash
```
`installer.sh` installs the dependencies (Debian/Ubuntu/Mint, Fedora, Arch, openSUSE) and adds `rc-dash` + a menu entry.

- 🇬🇧 Full guide: [README-EN.txt](README-EN.txt)
- 🇫🇷 Notice complète : [LISEZ-MOI.txt](LISEZ-MOI.txt)

## What it shows / Ce qu'il affiche

- Total money (bank + cash), savings goal, current bonus (S / L, level, km), in-game time
- Speed (km/h, mph or both), gear, speed limit + location, car ODO, trip, time online
- Rev bar, fuel gauge (flashes yellow below 5 %)
- Warning lights: indicators, lights, fog lights, engine off / damaged, handbrake, **pit limiter** (with rev LED animation)
- Auto lights at night (in-game time), lights off when the engine stops
- **Reality Cruise API** (v1.5): money, distance, bonus and street come from the server's public API
  ([rcruise.net](https://rcruise.net), every 10 s, with the admin's OK): always right, even with LFS windowed,
  and no bank to type in. Screen reading stays as a backup and for the speed limit and ODO.
  Only your LFS username is sent; turn off with `"api_rc": false` in reglages.json
- **Update notice** (v1.4.4): checks GitHub for a new version at start and every 6 h (only request: api.github.com, nothing sent; turn off with `"verifier_maj": false` in reglages.json)
- **km/h, mph or both** (v1.4.3, right-click menu); pit limiter light + LED animation
- LFS **windowed or full screen** (v1.4.1): the server bar and the Location box are found on screen automatically
- **Pages** (v1.4): Cruise, Goal, **Christmas tree bonus** (December), Server messages; next page with a button:
  Windows **Ctrl+Alt+P** (or `RC Dash.exe --page`), Linux `rc-dash --page` or a click on the unlocked dash,
  and in LFS `/o page` (can go on an LFS message key). Choose the pages from the right-click menu.
- Hidden in the garage and on other servers; drag it anywhere, mouse wheel to resize, **Ctrl+Alt+D** to lock (Linux: launch it again)

English or French (follows your system language, switch from the right-click menu).
LFS must run **windowed or borderless fullscreen**. InSim (`/insim 29999`) and OutGauge (port 30000) are set up from the right-click menu.

### Linux

| Desktop | Overlay | Screen reading (money, bonus, ODO, limit) |
|---|---|---|
| X11: Linux Mint Cinnamon, Xfce, MATE, GNOME/KDE on X11 | ✅ | ✅ |
| GNOME on Wayland (Ubuntu, Fedora) | ✅ (via XWayland) | ✅ screen-share prompt once: pick LFS's screen |
| KDE Plasma on Wayland (Kubuntu, Fedora KDE, Bazzite, SteamOS desktop) | ✅ | ✅ screen-share prompt once: pick LFS's screen |
| Hyprland, Sway | ✅ | ✅ (grim) |

- No global hotkey on Wayland: **launch RC Dash again** (or `rc-dash --basculer`) to lock / unlock — you can bind that command to a keyboard shortcut in your desktop settings.
- Several monitors: right-click → *Game screen* to pick the one LFS is on.
- LFS runs in Wine/Proton/Lutris: *Set up LFS…* asks for the LFS folder (inside the Wine prefix, e.g. `~/.wine/drive_c/LFS`).
- Tested on Hyprland (all three screen-reading methods); GNOME and KDE feedback welcome!

## How it works / Fonctionnement

Local program: LFS data comes from InSim and OutGauge. Money, distance, bonus and street come from the
Reality Cruise public API (v1.5); the speed limit and ODO (and everything else if the API can't be reached)
are read from the server bar on screen with [Tesseract OCR](https://github.com/tesseract-ocr/tesseract).

## Build (from Linux, with Wine)

`./fabriquer.sh` → `dist/RC-Dash-Windows.zip` (needs a Wine prefix in `build/wine` with Windows Python 3.12,
`pyinstaller pillow numpy mss pefile`, and Tesseract 5.4 from UB Mannheim).
Running from source on Windows: `pip install pillow numpy mss` then `python rc_dash.py`.
Linux archive: `./fabriquer-linux.sh` → `dist/RC-Dash-Linux.tar.gz` (or just run `python3 rc_dash.py` from the source).

Fonts: Noto Sans (SIL Open Font License). OCR: Tesseract (Apache 2.0).
