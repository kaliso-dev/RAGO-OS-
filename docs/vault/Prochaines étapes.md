---
type: pilotage
tags: [pilotage]
maj: 2026-12-21
---
# Prochaines étapes

Retour à [[Projet]]. Voir [[État actuel]] et [[Reprendre le projet]].

## Dans l'ordre (18/12/2026)
0. ~~**Rendre permanent le correctif USB du SSD**~~ **Fait le 18/12 à 23:51** (à vérifier au prochain redémarrage : `cat /proc/cmdline`). (`usb-storage.quirks=0bda:9210:u` dans `RAGO_CMDLINE_EXTRA` de `/etc/rago/kernel.conf`, puis régénérer l'entrée de démarrage) : avec l'accord de Sofiene. Sans lui, le SSD décroche ~5 min après chaque démarrage ([[État actuel]], « Problèmes connus »).
1. **Secure Boot : fait le 19/12** ([[Sécurité et boot]]). Secure Boot actif sur la Victus, test de M0 = PASS, latence identique (0 pic > 1 ms), PR #20 fusionnée, Victus à jour sur `main`.
2. **Mesurer Arch sans scx_rago**, avec le même protocole et le même état thermique que les mesures du 16/12 (entrée systemd-boot d'Arch, noyau 7.3.8).
   - `runner.sh` s'arrête si scx_rago n'est pas actif : il faut une variante.
   - À décider : mesurer aussi le noyau Rago avec scx_rago arrêté ([[Questions ouvertes]]).
3. **Diagnostiquer l'écran gris** à la connexion (kwin « Modeset failed », amdgpu « Pageflip timed out ») : **fait le 19/12**. Les « Modeset failed » sont des essais ratés de kwin au premier affichage, sans effet visible, rien à corriger. Reste à surveiller le « Pageflip timed out » pendant M2 (voir [[Questions ouvertes]]).
4. **[[M1 Tuning hôte]] sur la Victus : installé le 19/12, latence identique à M0** (les pics de ≈ 3,3 ms restent). `--cstates shallow` mesuré aussi le 19/12 : identique, les pics ne viennent pas des C-states (`deep` retenu par défaut, Victus remise en `deep`). Les 2 défauts vus (zswap en double, `bfq` sur le SSD USB) sont corrigés (PR #15, fusionnée le 19/12) et réinstallés sur la Victus. Reste : le 1 % low avec M2. Ensuite seulement, optimiser M0 plus loin ( `-march=znver3`, AutoFDO / Propeller, réglage de scx_rago, `mitigations=off` au choix de Sofiene). Puis **[[M14 Profils par jeu]], puis [[M2 Couche Proton]]**, avec le 1 % low sous MangoHud. Commandes dans [[État actuel]].
5. **PR des correctifs** (avec l'accord de Sofiene) :
   - `kernel/build_rago_kernel.sh` : `log` sur `>&2`, boucle du manifeste sous `set -e`, dépendance `rsync`, `install` qui signe déjà, `lock` qui touche les commentaires ;
   - `kernel/tests/m0_hardware_test.sh` : critère cyclictest ;
   - `dosfstools` en dépendance, option tracefs pour hwlatdetect ;
   - ~~`kernel/patches/sources.lock` (6.18.13) et le patch Clang local~~ : dans `main` (PR #23, 19/12) ;
   - verser `runner.sh` / `analyse.py` dans `kernel/tests/`.
6. **Finir [[M6 Fast OS Switch]]** (module dur) : première version codée le 18/12 sur la branche locale `claude/m6-fast-os-switch`.
   - **Dans `main` depuis le 19/12** (PR #22, sur la demande de Rago ; PR #13 fusionnée avec, PR #14 fermée car remplacée).
   - ~~Passer les 2 tests d'installation sous Linux~~ : fait sur la Victus le 18/12 (47/47), ainsi que le correctif du choix `auto` du Windows.
   - Sur la Victus, après M3, M5 et M7 installés : `rago-switch check` doit passer, puis un vrai aller-retour (critère dans la note du module).
   - La PR #9 ([[M7 Bibliothèque partagée]]) est fusionnée depuis le 18/12.
   - Reste à valider par Sofiene : les choix techniques de M7 ([[Décisions]], « Choix techniques de Claude (M7) »).
7. **[[M5 Micro-Windows]] sur la Victus** (choix de Rago du 20/12, [[Décisions]]) :
   - ~~VM de construction et `-PlanOnly`~~ : fait le 21/12 (0 erreur).
   - Vraie construction dans la même VM (`~/m5/build.qcow2`), avec les redistribuables Visual C++, sans `-UpdatePath` (pas d'Internet dans la VM : avertissement attendu).
   - **Bloqué le 21/12** : 1er essai refusé par le contrôle de sécurité du script (`hvcrash`, `Start = 4` d'origine dans l'image Microsoft) ; corriger le contrôle (fil à part, accord de Rago), puis relancer.
   - Réduire `sda2` (150 Go proposés) depuis la clé GParted Live préparée le 21/12 : Rago la branche, démarre dessus (F9), Claude pilote. Redémarrage de la Victus nécessaire.
   - Poser l'image à la main sur la place libérée, puis premier démarrage, `m5-engine.json`, un jeu réel.
   - **Puis allègement profond du cœur de Windows** (décision de Rago du 21/12, [[Décisions]]), dans un fil à part, après les mesures de référence.
   - Règle de l'allègement : Edge / WebView2, polices, pilotes graphiques et tout ce qu'utilisent les navigateurs intégrés des clients (CEF, WebView2) sont intouchables, comme la pile exigée par les anti-triche.
   - À trancher avant : retrait du Store, de winget et de l'appli Xbox ([[Questions ouvertes]]).
8. **Tester [[M7 Bibliothèque partagée]] sur la Victus**, après [[M5 Micro-Windows]], seulement sur le SSD de test. Commandes dans [[État actuel]].

## Ordre de build restant
**M6 (en cours) → M8 → M9 → M10 → M11 → M12 → M13** (ordre retenu le 14/11 : « M7 passe AVANT M6 : le switch doit être bâti contre une bibliothèque partagée déjà figée »).
- [[M6 Fast OS Switch]] · [[M8 Optimisation switch]] · [[M9 GPU]] · [[M10 Télémétrie]] · [[M11 Rago UI]] · [[M12 Installateur]] · [[M13 Build ISO]].

## Déjà fait
- **Dans `main`, testés sans matériel** (conteneur, VM, chroot) : [[M1 Tuning hôte]], [[M14 Profils par jeu]], [[M2 Couche Proton]], [[M3 Chiffrement LUKS]], [[M4 Updates A-B]], [[M5 Micro-Windows]]. Aucun n'est encore testé sur matériel.
- **[[M0 Noyau scx_rago]]** : dans `main` et testé sur matériel (VictusHP), Secure Boot compris depuis le 19/12.
- [[M7 Bibliothèque partagée]] : codé (14/11) ; côté Linux testé (conteneur, VM qemu avec vrai ntfs3) ; agent Windows jamais exécuté ; PR #9 fusionnée le 18/12.

## Le nettoyage reste à faire à la fin des tests
Liste dans [[État actuel]] : démasquer la veille et retirer le réglage temporaire de logind (capot ignoré, 18/12), supprimer les fichiers temporaires, arrêter `caffeinate` ; Sofiene coupe sshd et change le mot de passe.

Les modules durs (R&D réelle, prévoir du débogage matériel) : [[M0 Noyau scx_rago]], [[M5 Micro-Windows]], [[M6 Fast OS Switch]].

## Plus tard
- **Assistant de connexion aux clients** dans [[M11 Rago UI]] (décision de Rago du 21/12, fil à part), avec [[M6 Fast OS Switch]] et [[M7 Bibliothèque partagée]].
