#!/usr/bin/env bash
# ============================================================
# scripts/build_rootfs.sh - assemble le rootfs Luminara
# Alpine minirootfs (aarch64) + rootfs-overlay/
# Resultat : out/rootfs  (sera embarque dans le kernel)
#
# Test local possible : ALPINE_TARBALL_LOCAL=/chemin/alpine-minirootfs-x.tar.gz
# ============================================================
set -euo pipefail
trap 'rc=$?; echo "::error::build_rootfs.sh ligne ${LINENO} : \"${BASH_COMMAND}\" a echoue (code ${rc})"' ERR

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${REPO_ROOT}/out"
ROOTFS_OUT="${OUT_DIR}/rootfs"
ALPINE_MIRROR="${ALPINE_MIRROR:-https://dl-cdn.alpinelinux.org/alpine}"

echo "[rootfs] preparation du dossier de sortie"
mkdir -p "${OUT_DIR}"

rm -rf "${ROOTFS_OUT}"
mkdir -p "${ROOTFS_OUT}"

# ------------------------------------------------------------
# 1. telecharger Alpine minirootfs aarch64 (version stable courante)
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

# nom du tarball depuis latest-releases.yaml (les noms embarquent la version)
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
# exclure ./dev : tar ne peut pas faire les mknod en non-root ; on recree
# les 2 noeuds utiles plus bas (ou pas, devtmpfs suffit au kernel)
tar -xzf "${ARCHIVE}" --exclude='./dev' -C "${ROOTFS_OUT}"

# ------------------------------------------------------------
# 3. appliquer l'overlay Luminara
# ------------------------------------------------------------
echo "[rootfs] application de rootfs-overlay/"
cp -a "${REPO_ROOT}/rootfs-overlay/." "${ROOTFS_OUT}/"

# nettoyage : pas de doc dans l'initramfs, pas de passwd/login inutiles
rm -f "${ROOTFS_OUT}/README.md" "${ROOTFS_OUT}/.gos" 2>/dev/null || true
rm -rf "${ROOTFS_OUT}/etc/init.d" "${ROOTFS_OUT}/etc/runlevels" 2>/dev/null || true

# droits d'execution des scripts Luminara
chmod 755 "${ROOTFS_OUT}/init" "${ROOTFS_OUT}/etc/rc.luminara"

# /dev minimal garanti (kernel ouvre /dev/console pour PID1) ;
# mknod demande root : on essaie sudo, sinon on saute (devtmpfs prend le relais)
mkdir -p "${ROOTFS_OUT}/dev" "${ROOTFS_OUT}/proc" "${ROOTFS_OUT}/sys" "${ROOTFS_OUT}/run" "${ROOTFS_OUT}/tmp"
create_node() {
    # $1=chemin $2=type $3=majeur $4=mineur $5=mode
    if [ "$(id -u)" = "0" ]; then
        mknod -m "$5" "$1" "$2" "$3" "$4" 2>/dev/null || true
    elif command -v sudo >/dev/null 2>&1; then
        sudo mknod -m "$5" "$1" "$2" "$3" "$4" 2>/dev/null || true
    fi
}
[ -c "${ROOTFS_OUT}/dev/console" ] || create_node "${ROOTFS_OUT}/dev/console" c 5 1 600
[ -c "${ROOTFS_OUT}/dev/null" ]    || create_node "${ROOTFS_OUT}/dev/null" c 1 3 666
# ajuster les droits seulement si le noeud nous appartient (sinon root l'a fait)
if [ -c "${ROOTFS_OUT}/dev/console" ] && [ -O "${ROOTFS_OUT}/dev/console" ]; then chmod 600 "${ROOTFS_OUT}/dev/console"; fi
if [ -c "${ROOTFS_OUT}/dev/null" ] && [ -O "${ROOTFS_OUT}/dev/null" ]; then chmod 666 "${ROOTFS_OUT}/dev/null"; fi

# ------------------------------------------------------------
# 4. verifications
# ------------------------------------------------------------
[ -x "${ROOTFS_OUT}/bin/sh" ]      || { echo "[rootfs] [ERREUR] /bin/sh absent" >&2; exit 1; }
[ -x "${ROOTFS_OUT}/sbin/init" ]   || { echo "[rootfs] [ERREUR] /sbin/init absent" >&2; exit 1; }
[ -f "${ROOTFS_OUT}/etc/inittab" ] || { echo "[rootfs] [ERREUR] /etc/inittab absent" >&2; exit 1; }
/usr/sbin/telnetd --help >/dev/null 2>&1 \
  || "${ROOTFS_OUT}/usr/sbin/telnetd" --help >/dev/null 2>&1 \
  || echo "[rootfs] [i] telnetd non verifiable ici (verifie au boot)"

echo "[rootfs] OK : ${ROOTFS_OUT} ($(du -sh "${ROOTFS_OUT}" | cut -f1))"
