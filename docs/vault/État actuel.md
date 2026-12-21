---
type: pilotage
tags: [état, pilotage]
maj: 2026-12-21
---
# État actuel (18/12/2026)

Pour repartir vite : [[Reprendre le projet]]. Voir aussi [[Prochaines étapes]], [[Questions ouvertes]], [[Journal]]. Retour à [[Projet]].

## En une phrase
`main` = M0 + M1 + M14 + M2 + M3 + M4 + M5 + M7 + M6 (M6 fusionné le 19/12 par la PR #22) (+ le hook Rago Hub de la PR #10 et le vault du 18/12 des PR #11 et #12). [[M7 Bibliothèque partagée]] est fusionné dans `main` depuis le 18/12 (PR #9). Prochain module : [[M6 Fast OS Switch]]. **Seul [[M0 Noyau scx_rago]] a été testé sur vrai matériel** (VictusHP, du 12 au 16/12) : le noyau Rago 6.18.13 et scx_rago tournent, et la latence a été mesurée de façon fiable. **Secure Boot est validé depuis le 19/12** : actif sur la Victus, test de M0 = PASS ; le refus du 16/12 venait de l'EKU « modules seulement » de la clé MOK ([[Sécurité et boot]]). Tous les autres modules n'ont **jamais été testés sur matériel**.

## PR (vérifié sur GitHub le 18/12)
| PR | Contenu | État |
|---|---|---|
| #1 | M0 | fusionnée le 13/11 |
| #2, #3 | M1 (la #2 a été fusionnée dans la branche de M0 ; la #3 l'a mis dans `main`) | fusionnées le 13/11 |
| #4 | M14 | fusionnée le 13/11 |
| #5 | M2 | fusionnée le 13/11 |
| #6 | M3 | fusionnée le 13/11 |
| #7 | M4 | fusionnée le 13/11 |
| #8 | M5 | fusionnée le 14/11 |
| #9 | M7, branche `claude/m7-bibliotheque-partagee` | ouverte le 14/11, remise à jour sur `main` puis fusionnée le 18/12 (commit de fusion `1420497`) |
| #10 | hook Rago Hub pour les fils cloud (`.claude/hooks/hub.py`, `.claude/hooks/rago-hub-report.py`, `.claude/settings.json`) | fusionnée le 26/11 |
| #11 | vault du 18/12 (branche `claude/vault-etat-18-12`, note [[Reprendre le projet]]) | fusionnée le 18/12 (commit de fusion `6dfc6f7`) |
| #13 | vault des fusions du 18/12 (branche `claude/vault-fusions-m7-18-12`) | ouverte le 18/12 |
| #14 | M6 Fast OS Switch + vault (branche `claude/m6-fast-os-switch`, empilée sur #13 : fusionner #13 d'abord) | ouverte le 18/12 |
| #15 | correctifs [[M1 Tuning hôte]] (zswap en double, disques USB en mq-deadline), branche `claude/m1-correctifs-victus` | fusionnée le 19/12 (commit de fusion `77cdb7b`) |
| #16 | vault M1 sur la Victus, fusionnée dans la branche de la #14 (pas dans `main`) | fusionnée le 19/12 (`43a4905`) |
| #18 | [[M1 Tuning hôte]] : économie d'énergie du Wi-Fi coupée par défaut (cause des pics de ≈ 3,3 ms, [[Pics de latence Victus]]), branche `claude/m1-wifi-economie-energie` ; installée sur la Victus le 19/12 (`verify` 37 OK) | fusionnée le 19/12 (commit de fusion `078e83b`) |
| #26 | [[M2 Couche Proton]] : `deps` sans `pacman -Sy` (archive Arch), pilotes Vulkan explicites, `lock` sans fichiers ARM ; branche `claude/m2-correctifs-deps` | fusionnée le 19/12 (commit de fusion `cf9145b`) |
| #12 | vault du 18/12 au soir (boucle de logind arrêtée, BIOS vérifié, option A datée du 12/12), branche `claude/vault-logind-bios-option-a-18-12` | fusionnée le 18/12 (commit de fusion `0c4506e`) |

## Tableau des modules
| Module | État | Statut |
|---|---|---|
| Architecture | 2 couches (Proton natif + Fast OS Switch), VM abandonnée | DÉCIDÉ |
| Plan technique | bible v7 + 4 études dans `docs/plan/` | CONFIRMÉ |
| [[M0 Noyau scx_rago]] | dans `main` (PR #1). **Testé sur matériel (VictusHP, 12–16/12)** : noyau `6.18.13-rago` (CachyOS + BORE, Clang, x86-64-v3) construit, empaqueté, installé et signé MOK ; scx_rago chargé ; clé MOK inscrite ; chaîne shim → systemd-boot → noyau en place. Latence fiable : moyenne ≈ 4,2 µs, 99,98 % des réveils ≤ 25 µs, pics de 2 à 3,3 ms qui viennent de la plateforme. **Secure Boot actif validé le 19/12** (nouvelle clé MOK, test de M0 = PASS). Restent aussi : la comparaison avec Arch sans scx_rago, les défauts du script de build | EN COURS (testé sur matériel, partiel) |
| [[M1 Tuning hôte]] | codé, dans `main` (PR #3) ; VM 59/59 ; **installé sur la Victus le 19/12 à 00:00** (tuned rago-gaming, irqbalance, threadirqs, sysctl, zram), `verify` = 0 après redémarrage ; latence mesurée le 19/12 avec le protocole de M0 : **identique à M0** (mêmes pics de ≈ 3,3 ms, ≈ 220 par passe), en C-states `deep` comme `shallow` ; `deep` retenu par défaut (19/12), Victus en `deep` ; correctifs de la PR #15 (fusionnée le 19/12) réinstallés sur la Victus ; frame-times reportés à M2 (pas de jeu) | EN COURS (installé sur matériel) |
| [[M14 Profils par jeu]] | codé, dans `main` (PR #4) ; vrai noyau 23/23, VM 43/43 ; **installé sur la Victus le 19/12** : service actif, test sur le vrai noyau 23/23 (vrai gouverneur cpufreq), base M1 intacte ; **premier vrai jeu le 20/12 (CS2)** : profil appliqué par le hook, base remise après ; avec Rago 1 % low +3,8 %, 0,1 % low +12 %, FPS moyen identique ([[Mesure CS2 avec et sans Rago]]) | EN COURS (installé sur matériel) |
| [[M2 Couche Proton]] | codé, dans `main` (PR #5) ; chroot Ubuntu 25.10 116/116 ; 3 défauts de `deps` / `lock` corrigés le 19/12 (PR #26) et un 4e (archive Proton-GE `-x86_64`, PR #27) ; **installé sur la Victus le 20/12** : paquets de l'archive Arch du 12/12, GE-Proton11-19, `verify` 29 OK / 0 échec, pas de pilote NVIDIA tiré ; **CS2 branché et mesuré le 20/12** (hook, Proton-GE par défaut ; gamemode limité par la règle polkit de Rago, comme prévu) ; **session « Rago OS » testée le 20/12 au soir** (GPU AMD, VRR / HDR / tearing annoncés à Steam) et **premier jeu Windows par Proton-GE** (Muck) ; voir [[Mesure CS2 avec et sans Rago]]. Écran gris : seul le « Pageflip timed out » du 16/12 reste à surveiller, voir plus bas | EN COURS (installé sur matériel) |
| [[M3 Chiffrement LUKS]] | codé, dans `main` (PR #6) ; VM UEFI + TPM émulé 90/90 ; jamais testé sur matériel | EN COURS |
| [[M4 Updates A-B]] | codé, dans `main` (PR #7) ; VM Secure Boot + TPM émulé 141/141 ; jamais testé sur matériel | EN COURS |
| [[M5 Micro-Windows]] | codé, **fusionné dans `main` (PR #8, 14/11)** ; côté Linux testé (conteneur, VM) ; **`-PlanOnly` exécuté pour la première fois le 21/12 sur un vrai Windows 11 (VM qemu sur la Victus, ISO 26300 fr-FR, index 6 Pro) : 0 erreur, 1 avertissement DISM** ; **vraie construction réussie le 21/12** (après correctif local du contrôle `never_touch`, branche `claude/m5-fix-never-touch-21-12` non poussée) : image finale 5 968 Mio, 7 843 Mio sur le disque en CompactOS, pose sur le SSD (après réduction de `sda2` par GParted Live) et premier démarrage pas encore faits ; jamais démarré sur matériel | EN COURS |
| [[M7 Bibliothèque partagée]] | codé le 14/11, **fusionné dans `main` le 18/12 (PR #9)** : partition NTFS RAGO-LIB montée par Linux avec ntfs3 (jamais ntfs-3g ni `force`), en écriture seulement si Windows s'est arrêté proprement (état dans RAGO-COMM) ET si le volume est propre sur le disque, sinon lecture seule ; hibernation de Linux refusée tant qu'un NTFS est monté ; requêtes install / launch (Steam, Epic, Riot) ; agent Windows (`C:\Rago\agent`) : RAGO-LIB en ligne au démarrage après « running » (réparée si « sale »), hors ligne à l'arrêt avant « off », verrou démarrage / arrêt, clients officiels, finalisation dans la session du joueur ; relecture indépendante (23 signalements, tous traités) ; tests Linux 58 en conteneur, VM qemu 66/66 (noyau Ubuntu 6.8, vrai ntfs3, systemd 255 ; les 58 tests repassés en vrai NTFS), agent 45/45 et charge utile 23/23 en lecture statique ; PR #9 fusionnée le 18/12 ; **jamais exécuté côté Windows ni testé sur matériel** | EN COURS |
| [[M6 Fast OS Switch]] | première version codée le 18/12, **dans `main` depuis le 19/12 (PR #22, qui remplace les PR #13 et #14)** : `rago-switch` côté Linux (BootNext vers le micro-Windows, mode rapide = redémarrage, mode preserve = hibernation qui redémarre, retour automatique) et nouveau shell Windows `windows/rago-shell/` (image de continuité, lancement par l'agent M7, retour à la fermeture du jeu). Tests : sur le Mac 45 + 2 sautés, **sur la Victus 47/47** (18/12 au soir, sans root, dans `/tmp`), shell 19/19 en lecture. Corrigé après les tests sur la Victus : `setup_fast_switch.sh check` sous `--root`, et **choix `auto` du Windows** (il prenait le Windows de Sofiene ; désormais seul un Windows sur le disque de RAGO-COMM compte). `rago-switch check` réel en lecture seule : refus attendus (pas de RAGO-COMM, pas d'hibernation : M3 / M5 pas installés). **Aucune vraie bascule, jamais exécuté côté Windows** | EN COURS |
| M8 à M13 | rien d'écrit ; ordre : M8 → M9 → M10 → M11 → M12 → M13 | CONFIRMÉ |
| Machine de test | VictusHP de Sofiene, Arch sur un SSD externe en USB (détail dans [[Prérequis matériel]]) | CONFIRMÉ |
| Modèle économique | freemium (base gratuite + Rago Pro ~30-40 € une fois), Console premium plus tard | À DÉCIDER ([[Monétisation]]) |

## Machine de test (résumé)
- VictusHP (Victus by HP Laptop 16-e0xxx) : Ryzen 5 5600H, iGPU AMD + **NVIDIA RTX 3060 Mobile**, BIOS AMI F.18 du 25/07/2023 (vérifié par `dmidecode` le 18/12).
- Arch Linux sur le SSD KIOXIA 256 Go branché en USB (`sda`). `sda1` = ESP (UUID `B079-AA8B`, montée sur `/boot`), `sda2` = ext4 (`/`).
- `nvme0n1` = le Windows de Sofiene : **jamais touché**.
- Hôte `RAGO-TEST`, IP 192.168.1.180, utilisateur `rago`, sshd actif. Pilotée en SSH depuis le MacBook.
- Détail dans [[Prérequis matériel]], reconnexion dans [[Reprendre le projet]].

## Test de M0 : où on en est
- **Fait** :
  - build ;
  - paquet `linux-rago 6.18.13_rago-2` ;
  - signature MOK, `install`, `scx-install`, `bootloader` (chaîne shim) ;
  - inscription de la clé MOK ;
  - 4 séries de mesure fiables de 36 min chacune : hwlatdetect, puis 3 × (cyclictest rt + other) sous charge.
- **Résultats** :
  - moyenne 4,2 µs à 100 °C (5,1 µs dans la série à 67 °C) ;
  - p99 de 5 à 8 µs ;
  - p99.9 de 7 à 12 µs ;
  - une seule passe sort du lot (série du 16/12 à 02:21, rt-3) : p99 13 µs, p99.9 22 µs ;
  - max ≈ 3,3 ms (19/12 : venait de l'économie d'énergie du Wi-Fi ; coupée, max 136–366 µs et 0 pic > 1 ms, voir [[Pics de latence Victus]]) ;
  - environ 200 à 240 pics > 1 ms par passe de 5 min ;
  - hwlatdetect : 0 dépassement ;
  - **other = rt sous scx_rago**.
  - Tableaux complets dans [[M0 Noyau scx_rago]].
- **Pas fait** :
  - mesure d'Arch sans scx_rago avec le même protocole et le même état thermique ;
  - test du routage (ce CPU est symétrique : ni X3D ni hybride).
- **Le script `kernel/tests/m0_hardware_test.sh` répond FAIL (4) le 16/12 à 00:00.** Les 4 échecs :
  - Secure Boot inactif ;
  - clé MOK pas encore inscrite à ce moment-là ;
  - cyclictest rt et other « pas meilleurs » que la référence Arch, alors que les écarts sont minimes (max 3107 contre 3111 µs, moyenne entière 4 contre 3). Le critère est trop bruité.

## Problèmes connus (Victus)
- **SSD externe qui décroche ~5 min après le démarrage** (18/12 au soir) : erreurs d'E/S sur `sda`, `sshd-session` / `sudo` / `grep` illisibles, puis plantage de Plasma. Cause : mode UAS du boîtier Ugreen (puce Realtek RTL9210, `0bda:9210`). **Le SSD est sain** (lu en entier sur le Mac, `dd` sans erreur, secteur fautif 115665240 lu en 4 ms). **Contournement** : `usb-storage.quirks=0bda:9210:u` (UAS coupé pour ce boîtier) tapé au menu de systemd-boot (touche `e`, clavier QWERTY) ; tenu plus de 2 h sans erreur. **Rendu permanent le 18/12 à 23:51** (accord de Sofiene) : `RAGO_CMDLINE_EXTRA="usb-storage.quirks=0bda:9210:u"` dans `/etc/rago/kernel.conf` et ajouté à la ligne `options` de `/boot/loader/entries/rago.conf` (copies d'origine : `/root/kernel.conf.avant-correctif-usb`, `/root/rago.conf.avant-correctif-usb`). Chargeur et firmware pas touchés. Pas encore redémarré pour le vérifier. Une clé SSH écrite pendant la panne a été perdue : `~/.ssh/authorized_keys` de `rago` réécrit ensuite (clé du MacBook).
- **Écran gris à la connexion** (démarrage du 16/12, 11:26) : kwin « Modeset failed », amdgpu « Pageflip timed out ». C'est un risque pour [[M2 Couche Proton]] et gamescope. Les journaux de ce démarrage sont perdus (rotation, voir plus bas). **Diagnostic du 19/12 (lecture des journaux seulement, 8 démarrages du 18/12 19:14 au 19/12 01:53, tous sur le noyau Rago 6.18.13)** :
  - **« Modeset failed » se reproduit à chaque démarrage, mais seulement dans le kwin de l'écran de connexion** (`plasma-login-kwin_wayland.service`, utilisateur `plasmalogin`, avec `KWIN_USE_OVERLAYS=0`) : 61 à 92 échecs en 0,6 s, juste après le démarrage de kwin, puis plus rien. Chaque échec va avec une ligne amdgpu « Mode Validation Warning: Unknown Status failed validation » : c'est le calcul de bande passante d'affichage de DCN 2.1 (`dcn20_validate_bandwidth`, puce Renoir/Cezanne) qui refuse une configuration, kwin réessaie (`DrmGpu::doModeset`, kwin 6.8.4) jusqu'à en trouver une qui passe.
  - **La session Plasma de l'utilisateur n'a aucun échec** (4 démarrages avec ouverture de session : 0 « Modeset failed », session tenue 3 h le 18/12). Son kwin part de `~/.config/kwinoutputconfig.json` (eDP-1, 1920x1080 à 144 Hz, sRGB, pas de HDR ni de gamme large). Celui de l'écran de connexion n'a sans doute pas cette config (`/var/lib/plasmalogin/.config/`, illisible sans sudo).
  - **« Pageflip timed out » (le vrai écran figé) n'est revenu sur aucun des 8 démarrages.** Cause encore inconnue.
  - Matériel vu : écran interne `eDP-1` relié à l'iGPU AMD (`card2`, `amdgpu`, `boot_vga=1`) ; la RTX 3060 (`card1`, `nouveau`, en veille) n'a aucun écran branché (kwin la passe en mode « legacy », normal avec nouveau). `vulkan-radeon` et `vulkan-nouveau` installés.
  - **Vérifié avec Rago le 19/12 (02:19 à 02:24)** : l'écran de connexion s'affiche normalement. Lecture sudo : l'écran de connexion a **déjà la même config** que la session (`/var/lib/plasmalogin/.config/kwinoutputconfig.json` : eDP-1, 144 Hz, sRGB), donc l'hypothèse « config manquante » est fausse. État affiché : plan principal en `AR30` (10 bits) avec compression DCC, curseur 256x256, sortie en 8 bits, sRGB. **PSR : l'écran le gère mais le pilote ne l'active pas** (« Driver support: no »), donc le PSR n'explique pas le « Pageflip timed out ».
  - **Test de reproduction** (accord de Rago) : `drm.debug=0x16` pendant 8 s et `systemctl restart plasmalogin`, puis `drm.debug` remis à 0. Résultat : **0 « Modeset failed »**, seulement 2 essais « test » refusés par amdgpu (« DC global validation failure: The operation is not supported. (24) »), ce qui est normal (kwin teste avant d'appliquer). **La salve d'échecs n'arrive donc qu'au premier lancement de kwin après un démarrage**, quand il prend la main sur l'écran du démarrage. La reproduire demande un redémarrage avec `drm.debug=0x16 log_buf_len=16M` ajoutés une fois au menu de systemd-boot. Fichiers sur la Victus : `~/ecran-gris-lecture-20261219-0219.txt`, `~/ecran-gris-repro-20261219-0223.txt`, scripts `~/ecran-gris-*.sh` (lecture et test seulement).
  - **Capture d'un démarrage le 19/12 à 19:43** (accord de Rago ; Victus chez son cousin, `192.168.1.75`, Secure Boot actif) : service temporaire `rago-test-drm-debug.service` qui met `drm.debug=0x16` juste avant l'écran de connexion pendant 60 s, retiré ensuite. Résultat : 55 « Modeset failed » en 1,4 s, puis l'écran de connexion s'affiche. Deux causes, toutes deux des **essais de kwin** au premier affichage (passage de l'image du démarrage à kwin, qui demande une reprogrammation complète de l'écran) :
    - 58 « Failed to create framebuffer » : kwin essaie des formats d'image compressés (modificateurs DCC) que amdgpu refuse à la création (« non-zero modifier for unused plane 1 ») ;
    - 15 refus de la vérification atomique d'amdgpu (« DC global validation failure: The operation is not supported. (24) », sortie en 10 bits), alors que **la même image et le même réglage passent à d'autres essais** : le refus dépend de l'état du moment, pas de la config.
    - kwin finit sur `AR30` + DCC, sortie 8 bits, 144 Hz. Aucun « Pageflip timed out » ni « flip_done timed out ».
  - **Conclusion (19/12)** : les « Modeset failed » sont des essais ratés de kwin 6.8.4 avec amdgpu (DCN 2.1) au premier affichage. Ils sont invisibles (moins de 1,5 s, écran de connexion normal pour Rago) et ne bloquent rien. **Rien à corriger dans Rago OS.** Le seul vrai écran figé reste celui du 16/12 (« Pageflip timed out »), vu une fois, pas revu en 9 démarrages, journaux perdus. On le surveille pendant les tests de [[M2 Couche Proton]].
  - Suite : voir [[Questions ouvertes]].
- **Fermer le capot = arrêt sale.** Le 16/12 à 08:35, « Lid closed » a mis la machine en veille, et elle ne s'est jamais réveillée proprement : le journal s'arrête à « PM: suspend entry ».
  - Contournement pendant les mesures : `sleep`, `suspend`, `hibernate` et `hybrid-sleep.target` masqués, et mesures lancées sous `systemd-inhibit`.
- **Boucle de `systemd-logind`, effet de bord du masquage : arrêtée le 18/12 à 18:04.** Capot fermé et hors verrou de mesure, logind bouclait sur « Suspending… / suspend.target is masked » :
  - environ 1 cœur occupé en continu (39 h de CPU sur 52 h de marche) ; 45 144 lignes de journal par minute le 18/12 à 18:03 ;
  - journal à 4 Go ;
  - début exact inconnu (le journal a tourné). Probablement depuis la fin du verrou de la mesure 3 (16/12, vers 17:26).
  - **Réglage TEMPORAIRE** (décision du chef, 18/12, [[Décisions]]) : fichier `/etc/systemd/logind.conf.d/90-rago-test-capot-ignore.conf` avec `HandleLidSwitch=ignore` et `HandleLidSwitchExternalPower=ignore`, puis `systemctl restart systemd-logind`. Il s'annule au nettoyage final, avec le démasquage de la veille (voir plus bas).
  - **Contrôle** à 18:05 :
    - logind à 0,03 % d'un cœur sur 30 s ;
    - plus aucune ligne de logind dans le journal ;
    - capot toujours fermé.
  - Capot fermé, la machine reste maintenant allumée : il n'y a plus de tentative de veille.
  - Chaque redémarrage de logind a ouvert un nouvel écran de connexion plasmalogin : `c2`, qui a été retiré, puis `c3` sur tty3, à côté de `c1` sur tty1. La session SSH n'a pas été coupée.
  - **Journal réduit** le 18/12 à 18:05 (`journalctl --vacuum-size=200M`) : de 4 Go à 164 Mo.
    - Les journaux système du 16/12, dont ceux de l'écran gris, avaient déjà disparu par rotation : la plus ancienne ligne système restante datait du 18/12 à 14:59.
    - Les 731 lignes plus anciennes qui restaient (journaux utilisateur) sont copiées dans `~/journal-avant-vacuum-20261218/` sur la Victus.
- **hwlatdetect a besoin d'un espace de montage privé** (`unshare -m`, avec tracefs monté sur `/sys/kernel/debug/tracing`). En cause, `CONFIG_TRACEFS_AUTOMOUNT_DEPRECATED` n'est pas activé dans le noyau Rago.

## À corriger
- ~~Fichiers de M0 restés sur la Victus~~ : `kernel/patches/sources.lock` (6.18.13) et `kernel/patches/local/0001-x86-boot-compressed-disable-jump-tables.patch` **dans `main` depuis le 19/12 (PR #23)**.
- **Défauts de `kernel/build_rago_kernel.sh`** :
  - `log()` écrit sur stdout au lieu de `>&2` ;
  - la boucle du manifeste casse sous `set -e` ;
  - la dépendance `rsync` manque (`pacman-pkg` a échoué au build 3) ;
  - l'étape `install` signe déjà (l'étape `sign` est en double) ;
  - `lock` remplace aussi `@PATCHES_REF@` / `@CONFIG_REF@` dans les commentaires de `sources.lock`.
- **`kernel/tests/m0_hardware_test.sh`** : critère cyclictest trop bruité.
- **À ajouter aux dépendances** :
  - `dosfstools` (sans lui, l'ESP n'est jamais contrôlée au démarrage) ;
  - l'option tracefs pour hwlatdetect.
- Tout cela se fera par PR, avec l'accord de Sofiene.

## Nettoyage à faire à la fin des tests
- Démasquer `sleep`, `suspend`, `hibernate` et `hybrid-sleep.target`, **capot ouvert**. **Dans le même temps**, supprimer le réglage temporaire `/etc/systemd/logind.conf.d/90-rago-test-capot-ignore.conf` (18/12), puis `systemctl restart systemd-logind`.
- Supprimer `~/journal-avant-vacuum-20261218/` sur la Victus s'il ne sert plus.
- Supprimer `/tmp/rago-m0` sur le Mac et `~/aur/shim-check` sur la Victus.
- Arrêter `caffeinate` sur le Mac.
- Sofiene coupe sshd et change le mot de passe de `rago`.

## Ce qui attend Sofiene
1. **Secure Boot : validé le 19/12** ([[Sécurité et boot]]) : Secure Boot actif sur la Victus, test de M0 = PASS. Correction de la clé MOK fusionnée (PR #20), latence avec Secure Boot identique (0 pic > 1 ms).
2. Dire si les choix techniques de M7 conviennent ([[Décisions]], « Choix techniques de Claude (M7) ») : la PR #9 est fusionnée depuis le 18/12. [[M6 Fast OS Switch]] : première version codée en local ; accord à donner pour pousser la branche et ouvrir la PR, et choix techniques de M6 à relire ([[Décisions]]).
3. Accord pour la PR des correctifs de scripts (section « À corriger » ; `sources.lock` est dans `main` depuis la PR #23).

## Comment tester les modules suivants sur la Victus
- **Seulement sur le SSD de test**, jamais sur `nvme0n1`.
- M3 et M4 formatent des volumes : les faire seulement si l'on accepte d'effacer l'Arch du SSD de test.
1. **M1** :
   - `sudo host/setup_host_tuning.sh deps`, `install`, puis `kernel/build_rago_kernel.sh bootloader` ;
   - redémarrer, puis `host/setup_host_tuning.sh verify` ;
   - comparer le 1 % low sous MangoHud avec `host/tests/m1_frametime_compare.sh`.
   - Détail : [[M1 Tuning hôte]].
2. **M14** :
   - `daemons/rago-profiled/install.sh build`, puis `sudo … install --user <toi>` ;
   - `sudo daemons/rago-profiled/tests/real_kernel_test.sh --bin /usr/bin/rago-profiled` ;
   - un jeu Steam avec `rago-profiled launch -- %command%`.
   - Détail : [[M14 Profils par jeu]].
3. **M2** :
   - avant : épingler Proton-GE et Heroic (`host/setup_proton_layer.sh lock`) ;
   - `sudo host/setup_proton_layer.sh deps --enable-32bit`, `install`, `verify` ;
   - démarrer Steam une fois puis le fermer, puis `host/setup_proton_layer.sh user` ;
   - session « Rago » ; un jeu Proton (MangoHud, profil M14, gamemode, 1 % low).
   - À surveiller : l'écran gris (kwin / amdgpu) et le GPU NVIDIA (pilote `nouveau` chargé, aucun pilote propriétaire).
   - Détail : [[M2 Couche Proton]].
4. **M3, M4, M5, M7** : voir leurs notes ([[M3 Chiffrement LUKS]], [[M4 Updates A-B]], [[M5 Micro-Windows]], [[M7 Bibliothèque partagée]]). Elles demandent toutes Secure Boot et un vrai TPM (la Victus a un TPM 2.0).
5. **M7** (après M5, seulement sur le SSD de test) :
   - partition NTFS `RAGO-LIB` (GPT « Microsoft basic data », à côté de RAGO-COMM) ;
   - `sudo host/setup_library.sh install`, `sudo rago-library check`, `sudo rago-library mount` une fois puis `umount` ;
   - `sudo rago-library install steam <id>` ; démarrer Windows (la fenêtre de la bibliothèque s'ouvre) ; installer dans `L:\Games\Steam` ; éteindre Windows par le menu ;
   - sous Linux, `sudo rago-library status` (doit dire « off », écriture permise) et `list`.
   - À regarder : RAGO-LIB bien hors ligne au démarrage suivant de Windows (Gestion des disques), journal `C:\ProgramData\Rago\logs\agent.log` (nom du signataire lu pour chaque installateur, « hors ligne » confirmé à l'arrêt), une installation coupée par un redémarrage qui reprend, Epic et Riot, Vanguard.
   - Détail : `windows/rago-agent/README.md` et [[M7 Bibliothèque partagée]].
