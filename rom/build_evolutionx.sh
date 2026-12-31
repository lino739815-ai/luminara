#!/usr/bin/env bash
# ============================================================
# rom/build_evolutionx.sh - compile Evolution X Android 16 pour
# Pixel 9 Pro (caiman) SUR UNE MACHINE DE BUILD DEDIEE.
#
# Prerequis (voir wiki Evolution X) :
#   - Ubuntu 22.04 LTS 64-bit, ext4
#   - 12+ coeurs, 64 Go RAM recommandes, ~250 Go d'espace libre
#   - git, git-lfs, repo, ccache, paquets de build (setup/android_build_env.sh)
# Ce script ne tourne PAS dans le sandbox Arena ni sur les runners
# GitHub standards (trop petits) : il prepare le build sur ta machine.
#
# Sources verifiees :
#   - manifest Evolution-X branche bka (= Android 16, aosp 16.0.0_r4)
#   - lunch : lineage_caiman-bp2a-userdebug (Android 16 QPR0 = BP2A)
#   - build : m evolution
# ============================================================
set -euo pipefail
trap 'rc=$?; echo "[evo-build] ligne ${LINENO} : \"${BASH_COMMAND}\" a echoue (code ${rc})"' ERR

EVO_DIR="${EVO_DIR:-$HOME/evo}"
EVO_BRANCH="${EVO_BRANCH:-bka}"          # Android 16 (Evolution X 11.x)
DEVICE="${DEVICE:-caiman}"                # Pixel 9 Pro
RELEASE="${RELEASE:-bp2a}"                # Android 16 QPR0 (bp3a=QPR1, bp4a=QPR2)
BUILD_TYPE="${BUILD_TYPE:-userdebug}"
JOBS="${JOBS:-$(nproc)}"

echo "[evo-build] dossier : ${EVO_DIR} (branche ${EVO_BRANCH}, cible lineage_${DEVICE}-${RELEASE}-${BUILD_TYPE})"

# --- controles préalables ------------------------------------
command -v git  >/dev/null || { echo "[evo-build] git manquant"; exit 1; }
command -v repo >/dev/null || {
    echo "[evo-build] l'outil 'repo' est manquant :"
    echo "  mkdir -p ~/bin && curl https://storage.googleapis.com/git-repo-downloads/repo -o ~/bin/repo && chmod a+x ~/bin/repo"
    exit 1
}
FREE_GB="$(df -BG --output=avail "${EVO_DIR:-$HOME}" 2>/dev/null | tail -1 | tr -dc '0-9' || echo 0)"
if [ "${FREE_GB:-0}" -lt 200 ]; then
    echo "[evo-build] [ATTENTION] seulement ${FREE_GB} Go libres : il en faut ~250."
fi

mkdir -p "${EVO_DIR}"
cd "${EVO_DIR}"

# --- synchronisation des sources ----------------------------
if [ ! -d .repo ]; then
    repo init -u https://github.com/Evolution-X/manifest -b "${EVO_BRANCH}" --git-lfs
fi
repo sync -c -j"${JOBS}" --force-sync --no-clone-bundle --no-tags

# --- environnement + lunch ----------------------------------
# shellcheck disable=SC1091
source build/envsetup.sh
lunch "lineage_${DEVICE}-${RELEASE}-${BUILD_TYPE}"

# --- integration Luminara (optionnel) ------------------------
# Pour embarquer le launcher dans la ROM (niveau "profond") :
#   1. Construire l'APK via le workflow GitHub "Build Luminara Launcher"
#      (ou Android Studio), puis le placer en priv-app :
#        vendor/luminara/priv-app/LuminaraLauncher/LuminaraLauncher.apk
#        vendor/luminara/priv-app/LuminaraLauncher/Android.mk (module LOCAL_MODULE_CLASS := APPS,
#          LOCAL_PRIVILEGED_MODULE := true, certificat platform)
#   2. Copier rom/privapp-permissions-org.luminara.launcher.xml dans
#        vendor/luminara/privapp-permissions-org.luminara.launcher.xml
#      et l'ajouter aux PRODUCT_COPY_FILES / packages du device.
#   3. Definir Luminara comme home par defaut via un overlay :
#        frameworks/base/core/res/res/values/config.xml ->
#        config_defaultHomeApp (fourni par un RRO du device caimito)
#   4. Centre de controle SYSTEME et ecran de verrouillage :
#        patchs SystemUI a preparer separement (voir docs/EVOLUTIONX-LUMINARA.md)
#      Un simple APK ne remplace ni le panneau QS ni Keyguard.
if [ -n "${LUMINARA_APK:-}" ] && [ -f "${LUMINARA_APK}" ]; then
    echo "[evo-build] APK Luminara detecte : ${LUMINARA_APK}"
    echo "[evo-build] (copie manuelle en priv-app requise, voir ci-dessus)"
fi

# --- build ----------------------------------------------------
echo "[evo-build] compilation : m evolution (plusieurs heures)"
m evolution

OUT_ZIP="$(find "${EVO_DIR}/out/target/product/${DEVICE}" -maxdepth 1 -name 'EvolutionX-*.zip' | head -n1)"
echo "[evo-build] OK : ${OUT_ZIP}"
echo "[evo-build] Flash : suivre les instructions du build caiman"
echo "  fastboot flash boot/dtbo/vendor_kernel_boot/vendor_boot (images du build)"
echo "  fastboot reboot recovery -> Factory reset data -> ADB sideload <zip>"
