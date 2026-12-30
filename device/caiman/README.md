# Device : Google Pixel 9 Pro (`caiman`)

## Identité

| | |
|---|---|
| Nom commercial | Google Pixel 9 Pro |
| Codename | `caiman` |
| SoC | Google Tensor G4 (`zumapro`) |
| Kernel stock | Linux 6.1 (GKI android14-6.1) |
| Partitions boot | A/B (slots `a` et `b`) |

## Partitions concernées par Luminara

| Partition | Taille | Contenu | Action Luminara |
|---|---|---|---|
| `boot_a` / `boot_b` | 0x04000000 (64 Mo) | boot image v4 : kernel + cmdline | kernel `Image` (initramfs embarqué) — via zip AnyKernel3 |
| `vendor_kernel_boot_a/b` | 0x04000000 (64 Mo) | ramdisk vendor + **dtb** + modules GKI | dtb `caiman.dtb` — via zip AnyKernel3 |
| `vendor_boot_a/b` | 0x04000000 (64 Mo) | vendor ramdisk + **recovery** | OrangeFox R11.3 RC5 zumapro — via `flash_recovery.bat` |
| `dtbo` | 0x01000000 (16 Mo) | overlays DT | touché (stock conservé) |
| `init_boot` | 0x00800000 (8 Mo) | ramdisk générique Android | ignoré (INITRAMFS_FORCE) |
| `super` | ~8 Gio | system/vendor/product dynamiques | ignoré (Linux-only) |

## Boot image v4 (caiman)

- `BOARD_BOOT_HEADER_VERSION := 4`, page 4096 (BoardConfig zumapro, AOSP/LineageOS).
- Le dtb est chargé par le bootloader depuis `vendor_kernel_boot` (le flow AnyKernel3 zumapro remplace kernel → `boot`, dtb → `vendor_kernel_boot`).
- Le bootloader Pixel (ABL) démarre une `Image` arm64 non compressée sans problème (header `Image` natif) ; les GKI stock utilisent lz4 pour le temps de boot.

## Kernel mainline Luminara

- Source : [WoodenWillis/Tensor-mainline](https://github.com/WoodenWillis/Tensor-mainline), branche `Sovereign` (Linux mainline, base v7.4-rc6).
- Defconfig : `arch/arm64/configs/caiman_defconfig` (embarque le cmdline force ci-dessous).
- Fragment Luminara : `RUST`/`ANDROID_BINDER_IPC_RUST` off ; `VT`/`VT_CONSOLE`/`FRAMEBUFFER_CONSOLE` on ; `INITRAMFS_SOURCE=rootfs-luminara` + `INITRAMFS_FORCE=y`.
- Cmdline force (du defconfig Sovereign) :
  `earlycon=exynos4210,mmio32,0x10870000 console=tty0 console=ttySAC0,921600n8 fbcon=font:TER16x32 clk_ignore_unused regulator_ignore_unused fw_devlink=permissive ehld.noehld=1 s3c2410_wdt.soft_noboot=1`

## Recovery OrangeFox

- Build non officiel zumapro : [leegarchat/twrp_device_google_pixels, tag RC5](https://github.com/leegarchat/twrp_device_google_pixels/releases/tag/RC5) — `OrangeFox-R11.3_RC5-zumapro.img` (64 Mo).
- SHA256 : `2af836965bdd04c277a24e9dad742eb54424d1a05afbb2301fd8c231a7afa2bd`
- Flash : `fastboot flash --slot=all vendor_boot OrangeFox-R11.3_RC5-zumapro.img` puis `fastboot reboot recovery`.
- ⚠️ Le tactile du recovery OrangeFox R11.3 exige un OS Android vivant sur un slot (les drivers touch sont des modules GKI). Si tout Android est remplacé par Luminara, le recovery devient utilisable à la souris OTG / via adb — mais **adb sideload depuis le PC marche toujours** (le binaire recovery + adb fonctionnent via le kernel stock que OrangeFox embarque dans son propre vendor_boot… en pratique : garde un slot Android si tu veux du tactile en recovery).
- Nuance importante : après installation de Luminara sur les 2 slots, le kernel n'est plus GKI : OrangeFox démarre alors sur le kernel mainline. Le recovery peut manquer de modules → utilise alors le mode ADB Sideload lancé **avant** l'installation (fonctionne toujours au boot recovery après flash du seul vendor_boot OrangeFox tant que boot/vkb sont stock), et garde l'Android Flash Tool pour revenir au stock.

## Retour au stock

Google [Flash Tool](https://flash.android.com) ou `adb reboot bootloader` + archive d'usine caiman (`flash-all.bat`) — restaure boot/vendor_boot/vendor_kernel_boot et re-verrouille éventuellement.
