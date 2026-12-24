"""Fenêtre Linux du tableau de bord (GTK 3) : calque transparent toujours au-dessus de LFS.

Deux façons de rester au-dessus du jeu, choisies au démarrage par preparer() :
  - « layer-shell » (Wayland KDE Plasma, Hyprland, Sway…) : vraie couche « overlay » du bureau,
    si gtk-layer-shell est installé ;
  - « x11 » (Linux Mint/Cinnamon, Xfce, GNOME — même en Wayland, par XWayland — et repli partout) :
    fenêtre « override-redirect », au-dessus de tout, même du plein écran.
Déverrouillé : on la glisse à la souris, molette = taille, clic droit = menu.
Verrouillé : les clics passent au jeu. Pas de raccourci clavier global possible sous Wayland :
on (dé)verrouille en relançant RC Dash (ou « rc-dash --basculer », à mettre sur un raccourci du bureau).
"""
import os
import socket
import subprocess
import sys
import threading

MODE = None


def preparer():
    """À appeler AVANT d'importer Gtk : choisit layer-shell ou x11. Renvoie le mode."""
    global MODE
    import gi
    force = os.environ.get("RCDASH_FENETRE")
    wayland = bool(os.environ.get("WAYLAND_DISPLAY")) and os.environ.get("GDK_BACKEND") != "x11"
    bureau = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    mode = "x11"
    if force in ("x11", "layer-shell"):
        mode = force
    elif wayland and "gnome" not in bureau:          # GNOME ne connaît pas layer-shell
        try:
            gi.require_version("GtkLayerShell", "0.1")
            mode = "layer-shell"
        except ValueError:
            mode = "x11"
    if mode == "x11":
        os.environ["GDK_BACKEND"] = "x11"
        # tout en pixels réels de X11 (positions, écrans, capture) : RC Dash gère lui-même sa taille
        os.environ["GDK_SCALE"] = "1"
        os.environ.pop("GDK_DPI_SCALE", None)
    else:
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import GtkLayerShell  # noqa: F401  (doit être chargé avant Gtk)
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    MODE = mode
    return mode


# ---------------------------------------------------------------- une seule instance

def _adresse():
    return "\0rc-dash-%d" % os.getuid()


def serveur_instance(rappel):
    """Renvoie True si on est la seule instance (et écoute les ordres « basculer »)."""
    s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    try:
        s.bind(_adresse())
    except OSError:
        return False

    def ecouter():
        while True:
            try:
                ordre = s.recv(64).decode(errors="replace")
            except OSError:
                return
            rappel(ordre)
    threading.Thread(target=ecouter, daemon=True).start()
    serveur_instance.sock = s
    return True


def envoyer_instance(ordre="basculer"):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    try:
        s.sendto(ordre.encode(), _adresse())
        return True
    except OSError:
        return False


def notifier(texte):
    print(texte, flush=True)
    try:
        subprocess.Popen(["notify-send", "-a", "RC Dash", "-t", "4000", "RC Dash", texte],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


# ---------------------------------------------------------------- écrans

def ecrans():
    """Liste des écrans [x, y, l, h] (repère du bureau)."""
    from gi.repository import Gdk
    d = Gdk.Display.get_default()
    res = []
    for i in range(d.get_n_monitors()):
        g = d.get_monitor(i).get_geometry()
        res.append([g.x, g.y, g.width, g.height])
    return res


def ecran_principal():
    from gi.repository import Gdk
    d = Gdk.Display.get_default()
    m = d.get_primary_monitor() or d.get_monitor(0)
    g = m.get_geometry()
    return [g.x, g.y, g.width, g.height]


# ---------------------------------------------------------------- fenêtre

class Fenetre:
    def __init__(self, tableau, actions):
        from gi.repository import Gdk, GLib, Gtk
        self.Gdk, self.GLib, self.Gtk = Gdk, GLib, Gtk
        self.t = tableau
        self.actions = actions
        self.visible = False
        self.pixbuf = None
        self.taille = (0, 0)
        self.glisse = None
        self.dialogue = lambda fn: GLib.idle_add(lambda: (fn(), False)[1])
        self.message = lambda texte: GLib.idle_add(lambda: (self.boite_message(texte), False)[1])

        if MODE == "layer-shell":
            from gi.repository import GtkLayerShell as L
            self.L = L
            w = Gtk.Window()
            L.init_for_window(w)
            L.set_layer(w, L.Layer.OVERLAY)
            L.set_namespace(w, "rc-dash")
            L.set_keyboard_mode(w, L.KeyboardMode.NONE)
            L.set_exclusive_zone(w, -1)
            L.set_anchor(w, L.Edge.TOP, True)
            L.set_anchor(w, L.Edge.LEFT, True)
        else:
            w = Gtk.Window(type=Gtk.WindowType.POPUP)       # override-redirect : au-dessus de tout
            w.set_type_hint(Gdk.WindowTypeHint.NOTIFICATION)
            w.set_accept_focus(False)
        self.w = w
        w.set_title("RC Dash")
        w.set_decorated(False)
        w.set_skip_taskbar_hint(True)
        w.set_skip_pager_hint(True)
        w.set_keep_above(True)
        w.set_app_paintable(True)
        visuel = w.get_screen().get_rgba_visual()
        if visuel is None:
            print("ATTENTION : pas de compositeur, le fond ne sera pas transparent", flush=True)
        else:
            w.set_visual(visuel)
        w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
                     | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK
                     | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        w.connect("draw", self.dessiner)
        w.connect("button-press-event", self.appui)
        w.connect("button-release-event", self.relache)
        w.connect("motion-notify-event", self.mouvement)
        w.connect("scroll-event", self.molette)
        w.connect("realize", lambda *_: self.appliquer_verrou())
        GLib.timeout_add(100, self.tick)
        GLib.timeout_add(1000, self.remonter)

    # ---------- état ----------

    def appliquer_verrou(self):
        import cairo
        g = self.w.get_window()
        if g is None:
            return
        if self.t.R["verrouille"]:
            self.w.input_shape_combine_region(cairo.Region())           # les clics traversent
        else:
            self.w.input_shape_combine_region(None)
        if MODE == "x11":
            curseur = None if self.t.R["verrouille"] else self.Gdk.Cursor.new_from_name(g.get_display(), "move")
            g.set_cursor(curseur)

    def basculer_verrou(self):
        self.t.R["verrouille"] = not self.t.R["verrouille"]
        self.appliquer_verrou()
        self.t.sauver()
        from .langue import tr
        notifier(tr("Verrouillé : les clics passent au jeu.") if self.t.R["verrouille"]
                 else tr("Déverrouillé : glisser pour déplacer, molette = taille, clic droit = menu."))

    def changer_echelle(self, k):
        self.t.R["echelle"] = round(max(0.4, min(3.0, self.t.R["echelle"] * k)), 3)
        self.t.sauver()

    def quitter(self):
        self.Gtk.main_quit()

    def ordre(self, texte):
        """Ordre d'une autre instance (relance de RC Dash)."""
        if texte.startswith("page"):
            self.t.page_suivante()
        elif texte.startswith("basculer"):
            self.GLib.idle_add(lambda: (self.basculer_verrou(), False)[1])
        elif texte.startswith("quitter"):
            self.GLib.idle_add(lambda: (self.quitter(), False)[1])

    # ---------- position ----------

    def placer(self, x, y):
        x, y = int(x), int(y)
        if MODE == "layer-shell":
            mon = self.moniteur_de(x, y)
            g = mon.get_geometry()
            self.L.set_monitor(self.w, mon)
            self.L.set_margin(self.w, self.L.Edge.LEFT, x - g.x)
            self.L.set_margin(self.w, self.L.Edge.TOP, y - g.y)
        else:
            self.w.move(x, y)
        self.pos = [x, y]

    def moniteur_de(self, x, y):
        d = self.Gdk.Display.get_default()
        return d.get_monitor_at_point(x, y) or d.get_monitor(0)

    # ---------- dessin ----------

    def tick(self):
        if self.t.a_recentrer:                  # écran du jeu changé : on se replace dessus
            self.t.a_recentrer = False
            if self.visible:
                self.w.hide()
                self.visible = False
        try:
            img = self.t.image(forcer=not self.t.R["verrouille"])
        except Exception as e:              # un souci de dessin ne doit pas tuer la fenêtre
            print("dessin :", e, flush=True)
            return True
        self.afficher(img)
        return True

    def afficher(self, img):
        from gi.repository import GdkPixbuf
        if img is None:
            if self.visible:
                self.w.hide()
                self.visible = False
            return
        w, h = img.size
        self.pixbuf = GdkPixbuf.Pixbuf.new_from_bytes(self.GLib.Bytes.new(img.tobytes()),
                                                      GdkPixbuf.Colorspace.RGB, True, 8, w, h, w * 4)
        if self.t.R["position"] is None:
            ex, ey, ew, eh = self.t.ecran
            self.t.R["position"] = [ex + (ew - w) // 2, ey + eh - h - 40]
        if (w, h) != self.taille:
            self.w.set_size_request(w, h)
            self.w.resize(w, h)
            self.taille = (w, h)
        if not self.visible:
            self.placer(*self.t.R["position"])
            self.w.show_all()
            self.appliquer_verrou()
            self.visible = True
        self.w.queue_draw()

    def dessiner(self, _w, cr):
        import cairo
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        if self.pixbuf is not None:
            cr.set_operator(cairo.OPERATOR_OVER)
            self.Gdk.cairo_set_source_pixbuf(cr, self.pixbuf, 0, 0)
            cr.paint()
        return True

    def remonter(self):
        """Fenêtre x11 : on la remet au-dessus (LFS en plein écran passe parfois devant)."""
        if self.visible and MODE == "x11" and self.w.get_window() is not None:
            self.w.get_window().raise_()
        return True

    # ---------- souris ----------

    def appui(self, _w, e):
        if self.t.R["verrouille"]:
            return False
        if e.button == 3:
            self.menu(e)
        elif e.button == 1:
            self.glisse = (e.x_root, e.y_root, e.x, e.y, list(self.t.R["position"] or self.pos))
        return True

    def mouvement(self, _w, e):
        if not self.glisse:
            return False
        xr, yr, x0, y0, (px, py) = self.glisse
        if MODE == "layer-shell":
            # repère du bureau inconnu sous Wayland : on suit le décalage du pointeur dans la fenêtre
            nx, ny = self.pos[0] + e.x - x0, self.pos[1] + e.y - y0
        else:
            nx, ny = px + e.x_root - xr, py + e.y_root - yr
        self.placer(nx, ny)
        return True

    def relache(self, _w, e):
        if self.glisse and e.button == 1:
            xr, yr = self.glisse[0], self.glisse[1]
            self.glisse = None
            if abs(e.x_root - xr) < 4 and abs(e.y_root - yr) < 4 and list(self.pos) == list(self.t.R["position"] or []):
                self.t.page_suivante()              # simple clic = page suivante
                return True
            self.t.R["position"] = list(self.pos)
            self.t.sauver()
        return True

    def molette(self, _w, e):
        if self.t.R["verrouille"]:
            return False
        D = self.Gdk.ScrollDirection
        if e.direction == D.UP:
            k = 1.08
        elif e.direction == D.DOWN:
            k = 1 / 1.08
        elif e.direction == D.SMOOTH and e.delta_y:
            k = 1.08 if e.delta_y < 0 else 1 / 1.08
        else:
            return True
        self.changer_echelle(k)
        return True

    def menu(self, e):
        Gtk = self.Gtk
        m = Gtk.Menu()
        for a in self.actions():
            if a is None:
                m.append(Gtk.SeparatorMenuItem())
                continue
            texte, fn, coche = a
            if coche:
                item = Gtk.CheckMenuItem(label=texte)
                item.set_active(True)
            else:
                item = Gtk.MenuItem(label=texte)
            item.set_sensitive(fn is not None)
            if fn:
                item.connect("activate", lambda _i, f=fn: f())
            m.append(item)
        m.show_all()
        m.attach_to_widget(self.w, None)
        m.popup_at_pointer(e)
        self.menu_ouvert = m

    # ---------- petites fenêtres ----------

    def boite_message(self, texte):
        Gtk = self.Gtk
        d = Gtk.MessageDialog(message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.OK, text=texte)
        d.set_title("RC Dash")
        d.set_keep_above(True)
        d.run()
        d.destroy()

    def boucle(self):
        self.Gtk.main()


# ---------------------------------------------------------------- dialogues GTK (remplacent tkinter)

def saisir_argent():
    """Banque, objectif et nom de l'objectif (argent.json)."""
    import json
    import time
    from gi.repository import Gtk
    from . import cruise as moteur_cruise
    from .langue import tr
    chemin = os.path.join(moteur_cruise.DOSSIER_ARGENT, "argent.json")
    try:
        a = json.load(open(chemin, encoding="utf-8"))
    except (OSError, ValueError):
        a = {}
    d = Gtk.Dialog(title="RC Dash")
    d.set_keep_above(True)
    d.add_buttons(tr("Annuler"), Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    grille = Gtk.Grid(row_spacing=8, column_spacing=10, margin=12)
    champs = []
    for i, (texte, valeur) in enumerate([(tr("Argent en BANQUE sur RC (€) :"), a.get("banque") or 0),
                                         (tr("OBJECTIF à atteindre (€), 0 = aucun :"), a.get("objectif") or 0),
                                         (tr("Nom de l'objectif (ex. FZR) :"), a.get("nom") or "")]):
        grille.attach(Gtk.Label(label=texte, xalign=0), 0, i, 1, 1)
        c = Gtk.Entry(text=str(valeur), activates_default=True)
        grille.attach(c, 1, i, 1, 1)
        champs.append(c)
    d.get_content_area().add(grille)
    d.show_all()
    while True:
        r = d.run()
        if r != Gtk.ResponseType.OK:
            break
        try:
            banque = int(champs[0].get_text().replace(" ", "").replace(".", "").replace(",", "") or 0)
            objectif = int(champs[1].get_text().replace(" ", "").replace(".", "").replace(",", "") or 0)
        except ValueError:
            continue
        a.update({"banque": max(0, banque), "objectif": max(0, objectif), "nom": champs[2].get_text().strip(),
                  "date_banque": time.strftime("%Y-%m-%dT%H:%M:%S")})
        os.makedirs(moteur_cruise.DOSSIER_ARGENT, exist_ok=True)
        tmp = chemin + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")
        os.replace(tmp, chemin)
        break
    d.destroy()


def lfs_lance():
    try:
        r = subprocess.run(["pgrep", "-fi", r"lfs\.exe"], capture_output=True, text=True)
        return bool(r.stdout.strip())
    except OSError:
        return False


def dossiers_lfs_probables():
    m = os.path.expanduser
    res = [m("~/.wine/drive_c/LFS"), m("~/Games/lfs"), m("~/Games/LFS"),
           m("~/.local/share/Steam/steamapps/common/Live for Speed"),
           m("~/.steam/steam/steamapps/common/Live for Speed")]
    return [d for d in res if os.path.isdir(d)]


def configurer_lfs(tableau, message):
    from gi.repository import Gtk
    from . import outils
    from .langue import tr
    d = Gtk.FileChooserDialog(title=tr("Dossier de Live for Speed (celui qui contient LFS.exe)"),
                              action=Gtk.FileChooserAction.SELECT_FOLDER)
    d.add_buttons(tr("Annuler"), Gtk.ResponseType.CANCEL, "OK", Gtk.ResponseType.OK)
    d.set_keep_above(True)
    d.set_show_hidden(True)                 # le préfixe Wine (~/.wine) est caché
    probables = dossiers_lfs_probables()
    if probables:
        d.set_current_folder(probables[0])
    r = d.run()
    dossier = d.get_filename() if r == Gtk.ResponseType.OK else None
    d.destroy()
    if not dossier:
        return
    if not os.path.exists(os.path.join(dossier, "LFS.exe")):
        message(tr("LFS.exe n'est pas dans ce dossier."))
        return
    r = outils.regler_lfs(dossier, tableau.R["insim_port"], tableau.port_pour_lfs(), lfs_lance(),
                          tableau.R["relais_outgauge"])
    tableau.R["dossier_lfs"] = dossier
    tableau.sauver()
    message(r)
