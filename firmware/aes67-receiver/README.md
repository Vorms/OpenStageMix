# Récepteur AES67 de validation (ESP32-S3)

*English: ESP32-S3 Wi-Fi receiver for the PC simulator. It decodes RTP L16/L24, runs a jitter buffer at the local 48 kHz rate without a DAC, and prints buffer and audio statistics. Code comments are in French.*

But : vérifier qu'un ESP32-S3 reçoit et décode correctement le son du simulateur, et mesurer la réserve dont le Wi-Fi a besoin. Aucun DAC n'est nécessaire. Il n'y a pas de PTP : ce programme valide le décodage, pas la conformité AES67.

**État :** la file et le décodage sont testés sur PC avec le vrai simulateur, et le programme compile pour l'ESP32-S3. Il n'a pas encore été essayé sur une vraie carte.

## Essai

Avec VS Code, suivre plutôt [LISEZ-MOI.md](LISEZ-MOI.md). En ligne de commande :

1. Copier `src/wifi_secrets.example.h` sous le nom `src/wifi_secrets.h`, puis y mettre le nom et le mot de passe du Wi-Fi. Le S3 ne voit que le 2,4 GHz. Ce fichier est ignoré par git.
2. Brancher la carte, puis compiler, envoyer et ouvrir la console (adapter le port COM) :

   ```powershell
   pio run -t upload --upload-port COM5
   pio device monitor -p COM5
   ```

3. La carte affiche son adresse et la commande exacte à lancer sur le PC, par exemple :

   ```powershell
   cd simulator\src
   py -3 OpenStageMix.py --channels 2 --bits 16 --packet-us 1000 --port 5004 --unicast 192.168.1.42
   ```

   `--unicast` est l'adresse de la carte. Celle du PC est trouvée toute seule.

Commencer en **unicast** (un seul destinataire). En Wi-Fi, le routeur confirme chaque paquet unicast et le renvoie s'il se perd. Le multicast n'est jamais confirmé et part souvent à bas débit. Pour l'essayer ensuite, retirer `--unicast` : la carte écoute déjà le groupe `239.69.0.1`.

## Lire les mesures

```
[   12 s] LECTURE | reserve min/moy/max = 18.0/20.2/22.0 ms | ecart max 2.6 ms | recus 11980 | perdus 2 | retard 0 | vides 2 | doubles 0 | relances 0
          son : canal 1 = -30.0 dBFS, 400 Hz | canal 2 = -30.0 dBFS, 500 Hz
```

| Mesure | Sens | Période |
|---|---|---|
| `reserve min` | marge réelle ; près de 0, la réserve est trop petite | dernière seconde |
| `reserve moy` | si elle monte ou descend lentement, c'est la dérive des quartz | dernière seconde |
| `ecart max` | plus long silence entre deux paquets ; la réserve doit être plus grande | dernière seconde |
| `perdus` | numéros de séquence jamais arrivés | depuis le démarrage |
| `retard` | paquets arrivés après leur moment de lecture | depuis le démarrage |
| `vides` | paquets remplacés par du silence, donc des trous audibles | depuis le démarrage |
| `doubles` | paquets reçus deux fois | depuis le démarrage |
| `relances` | fois où la file a été vidée puis remplie de nouveau | depuis le démarrage |

- **Le décodage est bon** si chaque canal est à -30 dBFS avec sa fréquence : 400 Hz, 500 Hz, 600 Hz, etc. Un trou décale un peu la fréquence affichée.
- **Des `perdus` ne viennent pas forcément du Wi-Fi.** Si le PC prend du retard, le simulateur saute des paquets. Il en affiche le nombre à l'arrêt (`skipped slots`) : le soustraire des `perdus`.
- **Arrêter le simulateur** ajoute normalement 64 `vides` et 1 `relances`.

## Réduire la réserve

Si `vides` n'augmente pas pendant deux ou trois minutes, réduire `JITTER_RESERVE_MS` dans `src/config.h` : 20, puis 10, puis 5. Tous les autres réglages sont au même endroit et doivent correspondre aux options du simulateur.

**Limite connue :** les horloges du PC et de l'ESP32 ne vont jamais exactement à la même vitesse, et rien ne corrige encore cet écart. Avec 50 millionièmes (50 ppm), la réserve change de 3 ms par minute : 20 ms sont épuisées en 7 minutes environ. Si `reserve moy` descend jusqu'à 0, les `vides` qui suivent viennent de la dérive, pas du Wi-Fi. Relancer le simulateur refait la réserve. La correction de cette dérive est l'étape suivante.

## Organisation du code

| Fichier | Rôle |
|---|---|
| `config.h` | tous les réglages (`#define`) |
| `stream_format.h` | fréquence, canaux, bits, taille d'un paquet |
| `rtp_packet` | lit l'en-tête RTP et convertit le L16 ou le L24 |
| `rtp_session` | vérifie chaque paquet, le décode et le met dans la file |
| `jitter_buffer` | range les paquets, garde la réserve, compte les pertes |
| `playout_engine` | sort les paquets au rythme de l'horloge locale |
| `level_meter` | mesure le niveau et la fréquence de chaque canal |
| `monitor` | met les mesures en forme |
| `wifi_station`, `rtp_receiver`, `playout_task`, `main` | partie propre à l'ESP32 |

## Tests sur PC

```sh
cmake -S test -B build
cmake --build build --config Debug
ctest --test-dir build -C Debug --output-on-failure
```

Sous Linux, `build/pc_receiver` est le même récepteur sans ESP32, à utiliser avec le simulateur.
