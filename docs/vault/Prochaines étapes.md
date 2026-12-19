---
type: pilotage
tags: [pilotage]
maj: 2026-12-19
---
# Prochaines étapes

Retour à [[Projet]]. Voir [[État actuel]] et [[Reprendre le projet]].

## Dans l'ordre (18/12/2026)
0. ~~**Rendre permanent le correctif USB du SSD**~~ **Fait le 18/12 à 23:51** (à vérifier au prochain redémarrage : `cat /proc/cmdline`). (`usb-storage.quirks=0bda:9210:u` dans `RAGO_CMDLINE_EXTRA` de `/etc/rago/kernel.conf`, puis régénérer l'entrée de démarrage) : avec l'accord de Sofiene. Sans lui, le SSD décroche ~5 min après chaque démarrage ([[État actuel]], « Problèmes connus »).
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
4. **[[M1 Tuning hôte]] sur la Victus : installé le 19/12, latence identique à M0** (les pics de ≈ 3,3 ms restent). `--cstates shallow` mesuré aussi le 19/12 : identique, les pics ne viennent pas des C-states (`deep` retenu par défaut, Victus remise en `deep`). Les 2 défauts vus (zswap en double, `bfq` sur le SSD USB) sont corrigés sur `claude/m1-correctifs-victus` (poussée, PR à ouvrir et fusionner avec l'accord de Sofiene). Reste : le 1 % low avec M2. Ensuite seulement, optimiser M0 plus loin ( `-march=znver3`, AutoFDO / Propeller, réglage de scx_rago, `mitigations=off` au choix de Sofiene). Puis **[[M14 Profils par jeu]], puis [[M2 Couche Proton]]**, avec le 1 % low sous MangoHud. Commandes dans [[État actuel]].
5. **PR des correctifs** (avec l'accord de Sofiene) :
   - `kernel/build_rago_kernel.sh` : `log` sur `>&2`, boucle du manifeste sous `set -e`, dépendance `rsync`, `install` qui signe déjà, `lock` qui touche les commentaires ;
   - `kernel/tests/m0_hardware_test.sh` : critère cyclictest ;
   - `dosfstools` en dépendance, option tracefs pour hwlatdetect ;
   - `kernel/patches/sources.lock` (6.18.13) et `kernel/patches/local/0001-x86-boot-compressed-disable-jump-tables.patch` ;
   - verser `runner.sh` / `analyse.py` dans `kernel/tests/`.
6. **Finir [[M6 Fast OS Switch]]** (module dur) : première version codée le 18/12 sur la branche locale `claude/m6-fast-os-switch`.
   - Branche poussée, **PR #14** ouverte le 18/12 (empilée sur la PR #13 du vault) : relecture et fusion par Sofiene.
   - ~~Passer les 2 tests d'installation sous Linux~~ : fait sur la Victus le 18/12 (47/47), ainsi que le correctif du choix `auto` du Windows.
   - Sur la Victus, après M3, M5 et M7 installés : `rago-switch check` doit passer, puis un vrai aller-retour (critère dans la note du module).
   - La PR #9 ([[M7 Bibliothèque partagée]]) est fusionnée depuis le 18/12.
   - Reste à valider par Sofiene : les choix techniques de M7 ([[Décisions]], « Choix techniques de Claude (M7) »).
7. **Tester [[M7 Bibliothèque partagée]] sur la Victus**, après [[M5 Micro-Windows]], seulement sur le SSD de test. Commandes dans [[État actuel]].

## Ordre de build restant
**M6 (en cours) → M8 → M9 → M10 → M11 → M12 → M13** (ordre retenu le 14/11 : « M7 passe AVANT M6 : le switch doit être bâti contre une bibliothèque partagée déjà figée »).
- [[M6 Fast OS Switch]] · [[M8 Optimisation switch]] · [[M9 GPU]] · [[M10 Télémétrie]] · [[M11 Rago UI]] · [[M12 Installateur]] · [[M13 Build ISO]].

## Déjà fait
- **Dans `main`, testés sans matériel** (conteneur, VM, chroot) : [[M1 Tuning hôte]], [[M14 Profils par jeu]], [[M2 Couche Proton]], [[M3 Chiffrement LUKS]], [[M4 Updates A-B]], [[M5 Micro-Windows]], [[M7 Bibliothèque partagée]]. Aucun n'est encore testé sur matériel.
- **[[M0 Noyau scx_rago]]** : dans `main` et testé sur matériel (VictusHP), sauf Secure Boot.
- [[M7 Bibliothèque partagée]] : codé (14/11) ; côté Linux testé (conteneur, VM qemu avec vrai ntfs3) ; agent Windows jamais exécuté ; PR #9 fusionnée le 18/12.

## Le nettoyage reste à faire à la fin des tests
Liste dans [[État actuel]] : démasquer la veille et retirer le réglage temporaire de logind (capot ignoré, 18/12), supprimer les fichiers temporaires, arrêter `caffeinate` ; Sofiene coupe sshd et change le mot de passe.

Les modules durs (R&D réelle, prévoir du débogage matériel) : [[M0 Noyau scx_rago]], [[M5 Micro-Windows]], [[M6 Fast OS Switch]].
