---
type: recherche
tags: [mesure, victus, m2, m14, m0]
maj: 2026-12-20
---
# Mesure CS2 avec et sans Rago (Victus, 20/12/2026)

Première mesure de jeu réel de Rago OS. Retour à [[État actuel]]. Modules : [[M2 Couche Proton]], [[M14 Profils par jeu]], [[M0 Noyau scx_rago]], [[M1 Tuning hôte]].

## Résultat
**Avec Rago, les pires images sont meilleures, pour un FPS moyen identique** :

| (moyenne de 3 passes) | avec Rago | sans Rago | écart |
|---|---|---|---|
| FPS moyen | 101,0 | 101,5 | −0,5 % (bruit) |
| 1 % low | **49,2** (48,5 à 50,1) | 47,4 (45,8 à 48,2) | **+3,8 %** |
| 0,1 % low | **33,6** | 29,9 | **+12 %** |
| p99 du temps d'image | 20,33 ms | 21,11 ms | −0,8 ms |
| images de plus de 25 ms | **42,7** | 57,7 | **−26 %** |
| température CPU | 75 °C | 73 °C | |

- Les plages ne se chevauchent pas pour le 1 % low : la pire passe « avec » (48,5) est au-dessus de la meilleure passe « sans » (48,2). Mais 3 passes par mode, c'est peu : c'est une tendance nette, pas encore une preuve. Le chiffre de la carte elle-même (P1 de la console de CS2, autre calcul) ne montre pas d'écart (56,7 contre 56,2).
- Le FPS moyen ne bouge pas : la Victus est limitée par le GPU (RTX 3060 sur le pilote libre NVK), Rago agit sur la régularité, pas sur le débit.
- Une passe « avec » (n° 3) a une image de 289 ms (une seule, sans doute un chargement) ; elle ne change ni le 1 % ni le 0,1 % low.

| passe | mode | FPS moy | 1 % low | 0,1 % low | p99 ms | > 25 ms | carte (Avg / P1) |
|---|---|---|---|---|---|---|---|
| 1 | avec | 101,0 | 48,5 | 32,7 | 20,62 | 43 | 101,7 / 55,2 |
| 2 | sans | 101,3 | 45,8 | 29,6 | 21,84 | 66 | 102,5 / 53,4 |
| 3 | avec | 100,7 | 49,0 | 32,7 | 20,41 | 54 | 102,0 / 55,1 |
| 4 | sans | 101,9 | 48,2 | 30,1 | 20,75 | 50 | 102,6 / 56,8 |
| 5 | avec | 101,3 | 50,1 | 35,4 | 19,97 | 31 | 102,0 / 59,8 |
| 6 | sans | 101,3 | 48,2 | 30,1 | 20,74 | 57 | 102,5 / 58,4 |

## Protocole
- Machine : Victus (Ryzen 5 5600H, RTX 3060 portable sur **NVK / nouveau**, iGPU AMD pour l'écran), noyau `6.18.13-rago`, secteur branché, session KDE Wayland ouverte.
- Jeu : CS2 natif Linux (Steam, hook `rago-launch`), carte workshop **CS2 FPS BENCHMARK DUST2** (3240880604), parcours scripté d'environ 2 min 8 s. Lancement sans clic : `steam -applaunch 730 -condebug -novid +map_workshop 3240880604 de_dust2` ; la carte rend la main au menu et écrit `FPS: Avg=…, P1=…` dans `console.log`.
- Journal MangoHud de toute la session (`~/.config/MangoHud/cs2.conf` : `autostart_log=1`), puis **fenêtre = passage en jeu + 3 s jusqu'au résultat − 1 s** (heures de `console.log`), environ 12 900 images par passe. 1 % low = 1000 / temps d'image au rang 1 % des pires, même définition que `rago_frametime_stats` ([[M1 Tuning hôte]]).
- 6 passes alternées avec / sans, pause de 2 min entre deux, une passe d'échauffement avant (non comptée).
- **« Avec »** : `rago-scx` (scx_rago), `rago-profiled` (profil `counter-strike-2` : C-states `shallow`, gouverneur `performance`, THP `madvise`), tuned `rago-gaming`.
- **« Sans »** : les trois arrêtés (`sched_ext` désactivé, ordonnanceur EEVDF du noyau). **Restent dans les deux modes** : réglages fixes de M1 (sysctl, zram, threadirqs, irqbalance, E/S), gouverneur `performance` (il reste après l'arrêt de tuned), MangoHud, et **gamemode** (le script voulait le couper par `~/.config/rago/proton-layer.conf`, mais le dossier n'existait pas : il est resté actif partout ; sans effet sur la mesure, gamemode ne règle presque rien dans Rago, voir plus bas). Ce n'est donc **pas** une comparaison contre un Arch nu, mais l'effet de scx_rago + M14 + tuned.
- Script : `~/rago-m2/auto.sh` (lancé par `systemd-run`, sudo une fois), récolte `~/rago-m2/recolte.sh`, analyse `~/rago-m2/analyse.py`. Données : `~/rago-m2/mesure/` sur la Victus (CSV MangoHud, consoles, `resume.txt` avec l'état de chaque passe).

## Constats en passant
- **gamemode n'agit presque pas** (`pkexec` refusé pour le gouverneur, « Skipping ioprio ») : c'est **voulu** : la règle polkit de Rago (`40-rago-gamemode.rules`) refuse à gamemode le gouverneur, les cœurs, le GPU et les sysctl (laissés à M14, M0, M9, M1), et `gamemode.ini` met `renice=0` et `ioprio=0` (« ioprio was (0) but we expected (4) » : le jeu est déjà à la bonne priorité, rien à changer). gamemode ne garde que l'écran de veille bloqué et le signal « GameMode actif ». Vérifié le 20/12 au soir (règles et `/etc/gamemode.ini` de la Victus) : pas un effet du lancement par SSH, rien à corriger.
- CS2 tourne sur la RTX 3060 par NVK, pas sur l'iGPU AMD.
- Le profil M14 s'applique bien par le hook : `rago-profiled status` = session ACTIVE « cs2.sh », profil `counter-strike-2`, latence C-states effective 1 µs, base remise à la fin.

## Suite
- Plus de passes (5 à 10 par mode) pour confirmer le +3,8 % de 1 % low.
- Séparer les effets : scx_rago seul, M14 seul (C-states `shallow`), tuned seul.
- Comparer à Arch nu (noyau d'Arch, sans M1) : demande un redémarrage.
