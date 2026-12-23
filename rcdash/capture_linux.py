"""Lecture d'une zone de l'écran sous Linux (pour l'OCR de la barre Reality Cruise).

Trois méthodes, choisies selon le bureau :
  - X11 (Linux Mint/Cinnamon, Xfce, MATE, GNOME ou KDE en session X11) : copie de l'écran par GTK ;
  - Wayland wlroots (Hyprland, Sway…) : grim ;
  - Wayland GNOME / KDE Plasma : portail « ScreenCast » (PipeWire + GStreamer). La première fois,
    le bureau demande quel écran partager (choisir celui de LFS) ; le choix est retenu ensuite.
Toutes renvoient une image PIL RGB, ou lèvent une exception si la lecture est impossible.
"""
import io
import json
import os
import shutil
import subprocess
import threading
import time

from PIL import Image


def session():
    """'x11', 'wlroots' ou 'portail'."""
    if os.environ.get("RCDASH_CAPTURE") in ("x11", "wlroots", "portail"):
        return os.environ["RCDASH_CAPTURE"]
    if os.environ.get("XDG_SESSION_TYPE") != "wayland" and not os.environ.get("WAYLAND_DISPLAY"):
        return "x11"
    bureau = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    if ("gnome" in bureau or "kde" in bureau or "plasma" in bureau or "unity" in bureau
            or "cinnamon" in bureau or not shutil.which("grim")):
        return "portail"
    return "wlroots"


# ---------------------------------------------------------------- X11

class CaptureGdk:
    """X11 par GTK : copie de la racine avec ses sous-fenêtres (fiable avec ou sans compositeur).
    GTK n'aime pas les fils : la copie est faite dans la boucle principale."""

    def __init__(self):
        import gi
        gi.require_version("Gdk", "3.0")
        from gi.repository import Gdk, GLib
        self.Gdk, self.GLib = Gdk, GLib

    def _copier(self, x, y, w, h):
        pb = self.Gdk.pixbuf_get_from_window(self.Gdk.get_default_root_window(), int(x), int(y), int(w), int(h))
        if pb is None:
            raise RuntimeError("X11 : copie de l'écran impossible (zone hors écran ?)")
        mode = "RGBA" if pb.get_has_alpha() else "RGB"
        img = Image.frombytes(mode, (pb.get_width(), pb.get_height()), pb.get_pixels(), "raw", mode,
                              pb.get_rowstride())
        return img.convert("RGB")

    def __call__(self, x, y, w, h):
        if threading.current_thread() is threading.main_thread():
            return self._copier(x, y, w, h)
        fini = threading.Event()
        res = {}

        def faire():
            try:
                res["img"] = self._copier(x, y, w, h)
            except Exception as e:
                res["err"] = e
            fini.set()
            return False
        self.GLib.idle_add(faire)
        if not fini.wait(3):
            raise RuntimeError("X11 : pas de réponse de la boucle GTK")
        if "err" in res:
            raise res["err"]
        return res["img"]


# ---------------------------------------------------------------- wlroots (grim)

def capture_grim(x, y, w, h):
    ppm = subprocess.run(["grim", "-g", f"{int(x)},{int(y)} {int(w)}x{int(h)}", "-t", "ppm", "-"],
                         capture_output=True, timeout=3).stdout
    return Image.open(io.BytesIO(ppm)).convert("RGB")


# ---------------------------------------------------------------- portail ScreenCast (GNOME, KDE)

class CapturePortail:
    """Partage d'écran par le portail (comme OBS). Le flux tourne à 2 images/s au plus, et seulement
    pendant qu'on lit l'écran : arrêté après 20 s sans lecture, relancé sans question grâce au jeton."""

    def __init__(self, dossier, ecran):
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gio, GLib, Gst
        Gst.init(None)
        self.Gio, self.GLib, self.Gst = Gio, GLib, Gst
        self.fichier_jeton = os.path.join(dossier, "portail.json")
        self.ecran = ecran            # [x, y, l, h] de l'écran de LFS (repère du bureau)
        self.verrou = threading.Lock()
        self.pipeline = None
        self.appsink = None
        self.taille_flux = None       # taille de l'écran partagé (repère du bureau)
        self.sur_ecran = None         # rappel : l'écran partagé devient l'écran du jeu
        self.derniere = 0.0
        self.refus = 0.0
        threading.Thread(target=self._surveiller, daemon=True).start()

    # --- appel du portail (D-Bus) ---

    def _demande(self, bus, methode, params, delai=120):
        """Appelle une méthode du portail et attend le signal Response de la requête."""
        Gio, GLib = self.Gio, self.GLib
        nom = bus.get_unique_name()[1:].replace(".", "_")
        jeton = "rcdash%d" % int(time.monotonic() * 1000 % 1e9)
        chemin = f"/org/freedesktop/portal/desktop/request/{nom}/{jeton}"
        resultat = {}
        fini = threading.Event()

        def reponse(_c, _e, _p, _i, _s, valeurs):
            code, res = valeurs.unpack()
            resultat["code"], resultat["res"] = code, res
            fini.set()

        abonnement = bus.signal_subscribe("org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request",
                                          "Response", chemin, None, Gio.DBusSignalFlags.NONE, reponse)
        try:
            params = list(params)
            params[-1]["handle_token"] = GLib.Variant("s", jeton)
            bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
                          "org.freedesktop.portal.ScreenCast", methode,
                          GLib.Variant(self._signature(methode), tuple(params)), None,
                          Gio.DBusCallFlags.NONE, delai * 1000, None)   # certains portails répondent après le choix
            limite = time.monotonic() + delai
            while not fini.is_set() and time.monotonic() < limite:
                self._ctx.iteration(False) or time.sleep(0.02)
        finally:
            bus.signal_unsubscribe(abonnement)
        if resultat.get("code") != 0:
            raise RuntimeError("partage d'écran refusé ou annulé (%s)" % resultat.get("code"))
        return resultat["res"]

    @staticmethod
    def _signature(methode):
        return {"CreateSession": "(a{sv})", "SelectSources": "(oa{sv})", "Start": "(osa{sv})"}[methode]

    def _demarrer(self):
        Gio, GLib, Gst = self.Gio, self.GLib, self.Gst
        self._ctx = GLib.MainContext.new()
        self._ctx.push_thread_default()
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            res = self._demande(bus, "CreateSession",
                                [{"session_handle_token": GLib.Variant("s", "rcdash")}])
            sess = res["session_handle"]
            options = {"types": GLib.Variant("u", 1), "multiple": GLib.Variant("b", False),
                       "cursor_mode": GLib.Variant("u", 1)}
            try:
                version = bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
                                        "org.freedesktop.DBus.Properties", "Get",
                                        GLib.Variant("(ss)", ("org.freedesktop.portal.ScreenCast", "version")),
                                        None, Gio.DBusCallFlags.NONE, 5000, None).unpack()[0]
            except Exception:
                version = 1
            jeton = None
            if version >= 4:
                options["persist_mode"] = GLib.Variant("u", 2)          # retenu jusqu'à révocation
                try:
                    jeton = json.load(open(self.fichier_jeton)).get("jeton")
                except (OSError, ValueError):
                    pass
                if jeton:
                    options["restore_token"] = GLib.Variant("s", jeton)
            self._demande(bus, "SelectSources", [sess, options], delai=300)
            res = self._demande(bus, "Start", [sess, "", {}], delai=300)
            if res.get("restore_token"):
                try:
                    with open(self.fichier_jeton, "w") as f:
                        json.dump({"jeton": res["restore_token"]}, f)
                except OSError:
                    pass
            noeud, props = res["streams"][0]
            fds, liste = bus.call_with_unix_fd_list_sync(
                "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
                "org.freedesktop.portal.ScreenCast", "OpenPipeWireRemote",
                GLib.Variant("(oa{sv})", (sess, {})), GLib.VariantType("(h)"),
                Gio.DBusCallFlags.NONE, 10000, None, None)
            fd = liste.get(fds.unpack()[0])
            pos = props.get("position")
            taille = props.get("size")
            pipe = Gst.parse_launch(
                f"pipewiresrc fd={fd} path={noeud} do-timestamp=true keepalive-time=1000 ! "
                "video/x-raw,max-framerate=2/1 ! videoconvert ! video/x-raw,format=RGBx ! "
                "appsink name=sortie max-buffers=1 drop=true sync=false")
            pipe.set_state(Gst.State.PLAYING)
            self.pipeline, self.appsink = pipe, pipe.get_by_name("sortie")
            self.session_bus, self.session_chemin = bus, sess
            self.taille_flux = tuple(taille) if taille is not None else None
            # GNOME / KDE donnent la vraie position de l'écran partagé (vu chez Kriss, KDE 6.8, 24/12) :
            # l'écran choisi dans la fenêtre de partage devient l'écran du jeu.
            # (Hyprland annonce 0,0 pour tous les écrans, mais Hyprland passe par grim, pas par ici.)
            if pos is not None and taille is not None and list(pos) + list(taille) != list(self.ecran):
                nouveau = [pos[0], pos[1], taille[0], taille[1]]
                if not os.environ.get("RCDASH_CAPTURE"):        # test forcé sous Hyprland : on garde l'écran réglé
                    self.ecran = nouveau
                    if self.sur_ecran:
                        self.sur_ecran(nouveau)
            print("capture portail : écran partagé", pos, taille, "→ écran du jeu", self.ecran, flush=True)
        finally:
            self._ctx.pop_thread_default()

    def _arreter(self):
        if self.pipeline:
            self.pipeline.set_state(self.Gst.State.NULL)
            try:
                self.session_bus.call_sync("org.freedesktop.portal.Desktop", self.session_chemin,
                                           "org.freedesktop.portal.Session", "Close", None, None,
                                           self.Gio.DBusCallFlags.NONE, 2000, None)
            except Exception:
                pass
        self.pipeline = self.appsink = None

    def _surveiller(self):
        while True:
            time.sleep(5)
            with self.verrou:
                if self.pipeline and time.monotonic() - self.derniere > 20:
                    self._arreter()

    def __call__(self, x, y, w, h):
        with self.verrou:
            self.derniere = time.monotonic()
            if self.pipeline is None:
                if time.monotonic() - self.refus < 60:
                    raise RuntimeError("partage d'écran indisponible (nouvel essai dans 1 min)")
                try:
                    self._demarrer()
                except Exception:
                    self.refus = time.monotonic()
                    self._arreter()
                    raise
            echantillon = self.appsink.emit("try-pull-sample", 3 * self.Gst.SECOND)
            if echantillon is None:
                # pas d'image neuve (écran immobile) : on garde la précédente
                img = getattr(self, "image", None)
                if img is None:
                    raise RuntimeError("partage d'écran : aucune image reçue")
            else:
                s = echantillon.get_caps().get_structure(0)
                lw, lh = s.get_value("width"), s.get_value("height")
                tampon = echantillon.get_buffer()
                ok, carte = tampon.map(self.Gst.MapFlags.READ)
                try:
                    pas = len(carte.data) // lh
                    img = Image.frombytes("RGB", (lw, lh), bytes(carte.data), "raw", "RGBX", pas)
                finally:
                    tampon.unmap(carte)
                self.image = img
            self.derniere = time.monotonic()
        ox, oy = self.ecran[0], self.ecran[1]
        ow, oh = self.taille_flux or (self.ecran[2], self.ecran[3])
        kx, ky = img.width / ow, img.height / oh            # écrans à l'échelle (HiDPI)
        boite = (round((x - ox) * kx), round((y - oy) * ky), round((x - ox + w) * kx), round((y - oy + h) * ky))
        morceau = img.crop(boite)
        if morceau.size != (int(w), int(h)):
            morceau = morceau.resize((int(w), int(h)), Image.LANCZOS)
        return morceau


_methode = None


def preparer(dossier, ecran, sur_ecran=None):
    """Choisit la méthode une fois pour toutes (appelé par RC Dash au démarrage)."""
    global _methode
    s = session()
    if s == "x11":
        try:
            _methode = CaptureGdk()
        except Exception as e:
            print("capture X11 :", e, flush=True)
            _methode = None
    elif s == "wlroots":
        _methode = capture_grim
    else:
        _methode = CapturePortail(dossier, ecran)
        _methode.sur_ecran = sur_ecran
    print("capture de l'écran :", s, flush=True)
    return s


def capture(x, y, w, h):
    if _methode is None:
        raise RuntimeError("aucune méthode de capture d'écran")
    return _methode(x, y, w, h)
