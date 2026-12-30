# Installer Luminara sur le Pixel 9 Pro — guide complet

> ⚠️ **AVANT TOUT**
> - Ça **efface tout** le téléphone (le déverrouillage du bootloader wipe les données).
> - **Appels d'urgence non testés** avec le kernel mainline. Ne rends pas ce téléphone indispensable.
> - Le retour au stock est possible via [Android Flash Tool](https://flash.android.com).
> - Garde le téléphone chargé (> 50 %) et un bon câble USB.

## Étape 0 — Ce dont tu as besoin

- Un PC **Windows** (pour le `.bat`) avec internet.
- Le dossier du repo Luminara : `flash_recovery.bat` + le fichier `luminara-caiman-*.zip` (depuis la Release GitHub, onglet *Releases* du repo).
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
   adb sideload luminara-caiman-0.1-AAAAMMJJ.zip
   ```
   Le zip (AnyKernel3) remplace le kernel dans `boot_a/b` et le dtb dans `vendor_kernel_boot_a/b`. **Il ne supprime rien** (pas de wipe data).
4. Une fois terminé : dans OrangeFox → **Reboot → System**.

## Étape 4 — Boot Luminara

Au démarrage, tu es sur Linux (kernel mainline, shell busybox) :

- **Écran du téléphone** : console sur VT1 (police TER16x32) — kernel messages + shell.
- **Port série** : `ttySAC0` à 921600 bauds (dongle [usb-cereal](https://github.com/oxda/usb-cereal) si tu en as un).
- **Câble USB (recommandé)** : branche le téléphone au PC → Windows voit une carte réseau « USB Ethernet Gadget » → DHCP automatique (le PC reçoit une IP en 192.168.237.x) → ouvre **PuTTY** → hôte `192.168.237.1`, protocole **Telnet** → shell root Luminara.

Quelques commandes utiles dans le shell : `uname -a`, `dmesg`, `ip a`, `ls /sys/class/graphics`, `poweroff`.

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
