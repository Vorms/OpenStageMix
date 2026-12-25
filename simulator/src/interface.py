#!/usr/bin/env python3
"""Fenêtre de commande du simulateur OpenStageMix.

Lancer : py -3 interface.py
La ligne de commande (OpenStageMix.py) reste utilisable sans cette fenêtre.
"""
import sys
import time
import tkinter as tk
from tkinter import ttk

import session

CONFIG = session.FOLDER / "interface_config.json"
REFRESH_MS = 200
STOP_TIMEOUT_S = 3
LOG_LINES = 500

MODE_LABELS = {
    session.CARD: "Envoyer à la carte ESP32-S3",
    session.MULTICAST: "Envoyer à tout le réseau (multicast)",
    session.PTP_MASTER: "Envoyer à tout le réseau et donner l'heure PTPv2",
    session.LOCAL_TEST: "Essai sans carte : ce PC s'envoie le son et le vérifie",
}
PACKET_LABELS = {125: "125 µs", 250: "250 µs", 333: "333 µs", 1000: "1 ms"}
GREY, GREEN, ORANGE, RED = "#6b7280", "#15803d", "#b45309", "#b91c1c"


def number(value):
    return f"{value:,}".replace(",", " ")


class Application(ttk.Frame):
    """La fenêtre : réglages, boutons, état de l'envoi et journal."""

    def __init__(self, root, config=CONFIG):
        super().__init__(root, padding=16)
        self.root, self.config_path = root, config
        self.session = None
        self.started = self.stopping_since = None
        self.closing = False

        saved = session.Settings.load(config)
        self.mode = tk.StringVar(value=saved.mode)
        self.card_ip = tk.StringVar(value=saved.card_ip)
        self.channels = tk.StringVar(value=str(saved.channels))
        self.bits = tk.StringVar(value=str(saved.bits))
        self.packet = tk.StringVar(value=PACKET_LABELS[saved.packet_us])

        root.title("Simulateur OpenStageMix")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.grid(sticky="nsew")
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self._build_mode()
        self._build_format()
        self._build_buttons()
        self._build_state()
        self._build_log()
        self._show_state("Arrêté", GREY)
        self._update_controls()
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())

    # --- Construction de la fenêtre ------------------------------------------

    def _build_mode(self):
        box = ttk.LabelFrame(self, text="Que faire ?", padding=12)
        box.grid(sticky="ew")
        box.columnconfigure(1, weight=1)
        self.mode_buttons = []
        for mode, label in MODE_LABELS.items():
            button = ttk.Radiobutton(box, text=label, value=mode, variable=self.mode,
                                     command=self._update_controls)
            button.grid(columnspan=2, sticky="w", pady=2)
            self.mode_buttons.append(button)
        ttk.Label(box, text="Adresse IP de la carte").grid(column=0, sticky="w", pady=(10, 0))
        self.ip_entry = ttk.Entry(box, textvariable=self.card_ip, width=18)
        self.ip_entry.grid(row=len(MODE_LABELS), column=1, sticky="w", padx=12, pady=(10, 0))
        self.ip_entry.bind("<Return>", lambda _: self.start())

    def _build_format(self):
        box = ttk.LabelFrame(self, text="Format du son", padding=12)
        box.grid(sticky="ew", pady=12)
        self.format_boxes = []
        choices = (("Canaux", self.channels, session.CHANNELS),
                   ("Bits", self.bits, session.BITS),
                   ("Paquet", self.packet, tuple(PACKET_LABELS.values())))
        for i, (label, variable, values) in enumerate(choices):
            ttk.Label(box, text=label).grid(row=0, column=2 * i, padx=(0 if i == 0 else 18, 6))
            combo = ttk.Combobox(box, textvariable=variable, values=values, width=7,
                                 state="readonly")
            combo.grid(row=0, column=2 * i + 1)
            self.format_boxes.append(combo)
        ttk.Label(box, text="Doit être identique à config.h du récepteur.",
                  foreground=GREY).grid(row=1, columnspan=6, sticky="w", pady=(8, 0))

    def _build_buttons(self):
        bar = ttk.Frame(self)
        bar.grid(sticky="ew")
        self.start_button = ttk.Button(bar, text="Démarrer", command=self.start)
        self.stop_button = ttk.Button(bar, text="Arrêter", command=self.stop)
        self.start_button.grid(row=0, column=0, ipadx=12, ipady=4)
        self.stop_button.grid(row=0, column=1, ipadx=12, ipady=4, padx=8)

    def _build_state(self):
        box = ttk.LabelFrame(self, text="État", padding=12)
        box.grid(sticky="ew", pady=12)
        box.columnconfigure(0, weight=1)
        self.state_label = ttk.Label(box, font=("TkDefaultFont", 12, "bold"), wraplength=460)
        self.state_label.grid(sticky="w")
        self.detail_label = ttk.Label(box, justify="left", wraplength=460)
        self.detail_label.grid(sticky="w", pady=(6, 0))

    def _build_log(self):
        box = ttk.LabelFrame(self, text="Journal", padding=8)
        box.grid(sticky="nsew")
        self.rowconfigure(self.grid_size()[1] - 1, weight=1)
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)
        self.log = tk.Text(box, height=8, width=70, wrap="word", state="disabled",
                           font="TkFixedFont", relief="flat")
        scroll = ttk.Scrollbar(box, command=self.log.yview)
        self.log.configure(yscrollcommand=scroll.set)
        self.log.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

    # --- Actions -------------------------------------------------------------

    def settings(self):
        packet = next(us for us, label in PACKET_LABELS.items() if label == self.packet.get())
        return session.Settings(self.mode.get(), self.card_ip.get().strip(),
                                int(self.channels.get()), int(self.bits.get()), packet)

    def start(self):
        if self.session:
            return
        settings = self.settings()
        if error := settings.error():
            self._show_state(error, RED)
            self.ip_entry.focus_set()
            return
        self._clear_log()
        try:
            settings.save(self.config_path)
        except OSError as e:
            self._write_log(f"Réglages non enregistrés : {e}")
        try:
            self.session = session.Session(settings)
        except OSError as e:
            self._show_state(f"Lancement impossible : {e}", RED)
            return
        self.started = self.stopping_since = None
        waiting = ("Démarrage : 6 secondes d'écoute avant de donner l'heure PTPv2"
                   if settings.mode == session.PTP_MASTER else "Démarrage")
        self._show_state(waiting, ORANGE)
        self._update_controls()
        self.after(REFRESH_MS, self._refresh)

    def stop(self):
        if self.session and self.stopping_since is None:
            self.stopping_since = time.monotonic()
            self.session.stop()
            self._show_state("Arrêt en cours", ORANGE, self.detail_label["text"])
            self._update_controls()

    def close(self):
        """Arrête l'envoi avant de fermer la fenêtre."""
        self.closing = True
        if self.session:
            self.stop()
        else:
            self.root.destroy()

    # --- Suivi de l'envoi ----------------------------------------------------

    def _refresh(self):
        current = self.session
        finished = current.finished        # avant poll : aucun dernier message n'est perdu
        for line in current.poll():
            self._write_log(line)
        if finished:
            self._finish()
            return
        now = time.monotonic()
        if self.stopping_since is not None:
            if now - self.stopping_since > STOP_TIMEOUT_S:
                current.kill()
        elif current.any_ended:
            self.stop()                    # un processus est tombé : arrêter l'autre
        elif current.counters.streaming:
            self.started = self.started or now
            seconds = int(now - self.started)
            self._show_state(f"Envoi en cours depuis {seconds // 60} min {seconds % 60:02d} s",
                             GREEN, self._details())
        self.after(REFRESH_MS, self._refresh)

    def _finish(self):
        failed, asked = self.session.failed, self.stopping_since is not None
        details = self._details()
        self.session = None
        if self.closing:
            self.root.destroy()
            return
        if failed:
            self._show_state("Arrêté à cause d'une erreur : voir le journal", RED, details)
        else:
            self._show_state("Arrêté" if asked else "Terminé", GREY, details)
        self._update_controls()

    def _details(self):
        c = self.session.counters
        if not c.sent:
            return ""
        lines = [f"Paquets envoyés : {number(c.sent)}",
                 f"Paquets sautés par le PC : {number(c.skipped)}"]
        if len(self.session.processes) > 1:
            lines += [f"Paquets reçus et corrects : {number(c.valid)}",
                      f"Paquets manquants : {number(c.missing)}, erreurs : {number(c.errors)}"]
        return "\n".join(lines)

    # --- Affichage -----------------------------------------------------------

    def _show_state(self, text, colour, details=""):
        self.state_label.configure(text=text, foreground=colour)
        self.detail_label.configure(text=details)

    def _update_controls(self):
        idle = self.session is None
        for button in self.mode_buttons:
            button.configure(state="normal" if idle else "disabled")
        for combo in self.format_boxes:
            combo.configure(state="readonly" if idle else "disabled")
        card = idle and self.mode.get() == session.CARD
        self.ip_entry.configure(state="normal" if card else "disabled")
        self.start_button.configure(state="normal" if idle else "disabled")
        stoppable = not idle and self.stopping_since is None
        self.stop_button.configure(state="normal" if stoppable else "disabled")

    def _write_log(self, line):
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        extra = int(self.log.index("end-1c").split(".")[0]) - LOG_LINES
        if extra > 0:
            self.log.delete("1.0", f"{extra + 1}.0")
        self.log.configure(state="disabled")
        self.log.see("end")

    def _clear_log(self):
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")


def main():
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)     # texte net sur écran agrandi
        except (AttributeError, OSError):
            pass
    root = tk.Tk()
    Application(root)
    root.mainloop()


if __name__ == "__main__":
    main()
