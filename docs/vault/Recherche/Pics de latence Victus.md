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

## Suite
1. ~~Trace root de 12 s~~ (faite à 02:15, voir plus haut) (`/tmp/rago-trace.sh` : événements workqueue et IRQ avec l'horloge `mono`, sonde en même temps, traceur remis comme avant) pour nommer la fonction qui tourne toutes les 2 s. Lancée à 02:10, le mot de passe sudo n'a pas été tapé (délai dépassé) : à relancer.
2. Confirmer : sonde avec le Wi-Fi coupé 60 s (coupe aussi le SSH, accord de Rago), puis nommer la fonction de rtw89 (function_graph), puis chercher un réglage (économie d'énergie de la carte, ASPM) et mesurer au protocole M0.
3. Ensuite seulement, si besoin : noyau Rago sans scx_rago, Arch seul.
