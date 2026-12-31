# Luminara sur Evolution X Android 16 (Pixel 9 Pro / caiman)

> Deux pistes coexistent dans ce dépôt :
> - **Luminara Linux** (d'origine) : kernel mainline + rootfs Alpine + UI pygame (`scripts/`, `gui-overlay/`) — inchangée, build CI verte.
> - **Luminara pour ROM Android** (ce document) : launcher Android + intégration Evolution X.
>
> On ne supprime pas la première piste : la ROM Android se construit sur une machine dédiée (~250 Go, 64 Go RAM), pas dans l'environnement de ce dépôt. Le launcher, lui, se compile en APK dès maintenant.

## 1. La base : Evolution X pour caiman

- Builds officiels Evolution X Android 16 pour le Pixel 9 Pro (`caiman`) : dernière version 11.7 (3 mai 2026), GApps inclus — mais référencée comme **plus maintenue** à ce jour. Les sources restent la base de travail.
- Sources : manifest `Evolution-X/manifest`, branche **`bka`** (= Android 16, AOSP `android-16.0.0_r4`, base LineageOS 23.2).
- Cible de build : `lunch lineage_caiman-bp2a-userdebug` (BP2A = Android 16 QPR0 ; BP3A = QPR1, BP4A = QPR2), puis `m evolution`.
- Arbres d'appareil : `device/google/caimito` + `device/google/zumapro` + kernels Tensor, synchronisés via les dépendances du device tree.
- Prérequis machine (wiki Evolution X) : Ubuntu 22.04+, 12+ cœurs, 64 Go RAM recommandés, **~250 Go libres sur ext4**.
- Script fourni : `rom/build_evolutionx.sh` (sync + lunch + build, sur ta machine).

## 2. Le launcher Luminara (livré ici)

`android-launcher/` — application Android autonome (Java, vues natives, aucune dépendance) :

- Accueil « Lumen Glass » (design original) : dégradé, horloge, recherche, grille d'apps avec icônes verre, dock Téléphone/Messages/Photos/Réglages.
- **Centre de contrôle interne au launcher** : tuiles Wi-Fi / Bluetooth / avion / torche / rotation, sliders luminosité et volume réels, verrouillage visuel, réglages, boutons arrêt/redémarrage (qui ne marchent qu'en ROM intégrée, permissions privilégiées).
- Écran de verrouillage visuel (glisser vers le haut) interne au launcher.
- Build : workflow GitHub **Build Luminara Launcher** → APK en artifact, Release sur tag `launcher-v*`.

Installation sur Evolution X déjà flashée : installer l'APK, puis
*Paramètres → Applications → Applications par défaut → Application d'accueil → Luminara*.

## 3. Intégration profonde dans la ROM (phase suivante)

Un APK, même défini comme accueil par défaut, ne remplace ni le panneau
de réglages rapides (QS), ni l'écran de verrouillage (Keyguard), ni les
animations système : tout ça vit dans **SystemUI** et le **framework**
(WindowManager/Shell), côté sources de la ROM.

Pour aller au bout, sur une machine de build :

1. Compiler Evolution X (section 1) avec nos propres clés de signature.
2. Embarquer le launcher en **priv-app** signée platform :
   `vendor/luminara/priv-app/LuminaraLauncher/` + `rom/privapp-permissions-org.luminara.launcher.xml`.
3. Définir Luminara comme accueil par défaut via un overlay
   (`config_defaultHomeApp` dans un RRO du device caimito).
4. **Forker SystemUI** pour remplacer le panneau QS et Keyguard par des
   vues Luminara glass, branchées sur les vraies API Android
   (Bluetooth/Wi-Fi via les services système, luminosité, contrôles média...).
   C'est le gros morceau : plusieurs semaines de travail au rythme d'1 à 2 jours/semaine, ou 2-4 semaines à temps plein.
5. Navigation gestuelle « récents » : partir d'un fork **Launcher3/QuickStep**
   pour conserver gestes et animations de retour prêtes à l'emploi, puis
   relooker l'UI par-dessus. Un launcher from scratch perd QuickStep.
6. Apps « Luminara » profondes (composer, messages, photos, notes...) :
   en ROM, ce sont des apps système sœurs (module par module), pas des
   écrans du launcher. Le launcher actuel lance les apps Android stock
   correspondantes (Dialer, Messages, Galerie, Paramètres).

## 4. Play Integrity / Snapchat : rappel honnête

Même sur Evolution X, **rien ne garantit** Snapchat ou les apps bancaires :

- La ROM intègre des options de *component spoofing* rapportées comme
  passant Basic/Device à un moment donné, Strong seulement avec un
  keybox non révoqué — et le mainteneur indique que Google a révoqué les
  clés utilisées, sans garantie de durée.
- Les retours Snapchat sont contradictoires selon les versions/périodes.
- Bootloader déverrouillé + ROM non certifiée = échec structurel du
  niveau Strong. Aucun launcher ne change ça.

Le launcher et la ROM ci-dessus améliorent l'expérience et la
compatibilité générale des apps Android natives ; ils ne « débloquent »
pas les attestations Google.

## 5. Ce qui reste à faire (ordre)

- [ ] Tester l'APK du launcher sur un vrai caiman sous Evolution X/LineageOS
- [ ] Base Launcher3/QuickStep pour les gestes « récents »
- [ ] Patches SystemUI (QS + Keyguard glass) + build ROM sur machine dédiée
- [ ] Apps système Luminara (téléphone/messages/photos/notes) en modules séparés
