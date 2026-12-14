# OpenStageMix · RTP/L24 test generator

[Guide en français](#guide-en-français) · [Python source](OpenStageMix.py)

Use a laptop as a 16-channel test source while developing the Linux or ESP32 receiver without a mixer or internet access. This standalone Python prototype exercises the RTP audio transport used in AES67. It uses a free-running local clock and has no PTPv2, SAP or RTCP. It does not implement OSM-P0 or the planned C++ simulator. A receiver requiring PTP lock may reject these streams.

## Quick start

Install Python 3.9 or later before travelling. No pip packages or build steps are needed. From the repository root run `cd simulator/src`. If you downloaded just the script, open a terminal in its folder. Use a writable directory for the generated SDP files.

**Windows** — start the checker first, then the sender in a second terminal in the same folder. The loopback example needs no external hardware.

```powershell
py -3 OpenStageMix.py --ip 127.0.0.1 --check --seconds 15
```

```powershell
py -3 OpenStageMix.py --ip 127.0.0.1 --seconds 5
```

**Linux** — use the same two terminals.

```bash
python3 OpenStageMix.py --ip 127.0.0.1 --check --seconds 15
```

```bash
python3 OpenStageMix.py --ip 127.0.0.1 --seconds 5
```

Start the sender within ten seconds of the checker. Expect 5,000 packets per flow in five seconds if the OS keeps up. Statistics are cumulative and printed in French. The checker uses this generator's SSRCs. It checks packet size, RTP headers, sequence gaps and timestamp increments, without playing audio or verifying PCM content. Restart the checker between runs.

## Ethernet test with an ESP32

Use a wired LAN. For an isolated bench, assign the PC 192.168.1.20/24 and the board 192.168.1.21/24 if available. No gateway is needed. On an existing LAN use the actual addresses. Find the PC's Ethernet IPv4 with `ipconfig` or `ip -4 addr`. **--ip is the PC interface address.** Loopback traffic stays on the PC.

```powershell
py -3 OpenStageMix.py --ip 192.168.1.20 --channels 2 --solo 1
```

Join 239.69.0.1 via IGMP on the board's Ethernet interface and bind UDP port 5004. Expect 300 bytes of UDP payload, channel 1 at 400 Hz and channel 2 silent. Keep headphone volume at minimum before enabling playback. Stop with Ctrl+C. For 16 channels omit both --channels and --solo and join both groups below. Use the same channel count and port on the Python checker as on the sender.

## Packet layout

Each millisecond the sender transmits one packet per group, with a shared RTP timestamp. Groups contain up to eight channels. The last group contains only the remaining channels. Multicast TTL is 1. Each launch writes OpenStageMix_1.sdp and so on in the current directory, replacing matching files. These are local stream descriptions without a PTP reference.

| Channels / Canaux | Group / Groupe | SSRC | UDP payload / Données UDP |
|---|---|---|---|
| 1–8 | 239.69.0.1 | 0x4F530001 | 1164 B |
| 9–16 | 239.69.0.2 | 0x4F530002 | 1164 B |
| 17–24 | 239.69.0.3 | 0x4F530003 | 1164 B |
| 25–32 | 239.69.0.4 | 0x4F530004 | 1164 B |

RTP v2, PT 96, no extensions. Bytes 0–1 are 0x80 0x60. Bytes 2–3 hold the sequence number, 4–7 the timestamp and 8–11 the SSRC, all in network order. Sequence numbers start independently and wrap at 16 bits. Align flows by timestamp (+48 per ms, modulo 2³²), not by sequence number. Each packet carries 48 frames of signed big-endian L24 PCM at 48 kHz. With N channels in the group, frame i and local channel c (both zero-based) start at byte `12 + 3*(i*N+c)` of the UDP payload. Sign-extend to int32. Total UDP payload is `12 + 144*N` bytes.

## Options

| Argument | Default | Effect / Effet |
|---|---|---|
| --ip | required | Local IPv4 / IPv4 locale du PC |
| --channels | 16 | 1–32 inputs / entrées |
| --port | 5004 | UDP port / port UDP |
| --mode | tone | tone or silence / sinusoïdes ou silence |
| --db | -30 | Peak dBFS per channel, -90 to -12 / niveau crête par canal |
| --solo | 0 | 0 = all, otherwise one active channel / tous ou un seul canal actif |
| --seconds | 0 | 0 = until Ctrl+C / jusqu’à Ctrl+C |
| --drop | 0 | Skip one packet in N per flow, N ≥ 2 / omettre un paquet sur N par flux |
| --check | off | Receive only / réception seule |
| --help | | Show examples / afficher les exemples |

The sender precomputes repeating 10 ms blocks. Channel C (starting at 1) uses a test frequency of 300 + 100 × C Hz. Try --drop 100 to simulate 1% loss. Only gaps between received packets are detectable. The sender catches up after short scheduling delays and skips intervals when at least 6 ms behind. Bursts and extra losses are possible. Use this for functional tests, never for physical latency measurements.

## Guide en français

Le PC remplace le boîtier de scène pour tester le décodage des paquets, le classement des canaux et la gestion des pertes. Ce prototype Python reproduit le transport RTP/L24 utilisé par AES67. Son horloge locale fonctionne sans synchronisation PTPv2. Il ne fournit ni annonces SAP ni RTCP. Un appareil exigeant une horloge PTP peut refuser le flux. Le protocole OSM-P0 et le futur simulateur C++ sont distincts.

### Premier essai sans matériel

Prévoir Python 3.9 ou plus récent. Aucune dépendance externe. Depuis la racine du dépôt, lancer `cd simulator/src` dans deux terminaux. Avec le fichier seul, ouvrir les terminaux dans son dossier. Sous Linux remplacer `py -3` par `python3`.

1. Démarrer le contrôle dans le premier terminal.
2. Dans les dix secondes, démarrer l’émetteur dans le second.
3. Vérifier les compteurs cumulés. Sans retard important, chaque flux affiche 5 000 paquets reçus, zéro manquant et zéro erreur. Le contrôleur ne joue aucun son. Relancer le contrôleur avant chaque nouvel essai.

```powershell
py -3 OpenStageMix.py --ip 127.0.0.1 --check --seconds 15
```

```powershell
py -3 OpenStageMix.py --ip 127.0.0.1 --seconds 5
```

### Essai sur le réseau Ethernet

Relier le PC et l’ESP32 au même réseau filaire. Sans routeur, utiliser par exemple 192.168.1.20 et 192.168.1.21 avec le masque 255.255.255.0. Sur un réseau existant, relever l’adresse Ethernet du PC avec `ipconfig` ou `ip -4 addr`. Remplacer 192.168.1.20 par cette adresse. La boucle locale 127.0.0.1 ne sort pas du PC.

```powershell
py -3 OpenStageMix.py --ip 192.168.1.20 --channels 2 --solo 1
```

Sur l’ESP32, rejoindre le groupe 239.69.0.1 par IGMP et écouter le port UDP 5004. Attendre 300 octets par paquet UDP, 400 Hz à gauche et du silence à droite si les deux canaux sont envoyés en stéréo. Régler le volume du casque au minimum avant écoute. Arrêter avec Ctrl+C.

Pour 16 canaux, rejoindre aussi 239.69.0.2 et lancer une seule des commandes suivantes à la fois.

```powershell
# 16 entrées, de 400 à 1 900 Hz
py -3 OpenStageMix.py --ip 192.168.1.20

# Vérifier le premier canal du second groupe, à 1 200 Hz
py -3 OpenStageMix.py --ip 192.168.1.20 --solo 9

# Simuler 1 % de pertes pendant 10 secondes
py -3 OpenStageMix.py --ip 192.168.1.20 --drop 100 --seconds 10

# Tester le transport sans signal sonore
py -3 OpenStageMix.py --ip 192.168.1.20 --mode silence
```

Le script prépare 10 ms de données en mémoire. Chaque milliseconde il envoie 48 échantillons par canal et par groupe. Les fichiers SDP de chaque groupe sont réécrits dans le dossier courant. Les numéros de séquence sont indépendants. Pour aligner les deux flux, utiliser le timestamp RTP commun, qui avance de 48 par milliseconde. Voir le tableau des groupes ci-dessus.

Pour N canaux par groupe, compter 12 + 144 × N octets de données UDP. Après les 12 octets RTP, lire les échantillons signés sur trois octets, poids fort en premier, en alternant les canaux. Étendre le signe sur 32 bits. Le canal C produit 300 + 100 × C Hz, C commençant à 1.

### Diagnostic / Troubleshooting

- Wireshark sur la carte Ethernet / on the Ethernet adapter — `udp.port == 5004 && ip.dst == 239.69.0.1`.
- Aucun paquet / no packets — vérifier IPv4 locale, abonnement IGMP et pare-feu du réseau privé. Check the local interface, multicast membership and private LAN firewall.
- Paquets invalides / invalid packets — utiliser le même nombre de canaux et le même port aux deux extrémités. Match channel count and UDP port.
- Un retard de 1 à 5 ms peut produire une rafale de rattrapage. À partir de 6 ms de retard, le générateur saute des intervalles. Le contrôle ne détecte que les pertes entre deux paquets reçus. Ces essais ne mesurent pas la latence physique.
