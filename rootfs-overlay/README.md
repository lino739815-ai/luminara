# rootfs-overlay/

Ce dossier est **l'overlay Luminara** appliqué par-dessus un rootfs Alpine minirootfs (aarch64) lors du build (`scripts/build_rootfs.sh`), puis **embarqué dans le kernel** via `CONFIG_INITRAMFS_SOURCE`.

## Contenu

| Fichier | Rôle |
|---|---|
| `init` | point d'entrée de l'initramfs — délègue à `/sbin/init` (busybox) |
| `etc/inittab` | busybox init : shell respawn sur `tty1` (écran) et `ttySAC0` (série) |
| `etc/rc.luminara` | sysinit : montages, réseau USB NCM (192.168.237.1 + DHCP), telnetd |
| `etc/udhcpd.conf` | serveur DHCP pour le PC branché en USB |
| `etc/profile` | prompt + alias + bannière du shell |
| `README.md` | ce fichier (exclu du rootfs final au build) |

## Pourquoi pas de partition root ?

Pour la v1 « juste un shell qui boot », tout vit en **initramfs embarqué** :
le téléphone boot un Linux complet depuis la partition `boot`, en RAM.
`CONFIG_INITRAMFS_FORCE=y` garantit que le kernel ignore les ramdisks
Android passés par le bootloader et utilise uniquement l'initramfs Luminara.

Une vraie partition root ext4 (installée sur `userdata` comme une ROM) pourra
être ajoutée plus tard avec l'interface graphique ; l'infrastructure zip est
déjà prévue pour ça dans `scripts/build_zip.sh`.
