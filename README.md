# luminara

**Luminara** = un Linux (boot + shell) pour le **Google Pixel 9 Pro** (`caiman`, Tensor G4 / zumapro), installé **comme une custom ROM** : recovery custom flashable en un clic, puis un `.zip` à sideload depuis le recovery.

> Statut : v1 = boot Linux + shell uniquement. Pas d'Android, pas d'interface graphique (plus tard).

## Le principe

Le Pixel 9 Pro n'a pas de partition `recovery` : le recovery vit dans la partition **`vendor_boot`** (A/B). Le kernel lui vit dans **`boot`**, et le device tree dans **`vendor_kernel_boot`**.

| Livrable | Partition | Comment |
|---|---|---|
| **Recovery OrangeFox R11.3 RC5 (zumapro)** | `vendor_boot` (les 2 slots) | `flash_recovery.bat` — télécharge, vérifie, flashe, redémarre en recovery |
| **Luminara Linux** (kernel mainline + shell) | `boot` + `vendor_kernel_boot` (les 2 slots) | `luminara-caiman-*.zip` → `adb sideload` depuis OrangeFox |

Le kernel Luminara est le port mainline de [WoodenWillis/Tensor-mainline](https://github.com/WoodenWillis/Tensor-mainline) (branche `Sovereign`), compilé avec le defconfig `caiman_defconfig`. L'initramfs (rootfs busybox basé sur Alpine, avec `/bin/sh`, `telnetd`, `udhcpd`) est **embarqué dans le kernel** (`CONFIG_INITRAMFS_SOURCE` + `CONFIG_INITRAMFS_FORCE`) : le téléphone boote donc **auto-contenu**, sans rien demander aux partitions Android.

Le `.zip` est un **AnyKernel3** (le format custom ROM standard) : il repack les images `boot_a/b` (kernel) et `vendor_kernel_boot_a/b` (dtb) **sans toucher au ramdisk ni effacer quoi que ce soit**. C'est exactement le flow utilisé par la communauté pour le Pixel 9 / 9 Pro / 9 Pro XL.

## Démarrage rapide (Windows)

1. **Déverrouille le bootloader** (une seule fois) — ça efface le téléphone :
   - Paramètres → À propos → appuie 7× sur « Numéro de build » → Options développeur → active « Débogage USB » et « Déverrouillage OEM ».
   - `adb reboot bootloader` puis `fastboot flashing unlock`, confirme sur le téléphone.
2. **Double-clique sur `flash_recovery.bat`** → il installe OrangeFox et redémarre dessus.
3. Dans OrangeFox : **Avancé → ADB Sideload** (ou depuis le PC : `adb reboot sideload`), puis sur le PC :
   ```
   adb sideload luminara-caiman-<version>.zip
   ```
4. Redémarre le système depuis le recovery → **Luminara boot**.

## Accéder au shell après le boot

Le kernel a `console=tty0 console=ttySAC0,921600` : un shell tourne sur l'écran du téléphone (VT1, police TER16x32) et sur le port série (il faut le dongle [usb-cereal](https://github.com/oxda/usb-cereal)). Mais la voie la plus simple :

- **Branche simplement le câble USB au PC.** Le gadget USB NCM (intégré au kernel) fait apparaître une interface réseau.
- Le téléphone lance un serveur **DHCP** (IP du téléphone : `192.168.237.1`) et un **telnetd**.
- Sur le PC : ouvre PuTTY → hôte `192.168.237.1` → protocole **Telnet** → tu as le shell root.

## Ce qui marche / pas (kernel mainline Sovereign)

✅ Boot, CPU, écran (60/120 Hz), tactile Synaptics, UFS, USB (gadget), WiFi BCM4390, GPU Panthor, haut-parleurs, modem LTE/SMS.
🛠️ Pas encore : audio en appel, caméra principale, BT, NFC.
⚠️ **Appels d'urgence non testés** — ne compte pas sur ce téléphone pour appeler.

## Structure du dépôt

```
flash_recovery.bat        Script Windows : flash OrangeFox sur vendor_boot (2 slots) + reboot recovery
device/caiman/            Fiche device : partitions, cmdline, sources
rootfs-overlay/           Notre overlay rootfs (inittab, rc.luminara, telnetd, udhcpd…)
kernel-fragments/         Fragments kconfig ajoutés au caiman_defconfig
scripts/                  build_rootfs.sh / build_kernel.sh / build_zip.sh / build_all.sh
.github/workflows/        CI : construit le kernel + le zip et publie une Release GitHub
docs/                     INSTALL.md (installation détaillée), BUILD.md (compiler soi-même)
```

## Build

Tout est compilable en un clic par la CI GitHub (onglet **Actions → Build Luminara → Run workflow**) : kernel `Image`, `caiman.dtb`, `Image.lz4`, `dtb` et le `.zip` flashable, publiés en Release. Pour compiler en local : voir `docs/BUILD.md` (Linux/WSL, cross-toolchain `aarch64-linux-gnu-`).

## Crédits

- Kernel : [WoodenWillis/Tensor-mainline](https://github.com/WoodenWillis/Tensor-mainline) (GPL-2.0)
- Recovery : [OrangeFox Recovery Project](https://orangefox.download) — build zumapro par [leegarchat](https://github.com/leegarchat/twrp_device_google_pixels/releases) (RC5)
- Zip flashable : [AnyKernel3](https://github.com/osm0sis/AnyKernel3) par osm0sis — config zumapro d'après [Ante0/AnyKernel3](https://github.com/Ante0/AnyKernel3) (branche `sultan-17-zumapro`)
- Rootfs : [Alpine Linux](https://alpinelinux.org) minirootfs (aarch64)
