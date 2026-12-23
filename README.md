# RC Dash

Dashboard overlay for **Live for Speed** on the **[RC] Reality Cruise** server (Windows).
Tableau de bord par-dessus **Live for Speed** pour le serveur **[RC] Reality Cruise** (Windows).

![RC Dash](capture.png)

## ⬇️ Download / Télécharger

Go to **[Releases](../../releases/latest)** and download `RC-Dash-Windows.zip`, unzip it and run `RC Dash.exe`.
Allez dans **[Releases](../../releases/latest)**, téléchargez `RC-Dash-Windows.zip`, décompressez et lancez `RC Dash.exe`.

- 🇬🇧 Full guide: [README-EN.txt](README-EN.txt)
- 🇫🇷 Notice complète : [LISEZ-MOI.txt](LISEZ-MOI.txt)

## What it shows / Ce qu'il affiche

- Total money (bank + cash), savings goal, current bonus (S / L, level, km), in-game time
- Speed, gear, speed limit + location, ODO, time online, fuel
- Rev bar, fuel gauge (flashes yellow below 5 %)
- Warning lights: indicators, lights, fog lights, engine off / damaged, handbrake
- Auto lights at night (in-game time), lights off when the engine stops
- Hidden in the garage and on other servers; drag it anywhere, mouse wheel to resize, **Ctrl+Alt+D** to lock

English or French (follows your Windows language, switch from the right-click menu).
LFS must run **windowed or borderless fullscreen**. InSim (`/insim 29999`) and OutGauge (port 30000) are set up from the right-click menu.

**Linux** (LFS under Wine/Proton): try `wine "RC Dash.exe"`, no guarantee — on Wayland the on-screen reading (money, bonus, ODO, limit) may not work.

## How it works / Fonctionnement

Plain local program, no online service: LFS data comes from InSim and OutGauge; money, bonus, ODO and
speed limit are read from the server bar on screen with [Tesseract OCR](https://github.com/tesseract-ocr/tesseract).

## Build (from Linux, with Wine)

`./fabriquer.sh` → `dist/RC-Dash-Windows.zip` (needs a Wine prefix in `build/wine` with Windows Python 3.12,
`pyinstaller pillow numpy mss pefile`, and Tesseract 5.4 from UB Mannheim).
Running from source on Windows: `pip install pillow numpy mss` then `python rc_dash.py`.

Fonts: Noto Sans (SIL Open Font License). OCR: Tesseract (Apache 2.0).
