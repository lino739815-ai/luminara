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
INITRAMFS_SRC="${INITRAMFS_SRC:-${OUT_DIR}/initramfs}"

ARCH=arm64
CROSS_COMPILE="${CROSS_COMPILE:-aarch64-linux-gnu-}"
# mode Android (binder Rust) : build LLVM obligatoire (clang/lld)
if [ "${WITH_ANDROID:-}" = "binder" ] && [ -z "${MAKE_EXTRA:-}" ]; then
    MAKE_EXTRA="LLVM=1"
fi

# run_make <args...> : lance make, et si echec, diffuse le log en annotations
# GitHub par morceaux (limite ~1 Ko/annotation respectee) + dans le SUMMARY
MAKE_LOG="${OUT_DIR}/make.log"
run_make() {
    echo "[kernel] make $*"
    set -o pipefail
    # stdbuf : force le line-buffering de make (sinon en pipe il bufferise par
    # blocs et un kill silencieux perd tout le tail)
    if ! stdbuf -oL -eL make ARCH=${ARCH} CROSS_COMPILE="${CROSS_COMPILE}" "$@" 2>&1 | tee "${MAKE_LOG}"; then
        echo "::error::make $* a echoue - fin du log :"
        # le tail complet, decoupe en annotations < 900 caracteres chacune
        tail -c 6000 "${MAKE_LOG}" | fold -w 850 | tr -d '\r' | while IFS= read -r l; do
            [ -n "$l" ] && echo "::error::| $l"
        done
        if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
            { echo "### make $* - echec"; echo '```'; tail -n 120 "${MAKE_LOG}"; echo '```'; } >> "${GITHUB_STEP_SUMMARY}"
        fi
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

# NB : ne PAS supprimer Documentation/ ni samples/ — l'arbre Kconfig les
# source (Kconfig:32 source "Documentation/Kconfig", lib/Kconfig.debug:1937
# source "samples/Kconfig") et conf echoue sinon.
df -h . 2>/dev/null | tail -1 || true

# ------------------------------------------------------------
# 2. embarquer le bootstrap Luminara dans l'arbre kernel
#    (CONFIG_INITRAMFS_SOURCE est relatif a la racine du kernel ;
#     c'est l'initramfs MINIMAL : busybox + /init qui switch_root
#     sur le rootfs complet installe sur userdata par le zip)
# ------------------------------------------------------------
if [ ! -d "${INITRAMFS_SRC}/bin" ]; then
    echo "[kernel] [i] out/initramfs absent -> lancement de build_rootfs.sh"
    bash "${REPO_ROOT}/scripts/build_rootfs.sh"
fi
echo "[kernel] embarque le bootstrap dans ${KERNEL_DIR}/initramfs-luminara"
# tar-pipe au lieu de cp -a : les noeuds /dev (root-owned via sudo) ne
# peuvent pas etre copies par un utilisateur ; on les recree ci-dessous.
rm -rf "${KERNEL_DIR}/initramfs-luminara"
mkdir -p "${KERNEL_DIR}/initramfs-luminara"
tar -C "${INITRAMFS_SRC}" --exclude='./dev/console' --exclude='./dev/null' -cf - . \
  | tar -C "${KERNEL_DIR}/initramfs-luminara" -xf -
create_node() {
    # $1=chemin $2=type $3=majeur $4=mineur $5=mode
    if [ "$(id -u)" = "0" ]; then
        mknod -m "$5" "$1" "$2" "$3" "$4" 2>/dev/null || true
    elif command -v sudo >/dev/null 2>&1; then
        sudo mknod -m "$5" "$1" "$2" "$3" "$4" 2>/dev/null || true
    fi
}
mkdir -p "${KERNEL_DIR}/initramfs-luminara/dev"
[ -c "${KERNEL_DIR}/initramfs-luminara/dev/console" ] || create_node "${KERNEL_DIR}/initramfs-luminara/dev/console" c 5 1 600
[ -c "${KERNEL_DIR}/initramfs-luminara/dev/null" ]    || create_node "${KERNEL_DIR}/initramfs-luminara/dev/null" c 1 3 666

# ------------------------------------------------------------
# 3. defconfig + fragment Luminara
#    - VT / framebuffer console assures (shell sur l'ecran)
#    - initramfs embarque force (ignore les ramdisks Android)
#    - mode binder (WITH_ANDROID=binder) : RUST + binder Android
#      (necessaire pour Waydroid) + PSI + cgroups supplementaires,
#      build passe en LLVM=1 (clang) car binder est en Rust ici.
#    - sinon : RUST desactive, build GCC pur (plus rapide)
# ------------------------------------------------------------
cd "${KERNEL_DIR}"
echo "[kernel] caiman_defconfig + fragment Luminara"
run_make ${MAKE_EXTRA:-} caiman_defconfig
FRAGMENT=(-d LOCALVERSION_AUTO
    -e VT -e VT_CONSOLE -e FRAMEBUFFER_CONSOLE -e FRAMEBUFFER_CONSOLE_DETECT_PRIMARY
    -e INITRAMFS_FORCE
    --set-str INITRAMFS_SOURCE "initramfs-luminara"
    --set-str LOCALVERSION "")
if [ "${WITH_ANDROID:-}" = "binder" ]; then
    echo "[kernel] mode ANDROID : binder (Rust) + PSI + cgroups"
    FRAGMENT+=(-e RUST -e ANDROID_BINDER_IPC_RUST -e PSI
        -e CGROUP_FREEZER -e CGROUP_DEVICE -e CGROUP_CPUACCT
        -e CGROUP_CPUSET -e CGROUP_SCHED -e USER_NS -e PID_NS -e NET_NS)
else
    echo "[kernel] mode classique : RUST desactive"
    FRAGMENT+=(-d RUST -d ANDROID_BINDER_IPC_RUST)
fi
./scripts/config --file .config "${FRAGMENT[@]}"
run_make ${MAKE_EXTRA:-} olddefconfig

# verifs rapides de la config effective
for opt in CONFIG_INITRAMFS_SOURCE CONFIG_INITRAMFS_FORCE CONFIG_VT CONFIG_FRAMEBUFFER_CONSOLE; do
    grep -q "^${opt}" .config || echo "[kernel] [!] ${opt} absent de .config"
done

# ------------------------------------------------------------
# 4. build : Image (non compresse : le bootloader Pixel l'accepte
#    tel quel, format header arm64 'Image') + dtbs
# ------------------------------------------------------------
echo "[kernel] build Image + dtbs"
run_make ${MAKE_EXTRA:-} -j"$(nproc)" Image dtbs

# ------------------------------------------------------------
# 5. copies finales
# ------------------------------------------------------------
cp -f "arch/arm64/boot/Image" "${OUT_DIR}/Image"
cp -f "arch/arm64/boot/dts/exynos/google/caiman.dtb" "${OUT_DIR}/caiman.dtb"

echo "[kernel] produits :"
ls -lh "${OUT_DIR}/Image" "${OUT_DIR}/caiman.dtb"
echo "[kernel] OK"
