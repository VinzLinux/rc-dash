RC DASH — Reality Cruise dashboard for Live for Speed
======================================================

A dashboard shown on top of LFS while you drive on the [RC] Reality Cruise server:
  - total money (bank + cash on you), savings goal and progress bar
  - current bonus (S or L, level, km), in-game time (sun / moon)
  - speed, gear, speed limit sign + location name (speed turns red when too fast)
  - ODO, time online, fuel
  - rev bar, fuel gauge (everything flashes yellow below 5 % fuel)
  - warning lights: indicators, dipped beam, main beam, side lights, fog lights,
    engine off (red) / engine damage (yellow inside), handbrake
  - auto lights: dipped beam on at night (19:00 → 07:00, in-game time)
  - lights switched off when you stop the engine
Hidden automatically in the garage, on other servers and when LFS is closed.

Language: English or French, chosen automatically from your Windows language.
Change it any time: right-click → "English" / "Français".


1. INSTALL
----------
Unzip the "RC Dash" folder anywhere (Desktop, Documents…) and run "RC Dash.exe".
Nothing to install.
(Windows may show "Windows protected your PC": click "More info" then "Run anyway".)


2. SET UP LFS (once)
--------------------
With LFS CLOSED, start RC Dash: an "RC DASH" box appears at the bottom of the screen.
Right-click it → "Set up LFS (InSim + OutGauge)…" → pick your LFS folder
(the one containing LFS.exe, often C:\LFS).
RC Dash then sets LFS up to send it data (your old settings are kept in
cfg.txt.avant-rc-dash).

By hand, if you prefer:
  - in LFS, type   /insim 29999   (needed at every start, or add that line to
    LFS\data\script\autoexec.lfs)
  - with LFS closed, in LFS\cfg.txt:  OutGauge Mode 2 / OutGauge Delay 1 /
    OutGauge IP 127.0.0.1 / OutGauge Port 30000

IMPORTANT: LFS must run WINDOWED or BORDERLESS FULLSCREEN (windowed fullscreen),
otherwise the dashboard cannot be drawn on top of the game.

LINUX: there is a native version, RC-Dash-Linux.tar.gz:
    tar xf RC-Dash-Linux.tar.gz && ./RC-Dash-Linux/installer.sh      then:  rc-dash
  - works on X11 (Mint Cinnamon, Xfce…), GNOME, KDE Plasma, Hyprland and Sway;
  - GNOME / KDE on Wayland: the first time, the desktop asks which screen to share:
    pick the screen LFS is on (the choice is remembered);
  - no Ctrl+Alt+D on Wayland: launch RC Dash again (or "rc-dash --basculer") to lock / unlock;
  - several screens: right-click > "Game screen" to pick LFS's screen;
  - "Set up LFS": choose the LFS folder inside the Wine prefix (e.g. ~/.wine/drive_c/LFS).


3. HOW TO USE
-------------
Unlocked (at first start):
  - drag the dashboard with the mouse to put it wherever you like
  - mouse wheel = bigger / smaller
  - right-click = menu
Ctrl + Alt + D = LOCK: clicks go through to the game and the dashboard only shows
on RC while you drive. Press Ctrl + Alt + D again to move it.

Right-click menu: Lock · Bigger / Smaller · Back to bottom centre · Bank money and goal…
· Set up LFS… · Auto lights at night · Lights off when the engine stops · Hide in the garage
· Save the screen areas read (troubleshooting) · Français / English · Quit

Money: right-click → "Bank money and goal…" to enter how much you have in the bank
and your goal (e.g. 265 000 € for an FZR). After that, the bank follows the deposits,
withdrawals and interest announced by the server on its own. Cash on you is read
straight from the server bar.


4. TROUBLESHOOTING
------------------
- "LFS: waiting": InSim isn't open, type /insim 29999 in LFS.
- No speed / revs / fuel: OutGauge isn't set up (see part 2).
- Money, bonus, ODO or speed limit empty: RC Dash reads the server bar at the top of
  the screen. Right-click → "Save the screen areas read (troubleshooting)" and send the
  pictures from the folder that opens to Vinz. LFS must be on your MAIN screen.
- You already use OutGauge (SimHub, another app): in %APPDATA%\RC-Dash\reglages.json
  put that app's port in "relais_outgauge", e.g. "relais_outgauge": [30001], and set
  the other app to that port. RC Dash forwards everything to it.
- Error log: %APPDATA%\RC-Dash\journal.txt

Settings and money: folder %APPDATA%\RC-Dash
Screen text reading: Tesseract OCR (Apache 2.0), Noto fonts (OFL).

PAGES (v1.4)
------------
Cruise, Goal, Christmas tree bonus (December only) and Server messages.
Next page: Windows Ctrl+Alt+P (or "RC Dash.exe --page"), Linux "rc-dash --page" or a click on the
unlocked dash, and in LFS type  /o page  (you can put it on an LFS message key).
Pick the pages you want in the right-click menu.

WINDOWED LFS (v1.4.1)
---------------------
LFS can be windowed or full screen: RC Dash finds the server bar (Cash, Distance, Bonus)
and the Location box on the game screen by itself.

UNITS (v1.4.3)
--------------
Right-click menu: speed in km/h, mph (distances in miles) or km/h + mph.

UPDATE NOTICE (v1.4.4)
----------------------
RC Dash checks GitHub for a new version at start and every 6 hours (nothing is sent).
If there is one: a message on the dash and "Update available" at the top of the right-click menu.
Turn it off: "verifier_maj": false in reglages.json.

REALITY CRUISE API (v1.5)
-------------------------
Money (bank + cash), distance, bonus and street come from the server's public API
(rcruise.net, every 10 s, with the admin's OK): always right, even with LFS windowed,
and no need to type in your bank. Screen reading stays as a backup, and for the speed limit and ODO.
Only your LFS username is sent (found automatically through InSim).
Turn it off: "api_rc": false in reglages.json. Force a name: "compte_lfs": "your_name".
