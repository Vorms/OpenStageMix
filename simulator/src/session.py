"""Lance le simulateur dans un processus séparé et suit son état.

L'envoi du son demande un rythme régulier : il ne partage donc jamais son
processus avec la fenêtre. Ce module ne dépend pas de Tkinter.
"""
import ipaddress
import json
import os
import queue
import re
import subprocess
import sys
import threading
from dataclasses import asdict, dataclass, fields
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
SIMULATOR = FOLDER / "OpenStageMix.py"

# Modes d'envoi
CARD, MULTICAST, PTP_MASTER, LOCAL_TEST = "carte", "multicast", "ptp", "essai"
MODES = (CARD, MULTICAST, PTP_MASTER, LOCAL_TEST)
CHANNELS = tuple(range(1, 9))
BITS = (16, 24)
PACKET_US = (125, 250, 333, 1000)

STATUS = re.compile(r"status: (\d+) sent, (\d+) skipped")
SUMMARY = re.compile(r"(\d+) packets sent; (\d+) skipped slots")
CHECK = re.compile(r"Flow \d+: (\d+) valid, (\d+) missing, (\d+) timestamp errors, "
                   r"(\d+) invalid/out of order")


@dataclass
class Settings:
    """Réglages choisis dans la fenêtre. Ils doivent correspondre au récepteur."""
    mode: str = CARD
    card_ip: str = ""
    channels: int = 2
    bits: int = 16
    packet_us: int = 1000

    def error(self):
        """Explique le premier réglage invalide, ou renvoie None."""
        if self.mode != CARD:
            return None
        try:
            ip = ipaddress.IPv4Address(self.card_ip)
        except ValueError:
            return "Écris l'adresse IP de la carte, par exemple 192.168.1.42."
        if ip.is_multicast or ip.is_unspecified or int(ip) == 0xFFFFFFFF:
            return "Cette adresse ne désigne pas une carte."
        return None

    def commands(self):
        """Arguments de chaque processus à lancer : l'envoi, puis la vérification."""
        common = ["--channels", str(self.channels), "--bits", str(self.bits),
                  "--packet-us", str(self.packet_us), "--supervised"]
        send = [*common, "--sdp-dir", str(FOLDER / "sdp")]
        if self.mode == CARD:
            return [["--unicast", self.card_ip, *send]]
        if self.mode == MULTICAST:
            return [["--sap", *send]]
        if self.mode == PTP_MASTER:
            return [["--ptp-master", "--sap", *send]]
        local = ["--unicast", "127.0.0.1"]
        return [[*local, *send], [*local, *common, "--check"]]

    def save(self, path):
        path.write_text(json.dumps(asdict(self), indent=4), encoding="utf-8")

    @classmethod
    def load(cls, path):
        """Relit les réglages ; remplace par défaut ce qui manque ou est invalide."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        settings = cls(**{f.name: data[f.name] for f in fields(cls)
                          if type(data.get(f.name)) is f.type})
        default = cls()
        for name, allowed in (("mode", MODES), ("channels", CHANNELS),
                              ("bits", BITS), ("packet_us", PACKET_US)):
            if getattr(settings, name) not in allowed:
                setattr(settings, name, getattr(default, name))
        return settings


@dataclass
class Counters:
    """Dernières mesures reçues du simulateur."""
    sent: int = 0
    skipped: int = 0
    valid: int = 0
    missing: int = 0
    errors: int = 0
    streaming: bool = False

    def update(self, line):
        """Lit une ligne du simulateur. Renvoie False si elle est à montrer au journal."""
        if match := STATUS.match(line) or SUMMARY.match(line):
            self.sent, self.skipped = map(int, match.groups())
            return match.re is STATUS
        if match := CHECK.match(line):
            self.valid, self.missing, stamps, invalid = map(int, match.groups())
            self.errors = stamps + invalid
            return True
        if line.startswith("Streaming"):
            self.streaming = True
            return True
        return False


class Session:
    """Un envoi en cours : un ou deux processus et leurs messages."""

    def __init__(self, settings):
        self.counters = Counters()
        self.lines = queue.Queue()
        self.processes = []
        self.readers = []
        environment = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
        try:
            for arguments in settings.commands():
                process = subprocess.Popen(
                    [sys.executable, str(SIMULATOR), *arguments], cwd=FOLDER,
                    env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                self.processes.append(process)
                reader = threading.Thread(target=self._read, args=(process,), daemon=True)
                reader.start()
                self.readers.append(reader)
        except OSError:
            self.stop()
            raise

    def _read(self, process):
        with process.stdout:
            for line in process.stdout:
                self.lines.put(line.rstrip())

    def poll(self):
        """Met les compteurs à jour et renvoie les lignes à montrer au journal."""
        shown = []
        while True:
            try:
                line = self.lines.get_nowait()
            except queue.Empty:
                return shown
            if line and not self.counters.update(line):
                shown.append(line)

    def stop(self):
        """Demande l'arrêt. Le simulateur s'arrête quand son entrée se ferme."""
        for process in self.processes:
            try:
                process.stdin.close()
            except OSError:
                pass

    def kill(self):
        for process in self.processes:
            if process.poll() is None:
                process.kill()

    @property
    def any_ended(self):
        return any(p.poll() is not None for p in self.processes)

    @property
    def finished(self):
        """Vrai quand tout est arrêté et que les derniers messages sont lus."""
        return (all(p.poll() is not None for p in self.processes) and
                not any(r.is_alive() for r in self.readers))

    @property
    def failed(self):
        return any(p.poll() not in (None, 0) for p in self.processes)
