# Luminara Launcher (Android)

Launcher d'accueil Android original « Lumen Glass » pour le Pixel 9 Pro
(caiman), conçu pour tourner sur une ROM Evolution X / LineageOS.

## Fonctionnalités

- Accueil plein écran : dégradé sombre, horloge/date, recherche d'apps
- Grille d'applications (toutes les apps de l'appareil, icônes verre)
- Dock : Téléphone, Messages, Photos, Réglages (apps système Android)
- **Centre de contrôle** interne : Wi-Fi, Bluetooth, mode avion, torche,
  rotation auto, luminosité (sysfs `Settings.System`), volume,
  verrouillage visuel, réglages, redémarrer/éteindre (en ROM intégrée)
- Écran de verrouillage visuel interne (glisser vers le haut)

## Build

- Android Studio : ouvrir ce dossier, Run sur un émulateur/appareil.
- Ligne de commande (JDK 17 + Android SDK 35) :

  ```bash
  gradle wrapper --gradle-version 8.9 --distribution-type bin   # si pas de wrapper
  ./gradlew :app:assembleDebug
  # APK : app/build/outputs/apk/debug/app-debug.apk
  ```

- CI : le workflow GitHub **Build Luminara Launcher** produit l'APK
  sur chaque push touchant ce dossier, et une Release sur tag `launcher-v*`.

## Limites (APK classique)

- Pas de navigation gestuelle « récents » type QuickStep : en ROM
  intégrée, baser le launcher sur Launcher3/QuickStep.
- Le panneau système (QS) et Keyguard restent ceux de la ROM :
  remplacement = fork SystemUI (voir `docs/EVOLUTIONX-LUMINARA.md`).
- Éteindre/redémarrer exigent des permissions privilégiées (ROM).
