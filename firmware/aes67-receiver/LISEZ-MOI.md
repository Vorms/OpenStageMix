# Récepteur ESP32-S3 dans VS Code

Le récepteur et le simulateur sont dans le même espace de travail : `OpenStageMix.code-workspace`, à la racine du dépôt.

## Installation (une seule fois)

1. Installer Git et VS Code, puis récupérer le projet dans un dossier **sans espace ni accent** (la compilation refuse les espaces). Un chemin court évite aussi les limites de Windows, et OneDrive ralentit la compilation :

   ```powershell
   mkdir C:\dev
   cd C:\dev
   git clone -b ptpv2-integre https://github.com/Vorms/OpenStageMix.git
   code OpenStageMix\OpenStageMix.code-workspace
   ```

   Projet déjà récupéré : **Contrôle de code source** (`Ctrl+Maj+G`), menu `...`, **Tirer (Pull)**.

2. Accepter les extensions recommandées. **pioarduino IDE** est une variante de PlatformIO tenue à jour pour les ESP32. Si **PlatformIO IDE** est déjà installée, la désactiver : les deux se gênent.
3. Attendre la fin de l'installation de pioarduino, puis recharger VS Code s'il le demande.
4. Dans le dossier **Récepteur ESP32-S3**, copier `src/wifi_secrets.example.h` sous le nom `src/wifi_secrets.h`. Y mettre le nom et le mot de passe du Wi-Fi 2,4 GHz. Git ignore ce fichier.

## Compiler, envoyer, lire la console

Brancher la carte en USB. Cliquer sur l'icône pioarduino à gauche, puis ouvrir **Project Tasks > esp32s3 > General** :

| Tâche | Utilité |
|---|---|
| **Build** | Compiler seulement |
| **Upload** | Compiler et envoyer à la carte |
| **Monitor** | Ouvrir la console de la carte |
| **Upload and Monitor** | Tout faire, la plus pratique |

La première compilation télécharge les outils Espressif et dure plusieurs minutes. Les suivantes sont beaucoup plus courtes.

## Écouter le simulateur

1. La console de la carte affiche son adresse IP.
2. L'écrire dans `.vscode/settings.json` du dossier **Simulateur PC**, à la ligne `openstagemix.ipCarte`.
3. Dans **Exécuter et déboguer** (`Ctrl+Maj+D`), choisir **1. Envoyer le son à l'ESP32-S3**, puis `Ctrl+F5`.
4. Revenir à la console de la carte et lire les mesures, expliquées dans [README.md](README.md).

## En cas de problème

- **`Copier src/wifi_secrets.example.h...`** à la compilation : l'étape 4 de l'installation manque.
- **`Detected a whitespace character in project paths`** : le dossier du projet contient un espace.
- **Port introuvable :** essayer un autre câble USB (certains ne font que charger) ou l'autre prise USB de la carte. Pour imposer le port, ajouter `upload_port = COM5` et `monitor_port = COM5` dans `platformio.ini`.
- **L'envoi échoue sur `Connecting...`** : garder **BOOT** appuyé, appuyer brièvement sur **RESET**, relâcher **BOOT**, puis relancer l'envoi. Appuyer sur **RESET** à la fin.
- **`Deconnecte (raison ...)` en boucle :** vérifier le nom, le mot de passe et que le réseau est en 2,4 GHz.
- **`ATTENTE` et `recus 0` :** la carte et le PC doivent être sur le même réseau, pas sur un réseau « invité ».
