---
type: index
tags: [index, reprise]
maj: 2026-12-18
---
# Reprendre le projet

> Une page pour repartir, par exemple dans Claude Desktop. Le détail est dans [[État actuel]]. Retour à [[Projet]].

## Où on en est (18/12/2026)
- **Code** : `main` contient M0, M1, M14, M2, M3, M4 et M5, plus le hook Rago Hub (PR #10).
  - [[M7 Bibliothèque partagée]] est codé, PR #9 ouverte : elle attend « fusionne ».
  - Il reste à coder, dans l'ordre : M6 → M8 → M9 → M10 → M11 → M12 → M13.
- **Matériel** : seul [[M0 Noyau scx_rago]] a tourné sur une vraie machine (VictusHP, SSD externe).
  - Le noyau `6.18.13-rago` et scx_rago marchent.
  - Latence : moyenne ≈ 4,2 µs ; 99,98 % des réveils ≤ 25 µs ; pics de 2 à 3,3 ms qui viennent de la plateforme.
- **Secure Boot** : le firmware HP refuse le shim Fedora 16.1, donc Secure Boot est désactivé. Décision : option A (shim plus récent) ; le diagnostic (étape B) n'est pas fini. Voir [[Sécurité et boot]].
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

Avant cela, regarder la boucle de `systemd-logind` (capot fermé et veille masquée) décrite dans [[État actuel]].

## Règles
- **Rien poussé ni modifié sans la demande explicite de Sofiene.** On travaille par branche + PR ; « fusionne » de Sofiene = accord pour fusionner.
- **Paquets** : `pacman -S --needed` uniquement ; jamais `pacman -Sy` seul ni `pacman -Syu`.
- **Ne jamais toucher `nvme0n1`** (le Windows de Sofiene) : ni écriture, ni montage, ni formatage, ni bootloader.
- Pas de redémarrage, ni de changement EFI / BIOS / MOK, sans demande de Sofiene. `efibootmgr` en lecture seule.
- Le noyau se construit en `rago`, jamais en root. Les tâches longues (build, mesures) se lancent en `nohup` sous `systemd-inhibit` et se vérifient toutes les 5 à 10 minutes.
- Aucun secret dans le vault, un commit ou le chat.
