#!/usr/bin/env bash
# ============================================================
# scripts/build_zip.sh - pack le .zip flashable Luminara
# Base : AnyKernel3 (Ante0/AnyKernel3, branche sultan-17-zumapro,
#        flow prouve pour Pixel 9 / Pro / Pro XL zumapro)
# Contenu : Image (kernel) + dtb (caiman.dtb concatene)
#         + META-INF AK3 + notre anykernel.sh
# Resultat : out/luminara-caiman-<version>-<date>.zip
# ============================================================
set -euo pipefail
trap 'rc=$?; echo "::error::build_zip.sh ligne ${LINENO} : \"${BASH_COMMAND}\" a echoue (code ${rc})"' ERR

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT_DIR="${REPO_ROOT}/out"
WORK_DIR="${REPO_ROOT}/work"
AK3_REPO="${AK3_REPO:-https://github.com/Ante0/AnyKernel3.git}"
AK3_BRANCH="${AK3_BRANCH:-sultan-17-zumapro}"

VERSION="${VERSION:-$(cat "${REPO_ROOT}/VERSION" 2>/dev/null || echo 0.1)}"
DATE_STAMP="$(date +%Y%m%d)"
ZIP_NAME="luminara-caiman-${VERSION}-${DATE_STAMP}.zip"
ZIP_PATH="${OUT_DIR}/${ZIP_NAME}"

echo "[zip] verification des produits du kernel"
for f in Image caiman.dtb; do
    if [ ! -f "${OUT_DIR}/${f}" ]; then
        echo "[zip] [ERREUR] out/${f} absent - lance scripts/build_kernel.sh d'abord" >&2
        exit 1
    fi
done
if [ ! -f "${OUT_DIR}/rootfs.ext4" ]; then
    echo "[zip] [ERREUR] out/rootfs.ext4 absent - lance scripts/build_rootfs.sh d'abord" >&2
    exit 1
fi

# ------------------------------------------------------------
# 1. AnyKernel3 (propre)
# ------------------------------------------------------------
rm -rf "${WORK_DIR}"
mkdir -p "${WORK_DIR}"
echo "[zip] clone AnyKernel3 (${AK3_BRANCH})"
git clone --depth=1 --branch "${AK3_BRANCH}" "${AK3_REPO}" "${WORK_DIR}/AnyKernel3"
rm -rf "${WORK_DIR}/AnyKernel3/.git" "${WORK_DIR}/AnyKernel3/.github" "${WORK_DIR}/AnyKernel3/README.md"

# ------------------------------------------------------------
# 2. notre anykernel.sh + artefacts
# ------------------------------------------------------------
cp -f "${REPO_ROOT}/anykernel/anykernel.sh" "${WORK_DIR}/AnyKernel3/anykernel.sh"
cp -f "${OUT_DIR}/Image"     "${WORK_DIR}/AnyKernel3/Image"
cat "${OUT_DIR}/caiman.dtb" > "${WORK_DIR}/AnyKernel3/dtb"
echo "[zip] ajout du rootfs (systeme complet) au zip..."
cp -f "${OUT_DIR}/rootfs.ext4" "${WORK_DIR}/AnyKernel3/rootfs.ext4"

# ------------------------------------------------------------
# 3. zip (stockage propre, compatible adb sideload)
# ------------------------------------------------------------
rm -f "${ZIP_PATH}"
(cd "${WORK_DIR}/AnyKernel3" && zip -r9 "${ZIP_PATH}" . -x "*.git*" "*.github*")

echo "[zip] produits : ${ZIP_PATH} ($(du -h "${ZIP_PATH}" | cut -f1))"

# verif rapide du contenu (|| true : head ferme le tube et grep recoit
# SIGPIPE -> pipefail tuerait le script apres avoir cree le zip)
if command -v unzip >/dev/null 2>&1; then
    echo "[zip] contenu :"
    unzip -l "${ZIP_PATH}" | grep -E "(anykernel.sh|Image$|dtb$|META-INF|tools/)" | head -10 || true
fi

# metadonnees pour la CI
if [ -n "${GITHUB_ENV:-}" ]; then
    echo "ZIP_NAME=${ZIP_NAME}" >> "${GITHUB_ENV}"
    echo "ZIP_PATH=${ZIP_PATH}" >> "${GITHUB_ENV}"
fi
echo "[zip] OK"
