#!/usr/bin/env bash
# ============================================================
# scripts/build_rootfs.sh - assemble le systeme Luminara OS
# Produits :
#   out/rootfs      -> rootfs complet (GUI) -> out/rootfs.ext4 (userdata)
#   out/initramfs   -> bootstrap minimal embarque dans le kernel
#
# Le rootfs GUI (python3/pygame/SDL2) est installe par apk via
# qemu-user si dispo (CI) ; sinon repli shell-only (tests locaux).
#
# Test local : ALPINE_TARBALL_LOCAL=/chemin/alpine-minirootfs-x.tar.gz
# ============================================================
set -euo pipefail
trap 'rc=$?; echo "::error::build_rootfs.sh ligne ${LINENO} : \"${BASH_COMMAND}\" a echoue (code ${rc})"' ERR

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${REPO_ROOT}/out"
ROOTFS_OUT="${OUT_DIR}/rootfs"
INITRAMFS_OUT="${OUT_DIR}/initramfs"
ROOTFS_IMG="${OUT_DIR}/rootfs.ext4"
ROOTFS_SIZE="${ROOTFS_SIZE:-1280M}"
ALPINE_MIRROR="${ALPINE_MIRROR:-https://dl-cdn.alpinelinux.org/alpine}"

echo "[rootfs] preparation du dossier de sortie"
mkdir -p "${OUT_DIR}"

rm -rf "${ROOTFS_OUT}" "${INITRAMFS_OUT}"
mkdir -p "${ROOTFS_OUT}" "${INITRAMFS_OUT}"

# ------------------------------------------------------------
# 1. telecharger Alpine minirootfs aarch64
# ------------------------------------------------------------
TARBALL=""
ARCHIVE=""

# chemin local (test sans reseau) prioritaire
if [ -n "${ALPINE_TARBALL_LOCAL:-}" ]; then
    echo "[rootfs] [i] tarball local : ${ALPINE_TARBALL_LOCAL}"
    ARCHIVE="${ALPINE_TARBALL_LOCAL}"
    TARBALL="$(basename "${ARCHIVE}")"
fi

dl() {
    local url="$1" dest="$2"
    echo "[rootfs] telechargement : ${url}"
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL --retry 3 -o "${dest}" "${url}" || { echo "::error::build_rootfs : curl a echoue sur ${url}"; return 1; }
    else
        wget -q -O "${dest}" "${url}" || { echo "::error::build_rootfs : wget a echoue sur ${url}"; return 1; }
    fi
}

if [ -z "${ARCHIVE}" ]; then
  if command -v curl >/dev/null 2>&1; then
      release_list="$(curl -fsSL --retry 3 "${ALPINE_MIRROR}/latest-stable/releases/aarch64/latest-releases.yaml" 2>/dev/null || true)"
  else
      release_list="$(wget -qO- "${ALPINE_MIRROR}/latest-stable/releases/aarch64/latest-releases.yaml" 2>/dev/null || true)"
  fi

  TARBALL="$(printf '%s' "${release_list}" | grep -oE 'alpine-minirootfs-[0-9]+\.[0-9]+\.[0-9]+[-_]aarch64\.tar\.gz' | head -n1 || true)"

  if [ -n "${TARBALL}" ]; then
      dl "${ALPINE_MIRROR}/latest-stable/releases/aarch64/${TARBALL}" "${OUT_DIR}/${TARBALL}"
      ARCHIVE="${OUT_DIR}/${TARBALL}"
  else
      # repli : version epinglee (convention actuelle : tiret avant l'arch)
      TARBALL="alpine-minirootfs-3.21.0-aarch64.tar.gz"
      echo "[rootfs] [i] latest-stable introuvable, repli sur ${TARBALL}"
      dl "${ALPINE_MIRROR}/v3.21/releases/aarch64/${TARBALL}" "${OUT_DIR}/${TARBALL}"
      ARCHIVE="${OUT_DIR}/${TARBALL}"
  fi

# verification sha256 officielle (le .sha256 est a cote du tarball)
if [ -n "${ALPINE_TARBALL_LOCAL:-}" ]; then
    echo "[rootfs] [i] tarball local : verification sha256 sautee"
else
    SHASUM_URL=""
    case "${ARCHIVE}" in
        */latest-stable/*) SHASUM_URL="${ALPINE_MIRROR}/latest-stable/releases/aarch64/${TARBALL}.sha256" ;;
        */v3.21/*)         SHASUM_URL="${ALPINE_MIRROR}/v3.21/releases/aarch64/${TARBALL}.sha256" ;;
    esac
    if [ -n "${SHASUM_URL}" ] && command -v curl >/dev/null 2>&1; then
        EXPECTED="$(curl -fsSL --retry 3 "${SHASUM_URL}" 2>/dev/null | awk '{print $1}' || true)"
        GOT="$(sha256sum "${ARCHIVE}" | awk '{print $1}')"
        if [ -n "${EXPECTED}" ] && [ "${EXPECTED}" = "${GOT}" ]; then
            echo "[rootfs] [OK] sha256 verifie"
        else
            echo "::error::build_rootfs : sha256 invalide pour ${TARBALL} (attendu ${EXPECTED:-?}, obtenu ${GOT})"
            exit 1
        fi
    fi
fi
fi

# ------------------------------------------------------------
# 2. extraire
# ------------------------------------------------------------
echo "[rootfs] extraction de ${TARBALL}"
tar -xzf "${ARCHIVE}" --exclude='./dev' -C "${ROOTFS_OUT}"

# ------------------------------------------------------------
# 3. overlays Luminara : base + GUI
# ------------------------------------------------------------
echo "[rootfs] application de rootfs-overlay/ + gui-overlay/"
cp -a "${REPO_ROOT}/rootfs-overlay/." "${ROOTFS_OUT}/"
if [ -d "${REPO_ROOT}/gui-overlay" ]; then
    cp -a "${REPO_ROOT}/gui-overlay/." "${ROOTFS_OUT}/"
fi

rm -f "${ROOTFS_OUT}/README.md" "${ROOTFS_OUT}/.gos" 2>/dev/null || true
chmod 755 "${ROOTFS_OUT}/init" "${ROOTFS_OUT}/etc/rc.luminara" \
          "${ROOTFS_OUT}/usr/bin/luminara-shell" 2>/dev/null || true

# identification du systeme (detectee par l'initramfs)
cat > "${ROOTFS_OUT}/etc/luminara-release" <<EOF
Luminara OS ${LUMINARA_VERSION:-0.2} (Pixel 9 Pro - caiman)
EOF

# repertoire home
mkdir -p "${ROOTFS_OUT}/root"

# ------------------------------------------------------------
# 4. initramfs minimal (bootstrap embarque dans le kernel)
#    busybox + /init + conf udhcpd de secours
# ------------------------------------------------------------
echo "[rootfs] construction de l'initramfs minimal"
mkdir -p "${INITRAMFS_OUT}/bin" "${INITRAMFS_OUT}/sbin" "${INITRAMFS_OUT}/etc" \
         "${INITRAMFS_OUT}/dev" "${INITRAMFS_OUT}/proc" "${INITRAMFS_OUT}/sys" \
         "${INITRAMFS_OUT}/tmp" "${INITRAMFS_OUT}/data" "${INITRAMFS_OUT}/run"
cp -f "${ROOTFS_OUT}/bin/busybox" "${INITRAMFS_OUT}/bin/busybox"
chmod 755 "${INITRAMFS_OUT}/bin/busybox"
ln -sf busybox "${INITRAMFS_OUT}/bin/sh"
cp -f "${ROOTFS_OUT}/init" "${INITRAMFS_OUT}/init"
chmod 755 "${INITRAMFS_OUT}/init"
cp -f "${REPO_ROOT}/rootfs-overlay/etc/udhcpd.conf" "${INITRAMFS_OUT}/etc/udhcpd.conf"

# ------------------------------------------------------------
# 5. paquets GUI (python3/pygame/SDL2) : apk via qemu-user (CI)
#    Localement (sandbox) : saute, le rootfs reste shell-only.
# ------------------------------------------------------------
GUI_PKGS="python3 py3-pygame sdl2 mesa-dri-gallium eudev e2fsprogs font-dejavu tzdata"
QEMU_BIN="/usr/bin/qemu-aarch64-static"
if command -v qemu-aarch64-static >/dev/null 2>&1; then QEMU_BIN="$(command -v qemu-aarch64-static)"; fi

if [ -x "${QEMU_BIN}" ] && command -v chroot >/dev/null 2>&1; then
    echo "[rootfs] installation des paquets GUI : ${GUI_PKGS}"
    cp -f "${QEMU_BIN}" "${ROOTFS_OUT}/usr/bin/" || true
    mkdir -p "${ROOTFS_OUT}/proc" "${ROOTFS_OUT}/sys" "${ROOTFS_OUT}/dev"
    mount -o bind /proc  "${ROOTFS_OUT}/proc"  2>/dev/null || \
        sudo -n mount -o bind /proc "${ROOTFS_OUT}/proc" || true
    mount -o bind /sys   "${ROOTFS_OUT}/sys"   2>/dev/null || \
        sudo -n mount -o bind /sys "${ROOTFS_OUT}/sys" || true
    mount -o bind /dev   "${ROOTFS_OUT}/dev"   2>/dev/null || \
        sudo -n mount -o bind /dev "${ROOTFS_OUT}/dev" || true

    RUN_CHROOT="chroot"
    if ! chroot "${ROOTFS_OUT}" /bin/true >/dev/null 2>&1; then
        RUN_CHROOT="sudo -n chroot"
    fi
    if ${RUN_CHROOT} "${ROOTFS_OUT}" /bin/sh -c \
        "apk add --no-cache --no-scripts ${GUI_PKGS}"; then
        echo "[rootfs] [OK] paquets GUI installes"
    else
        echo "::warning::build_rootfs : apk GUI a echoue (rootfs shell-only)"
    fi
    rm -f "${ROOTFS_OUT}/usr/bin/$(basename "${QEMU_BIN}")" || true
    umount "${ROOTFS_OUT}/dev" "${ROOTFS_OUT}/sys" "${ROOTFS_OUT}/proc" 2>/dev/null || \
        sudo -n umount "${ROOTFS_OUT}/dev" "${ROOTFS_OUT}/sys" "${ROOTFS_OUT}/proc" 2>/dev/null || true
else
    echo "[rootfs] [i] qemu-user absent : paquets GUI non installes (tests locaux)"
fi

# verification python si present
if [ -x "${ROOTFS_OUT}/usr/bin/python3" ]; then
    echo "[rootfs] [OK] python3 present"
fi

# ------------------------------------------------------------
# 6. verifications de base
# ------------------------------------------------------------
[ -x "${ROOTFS_OUT}/bin/sh" ]    || { echo "::error::build_rootfs : /bin/sh absent" >&2; exit 1; }
[ -x "${ROOTFS_OUT}/sbin/init" ] || { echo "::error::build_rootfs : /sbin/init absent" >&2; exit 1; }
[ -f "${ROOTFS_OUT}/etc/inittab" ] || { echo "::error::build_rootfs : /etc/inittab absent" >&2; exit 1; }
[ -x "${INITRAMFS_OUT}/init" ]   || { echo "::error::build_rootfs : initramfs/init absent" >&2; exit 1; }

# ------------------------------------------------------------
# 7. image ext4 pour la partition userdata (pas de root requis)
#    mke2fs -d remplit l'image depuis un dossier sans chroot.
# ------------------------------------------------------------
if command -v mkfs.ext4 >/dev/null 2>&1 || command -v mke2fs >/dev/null 2>&1; then
    echo "[rootfs] creation de l'image ${ROOTFS_SIZE} : ${ROOTFS_IMG}"
    rm -f "${ROOTFS_IMG}"
    MKFS="mkfs.ext4"
    command -v mkfs.ext4 >/dev/null 2>&1 || MKFS="mke2fs"
    "${MKFS}" -t ext4 -d "${ROOTFS_OUT}" -F -L luminara \
        -I 256 -b 4096 "${ROOTFS_IMG}" "${ROOTFS_SIZE}" >/dev/null
    echo "[rootfs] [OK] image : $(du -h "${ROOTFS_IMG}" | cut -f1)"
else
    echo "[rootfs] [!] mkfs.ext4 absent : pas d'image (le zip ne contiendra pas le systeme)"
fi

echo "[rootfs] OK : rootfs $(du -sh "${ROOTFS_OUT}" | cut -f1) + initramfs $(du -sh "${INITRAMFS_OUT}" | cut -f1)"
