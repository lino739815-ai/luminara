# Installer Luminara OS sur le Pixel 9 Pro — guide complet

> ⚠️ **AVANT TOUT**
> - Ça **efface tout** le téléphone (déverrouillage bootloader + le zip remplace userdata).
> - **Appels d'urgence non testés** avec le kernel mainline. Ne rends pas ce téléphone indispensable.
> - Le retour au stock est possible via [Android Flash Tool](https://flash.android.com).
> - Garde le téléphone chargé (> 50 %) et un bon câble USB.

## Étape 0 — Ce dont tu as besoin

- Un PC **Windows** (pour le `.bat`) avec internet.
- `flash_recovery.bat` + `luminara-caiman-*.zip` (Release GitHub du repo).
- Un Pixel 9 Pro (`caiman`) — pas le Pro XL (`komodo`) ni le 9 (`tokay`).

## Étape 1 — Déverrouiller le bootloader (une fois)

1. Paramètres → À propos du téléphone → appuie **7×** sur « Numéro de build » → retour → Système → Options développeur.
2. Active **Débogage USB** et **Déverrouillage OEM**.
3. Sur le PC : `adb reboot bootloader` (ou éteins + POWER + VOLUME BAS).
4. Sur le PC : `fastboot flashing unlock` → confirme sur le téléphone avec les boutons volume.
5. Le téléphone wipe et redémarre. **Refais l'étape 2** (l'option « Déverrouillage OEM » peut rester activée).

## Étape 2 — Installer le recovery OrangeFox (le `.bat`)

Double-clique sur **`flash_recovery.bat`**. Il fait tout :

1. Télécharge `platform-tools` (adb + fastboot) s'ils ne sont pas installés.
2. Télécharge OrangeFox R11.3 RC5 pour zumapro (64 Mo) et vérifie son SHA256.
3. Redémarre le téléphone en mode bootloader.
4. Flashe OrangeFox dans `vendor_boot` **des deux slots** (`--slot=all`).
5. Redémarre en recovery → tu tombes sur **OrangeFox**.

Si le `.bat` échoue : vérifie le câble, les drivers USB Google (`usbdriver`), et que le téléphone est bien en mode bootloader.

## Étape 3 — Sideload le zip Luminara

1. Sur le PC : `adb devices` → le téléphone doit apparaître en `sideload` ou `recovery`.
2. Dans OrangeFox : **Advanced → ADB Sideload → Swipe to Start Sideload**.
   (Ou depuis le PC : `adb reboot sideload` puis attends `adb devices` → `sideload`.)
3. Sur le PC :
   ```
   adb sideload luminara-caiman-0.3-AAAAMMJJ.zip
   ```
   Le zip (AnyKernel3) :
   - remplace le kernel dans `boot_a/b` et le dtb dans `vendor_kernel_boot_a/b` ;
   - écrit le **système Luminara OS complet** (`rootfs.ext4` : Alpine + interface Luminara UI) sur `userdata` — **la partition userdata est effacée et remplacée**, c'est l'installation type custom ROM.
4. Une fois terminé : dans OrangeFox → **Reboot → System**.

## Étape 4 — Boot Luminara OS

Au démarrage : kernel → initramfs embarqué → `switch_root` sur userdata → **session graphique** :

- **Écran verrouillé** : glisse vers le haut pour déverrouiller.
- **Home** : tape une icône pour ouvrir l'app (Réglages, Horloge, Calculette, Terminal, À propos).
- **Centre de contrôle** : glisse depuis le **coin haut-droit** → Wi-Fi, avion, rotation, torche, luminosité (réelle, sysfs), volume, Éteindre/Réglages/Verrouiller.
- **Volet notifications** : glisse depuis le **coin haut-gauche**.
- **Terminal** : clavier AZERTY tactile, exécute de vraies commandes shell (`uname -a`, `dmesg`, `ip a`…).
- **Shell secours** : branche le câble USB → PuTTY Telnet `192.168.237.1` (marche même sans session graphique).

## Étape 5 — Android (optionnel, Waydroid)

1. Ouvre l'app **Android** sur le téléphone (ou Réglages → Android).
2. **1. Installer Android (images)** : télécharge ~1 Go d'images Android sur le téléphone (Wi-Fi/USB requis, plusieurs minutes).
3. **2. Ouvrir Android** : la session Android s'affiche. Pour installer une APK : dans le Terminal Luminara, `waydroid app install /chemin/fichier.apk`, ou depuis le PC via adb (Waydroid écoute sur le port réseau habituel).
4. Ferme la fenêtre Android pour revenir à Luminara.

> Play Integrity ne passe pas : banques et Snapchat risquent d'être bloqués (voir README).

## Revenir au stock

`adb reboot bootloader` puis [Android Flash Tool](https://flash.android.com) (choisir Pixel 9 Pro, image d'usine) — ça réécrit boot/vendor_boot/vendor_kernel_boot d'origine. Re-verrouillage possible ensuite (`fastboot flashing lock`).

## Dépannage

| Symptôme | Piste |
|---|---|
| Le `.bat` ne voit pas le téléphone en fastboot | Autre port USB / câble, drivers Google USB, mode bootloader confirmé à l'écran |
| `adb sideload` échoue à ~47 % | Normal pour les gros zips si le câble bouge — relance ; vérifie aussi la version de platform-tools |
| Le téléphone ne boot plus (écran noir) | POWER + VOLUME BAS → fastboot → reflash stock via Android Flash Tool |
| Boot boucle sur le logo | `fastboot flashing get_unlock_ability`… plutôt : Android Flash Tool pour repartir du stock |
| Le tactile ne marche pas dans OrangeFox | Normal sans slot Android vivant : utilise adb sideload au PC, ou souris USB-OTG |
