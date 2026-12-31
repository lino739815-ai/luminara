# Luminara sur Evolution X (Pixel 9 Pro / caiman)

Deux niveaux d'intégration, du plus simple au plus profond :

1. **APK (maintenant)** — le launcher Luminara se compile en APK
   (workflow GitHub *Build Luminara Launcher*) et s'installe sur une ROM
   Evolution X / LineageOS caiman déjà flashée, puis se choisit comme
   application d'accueil par défaut.
2. **ROM intégrée (machine de build dédiée)** — on compile Evolution X
   Android 16 (`bka`) avec le launcher en `priv-app` platform-signée.
   Voir `build_evolutionx.sh` et `docs/EVOLUTIONX-LUMINARA.md`.

Le centre de contrôle **système** (panneau QS) et l'écran de verrouillage
sont dans SystemUI : les remplacer par le design Luminara demande des
patchs SystemUI dans les sources de la ROM — pas un simple APK.
