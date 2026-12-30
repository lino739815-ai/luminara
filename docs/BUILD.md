# Compiler Luminara soi-même

Deux voies : **la CI GitHub** (recommandé, rien à installer) ou **en local** (Linux ou WSL).

## Voie CI (recommandée)

1. Va sur le repo GitHub → onglet **Actions** → **Build Luminara** → **Run workflow**.
2. La CI fait : rootfs Alpine → kernel `Image` + `caiman.dtb` → zip AnyKernel3.
3. Résultat dans **Artifacts** (fichier `luminara-caiman`) et, si l'option release est cochée, une **Release** avec le zip prêt à sideload.

La CI clone le kernel avec `--filter=blob:none --sparse` en excluant `Documentation/`, `samples/`, `tools/` pour tenir sur le disque du runner.

## Voie locale (Debian/Ubuntu/WSL)

### 1. Outils

```sh
sudo apt install build-essential git curl cpio flex bison bc \
  libssl-dev libelf-dev dwarves zip unzip \
  gcc-aarch64-linux-gnu lz4
```

(Rust **inutile** : le fragment Luminara désactive `CONFIG_RUST`.)

### 2. Build complet

```sh
git clone https://github.com/lino739815-ai/luminara.git
cd luminara
bash scripts/build_all.sh
```

Ou étape par étape :

```sh
bash scripts/build_rootfs.sh   # out/rootfs (Alpine + overlay)
bash scripts/build_kernel.sh   # out/Image + out/caiman.dtb (clone shallow du kernel)
bash scripts/build_zip.sh      # out/luminara-caiman-*.zip (AnyKernel3)
```

### 3. Ce que fait `build_kernel.sh` précisément

- clone shallow de `WoodenWillis/Tensor-mainline` (branche `Sovereign`),
- copie `out/rootfs` → `kernel/rootfs-luminara`,
- `make caiman_defconfig` puis fragment via `scripts/config` :
  `-d RUST -d ANDROID_BINDER_IPC_RUST`, `-e VT VT_CONSOLE FRAMEBUFFER_CONSOLE…`,
  `--set-str INITRAMFS_SOURCE rootfs-luminara`, `olddefconfig`,
- `make Image dtbs` (l'`Image` est volontairement **non compressée** : le bootloader Pixel l'accepte nativement, pas besoin de lz4),
- copie `arch/arm64/boot/Image` et `arch/arm64/boot/dts/exynos/google/caiman.dtb` vers `out/`.

### 4. Zip flashable

`build_zip.sh` clone AnyKernel3 (branche `sultan-17-zumapro` d'Ante0 — le flow prouvé pour Pixel 9/Pro/Pro XL), remplace `anykernel.sh` par le nôtre (`anykernel/anykernel.sh`), y dépose `Image` + `dtb` (concat du `caiman.dtb`), et zip le tout.

Le zip fait :
- `boot_a`+`boot_b` ← notre `Image` (repack magiskboot, ramdisk intact) ;
- `vendor_kernel_boot_a`+`vendor_kernel_boot_b` ← notre `dtb` ;
- rien d'autre (pas de modules, pas de wipe).

### 5. Variables utiles

| Variable | Défaut | Rôle |
|---|---|---|
| `KERNEL_DIR` | `./kernel` | arbre kernel (déjà clone → reprise) |
| `KERNEL_REPO` / `KERNEL_BRANCH` | Tensor-mainline / `Sovereign` | source du kernel |
| `CROSS_COMPILE` | `aarch64-linux-gnu-` | toolchain |
| `ALPINE_MIRROR` | dl-cdn.alpinelinux.org | miroir Alpine |
| `AK3_REPO` / `AK3_BRANCH` | Ante0/AnyKernel3 / `sultan-17-zumapro` | base du zip |
| `VERSION` | `VERSION` (0.1) | nom du zip |

## Tester sans téléphone

Le plus simple : QEMU ne peut pas émuler un zumapro, mais tu peux tester le **rootfs** seul sur ton PC avec `chroot out/rootfs /bin/sh` (qemu-user-static + binfmt) pour valider `rc.luminara`, `inittab`, `telnetd`.
