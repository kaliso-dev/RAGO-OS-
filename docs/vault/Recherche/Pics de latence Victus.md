---
type: recherche
tags: [recherche, latence, victus]
maj: 2026-12-19
---
# Pics de latence de la Victus (≈ 3,3 ms)

Retour à [[Projet]]. Question d'origine dans [[Questions ouvertes]] ; mesures dans [[M0 Noyau scx_rago]] et [[M1 Tuning hôte]].

## Le problème
Avec le protocole de M0 (hwlatdetect 5 min, puis 3 × cyclictest rt + other sous la charge `fake_game`), toutes les séries donnent environ **200 à 240 réveils > 1 ms par passe de 5 min**, max ≈ 3,3 ms : M0 seul, M0 + M1 `deep`, M0 + M1 `shallow`, à 67 °C comme à 100 °C. hwlatdetect au repos = 0.

## 19/12/2026, 02:05 — sonde sans root, au repos
- Victus sur le noyau `6.18.13-rago`, scx_rago actif, M1 corrigé (`threadirqs`, correctif USB), écran de connexion Plasma affiché, secteur.
- Sonde écrite pour ce fil (`/tmp/rago-probe.c` sur la Victus, pas dans le dépôt) : 1 thread par CPU (SCHED_OTHER, sans root), réveil absolu toutes les 1 ms, chaque retard > 500 µs noté avec l'heure ; un autre thread note les changements d'état runtime PM du GPU NVIDIA et l'IRQ 9 (ACPI). 120 s, sans charge.
- **Résultat : un retard de 3 à 6 ms revient toutes les 2 s pile** (682,79 ; 684,77 ; 686,82 ; 688,80 ; 690,79 ; 692,77 ; 694,82 s…), sur un ou deux cœurs qui démarrent au même instant (exemple : CPU 2 bloqué 5,7 ms et CPU 3 bloqué 2,9 ms à partir de 682,786 s), puis un cœur voisin juste après.
- 2 s pile ≈ 150 événements par 5 min, sur 1 à 2 cœurs : **cela colle aux ~220 pics par passe** des mesures M0 / M1. Ce serait donc un travail périodique du noyau, pas la charge ni la chaleur.
- Temps CPU sur 20 s au repos : un worker `kworker/u48:2-events_unbound` prend ≈ 70 ms, soit ≈ 6 ms toutes les 2 s.
- IRQ au repos (10 s) : rtw89_pci (Wi-Fi) ≈ 70/s, amdgpu ≈ 15/s, ACPI (IRQ 9) ≈ 5/s. Le GPU NVIDIA (nouveau) est en runtime suspend et se réveille de temps en temps.
- Piste en tête (pas prouvée) : le travail périodique de 2 s du pilote Wi-Fi rtw89 (RTL8852AE), qui lit des registres de la carte. Une lecture de registre sur un lien PCIe en économie d'énergie bloque le cœur sans qu'on puisse le préempter. Autres suspects : amdgpu, nouveau, ACPI.

## 19/12/2026, 02:15 — trace root : la cause est le Wi-Fi
- `/tmp/rago-trace.sh` lancé par Rago (sudo), 12 s au repos ; sortie dans `/tmp/rago-trace/` sur la Victus (`trace.txt`, `probe.txt`). Traceur remis comme avant.
- **Chaque blocage commence à la microseconde près avec un travail `cfg80211_wiphy_work` (pile Wi-Fi, pilote rtw89) qui dure ≈ 11 ms, toutes les 2 s, sur le cœur bloqué** :

| début du travail | cœur | durée | blocage vu par la sonde |
|---|---|---|---|
| 1320,802013 s | 2 | 11,12 ms | CPU 2 dès 1320,802011 (5,0 ms), puis CPU 3 et 4 |
| 1322,786013 s | 5 | 10,94 ms | CPU 5 dès 1322,786163 (7,2 ms), CPU 4 |
| 1324,771013 s | 6 | 11,10 ms | CPU 6 dès 1324,771189 (5,9 ms), CPU 7, CPU 2 |

- Le travail de 2 s est celui de rtw89 (suivi périodique de la carte RTL8852AE) ; pendant ces ≈ 11 ms, une partie tourne sans pouvoir être préemptée. La fonction exacte n'est pas encore nommée.
- Autres travaux vus, sans lien avec les blocages : `commit_work` (affichage amdgpu, 1,5 ms toutes les 0,5 s, préemptible), écritures ext4 sur le SSD USB (pas aux mêmes instants).
- **Conclusion** : les pics de ≈ 3,3 ms de M0 / M1 viennent très probablement du pilote Wi-Fi rtw89, pas du noyau Rago, de scx_rago ni de M1. À confirmer par une mesure sans Wi-Fi.

## 19/12/2026, 02:28 — confirmé sans Wi-Fi
- Accord de Rago (« vasy »). Script `/tmp/rago-wifi.sh` lancé détaché (`systemd-run --unit=rago-wifi-test`), sortie dans `/tmp/rago-wifi/` : `nmcli radio wifi off`, sonde 60 s, Wi-Fi remis (reconnecté seul), sonde 60 s. Au repos, écran de connexion affiché.

| état | retards > 500 µs en 60 s | max |
|---|---|---|
| Wi-Fi coupé | 7 | 1,68 ms |
| Wi-Fi remis | 258 | 7,71 ms |

- **Confirmé : le Wi-Fi (rtw89) fait presque tous les blocages.** Il reste quelques retards isolés sans Wi-Fi (jusqu'à 1,7 ms), source pas cherchée.
- La trace function_graph de 5 s pour nommer la fonction exacte est vide (le passage du traceur à `nop` a vidé le tampon avant la copie) : à refaire si besoin.
- Pas de câble Ethernet sur la Victus (seule la carte Wi-Fi en PCI) : on ne peut pas mesurer 36 min sans Wi-Fi tout en gardant le SSH.
- Piste de réglage : l'économie d'énergie de la carte (LPS). Paramètres disponibles : `rtw89_core disable_ps_mode` (modifiable à chaud), `rtw89_pci disable_aspm_l1`, `disable_aspm_l1ss`, `disable_clkreq` (au chargement du module) ; NetworkManager `802-11-wireless.powersave` = 0 (défaut). Test prêt : `/tmp/rago-ps.sh` (A : `disable_ps_mode=Y`, B : powersave NM coupé, puis tout remis).

## 19/12/2026, 02:34 — réglage trouvé : économie d'énergie du Wi-Fi coupée
- Accord de Rago (« oui lance le test »). `/tmp/rago-ps.sh` lancé détaché (`systemd-run --unit=rago-ps-test`), sortie dans `/tmp/rago-ps/`. Sonde de 60 s au repos après chaque reconnexion.

| essai | retards > 500 µs en 60 s | max |
|---|---|---|
| A : `rtw89_core disable_ps_mode=Y` + reconnexion | 199 | 7,49 ms |
| B : NetworkManager `802-11-wireless.powersave = 2` (coupé) + reconnexion | 5 | 1,41 ms |
| C : NetworkManager remis à `0 (default)` + reconnexion | 3 | 1,40 ms |
| 02:38, sans rien toucher | 3 | 1,55 ms |

- **Lecture** : le paramètre du module (A) n'y fait rien. Couper l'économie d'énergie du Wi-Fi par NetworkManager (B) enlève les blocages. C reste propre parce que NetworkManager, réglé sur « default », ne touche plus à l'économie d'énergie de la carte : elle reste coupée depuis B (déduit ; `iw` n'est pas installé pour le vérifier).
- **État de la Victus après le test** : réglage NetworkManager remis comme avant (`0 (default)`, `disable_ps_mode=N`), mais **l'économie d'énergie de la carte reste probablement coupée jusqu'au prochain redémarrage** (ou rechargement du pilote).
- Chiffres à confirmer par une mesure au protocole M0 (36 min, sous charge).

## 19/12/2026, 02:43–03:19 — mesure au protocole M0 : les pics ont disparu
- Accord de Rago (« oui lance »). `~/pics-mesure.sh` (lancé par `sudo systemd-run --unit=rago-pics-mesure`) : économie d'énergie du Wi-Fi coupée par NetworkManager (`powersave = 2`, reconnexion), puis `runner.sh` et `analyse.py` de la série du 16/12 à 16:20, à l'identique. Dossier `~/pics-mesure-20261219-0243/` sur la Victus. Noyau Rago + scx_rago + M1 (`deep`), secteur, 100 °C sous charge (comme les séries de M0 à 100 °C). Réglage NetworkManager remis à `default` à la fin.

| passe | moyenne (µs) | p99 | p99.9 | max (µs) | pics > 1 ms |
|---|---|---|---|---|---|
| rt-1 | 4,03 | 5 | 7 | 185 | 0 |
| rt-2 | 4,01 | 5 | 7 | 136 | 0 |
| rt-3 | 4,01 | 5 | 7 | 168 | 0 |
| other-1 | 4,04 | 6 | 7 | 341 | 0 |
| other-2 | 4,03 | 5 | 8 | 323 | 0 |
| other-3 | 4,02 | 5 | 7 | 366 | 0 |

- hwlatdetect : 0 dépassement.
- **Avant (M0 et M1, Wi-Fi par défaut)** : max 3209–3333 µs, 198 à 237 pics > 1 ms par passe. **Après** : max 136–366 µs, **0 pic > 1 ms**. La moyenne baisse aussi un peu (4,01–4,04 µs contre 4,18–4,46).
- **Question résolue** : les pics de ≈ 3,3 ms venaient de l'économie d'énergie du Wi-Fi (pilote rtw89 de la RTL8852AE), pas du noyau Rago, de scx_rago ni de M1. Les comparaisons prévues (noyau Rago sans scx_rago, Arch seul) ne sont plus nécessaires pour ce sujet.
- Petit défaut vu : `runner.sh` garde son verrou anti-veille jusqu'à 30 min après DONE, en attendant un fichier `LIBERE` ; le script appelant attend donc lui aussi. `LIBERE` posé à la main à 03:21.

## Suite
1. ~~Trace root de 12 s~~ (faite à 02:15, voir plus haut) (`/tmp/rago-trace.sh` : événements workqueue et IRQ avec l'horloge `mono`, sonde en même temps, traceur remis comme avant) pour nommer la fonction qui tourne toutes les 2 s. Lancée à 02:10, le mot de passe sudo n'a pas été tapé (délai dépassé) : à relancer.
2. ~~Confirmer sans Wi-Fi~~ (fait à 02:28). Reste : nommer la fonction de rtw89 (coupe aussi le SSH, accord de Rago), puis nommer la fonction de rtw89 (function_graph), ~~chercher un réglage~~ (trouvé à 02:34 : économie d'énergie du Wi-Fi coupée), ~~puis mesurer au protocole M0~~ (fait de 02:43 à 03:19 : 0 pic).
3. Ensuite seulement, si besoin : noyau Rago sans scx_rago, Arch seul.

## Décision (19/12)
- **Prise par Rago le 19/12** : oui ([[Décisions]]). Code sur la branche locale `claude/m1-wifi-economie-energie`, voir [[M1 Tuning hôte]].

## Proposition d'origine
- Faut-il que Rago OS coupe l'économie d'énergie du Wi-Fi ? Proposition de Claude : oui, dans [[M1 Tuning hôte]] (fichier NetworkManager `wifi.powersave = 2` posé par `install`, retiré par `uninstall`, vérifié par `verify`), pour toutes les cartes et pas seulement rtw89. Coût : un peu de batterie quand le Wi-Fi est au repos. À valider par Rago ([[Questions ouvertes]]).
