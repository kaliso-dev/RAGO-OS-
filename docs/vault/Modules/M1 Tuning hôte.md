---
type: module
tags: [module, phase-A]
maj: 2026-12-20
statut: EN COURS
---
# M1 Tuning hôte

> Phase A. Statut : **EN COURS** — code écrit et testé en conteneur et en VM qemu ; **installé sur la Victus le 18/12 à 23:59, version corrigée (PR #15) depuis le 19/12 à 01:53** (voir « Installation sur la Victus ») ; latence mesurée le 19/12 : **identique à M0** (ni gain ni perte) ; frame-times : CS2 mesuré le 20/12, mais **avec M1 dans les deux modes** (seul tuned était coupé), donc l'effet de M1 seul n'est pas mesuré ([[Mesure CS2 avec et sans Rago]]). Retour à [[Projet]], carte [[Architecture]].

**Objectif.** Régler l'hôte Linux pour le jeu natif ([[Couche Proton]]), sans isolation de cœurs : le jeu natif utilise tous les cœurs et [[M0 Noyau scx_rago]] le route déjà.

## Fichiers de code (dans `kaliso-dev/rago-os-`)
- `host/setup_host_tuning.sh` — commandes `install` (défaut), `verify` / `status`, `uninstall`, `deps` ; `--help` pour le détail. Choix mémorisés dans `/etc/rago/host-tuning.conf`, état d'avant l'installation dans `/var/lib/rago/host-tuning/`.
- `host/lib/rago_host_lib.sh` — fonctions pures (C-states, dossier des profils tuned, édition de `kernel.conf`, ordonnanceur d'E/S attendu, sysctl, 1 % low).
- `host/tuned/rago-gaming/tuned.conf` — profil tuned dérivé de `latency-performance`.
- `host/tuned/rago-gaming-variables.conf` — variables du profil (mode C-states) ; le script réécrit ce fichier à chaque installation.
- `host/sysctl.d/99-rago.conf` — sysctl.
- `host/udev/60-rago-iosched.rules` — ordonnanceur d'E/S par type de disque (`@NVME_SCHED@` remplacé à l'installation).
- `host/zram/rago-zram.conf` — swap zram (drop-in zram-generator).
- `host/networkmanager/90-rago-wifi-powersave.conf` — économie d'énergie du Wi-Fi coupée (`wifi.powersave = 2`, drop-in NetworkManager), ajouté le 19/12/2026.
- Tests : `host/tests/test_host_lib.sh`, `host/tests/test_setup_sysroot.sh`, `host/tests/vm/run_m1_vm_test.sh` + `host/tests/vm/m1_vm_guest.sh`, `host/tests/m1_frametime_compare.sh` (critère matériel).

## Ce qu'il fait
| Réglage | Valeur | Où |
|---|---|---|
| Profil tuned | `rago-gaming`, hérite de `latency-performance` (gouverneur performance, EPB/EPP performance, `min_perf_pct=100`, boost, `platform_profile=performance`, dirty bytes) | `/etc/tuned/profiles/rago-gaming/` (tuned ≥ 2.23) ou `/etc/tuned/rago-gaming/` (avant) |
| `vm.stat_interval` | 60 | tuned |
| `kernel.watchdog` | 0 (détecteurs de blocage coupés) | tuned |
| C-states | `--cstates deep` (défaut, aucune limite) · `shallow` (C1 max, comme latency-performance) · `poll` (aucun) | variable `rago_force_latency` → `[cpu] force_latency` |
| THP | `madvise` ; un profil de jeu [[M14 Profils par jeu]] peut le changer pendant un jeu | tuned `[vm]` |
| `vm.max_map_count` | 2147483642 (comme SteamOS) | sysctl |
| `vm.swappiness` / `vm.page-cluster` | 10 / 0 | sysctl |
| Tampons réseau | rmem/wmem max 16 Mio, défaut 1 Mio, tcp_rmem/wmem, udp min | sysctl |
| File réseau | `fq_codel` | sysctl |
| `kernel.split_lock_mitigate` | 0, documenté dans le fichier (perf des jeux Proton contre un déni de service local possible) ; ignoré si le CPU n'a pas la clé | sysctl |
| E/S | NVMe `none` (ou `--nvme-scheduler mq-deadline`), SSD SATA/eMMC `mq-deadline`, HDD `bfq`, tout disque en USB `mq-deadline` (19/12) | udev |
| zram | moitié de la RAM, max 8 Gio, zstd, priorité 100 ; jamais utilisé pour l'hibernation ([[M8 Optimisation switch]] a son swap NVMe) ; zswap coupé (pas de double compression) | zram-generator + `zswap.enabled=0` |
| IRQ | `threadirqs` ; irqbalance actif ; `--irq-ban LISTE` optionnel (CPU évités par les IRQ, sans isoler les tâches) | `RAGO_CMDLINE_EXTRA` de `/etc/rago/kernel.conf` (M0) + irqbalance |
| Wi-Fi | économie d'énergie coupée (`--wifi-powersave off`, défaut) ; `keep` pour ne pas y toucher. Tout de suite par `iw dev <if> set power_save off` (état d'avant noté et remis à la désinstallation), et pour les connexions suivantes par NetworkManager. Raison : sur la Victus, elle faisait ≈ 220 pics > 1 ms par passe (max 3,3 ms) ; coupée, 0 ([[Pics de latence Victus]]) | `/etc/NetworkManager/conf.d/90-rago-wifi-powersave.conf` + `iw` (ajouté à `deps`) |
| power-profiles-daemon | arrêté (il se battrait avec tuned), remis à la désinstallation ; `--keep-ppd` pour le garder | systemd |

- `threadirqs` et `zswap.enabled=0` vont dans `/etc/rago/kernel.conf` du noyau Rago : il faut ensuite `sudo kernel/build_rago_kernel.sh bootloader` et redémarrer (`verify` le signale en « REDÉMARRER »). Sans noyau Rago, le script avertit et ne crée pas ce fichier. Le code de M0 n'est pas modifié.
- `uninstall` remet tout comme avant : profil tuned d'origine (même si le daemon était arrêté), sysctl et ordonnanceurs d'origine, fichiers de l'utilisateur sauvegardés puis restaurés, jetons retirés de `kernel.conf` (seulement ceux que M1 a ajoutés), zram/zswap, irqbalance, power-profiles-daemon.
- Aucune isolation : `verify` signale `isolcpus` / `nohz_full` / `rcu_nocbs` / `irqaffinity` s'ils sont sur la ligne de commande.

## Tests faits (par Claude, sans matériel)
- **19/12/2026, réglage Wi-Fi** (branche `claude/m1-wifi-economie-energie`) : `host/tests/test_host_lib.sh` 117/117 et `host/tests/test_setup_sysroot.sh` 122/122, lancés sans root dans `/tmp` sur la Victus (Arch). Faux `iw` et `nmcli` : coupure tout de suite, état d'avant noté une seule fois, `keep` qui remet la carte, désinstallation qui remet l'économie d'énergie, `verify` qui voit le Wi-Fi revenu en économie d'énergie et NetworkManager inactif, Ethernet pas touché, `--wifi-powersave on` refusé. VM qemu de M1 pas relancée (pas de Wi-Fi émulé).
- `host/tests/test_host_lib.sh` : 105 tests OK (fonctions pures, outil 1 % low).
- `host/tests/test_setup_sysroot.sh` : 89 tests OK — fausse racine, faux `/sys` et `/proc`, `systemctl` / `tuned-adm` / `udevadm` factices : installation, sauvegarde et restauration d'un fichier existant, idempotence, changements d'options mémorisés, refus des options invalides sans rien écrire, `--dry-run`, ancien et nouveau dossier tuned, sans `kernel.conf`, jeton de l'utilisateur jamais retiré, `verify` qui détecte un gouverneur, un sysctl ou power-profiles-daemon revenus, désinstallation complète.
- `host/tests/vm/run_m1_vm_test.sh` (13/11) : VM qemu Ubuntu 24.04 (noyau 6.8, tuned 2.21, vrais systemd, udev, irqbalance, zram-generator, power-profiles-daemon) avec un NVMe, un SSD SATA et un HDD SATA émulés : **59/59 PASS sur deux démarrages**. Démarrage 1 : install puis effets réels (profil actif, `tuned-adm verify`, THP, chaque sysctl, NVMe none, SSD mq-deadline, HDD bfq, zram prio 100, zswap coupé, irqbalance, ppd arrêté), C-states mesurés dans `/dev/cpu_dma_latency` (deep 2000000000, shallow 3, poll 0), NVMe mq-deadline et retour, `--irq-ban 0`, désinstallation qui remet exactement l'état d'origine, réinstallation. Démarrage 2 (avec `threadirqs zswap.enabled=0`, comme l'entrée de M0) : tout est revenu seul au démarrage, `verify` = 0 échec, 19 threads d'IRQ, aucun CPU isolé.
- **Pas testé** : gouverneur (pas de cpufreq en VM), base Arch / tuned ≥ 2.23 (seulement la logique de chemin), vraie entrée systemd-boot, FPS / 1 % low.

## Installation sur la Victus (18–19/12/2026)
- Accord de Sofiene le 18/12 (« tu peux y aller le correctif est installer », puis « oui » pour perf et pour le redémarrage). Mot de passe sudo tapé par Sofiene dans un terminal du Mac (`ssh -t … sudo`).
- **Paquets** : la base pacman de la Victus date du 12/12, et `perf` 7.3.8 (dépendance de tuned) n'est plus sur aucun miroir (404). Sur accord de Sofiene : `pacman -U` de `perf-7.3.8-1` depuis archive.archlinux.org (signature vérifiée par pacman), puis `setup_host_tuning.sh deps` (`pacman -S --needed`). Installés : tuned 2.29.0-1, irqbalance 1.9.5-3, perf 7.3.8-1 et 8 dépendances (ethtool, hdparm, libpfm, libtraceevent, python-configobj, python-dbus, python-linux-procfs, python-pyudev). Pas de `-Syu`.
- **Script** : `~/m1-install.sh` (journal `~/m1-install-20261218.log`) = `deps`, `install` (défauts : C-states deep, NVMe none, zram, threadirqs), `kernel/build_rago_kernel.sh bootloader`, `verify`. Code M1 de la Victus identique à `main`.
- `kernel.conf` : `RAGO_CMDLINE_EXTRA="usb-storage.quirks=0bda:9210:u threadirqs zswap.enabled=0"` (le correctif USB y était déjà, [[État actuel]]).
- **Redémarrage** le 19/12 à 00:00:45, sans rien taper au menu. Après : `verify` = **0** (34 OK, 1 ignoré sans root : `/dev/cpu_dma_latency`), `threadirqs` actif (51 threads `irq/`), tuned `rago-gaming`, gouverneur `performance`, `platform_profile` passé de `balanced` à `performance`, irqbalance actif, scx_rago chargé, 0 erreur d'E/S.
- Avant M1, le gouverneur était **déjà** `performance` (réglé ailleurs, origine non cherchée) ; `platform_profile` était `balanced`.
- **Défauts vus en vrai**, **corrigés le 19/12** sur la branche `claude/m1-correctifs-victus` (commit `4209882`, accord de Sofiene : « oui fait les corrections et si tout est bon tu push ») : un jeton déjà dans `RAGO_CMDLINE` n'est plus ajouté (et l'ancien doublon est retiré à la réinstallation) ; les disques derrière un pont USB (`SUBSYSTEMS=="usb"` dans la règle udev, chemin `/sys` sous `usbN` dans `verify`) passent en `mq-deadline`, rotatifs ou non. Tests sur la Victus dans `/tmp` : `test_host_lib.sh` 108/108, `test_setup_sysroot.sh` 96/96 (1 sauté : « sans tuned-adm », impossible quand tuned est installé), `udevadm verify` OK, détection USB juste sur le vrai `/sys` (`sda` = usb → mq-deadline). **Fusionnés dans `main` le 19/12 (PR #15, commit de fusion `77cdb7b`)** et réinstallés sur la Victus le 19/12 à 01:53 (`~/m1-reinstall.sh`, journal `~/m1-reinstall-20261219.log`) : `RAGO_CMDLINE_EXTRA` = `usb-storage.quirks=0bda:9210:u threadirqs` (doublon retiré), `sda` en `mq-deadline`, redémarrage, `verify` = 0 (34 OK, 1 ignoré sans root), scx_rago chargé, 0 erreur d'E/S. Détail mineur restant : l'avertissement « ligne de commande changée » cite les jetons voulus, pas ceux réellement changés. Détail :
  - `zswap.enabled=0` ajouté dans `RAGO_CMDLINE_EXTRA` alors qu'il est déjà dans `RAGO_CMDLINE` : il apparaît deux fois sur la ligne de démarrage (sans effet). Le script ne regarde que `RAGO_CMDLINE_EXTRA`.
  - Le SSD externe `sda` reçoit `bfq` : le boîtier USB (RTL9210) se déclare rotatif, donc il est pris pour un disque dur. Sans effet sur une vraie installation NVMe, mais la règle udev pourrait regarder le transport USB.

## Mesure de latence après M1 (19/12/2026, 00:01–00:38)
- **Protocole identique à M0** ([[M0 Noyau scx_rago]]) : `runner.sh` et `analyse.py` de la série du 16/12 à 16:20, copiés dans `~/m1-mesure-20261219-0001/` sur la Victus, lancés par `~/m1-mesure.sh` (root, `nohup systemd-inhibit`). hwlatdetect 5 min au repos, puis 3 × (cyclictest rt, puis other par `rago-sched-hint`) de 5 min sous la charge `fake_game` sur 12 threads, intervalle 1 ms. Secteur, batterie 100 %, k10temp à 100 °C sous charge (comme les séries de M0 à 100 °C). C-states `deep` (défaut de M1).

| passe | moyenne (µs) | p99 | p99.9 | max (µs) | pics > 1 ms |
|---|---|---|---|---|---|
| rt-1 | 4,23 | 6 | 9 | 3209 | 202 |
| rt-2 | 4,22 | 6 | 7 | 3315 | 218 |
| rt-3 | 4,20 | 5 | 9 | 3319 | 206 |
| other-1 | 4,22 | 5 | 7 | 3311 | 234 |
| other-2 | 4,20 | 5 | 7 | 3303 | 217 |
| other-3 | 4,18 | 5 | 7 | 3310 | 222 |

- hwlatdetect : 0 dépassement du seuil de 50 µs (comme M0).
- **Comparaison avec M0 seul** (séries à 100 °C du 16/12 à 02:21, 14:18 et 16:20) : moyenne 4,19–4,46 µs, p99 5–13, max 3249–3333 µs, **206 à 232 pics > 1 ms par passe**. Avec M1 : moyenne 4,18–4,23, p99 5–6, max 3209–3319, **202 à 234 pics**. Les écarts sont dans le bruit d'une série à l'autre.
- **Conclusion** : M1 ne dégrade pas la latence, mais ne l'améliore pas non plus. Les pics de ≈ 3,3 ms ne viennent donc ni du profil d'énergie de la plateforme (`balanced` → `performance`), ni des IRQ non threadées, ni du watchdog, ni de `vm.stat_interval`. Origine trouvée le 19/12 : l'économie d'énergie du Wi-Fi (pilote rtw89) ; coupée, 0 pic > 1 ms ([[Pics de latence Victus]]). Proposition : que M1 la coupe (décision à prendre). Pistes : C-states `shallow` / `poll` de M1, puis comparaison noyau Rago sans scx_rago et Arch.
- 0 erreur d'E/S sur le SSD pendant toute la mesure (correctif USB permanent).

## Mesure avec C-states `shallow` (19/12/2026, 00:44–01:21)
- Sur l'accord de Sofiene (« ok lance ») : `setup_host_tuning.sh install --cstates shallow` (`~/m1-shallow.sh`, journal `~/m1-shallow-20261219.log`), `verify` 35 OK, `/dev/cpu_dma_latency` = **1 µs** sur ce CPU (tuned `cstate.id_no_zero:1|3` ; la VM donnait 3). Puis même protocole, dossier `~/m1-mesure-20261219-0044/`. Mêmes conditions (secteur, 100 °C sous charge).

| passe | moyenne (µs) | p99 | p99.9 | max (µs) | pics > 1 ms |
|---|---|---|---|---|---|
| rt-1 | 4,26 | 6 | 7 | 3307 | 198 |
| rt-2 | 4,47 | 10 | 17 | 3328 | 215 |
| rt-3 | 4,19 | 6 | 7 | 3321 | 219 |
| other-1 | 4,19 | 6 | 7 | 3320 | 229 |
| other-2 | 4,21 | 6 | 7 | 3319 | 223 |
| other-3 | 4,27 | 7 | 10 | 3322 | 212 |

- hwlatdetect : 0 dépassement.
- **Conclusion** : identique à `deep` et à M0. Les pics ne viennent pas des C-states, du moins sous charge (la charge `fake_game` occupe les 12 threads, les cœurs dorment peu). `shallow` n'apporte rien en latence et chauffe plus au repos : **le défaut `deep` reste le bon choix** côté latence ; le 1 % low (M2) tranchera pour les jeux.
- **Décision (19/12)** : `deep` par défaut pour toutes les machines ([[Décisions]]). Victus remise en `deep` le 19/12 à 01:33 (`install --cstates deep`, `verify` 35 OK, `cpu_dma_latency` = 2000000000).

## Critère de test sur matériel (à faire par Sofiene)
1. `sudo host/setup_host_tuning.sh deps` puis `sudo host/setup_host_tuning.sh install` ; si le noyau Rago est installé : `sudo kernel/build_rago_kernel.sh bootloader` et redémarrer.
2. `host/setup_host_tuning.sh verify` → code 0 (`tuned-adm active` = rago-gaming, gouverneur performance sur tous les CPU, threadirqs actif).
3. 1 % low MangoHud : journal de 60 s dans la même scène, avant (`uninstall`) et après (`install`), puis `host/tests/m1_frametime_compare.sh avant.csv après.csv` → pas de régression (tolérance 2 %). Refaire avec `--cstates shallow` pour choisir le défaut.

**Dépend de / relié à :** [[M0 Noyau scx_rago]] (ligne de commande via `kernel.conf`), [[Couche Proton]], [[M14 Profils par jeu]] (THP par jeu), [[M8 Optimisation switch]] (hibernation hors zram).

**Prompt complet** : `docs/plan/Rago_Prompts_Sequence.md` (M1). Détail : bible v7, module M1.

## Réglage Wi-Fi installé sur la Victus (19/12/2026, 10:33)
- Sur l'accord de Rago (« oui vasy ») : code de la PR #18 (branche `claude/m1-wifi-economie-energie`) copié dans `/tmp/m1-wifi-test/` sur la Victus, puis `deps` (installe `iw` 6.17-1 avec `pacman -S --needed`), `install` et `verify` (`/tmp/m1-wifi-install.sh`, journal `~/m1-wifi-install-20261219-1033.log`). Le dépôt `~/RAGO-OS-` de la Victus n'est pas touché.
- **`verify` : 37 OK, 0 échec**, dont « Wi-Fi wlo1 : économie d'énergie coupée » ; `iw dev wlo1 get power_save` = off. Sonde de 60 s au repos ensuite : 3 retards > 500 µs, max 1,18 ms (contre ≈ 258 avec l'économie d'énergie active).
- L'économie d'énergie était déjà coupée par le test de 02:34, donc M1 n'a pas noté d'état d'avant (`wifi-ps-before` absent) : un `uninstall` sur la Victus la laisserait coupée jusqu'au prochain redémarrage.
