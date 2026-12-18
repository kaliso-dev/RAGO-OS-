---
type: pilotage
tags: [pilotage]
maj: 2026-12-18
---
# Prochaines étapes

Retour à [[Projet]]. Voir [[État actuel]] et [[Reprendre le projet]].

## Dans l'ordre (18/12/2026)
1. **Secure Boot, option A, puis relancer M0** ([[Sécurité et boot]], [[Décisions]]).
   - **Étape B (diagnostic, rien d'installé)** :
     - `makepkg` du shim plus récent d'AUR `shim-signed-bin`, sans l'installer ;
     - trouver l'autorité Microsoft qui l'a signé (UEFI CA 2011 ou 2023) ;
     - lire la db du firmware HP en lecture seule, et comparer.
   - **Ensuite, avec l'accord de Sofiene** : installer le shim, réactiver Secure Boot dans le BIOS (F10), vérifier le démarrage « Rago OS » (Boot0005), puis relancer `kernel/tests/m0_hardware_test.sh` et la mesure fiable.
2. **Mesurer Arch sans scx_rago**, avec le même protocole et le même état thermique que les mesures du 16/12 (entrée systemd-boot d'Arch, noyau 7.3.8).
   - `runner.sh` s'arrête si scx_rago n'est pas actif : il faut une variante.
   - À décider : mesurer aussi le noyau Rago avec scx_rago arrêté ([[Questions ouvertes]]).
3. **Diagnostiquer l'écran gris** à la connexion (kwin « Modeset failed », amdgpu « Pageflip timed out »).
4. **Tester sur la Victus [[M1 Tuning hôte]], puis [[M14 Profils par jeu]], puis [[M2 Couche Proton]]**, avec le 1 % low sous MangoHud. Commandes dans [[État actuel]].
5. **PR des correctifs** (avec l'accord de Sofiene) :
   - `kernel/build_rago_kernel.sh` : `log` sur `>&2`, boucle du manifeste sous `set -e`, dépendance `rsync`, `install` qui signe déjà, `lock` qui touche les commentaires ;
   - `kernel/tests/m0_hardware_test.sh` : critère cyclictest ;
   - `dosfstools` en dépendance, option tracefs pour hwlatdetect ;
   - `kernel/patches/sources.lock` (6.18.13) et `kernel/patches/local/0001-x86-boot-compressed-disable-jump-tables.patch` ;
   - verser `runner.sh` / `analyse.py` dans `kernel/tests/`.
6. **Relire puis « fusionne » sur la PR #9** ([[M7 Bibliothèque partagée]]), puis [[M6 Fast OS Switch]] avec Sofiene (module dur).
   - À relire : les choix techniques de M7 ([[Décisions]], « Choix techniques de Claude (M7) »).
   - Branche remise à jour sur `main` le 18/12, après la fusion de la PR #11.
7. **Tester [[M7 Bibliothèque partagée]] sur la Victus**, après [[M5 Micro-Windows]], seulement sur le SSD de test. Commandes dans [[État actuel]].

## Ordre de build restant
**M6 → M8 → M9 → M10 → M11 → M12 → M13** (ordre retenu le 14/11 : « M7 passe AVANT M6 : le switch doit être bâti contre une bibliothèque partagée déjà figée »).
- [[M6 Fast OS Switch]] · [[M8 Optimisation switch]] · [[M9 GPU]] · [[M10 Télémétrie]] · [[M11 Rago UI]] · [[M12 Installateur]] · [[M13 Build ISO]].

## Déjà fait
- **Dans `main`, testés sans matériel** (conteneur, VM, chroot) : [[M1 Tuning hôte]], [[M14 Profils par jeu]], [[M2 Couche Proton]], [[M3 Chiffrement LUKS]], [[M4 Updates A-B]], [[M5 Micro-Windows]]. Aucun n'est encore testé sur matériel.
- **[[M0 Noyau scx_rago]]** : dans `main` et testé sur matériel (VictusHP), sauf Secure Boot.
- [[M7 Bibliothèque partagée]] : codé (14/11) ; côté Linux testé (conteneur, VM qemu avec vrai ntfs3) ; agent Windows jamais exécuté ; PR #9 ouverte, attend « fusionne ».

## Le nettoyage reste à faire à la fin des tests
Liste dans [[État actuel]] : démasquer la veille et retirer le réglage temporaire de logind (capot ignoré, 18/12), supprimer les fichiers temporaires, arrêter `caffeinate` ; Sofiene coupe sshd et change le mot de passe.

Les modules durs (R&D réelle, prévoir du débogage matériel) : [[M0 Noyau scx_rago]], [[M5 Micro-Windows]], [[M6 Fast OS Switch]].
