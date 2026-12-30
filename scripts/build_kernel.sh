#!/usr/bin/env bash
# ============================================================
# scripts/build_kernel.sh - compile le kernel Luminara (caiman)
# Source : WoodenWillis/Tensor-mainline (branche Sovereign)
# Defconfig : arch/arm64/configs/caiman_defconfig
# Produits : out/Image, out/caiman.dtb (+ out/rootfs embarque)
#
# Prerequis : make gcc-aarch64-linux-gnu flex bison bc libssl-dev
#             libelf-dev cpio (Debian/Ubuntu)
# ============================================================
set -euo pipefail
trap 'rc=$?; echo "::error::build_kernel.sh ligne ${LINENO} : \"${BASH_COMMAND}\" a echoue (code ${rc})"' ERR

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${REPO_ROOT}/out"
KERNEL_DIR="${KERNEL_DIR:-${REPO_ROOT}/kernel}"
KERNEL_REPO="${KERNEL_REPO:-https://github.com/WoodenWillis/Tensor-mainline.git}"
KERNEL_BRANCH="${KERNEL_BRANCH:-Sovereign}"
ROOTFS_SRC="${ROOTFS_SRC:-${OUT_DIR}/rootfs}"

ARCH=arm64
CROSS_COMPILE="${CROSS_COMPILE:-aarch64-linux-gnu-}"

# run_make <args...> : lance make, et si echec, ecrit le log complet dans le
# resume du step ($GITHUB_STEP_SUMMARY, lisible via l'API check-runs) + annotations
MAKE_LOG="${OUT_DIR}/make.log"
run_make() {
    echo "[kernel] make $*"
    if ! make ARCH=${ARCH} CROSS_COMPILE="${CROSS_COMPILE}" "$@" >"${MAKE_LOG}" 2>&1; then
        echo "::error::make $* a echoue (voir le SUMMARY du step pour le log complet)"
        if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
            {
                echo "### make $* - echec"
                echo ""
                echo "Log complet (fin) :"
                echo ""
                echo '```'
                tail -n 80 "${MAKE_LOG}"
                echo '```'
                echo ""
                echo "Lignes d'erreur :"
                echo ""
                echo '```'
                grep -aEn "([Ee]rror|fatal|No (such|rule)|cannot|not found|missing|[Aa]bort|[Ww]arning)" "${MAKE_LOG}" | tail -n 40 || true
                echo '```'
            } >> "${GITHUB_STEP_SUMMARY}"
        fi
        grep -aE "(error|Error|fatal)" "${MAKE_LOG}" | tail -n 4 | tr -d '\r' | cut -c1-240 | sed 's/^/::error::/'
        exit 1
    fi
}

echo "[kernel] depots/out"
mkdir -p "${OUT_DIR}"

# ------------------------------------------------------------
# 1. recuperer / rafraichir le kernel (clone shallow)
# ------------------------------------------------------------
if [ ! -f "${KERNEL_DIR}/arch/arm64/configs/caiman_defconfig" ]; then
    echo "[kernel] clone ${KERNEL_REPO} (branche ${KERNEL_BRANCH}, shallow)"
    rm -rf "${KERNEL_DIR}"
    git clone --depth=1 --branch "${KERNEL_BRANCH}" "${KERNEL_REPO}" "${KERNEL_DIR}"
fi

# liberer de l'espace disque : inutiles pour Image+dtbs
rm -rf "${KERNEL_DIR}/Documentation" "${KERNEL_DIR}/samples" 2>/dev/null || true
df -h . 2>/dev/null | tail -1 || true

# ------------------------------------------------------------
# 2. embarquer le rootfs Luminara dans l'arbre kernel
#    (CONFIG_INITRAMFS_SOURCE est relatif a la racine du kernel)
# ------------------------------------------------------------
if [ ! -d "${ROOTFS_SRC}/bin" ]; then
    echo "[kernel] [i] out/rootfs absent -> lancement de build_rootfs.sh"
    bash "${REPO_ROOT}/scripts/build_rootfs.sh"
fi
echo "[kernel] embarque le rootfs dans ${KERNEL_DIR}/rootfs-luminara"
# tar-pipe au lieu de cp -a : les noeuds /dev (root-owned via sudo) ne
# peuvent pas etre copies par un utilisateur ; on les recree ci-dessous.
rm -rf "${KERNEL_DIR}/rootfs-luminara"
mkdir -p "${KERNEL_DIR}/rootfs-luminara"
tar -C "${ROOTFS_SRC}" --exclude='./dev/console' --exclude='./dev/null' -cf - . \
  | tar -C "${KERNEL_DIR}/rootfs-luminara" -xf -
create_node() {
    # $1=chemin $2=type $3=majeur $4=mineur $5=mode
    if [ "$(id -u)" = "0" ]; then
        mknod -m "$5" "$1" "$2" "$3" "$4" 2>/dev/null || true
    elif command -v sudo >/dev/null 2>&1; then
        sudo mknod -m "$5" "$1" "$2" "$3" "$4" 2>/dev/null || true
    fi
}
mkdir -p "${KERNEL_DIR}/rootfs-luminara/dev"
[ -c "${KERNEL_DIR}/rootfs-luminara/dev/console" ] || create_node "${KERNEL_DIR}/rootfs-luminara/dev/console" c 5 1 600
[ -c "${KERNEL_DIR}/rootfs-luminara/dev/null" ]    || create_node "${KERNEL_DIR}/rootfs-luminara/dev/null" c 1 3 666

# ------------------------------------------------------------
# 3. defconfig + fragment Luminara
#    - RUST desactive (pas besoin de binder pour un Linux pur)
#    - VT / framebuffer console assures (shell sur l'ecran)
#    - initramfs embarque force (ignore les ramdisks Android)
# ------------------------------------------------------------
cd "${KERNEL_DIR}"
echo "[kernel] caiman_defconfig + fragment Luminara"
run_make caiman_defconfig
./scripts/config --file .config \
    -d RUST \
    -d ANDROID_BINDER_IPC_RUST \
    -e VT \
    -e VT_CONSOLE \
    -e FRAMEBUFFER_CONSOLE \
    -e FRAMEBUFFER_CONSOLE_DETECT_PRIMARY \
    -e INITRAMFS_FORCE \
    --set-str INITRAMFS_SOURCE "rootfs-luminara" \
    --set-str LOCALVERSION "" \
    -d LOCALVERSION_AUTO
run_make olddefconfig

# verifs rapides de la config effective
for opt in CONFIG_INITRAMFS_SOURCE CONFIG_INITRAMFS_FORCE CONFIG_VT CONFIG_FRAMEBUFFER_CONSOLE; do
    grep -q "^${opt}" .config || echo "[kernel] [!] ${opt} absent de .config"
done

# ------------------------------------------------------------
# 4. build : Image (non compresse : le bootloader Pixel l'accepte
#    tel quel, format header arm64 'Image') + dtbs
# ------------------------------------------------------------
echo "[kernel] build Image + dtbs"
run_make -j"$(nproc)" Image dtbs

# ------------------------------------------------------------
# 5. copies finales
# ------------------------------------------------------------
cp -f "arch/arm64/boot/Image" "${OUT_DIR}/Image"
cp -f "arch/arm64/boot/dts/exynos/google/caiman.dtb" "${OUT_DIR}/caiman.dtb"

echo "[kernel] produits :"
ls -lh "${OUT_DIR}/Image" "${OUT_DIR}/caiman.dtb"
echo "[kernel] OK"
