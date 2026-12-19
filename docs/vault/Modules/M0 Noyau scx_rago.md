---
type: module
tags: [module, phase-A]
maj: 2026-12-19
statut: EN COURS (testé sur matériel, Secure Boot compris)
---
# M0 Noyau scx_rago

> Phase A. Statut : **EN COURS, testé sur matériel** (VictusHP, du 12 au 16/12/2026) : le noyau Rago et scx_rago tournent, et la latence est mesurée de façon fiable. **Secure Boot actif validé le 19/12** : chaîne shim → systemd-boot → noyau acceptée, `m0_hardware_test.sh` = PASS (sans cyclictest). La cause du refus du 16/12 était l'EKU « modules seulement » de la clé MOK, corrigée ([[Sécurité et boot]]). Dans `main` (PR #1). Adapté le 13/11 par [[M4 Updates A-B]] (mode A/B : le noyau est embarqué dans l'UKI signée de chaque slot) : fusionné dans `main` (PR #7, 13/11). Retour à [[Projet]], carte [[Architecture]].

**Objectif.** Le meilleur noyau possible pour le jeu, signé Secure Boot, avec un ordonnanceur informé par le launcher.

## Fichiers de code (dans `kaliso-dev/rago-os-`)
- `kernel/build_rago_kernel.sh` — pipeline : `deps`, `lock`, `fetch`, `prepare`, `config`, `verify`, `build`, `package`, `scx` (sans root) ; `mok-gen`, `mok-enroll`, `install`, `sign`, `bootloader`, `scx-install`, `secureboot-status` (root). `--help` pour le détail.
- `kernel/lib/rago_kernel_lib.sh` — fonctions pures du build (niveau x86-64, vérification de config, ligne de commande, entrée systemd-boot ; depuis M4 : `rago_ab_mode`, `rago_is_sdboot`).
- `kernel/config/rago-gaming.config` — fragment de config documenté (vérifié ligne par ligne après le build de la config).
- `kernel/config/rago-keep.config` — ce que `localmodconfig` ne doit jamais retirer (GPU, USB, réseau, stockage, hibernation).
- `kernel/patches/sources.lock` — sources épinglées (tarball 6.18, config et patchs CachyOS, sha256). **Dans `main`, il est toujours en `PENDING`.** Sur la Victus, il est épinglé mais pas commité : 6.18.13, commits CachyOS `505aef2086e584ba683a5ac1cb8ed8252fea2cfd` (patchs) et `39737576a25091a3c4ca00729b769a1f92ec98d5` (config `linux-cachyos-lts/config`).
- `kernel/patches/README.md`.
- `kernel/patches/local/` : vide dans `main`. Sur la Victus, il contient `0001-x86-boot-compressed-disable-jump-tables.patch` (patch de Nathan Chancellor, pas commité). Sans lui, le Clang / LLD 23 d'Arch fait échouer le lien de l'image compressée : `ld.lld: error: Unexpected run-time relocations (.rela) detected!`.
- `kernel/scx/scx_rago/` — fork de scx_lavd 1.1.4 ; ajouts : `src/bpf/rago.bpf.c`, `src/bpf/rago.bpf.h`, `src/bpf/rago_intf.h`, `src/rago.rs`, accroches `RAGO:` dans le code lavd. Explication : `kernel/scx/scx_rago/RAGO_FORK.md`.
- `kernel/scx/rago-common/` — brique commune Rust (protocole du socket, topologie, serveur, client, affinité).
- `host/bin/rago-sched-hint/` — outil du launcher (`rago-sched-hint run -- <jeu>`, `tag`, `untag`, `list`, `status`, `topology`).
- `host/systemd/rago-scx.service` — chargement de scx_rago au boot, relance limitée, filet EEVDF+BORE.
- `Cargo.toml` (racine) — espace de travail Rust (scx_rago, rago-common, rago-sched-hint ; depuis le 13/11 aussi `rago-profiled` de [[M14 Profils par jeu]]).
- Tests : `kernel/tests/test_kernel_lib.sh`, `kernel/tests/vm/run_scx_vm_test.sh` + `kernel/tests/vm/vm_init.sh`, `kernel/tests/m0_hardware_test.sh`, `kernel/tests/check_routing.sh`, `kernel/tests/fake_game.c`.

## Ce qu'il fait
- **Noyau** : Linux 6.18 LTS + patchset CachyOS (base + BORE) + config CachyOS, puis `localmodconfig` (sauf `--no-localmodconfig` pour l'ISO) + fragments Rago. PREEMPT, 1000 Hz, MGLRU, Clang ThinLTO (`LLVM=1`), x86-64-v3 (v4 si le CPU l'a), ZRAM, amd-pstate actif + gouverneur performance, `SCHED_CLASS_EXT=y`, BTF, `IKCONFIG_PROC`, hibernation LZ4, lockdown non imposé.
- **Reproductible** : sources vérifiées par sha256, `SOURCE_DATE_EPOCH` = date du commit Rago, utilisateur/hôte de build fixes, manifeste sha256 dans `kernel/out/manifest.txt`.
- **Secure Boot** : clé MOK de la machine (`openssl`, dans `/etc/rago/secureboot/`), inscrite via `mokutil` + MokManager ; noyau et systemd-boot signés par `sbsign` ; chaîne shim → systemd-boot → noyau si `shim-signed` est installé ; clé MOK avec l'EKU `codeSigning` seul (shim refuse une clé « modules seulement », corrigé le 19/12) ; `mok-rotate` et `mok-delete-old` pour changer de clé ; modules DKMS signés MOK. systemd-boot signé est posé par une copie explicite puis vérifié (`sbverify`) : `bootctl update` ne remplace pas un systemd-boot de même version, même non signé (défaut trouvé par la VM de M4, corrigé le 13/11) ; `EFI/BOOT/BOOTX64.EFI` n'est remplacé que si c'est déjà systemd-boot.
- **mitigations=off** : option exposée, `RAGO_MITIGATIONS=off` dans `/etc/rago/kernel.conf` (défaut : `auto`).
- **scx_rago** : le launcher tague l'arbre de processus du jeu **avant** l'exec via le socket `/run/rago/sched-hint.sock` (root:rago, 0660). En BPF : héritage du tag au fork, thread de rendu reconnu par son nom, boost de latence, routage (X3D : CCD à cache 3D + affinité dure ; Intel hybride : P-cores, fond vers E-cores), garde contre le vol des threads confinés. Détail : [[Noyau et ordonnanceur]].
- **Filet** : si scx_rago s'arrête ou plante, retour automatique à EEVDF + BORE ; le jeu se lance quand même.

## Avec M4 (mode A/B)
Actif quand `/etc/rago/update.conf` existe ([[M4 Updates A-B]], `rago-update setup`). Le slot en marche ne se modifie jamais, et le noyau nu n'est plus signé : signé, il démarrerait avec n'importe quelle initramfs et pourrait rejouer la mesure PCR 11 d'une UKI.
- `install` : refusé sur le slot en marche, avec la commande à lancer : `sudo rago-update apply --clone --bind <dépôt> --run "<dépôt>/kernel/build_rago_kernel.sh install"`. Dans le slot écrit, il range le noyau avec ses modules (`/usr/lib/modules/<version>/vmlinuz` + `pkgbase` = `linux-rago`, aussi sans M4) sans signer ni toucher l'ESP ; `rago-update` en fait ensuite l'UKI signée du slot.
- `sign` : refusé (la signature se fait dans l'UKI : `rago-update uki`).
- `bootloader` : systemd-boot signé, pas d'entrée `rago.conf`, puis `rago-update uki` (nouvelle UKI du slot en marche, essayée au redémarrage).
- `kernel/tests/m0_hardware_test.sh` : vérifie alors que l'UKI démarrée (variable `LoaderEntrySelected`) est signée par la clé MOK.

## Tests faits (par Claude, sans matériel)
- `cargo test` : 34 tests rago-common + 7 tests rago-sched-hint, OK.
- `kernel/tests/test_kernel_lib.sh` : 63 tests OK (6 ajoutés avec M4 : mode A/B, reconnaissance de systemd-boot).
- VM qemu (noyau Ubuntu 7.0 avec sched_ext, 8 vCPU sur 2 sockets, faux X3D) : **9/9 PASS** le 12/11 et à nouveau le 13/11 avec les binaires finaux — scx_rago accepté par le vérifieur BPF et actif ; jeu tagué avant exec ; enfant tagué par héritage ; jeu 100 % sur le « CCD X3D » sous charge (52 % sans Rago) ; thread de rendu 100 % ; tâches de fond 92 % sur l'autre CCD ; untag ; arrêt de scx_rago → retour EEVDF, jeu vivant ; lancement sans scx_rago OK.
- Pipeline noyau dans le conteneur (13/11), faute d'accès à kernel.org : sur les sources Ubuntu **6.8** (pas la 6.18 visée, pas de patch CachyOS), config de base = noyau 7.0 d'Ubuntu, `localmodconfig` → fusion des fragments → build **Clang ThinLTO** (`6.8.12-rago`) → tarball + manifeste sha256 → clé MOK (`mok-gen`) → signature `sbsign` vérifiée par `sbverify` → **le noyau signé démarre dans qemu** (uname `6.8.12-rago`, PREEMPT, HZ 1000, ThinLTO, MGLRU confirmés dans `/proc/config.gz`). La config est identique d'un passage à l'autre (même sha256). `verify` signale bien les 8 options absentes de la 6.8 (sched_ext, BORE, NTSYNC…) : c'est attendu, elles existent en 6.18.
- Dans la VM de [[M4 Updates A-B]] (13/11, Secure Boot actif, clé MOK de test de `mok-gen` dans la db UEFI, sans shim) : `sign` et `bootloader` lancés pour de vrai dans le chroot de l'installateur (noyau signé, entrée `rago.conf`, systemd-boot signé sur l'ESP vérifié par `sbverify`), puis la machine démarre par systemd-boot signé → noyau signé avec **Secure Boot actif**. Mode A/B (refus d'`install` / `sign`, `bootloader` sans `rago.conf`) : `host/tests/test_ab_sysroot.sh`.
- Faits depuis sur la Victus (voir plus bas) : `lock`, `fetch` / `prepare` réels, paquet pacman, `install`, shim, `mok-enroll` (MokManager).

## Test sur matériel (VictusHP, du 12 au 18/12/2026)
- **Machine** : [[Prérequis matériel]] (Ryzen 5 5600H symétrique, 12 threads ; Arch sur un SSD externe en USB ; `nvme0n1` jamais touché).
- **Build (12/12)**, en `rago`, Clang / LLD 23 :
  1. échec : des options obligatoires, dont `HIBERNATION`, n'ont pas pris après `localmodconfig`. Comment ça a été réglé : À VÉRIFIER ([[Questions ouvertes]]) ;
  2. échec : `ld.lld: Unexpected run-time relocations`, corrigé par le patch local ;
  3. le noyau se construit, mais le paquet échoue faute de `rsync` ;
  4. paquet `linux-rago 6.18.13_rago-2` (avec `linux-rago-headers`) ;
  5. `scx` : scx_rago construit.
- **Installation (12/12)** :
  - `install` : noyau et systemd-boot signés MOK ;
  - `scx-install --user rago` : `rago-scx.service` actif ;
  - shim AUR `shim-signed-bin 16.1+fedora+7-1` ;
  - `bootloader` : `\EFI\rago\shimx64.efi` → `\EFI\rago\grubx64.efi` (= systemd-boot signé MOK) → `/vmlinuz-linux-rago`, entrée `rago.conf`, entrée UEFI Boot0005 « Rago OS » placée en premier.
  - Clé « CN=Rago OS Secure Boot MOK (machine) » (SHA1 `18:35:1c:3f:…:f9:94`), dans `/etc/rago/secureboot/`. Elle est inscrite : vérifié par `mokutil --list-enrolled` le 16/12. **Inutilisable par shim** (EKU « modules seulement ») : remplacée le 19/12 par une nouvelle clé (SHA1 `8b:56:cd:fe:…:ad:d9`), voir plus bas.
- **Secure Boot, 19/12** : diagnostic en lecture seule, puis `mok-rotate`, `sign`, `bootloader` (depuis la branche locale `claude/secureboot-mok-eku-19-12`), inscription dans MokManager, Secure Boot activé dans le BIOS. Résultat : `SecureBoot enabled`, noyau `6.18.13-rago` démarré, lockdown `[none]`, **`m0_hardware_test.sh --skip-cyclictest` = PASS** (10 PASS, 0 FAIL ; `~/m0-secureboot-20261219.log`). Ancienne clé retirée de la MokList (`mok-delete-old`, vérifié à 18:50 : Secure Boot toujours actif, scx_rago actif). PR #20 fusionnée, dépôt de la Victus mis à jour sur `main` (`b25253c`).
- **Mesure fiable avec Secure Boot actif, 19/12 (18:54–19:31)** : même protocole (3 paires rt / other sous charge, cyclictest 12 threads), économie d'énergie du Wi-Fi coupée. Moyenne 4,01–4,04 µs ; p99 4–5 µs ; p99.9 7–9 µs ; **0 réveil > 1 ms** ; max rt 175 / 177 / 182 µs, other 352 / 343 / 351 µs ; hwlatdetect 0 dépassement ; `m0_hardware_test.sh --skip-cyclictest` = PASS juste avant. Même résultat que sans Secure Boot. Dossier `~/sb-mesure-20261219-1854`. Détail dans [[Sécurité et boot]].
- **Vérifié le 16/12** :
  - `uname -r` = `6.18.13-rago` ;
  - `CONFIG_SCHED_CLASS_EXT=y` et toutes les options de `rago-gaming.config` actives ;
  - `CONFIG_X86_64_VERSION=3` (fourni par le patchset CachyOS) ;
  - lockdown `[none]` ;
  - scx_rago chargé (`ops=rago_0.1.0_x86_64_unknown_linux_gnu`, `nr_rejected=0`) ;
  - canal launcher joignable ;
  - `sbverify` OK sur le noyau et sur systemd-boot.
- **`kernel/tests/m0_hardware_test.sh` (16/12, 00:00) : FAIL (4).** Les 4 échecs :
  - Secure Boot inactif ;
  - clé MOK pas encore inscrite à ce moment-là ;
  - cyclictest rt : max 3107 µs contre 3111 pour la référence, moyenne 4 contre 3 ;
  - cyclictest other : max 3215 µs contre 3194, moyenne 4 contre 3.
  - Les deux derniers échecs viennent d'un critère trop bruité. Routage : SKIP (CPU symétrique, seul le boost de criticité s'applique).
- **Référence d'Arch** : `/root/m0-baseline.txt` (noyau 7.3.8, 2 × 60 s, ancienne méthode) : rt max 3111 / moyenne 3 µs, other 3194 / 3. **Ne jamais l'écraser.**

### Mesures fiables (16/12, dossiers `~/m0-mesure-*/` sur la Victus)
- **Protocole** (≈ 36 min) :
  - `hwlatdetect` 5 min, seuil 50 µs, sans charge ;
  - puis 3 × (cyclictest rt `-p 90` SCHED_FIFO, puis cyclictest other par `rago-sched-hint run --confine off`), 5 min chacun, 12 threads, intervalle 1 ms ;
  - charge : `fake_game -t 12 -s 100000 -n bg` ;
  - histogrammes au µs.
  - Détail dans [[Décisions]] (« Choix techniques de Claude (test matériel de M0) »).
- Le tout est lancé en `nohup` sous `systemd-inhibit`, avec la veille masquée. Profil plateforme `balanced`, sur secteur.
- **Résultats** (tous threads, plage sur les 3 passes ; µs ; « > 1 ms » = nombre de réveils par passe) :

| Série (dossier) | Tctl sous charge (entre paires) | Moyenne rt | Moyenne other | p99 | p99.9 | Max | > 1 ms | ≤ 25 µs | hwlat |
|---|---|---|---|---|---|---|---|---|---|
| 0 : `2026-12-16-0221` | 100 °C (88) | 4,20–4,46 | 4,23–4,33 | 5–13 | 7–22 | 3277–3293 | 209–229 | 99,985–99,987 % | 0 |
| 1 : `20261216-1219` | 66–68 °C (61) | 5,08 | 5,09–5,18 | 6–8 | 8–11 | 3155–3257 | 202–237 | 99,984–99,988 % | 0 |
| 2 : `20261216-1418` | 100 °C (90) | 4,20–4,23 | 4,19–4,20 | 5–6 | 7–9 | 3289–3333 | 208–232 | 99,984–99,988 % | 0 |
| 3 : `20261216-1620` | 100 °C (89) | 4,19–4,20 | 4,19–4,24 | 5–6 | 7–9 | 3249–3323 | 206–229 | 99,984–99,988 % | 0 |

- **Lecture** :
  - **other = rt sous scx_rago**, à moins de 0,05 µs près sur la moyenne.
  - Les mesures 2 et 3 se reproduisent.
  - 99,98 % des réveils sont ≤ 25 µs.
  - Les pics de 2 à 3,3 ms touchent tous les threads, en rt comme en other, avec hwlatdetect à 0 ; la référence d'Arch a les mêmes maxima. Ils viennent donc de la plateforme, pas de scx_rago. **Source trouvée le 19/12** : l'économie d'énergie du Wi-Fi (pilote rtw89) ; coupée, 0 pic > 1 ms et max 136–366 µs ([[Pics de latence Victus]]).
  - **La chaleur influe** : la série à 66–68 °C a une moyenne plus haute (5,1 contre 4,2 µs).
  - **Pas encore fait** : la même mesure sous Arch sans scx_rago, au même état thermique.
- Scripts de la mesure : `runner.sh` et `analyse.py`, dans chaque dossier ; résumé dans `resume.txt`. Pas dans le dépôt.

### Défauts trouvés (pas encore corrigés, PR à faire avec l'accord de Sofiene)
- `kernel/build_rago_kernel.sh` :
  - `log()` écrit sur stdout au lieu de `>&2` ;
  - la boucle du manifeste casse sous `set -e` ;
  - la dépendance `rsync` manque ;
  - `install` signe déjà (l'étape `sign` est en double) ;
  - `lock` remplace aussi `@PATCHES_REF@` / `@CONFIG_REF@` dans les commentaires de `sources.lock`.
- `kernel/tests/m0_hardware_test.sh` : critère cyclictest trop bruité.
- Dépendances à ajouter : `dosfstools` (sinon l'ESP n'est jamais contrôlée), et l'option tracefs (`CONFIG_TRACEFS_AUTOMOUNT_DEPRECATED`) pour `hwlatdetect`.

## Critère de test sur matériel (à faire par Sofiene)
`kernel/tests/m0_hardware_test.sh` : uname = `-rago` ; `SCHED_CLASS_EXT=y` et toutes les options du fragment ; Secure Boot ON + clé MOK inscrite + noyau signé ; scx_rago chargé ; cyclictest meilleur que le noyau d'origine (référence avec `--save-baseline`) ; jeu tagué → bons cœurs (X3D ≥ 95 %, hybride ≥ 80 %, rendu ≥ 95 %).

**Dépend de / relié à :** [[Noyau et ordonnanceur]], [[Sécurité et boot]], [[M11 Rago UI]], [[M14 Profils par jeu]]

**Prompt complet** : `docs/plan/Rago_Prompts_Sequence.md` (M0). Détail : bible v7, module M0.
