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
          "${ROOTFS_OUT}/usr/bin/luminara-shell" \
          "${ROOTFS_OUT}/usr/bin/luminara-android" \
          "${ROOTFS_OUT}/usr/bin/luminara-session" 2>/dev/null || true

# identification du systeme (detectee par l'initramfs)
cat > "${ROOTFS_OUT}/etc/luminara-release" <<EOF
Luminara OS ${LUMINARA_VERSION:-0.3} (Pixel 9 Pro - caiman)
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
# 5. paquets GUI (python3/pygame/SDL2) : apk dans Docker (CI)
#    l'image alpine:latest a l'apk de la bonne version ; il deballe
#    les paquets aarch64 dans out/rootfs sans chroot aarch64.
#    Repli local : apk.static telecharge (sandbox sans docker).
# ------------------------------------------------------------
GUI_PKGS="python3 py3-pygame sdl2 mesa-dri-gallium eudev e2fsprogs font-dejavu tzdata"
# couche Android (Waydroid dans un conteneur LXC, affiche par cage)
if [ "${WITH_ANDROID:-}" = "binder" ]; then
    GUI_PKGS="${GUI_PKGS} waydroid cage lxc dnsmasq iptables"
fi
APK_LOG="${OUT_DIR}/apk.log"
APK_DONE="no"

# repositories du rootfs = ceux du minirootfs (version exacte) ;
# on s'assure que main+community sont la
grep -q community "${ROOTFS_OUT}/etc/apk/repositories" 2>/dev/null || \
    echo "${ALPINE_MIRROR}/latest-stable/community" >> "${ROOTFS_OUT}/etc/apk/repositories" || true
mkdir -p "${ROOTFS_OUT}/etc/apk/cache" "${ROOTFS_OUT}/lib/apk/db" "${ROOTFS_OUT}/var/cache/apk" 2>/dev/null || true

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    echo "[rootfs] installation des paquets GUI via docker : ${GUI_PKGS}"
    if docker run --rm -v "${ROOTFS_OUT}:/target" -w / \
        alpine:latest \
        sh -c "apk add --root /target --arch aarch64 --no-scripts --initdb --verbose ${GUI_PKGS}" \
        >"${APK_LOG}" 2>&1; then
        APK_DONE="yes"
        echo "[rootfs] [OK] paquets GUI installes (docker)"
        # rendre les fichiers au user du runner (docker tourne en root)
        MYUID="$(id -u)"; MYGID="$(id -g)"
        docker run --rm -v "${ROOTFS_OUT}:/target" alpine:latest \
            chown -R "${MYUID}:${MYGID}" /target >/dev/null 2>&1 || true
    else
        echo "[rootfs] apk (docker) a echoue - essai apk.static..."
        tail -n 15 "${APK_LOG}" || true
    fi
fi

if [ "${APK_DONE}" != "yes" ]; then
    # repli : apk-tools-static x86_64 (meme methode que docker, sans docker)
    IDXURL="${ALPINE_MIRROR}/latest-stable/main/x86_64/"
    if command -v curl >/dev/null 2>&1; then
        APKFN="$(curl -fsSL --retry 3 "${IDXURL}" 2>/dev/null \
            | grep -oE 'apk-tools-static-[0-9.]+-r[0-9]+\.apk' | head -n1 || true)"
    else
        APKFN="$(wget -qO- "${IDXURL}" 2>/dev/null \
            | grep -oE 'apk-tools-static-[0-9.]+-r[0-9]+\.apk' | head -n1 || true)"
    fi
    if [ -n "${APKFN}" ] && dl "${ALPINE_MIRROR}/latest-stable/main/x86_64/${APKFN}" \
        "${OUT_DIR}/apk-tools-static.apk"; then
        mkdir -p "${OUT_DIR}/apk-tools"
        tar -xzf "${OUT_DIR}/apk-tools-static.apk" -C "${OUT_DIR}/apk-tools" 2>/dev/null || true
        APK_BIN="${OUT_DIR}/apk-tools/sbin/apk.static"
        if [ -x "${APK_BIN}" ]; then
            echo "[rootfs] installation des paquets GUI via apk.static : ${GUI_PKGS}"
            if "${APK_BIN}" --root "${ROOTFS_OUT}" --arch aarch64 \
                --no-scripts --initdb add ${GUI_PKGS} >"${APK_LOG}" 2>&1; then
                APK_DONE="yes"
                echo "[rootfs] [OK] paquets GUI installes (apk.static)"
            fi
        fi
    fi
fi

if [ "${APK_DONE}" != "yes" ]; then
    echo "::error::build_rootfs : installation des paquets GUI impossible - apk.log :"
    tail -n 20 "${APK_LOG}" 2>/dev/null | tr -d '\r' | cut -c1-240 | sed 's/^/::error:: /'
    exit 1
fi

# verification python
if [ ! -x "${ROOTFS_OUT}/usr/bin/python3" ]; then
    echo "::error::build_rootfs : python3 absent du rootfs"
    exit 1
fi
echo "[rootfs] [OK] python3 present"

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
    MKFS_LOG="${OUT_DIR}/mkfs.log"
    if ! "${MKFS}" -t ext4 -d "${ROOTFS_OUT}" -F -L luminara \
        -I 256 -b 4096 "${ROOTFS_IMG}" "${ROOTFS_SIZE}" >"${MKFS_LOG}" 2>&1; then
        echo "::error::build_rootfs : mkfs.ext4 a echoue :"
        tail -n 15 "${MKFS_LOG}" | tr -d '\r' | cut -c1-240 | sed 's/^/::error:: /'
        exit 1
    fi
    echo "[rootfs] [OK] image : $(du -h "${ROOTFS_IMG}" | cut -f1)"
else
    echo "::error::build_rootfs : mkfs.ext4 absent - impossible de produire rootfs.ext4"
    exit 1
fi

echo "[rootfs] OK : rootfs $(du -sh "${ROOTFS_OUT}" | cut -f1) + initramfs $(du -sh "${INITRAMFS_OUT}" | cut -f1)"
