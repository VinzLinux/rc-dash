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

Note: the dashboard and its menu are in French for now
(ARGENT TOTAL = total money, Banque = bank, Sur moi = cash on you,
EN LIGNE = time online, CARBU = fuel, reste = left to go).


1. INSTALL
----------
Unzip the "RC Dash" folder anywhere (Desktop, Documents…) and run "RC Dash.exe".
Nothing to install.
(Windows may show "Windows protected your PC": click "More info" then "Run anyway".)


2. SET UP LFS (once)
--------------------
With LFS CLOSED, start RC Dash: an "RC DASH" box appears at the bottom of the screen.
Right-click it → « Configurer LFS (InSim + OutGauge)… » → pick your LFS folder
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


3. HOW TO USE
-------------
Unlocked (at first start):
  - drag the dashboard with the mouse to put it wherever you like
  - mouse wheel = bigger / smaller
  - right-click = menu
Ctrl + Alt + D = LOCK: clicks go through to the game and the dashboard only shows
on RC while you drive. Press Ctrl + Alt + D again to move it.

Menu (right-click) in English:
  Verrouiller ............................ Lock (clicks go to the game)
  Plus grand / Plus petit ................ Bigger / Smaller
  Remettre en bas au centre .............. Back to bottom centre
  Banque et objectif… .................... Bank money and goal…
  Configurer LFS (InSim + OutGauge)… ..... Set up LFS…
  Phares auto la nuit .................... Auto lights at night
  Phares coupés moteur arrêté ............ Lights off when engine stops
  Cacher au garage ....................... Hide in garage
  Enregistrer les zones lues (dépannage) . Save the screen areas read (troubleshooting)
  Quitter ................................ Quit

Money: right-click → « Banque et objectif… » to enter how much you have in the bank
and your goal (e.g. 265 000 € for an FZR). After that, the bank follows the deposits,
withdrawals and interest announced by the server on its own. Cash on you is read
straight from the server bar.


4. TROUBLESHOOTING
------------------
- "LFS : en attente" (waiting): InSim isn't open, type /insim 29999 in LFS.
- No speed / revs / fuel: OutGauge isn't set up (see part 2).
- Money, bonus, ODO or speed limit empty: RC Dash reads the server bar at the top of
  the screen. Right-click → « Enregistrer les zones lues (dépannage) » and send the
  pictures from the folder that opens to Vinz. LFS must be on your MAIN screen.
- You already use OutGauge (SimHub, another app): in %APPDATA%\RC-Dash\reglages.json
  put that app's port in "relais_outgauge", e.g. "relais_outgauge": [30001], and set
  the other app to that port. RC Dash forwards everything to it.
- Error log: %APPDATA%\RC-Dash\journal.txt

Settings and money: folder %APPDATA%\RC-Dash
Screen text reading: Tesseract OCR (Apache 2.0), Noto fonts (OFL).
