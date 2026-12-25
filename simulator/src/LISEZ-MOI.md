# Simulateur OpenStageMix dans VS Code

## Installation (une seule fois)

1. Installer Git et Python 3.11 ou plus récent, par exemple dans PowerShell, puis fermer et rouvrir PowerShell :

   ```powershell
   winget install Git.Git
   winget install Python.Python.3.13
   ```

2. Se placer dans un dossier dont le chemin n'a ni espace ni accent, par exemple `C:\dev` (nécessaire pour compiler le programme de l'ESP32-S3), puis récupérer le projet et l'ouvrir :

   ```powershell
   git clone -b ptpv2-integre https://github.com/Vorms/OpenStageMix.git
   code OpenStageMix\OpenStageMix.code-workspace
   ```

   Si `code` n'est pas reconnu : dans VS Code, **Fichier > Ouvrir l'espace de travail à partir du fichier**.

3. Accepter les extensions recommandées (Python et Python Debugger).
4. Si VS Code ne trouve pas Python : `Ctrl+Maj+P`, **Python: Select Interpreter**.

Aucun paquet Python n'est à installer.

## Git dans VS Code

Tout se fait dans **Contrôle de code source** (`Ctrl+Maj+G`) :

- **Récupérer les mises à jour :** menu `...`, puis **Tirer (Pull)**.
- **Enregistrer ses changements :** écrire un message, **Valider (Commit)**, puis **Synchroniser**.

Au premier envoi, une fenêtre demande de se connecter à GitHub. Si Git demande un nom et une adresse :

```powershell
git config --global user.name "Ton nom"
git config --global user.email "ton adresse GitHub"
```

## Interface graphique

Le plus simple : choisir le lancement **0. Interface graphique** (`Ctrl+Maj+D`), puis `Ctrl+F5`. Sans VS Code, dans le dossier `simulator\src` : `py -3 interface.py`.

1. Commencer par **Essai sans carte**, puis **Démarrer** : `Paquets manquants` et `erreurs` doivent rester à 0, ou presque.
2. Choisir ensuite **Envoyer à la carte ESP32-S3** et écrire l'adresse IP affichée par la carte.

La fenêtre retient les réglages. L'envoi tourne dans un processus séparé, donc la fenêtre ne perturbe pas le rythme du son. Les autres lancements utilisent la ligne de commande et restent disponibles.

## Lancer en ligne de commande

Ouvrir **Exécuter et déboguer** (`Ctrl+Maj+D`), choisir un lancement dans la liste, puis faire `Ctrl+F5`.
Pour arrêter : cliquer dans le terminal, puis `Ctrl+C`.

`Ctrl+F5` lance sans débogueur. `F5` marche aussi, mais le débogueur peut perturber le rythme des paquets.

| Lancement | Utilité |
|---|---|
| **0. Interface graphique** | La fenêtre décrite plus haut |
| **1. Envoyer le son à l'ESP32-S3** | Son vers la carte : 2 canaux, 16 bits, paquets de 1 ms |
| **2. Essai sans carte (10 s)** | Le PC s'envoie le son et vérifie les paquets |
| **3. Envoyer en multicast** | Son vers tout le réseau, groupe 239.69.0.1 |
| **4. Audio + maître PTPv2** | Le PC donne aussi l'heure au réseau |
| **5. Moniteur PTPv2** | Mesure l'écart avec le maître, à lancer en plus du 4 |

**Commencer par le 2.** Le vérificateur doit afficher des paquets `valid` et `0 timestamp errors`.

## Envoyer le son à la carte sans l'interface

Le programme de la carte a son propre projet VS Code : voir [son guide](../../firmware/aes67-receiver/LISEZ-MOI.md).

1. Démarrer l'ESP32-S3 et lire son adresse IP dans sa console.
2. L'écrire dans `.vscode/settings.json` du dossier **Simulateur PC**, à la ligne `openstagemix.ipCarte`.
3. Lancer **1. Envoyer le son à l'ESP32-S3**.

L'adresse du PC est trouvée toute seule. Pour l'imposer, ajouter `"--ip", "192.168.1.20"` aux `args` dans `.vscode/launch.json`.
Le nombre de canaux, les bits et la durée des paquets doivent être les mêmes que dans `config.h` du récepteur.

## En cas de problème

- **`ADRESSE_DE_LA_CARTE`** dans une erreur : l'adresse de la carte n'est pas encore écrite dans `settings.json`.
- **La carte ne reçoit rien :** le PC et la carte doivent être sur le même réseau. Un réseau Wi-Fi « invité » bloque souvent les échanges.
- **Le moniteur PTPv2 ne voit rien :** autoriser Python dans le pare-feu Windows, sur le réseau privé.
- **Beaucoup de `skipped slots` à l'arrêt :** le PC a pris du retard. Lancer avec `Ctrl+F5` et fermer les programmes lourds.

Les tests se lancent depuis l'icône **Tests** (bécher) de VS Code. Toutes les options sont dans [README.md](README.md).
