#!/usr/bin/env bash
# ============================================================
# scripts/build_all.sh - build complet (rootfs -> kernel -> zip)
# Usage : bash scripts/build_all.sh
# ============================================================
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "===== [1/3] rootfs ====="
bash "${REPO_ROOT}/scripts/build_rootfs.sh"

echo "===== [2/3] kernel ====="
bash "${REPO_ROOT}/scripts/build_kernel.sh"

echo "===== [3/3] zip flashable ====="
bash "${REPO_ROOT}/scripts/build_zip.sh"

echo ""
echo "LUMINARA : build termine."
echo "  out/luminara-caiman-*.zip  ->  adb sideload depuis OrangeFox"
echo "  flash_recovery.bat         ->  installe OrangeFox (Windows)"
