---
type: index
tags: [index, reprise]
maj: 2026-12-18
---
# Reprendre le projet

> Une page pour repartir, par exemple dans Claude Desktop. Le détail est dans [[État actuel]]. Retour à [[Projet]].

## Où on en est (18/12/2026)
- **Code** : `main` contient M0, M1, M14, M2, M3, M4, M5 et M7, plus le hook Rago Hub (PR #10).
  - [[M7 Bibliothèque partagée]] : PR #9 fusionnée le 18/12.
  - [[M6 Fast OS Switch]] : première version codée le 18/12 sur la branche locale `claude/m6-fast-os-switch` (sur le Mac, dans `~/RAGO-OS-`), rien de poussé. Tests : `host/tests/run_m6_tests.sh`.
  - Il reste à coder, dans l'ordre : M6 → M8 → M9 → M10 → M11 → M12 → M13.
- **Matériel** : seul [[M0 Noyau scx_rago]] a tourné sur une vraie machine (VictusHP, SSD externe).
  - Le noyau `6.18.13-rago` et scx_rago marchent.
  - Latence : moyenne ≈ 4,2 µs ; 99,98 % des réveils ≤ 25 µs ; les pics de 2 à 3,3 ms venaient de l'économie d'énergie du Wi-Fi (trouvé le 19/12, [[Pics de latence Victus]]) : coupée, 0 pic > 1 ms et max ≈ 0,4 ms.
- **Secure Boot** : le firmware HP refuse le shim Fedora 16.1, donc Secure Boot est désactivé. Option A retenue le 12/12 : shim-signed-bin (shim signé Microsoft) + MOK, Rago OS par défaut. Le diagnostic du refus (étape B) n'est pas fini. Voir [[Sécurité et boot]].
- **Non commité** (sur la Victus seulement) : `kernel/patches/sources.lock` (6.18.13) et `kernel/patches/local/0001-x86-boot-compressed-disable-jump-tables.patch`.

## Quoi lire en premier
1. [[État actuel]] : tableau des modules, problèmes connus, nettoyage à faire.
2. [[Prochaines étapes]] : la suite, dans l'ordre.
3. [[M0 Noyau scx_rago]] : résultats du test sur matériel.
4. [[Sécurité et boot]] : la chaîne réelle et le blocage Secure Boot.
5. [[Questions ouvertes]] et [[Décisions]].
6. [[Règles de travail]] et [[Mettre à jour le vault]] avant de toucher à quoi que ce soit.

## Se reconnecter à la Victus (sans secret)
1. Allumer la Victus et laisser démarrer « Rago OS » (premier dans l'ordre UEFI ; menu systemd-boot de 3 s).
   - F9 = menu de démarrage, F10 = BIOS.
   - Code de confirmation HP : la rangée de chiffres du haut, sans Maj, puis Entrée.
2. Depuis le MacBook, sur le même réseau : `ssh rago@192.168.1.180` (hôte `RAGO-TEST`).
   - Le mot de passe se demande à Sofiene ; il n'est jamais écrit ici.
   - `sudo` demande le même mot de passe.
3. Empreinte attendue de la clé d'hôte : `SHA256:L5vDWwQlC+ePjiwpZ9bsfh9lgsqroyQ1vwtUzdQ+i9w` (ED25519). Si elle a changé : s'arrêter et prévenir Sofiene.
4. Si l'IP ne répond pas : sur la Victus, `ip -br a` (interface `wlo1`) et `systemctl status sshd`.
5. Une fois connecté :
   - dépôt : `~/RAGO-OS-` (branche `main`, 2 fichiers non commités) ;
   - mesures : `~/m0-mesure-*/` (chacune avec `runner.sh`, `analyse.py`, `fake_game` et `resume.txt`) ;
   - journaux du test : `~/m0-*.log` ;
   - référence d'Arch : `/root/m0-baseline.txt`, **à ne jamais écraser**.

## Prochaine action exacte
**Étape B du Secure Boot (diagnostic, rien d'installé)** :
1. Construire le shim plus récent d'AUR `shim-signed-bin` avec `makepkg`, **sans l'installer**.
2. Identifier quelle autorité Microsoft a signé ce shim : « UEFI CA 2011 » ou « UEFI CA 2023 ».
3. Lire, en lecture seule, la db Secure Boot du firmware HP, et comparer.
4. Avec l'accord de Sofiene seulement : installer le shim, réactiver Secure Boot, relancer le test de M0.

La boucle de `systemd-logind` est arrêtée depuis le 18/12 : le capot est ignoré par un réglage temporaire, à retirer au nettoyage final. Voir [[État actuel]].

## Plan détaillé (`docs/plan/` du dépôt)
- `Rago_OS_Pro_Build_Bible.md` — **la bible v7**, le plan d'ingénierie complet :
  - mode d'emploi et bloc de contexte (partie 0) ;
  - architecture à 2 couches (partie 1) ;
  - chaque module M0 à M14 : objectif, fichiers, tests (partie 2) ;
  - orchestration (partie 3), prérequis (partie 4), R&D et premium (partie 5).
- `Rago_Prompts_Sequence.md` — **le plan ultra détaillé du code, module par module** : le « bloc contexte permanent » à coller en tête de chaque session, puis un prompt par module (phases A, B et C).
- `Rago_Etude_Fast_OS_Switch.md` — étude du switch Linux ⇄ micro-Windows : le POST qu'on ne peut pas sauter, les 3 postes de latence (hibernation, POST, démarrage de Windows), les innovations, le budget de temps et le banc d'essai. Sert à [[M6 Fast OS Switch]] et [[M8 Optimisation switch]].
- `Rago_Etude_Micro_Windows.md` — anatomie de Windows : ce qu'on retire et jusqu'où, les exigences des anti-triche (Vanguard On-Demand), la méthode de construction. Sert à [[M5 Micro-Windows]].
- `Rago_Innovations_Avancees.md` — innovations notées de ✅ à 🏭 :
  - partie A, casser les limites du switch : coordinateur UEFI, modes Rapide / Préservé, gel de frame, coreboot ;
  - partie B, performances : canal launcher → ordonnanceur, routage X3D / P-cores, profils par jeu.
  - Voir [[Innovations avancées]].
- `Rago_Etude_Marche.md` — étude de marché : concurrence, taille du marché, risques, monétisation, verdict. Voir [[Marché]] et [[Monétisation]].

**Module en cours : M6 (PR #9 de M7 fusionnée le 18/12).** Code écrit (voir [[M6 Fast OS Switch]]) ; il reste : pousser avec l'accord du chef, l'installation sous fausse racine à tester sous Linux, puis le test sur matériel.
- **Entrée exacte de `Rago_Prompts_Sequence.md`** : sous `# PHASE B`, la section `## M6 — Fast OS Switch (modes + continuité visuelle)`.
  - Coller d'abord le `## 🔑 BLOC CONTEXTE PERMANENT`, puis le bloc de code de cette section.
- **Référence de la bible** : `# PARTIE 2 — MODULES` › `## M6 — Fast OS Switch (modes Rapide/Préservé, continuité visuelle)`.
- **À croiser avant de coder** : [[M6 Fast OS Switch]] et [[Questions ouvertes]].
  - RAGO-COMM et le shell provisoire existent déjà grâce à [[M5 Micro-Windows]].
  - Le choix entre `BootNext` et l'entrée à usage unique de systemd-boot, partagée avec [[M4 Updates A-B]], est encore ouvert.
  - M6 se fait avec Sofiene (module dur).

**Ordre restant : M6 → M8 → M9 → M10 → M11 → M12 → M13.** Sections correspondantes de `Rago_Prompts_Sequence.md` :
- `## M8 — Optimisation du switch` (phase B) ;
- `## M9 — Énergie/thermique GPU` (phase C) ;
- `## M10 — Télémétrie Rust` ;
- `## M11 — Rago UI (Tauri v2)` ;
- `## M12 — Installateur & migration` ;
- `## M13 — Build ISO`.

La ligne « Ordre : M0 → … → M6 → M7 → … » en tête de ce fichier est périmée. Sofiene a décidé le 14/11 de faire M7 **avant** M6 ([[Décisions]]).

## Règles
- **Rien poussé ni modifié sans la demande explicite de Sofiene.** On travaille par branche + PR ; « fusionne » de Sofiene = accord pour fusionner.
- **Les questions techniques sont tranchées par le chef** (18/12 : « Sofiene ne peut pas répondre aux questions techniques, je tranche »).
- **Paquets** : `pacman -S --needed` uniquement ; jamais `pacman -Sy` seul ni `pacman -Syu`.
- **Ne jamais toucher `nvme0n1`** (le Windows de Sofiene) : ni écriture, ni montage, ni formatage, ni bootloader.
- Pas de redémarrage, ni de changement EFI / BIOS / MOK, sans demande de Sofiene. `efibootmgr` en lecture seule.
- Le noyau se construit en `rago`, jamais en root. Les tâches longues (build, mesures) se lancent en `nohup` sous `systemd-inhibit` et se vérifient toutes les 5 à 10 minutes.
- Aucun secret dans le vault, un commit ou le chat.
