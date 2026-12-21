---
type: module
tags: [module, phase-B]
maj: 2026-12-21
statut: EN COURS
---
# M6 Fast OS Switch

> Phase B. Statut : **EN COURS** — première version codée le 18/12, **dans `main` depuis le 19/12** (PR #22). Côté Linux testé sans matériel (faux firmware, faux /proc et /sys) ; côté Windows **jamais exécuté**, validé seulement par lecture ; **jamais testé sur matériel**. Retour à [[Projet]], carte [[Architecture]] et [[Fast OS Switch]].

**Objectif.** La bascule vers le micro-Windows ([[M5 Micro-Windows]]) pour un jeu à anti-triche strict : clic dans Rago, le jeu s'ouvre en plein écran sans bureau ni connexion Windows, et sa fermeture ramène dans Rago. Pas de VM, aucune dissimulation.

## Fichiers de code (dans `kaliso-dev/rago-os-`)
Côté Linux :
- `host/bin/rago-switch-to-windows.sh` — commande `rago-switch` (lien `/usr/bin/rago-switch`), en root ; appelle la logique Python.
- `host/lib/rago_switch.py` — toute la logique : entrée du firmware, mode, étapes, BootNext, retour. Réutilise `host/lib/rago_library.py` de [[M7 Bibliothèque partagée]] (RAGO-COMM, JSON).
- `host/rago-switch.conf` — réglages (`/etc/rago/rago-switch.conf`).
- `host/systemd/rago-switch-return.service` — solde la bascule au retour (démarrage, ou après la reprise).
- `host/systemd/system-sleep/rago-switch` — après une reprise : retire le réglage d'hibernation temporaire et lance le service de retour.
- `host/setup_fast_switch.sh` — `install`, `uninstall`, `check` ; règle aussi `timeout 0` dans `loader.conf` de systemd-boot (copie d'origine gardée).

Côté Windows (copié dans `C:\Rago\shell` par `windows/compile_micro_engine.ps1`, paramètre `-ShellPath`) :
- `windows/rago-shell/rago-shell.ps1` — nouveau shell Winlogon (remplace celui de M5 comme shell par défaut).
- `windows/rago-shell/RagoSwitch.psm1` — fonctions : demande, compte des démarrages, suivi du jeu, résultat, retour.
- `windows/rago-shell/rago-splash.ps1` — image de continuité plein écran.
- `windows/rago-shell/README.md` — déroulé et limites.
- Le shell de M5 (`windows/rago/bin/rago-shell.ps1`) reste : c'est le **shell de maintenance**, ouvert quand il n'y a pas de bascule.

Tests : `host/tests/test_switch.py`, `windows/tests/test_switch_shell.py`, `host/tests/run_m6_tests.sh` ; `windows/tests/test_payload.py` mis à jour (nouveau chemin du shell).

## Ce qu'il fait
**Commande** : `sudo rago-switch go --profile valorant --launcher riot --id valorant [--name NOM] [--exe JEU.exe] [--mode auto|rapide|preserve] [--frame IMAGE.png] [--yes] [--dry-run]`. Aussi `check` (n'écrit rien), `status` (dernières bascules, porte-à-porte), `cancel`. Codes : 0 fait, 1 erreur, 2 entrée refusée, 3 bascule refusée (rien changé).

**Étapes de `go`** (tout ce qui peut échouer passe avant la moindre écriture dans le firmware) :
1. Verrou (`/run/rago/switch.lock`), pas de bascule précédente pas soldée.
2. **Entrée du micro-Windows** lue par `efibootmgr -v` : la seule entrée qui démarre `\EFI\Microsoft\Boot\bootmgfw.efi`, ou celle de `RAGO_SWITCH_WINDOWS_ENTRY` / `RAGO_SWITCH_WINDOWS_ESP_PARTUUID`. En `auto`, **seul compte un Windows dont l'ESP est sur le même disque que RAGO-COMM** (disque trouvé par `/dev/disk/by-partuuid` et `/sys/class/block`) : le Windows de Sofiene (`nvme0n1`) n'est jamais pris, même s'il est le seul de la machine ; RAGO-COMM absente = refus ; plusieurs Windows sur ce disque = refus (correctif du 18/12 au soir, après le `check` sur la Victus). BootNext déjà posé par quelqu'un d'autre = refus.
3. **Mode** :
   - `rapide` si la session est **légère** : seulement des processus de la liste `RAGO_SWITCH_LIGHT_ALLOW` (Steam, gamescope, lanceur Rago, PipeWire, etc.) pour les comptes de joueurs (uid 1000 à 60000). Pas d'hibernation : Linux redémarre, et démarre à froid au retour.
   - `preserve` si la session est **chargée** et que l'hibernation est prête ; sinon refus (forcer : `--mode rapide --yes`, la session est alors perdue).
   - Hibernation prête si : `disk` dans `/sys/power/state`, mode `reboot` dans `/sys/power/disk`, noyau non verrouillé (lockdown), périphérique de reprise (`resume=` de [[M3 Chiffrement LUKS]]), swap disque libre (zram exclu) ≥ mémoire utilisée, et avec le pilote NVIDIA propriétaire : `NVreg_PreserveVideoMemoryAllocations=1` et `nvidia-hibernate.service` (sinon écran noir à la reprise).
4. Profil de sécurité : `rago-profiled prepare-switch --id <profil>` ([[M14 Profils par jeu]] → hook de [[M5 Micro-Windows]]). Démon injoignable = refus.
5. `rago-library umount` ([[M7 Bibliothèque partagée]]) : code 0 obligatoire.
6. `rago-library launch <lanceur> <id>` : requête de lancement M7, prise par l'agent Windows dans la session du joueur, avec le client officiel.
7. Écrit dans RAGO-COMM `switch/request.json` (nonce, mode, jeu avec ses exécutables pris dans `[match] exe` du profil, délais) et `switch/frame.png` (image PNG donnée par le lanceur, 8 Mio au plus), note `/var/lib/rago/switch/pending.json`.
8. **BootNext** = entrée du micro-Windows (`efibootmgr --bootnext`), relu pour vérifier. Mode `preserve` : réglage temporaire `/run/systemd/sleep.conf.d/90-rago-switch.conf` avec `HibernateMode=reboot` (l'image écrite, la machine **redémarre** au lieu de s'éteindre, donc vers Windows).
9. `systemctl reboot` (rapide) ou `systemctl hibernate` (preserve). Si ça échoue : tout est défait (BootNext effacé, demande retirée, réglage retiré, ligne « cancelled » dans l'historique).

**Côté Windows** (`rago-shell.ps1`) : attend l'état de sécurité de ce démarrage (comme le shell de M5 ; si Windows redémarre sur lui-même pour le profil, il attend) ; compte le démarrage pour ce nonce (`C:\ProgramData\Rago\switch-state.json`, au plus `max_windows_boots` = 3, sinon retour à Linux) ; affiche l'image, réduit sa console ; ouvre l'agent M7 (`rago-agent.ps1 -Session`) qui lance le jeu ; attend le jeu (exécutables du profil, sinon `RunningAppID` de Steam, sinon fichiers principaux du produit Riot de `launchers.json`) ; ferme l'image dès que le jeu tourne ou que le client attend le joueur (`waiting_user`), au plus tard 90 s ; à la fermeture du jeu (marge de 20 s pour un jeu qui se relance), écrit `switch/result.json` et fait `shutdown /r` : le firmware a déjà consommé BootNext, il reprend son ordre, donc systemd-boot puis Linux. **Windows n'écrit jamais dans les variables de démarrage** dans ce shell. États du résultat : `started`, `running`, `game_exited`, `no_game` (retour après 30 s, touche M pour rester), `error`, `launched_unwatched` (jeu impossible à suivre, par exemple Epic sans exécutable connu : retour par le menu), `abandoned`.

**Retour sous Linux** : `rago-switch-return.service` (au démarrage pour `rapide` ; lancé par le crochet de veille après la reprise pour `preserve`, puisque RAGO-COMM est en conflit avec `sleep.target`). Il lit le résultat du même nonce, efface BootNext s'il n'a pas servi (« Windows jamais démarré »), retire le réglage d'hibernation, et ajoute une ligne à `/var/lib/rago/switch/history.jsonl` avec les heures (clic, shell, jeu vu, jeu fermé, retour, porte-à-porte) pour [[M8 Optimisation switch]]. Reprise ou démarrage : reconnu par `boot_id` du noyau.

**Avec [[M4 Updates A-B]]** : BootNext ne touche pas à l'entrée à usage unique de systemd-boot. Le crochet d'hibernation de M4 peut donc continuer à faire reprendre Linux sur la même entrée : systemd-boot ne tourne pas pendant le passage par Windows, l'entrée à usage unique reste pour le retour.

## Tests (sans matériel, 18/12, sur le Mac)
- `test_switch.py` : **42 tests, 40 passés, 2 sautés**. Les 2 sautés sont l'installation sous fausse racine (`setup_fast_switch.sh`), qui demande `install` de GNU (absent du Mac) : **pas encore passés**. Couvert : lecture d'efibootmgr 17 et 18, choix de l'entrée et refus si plusieurs Windows, hibernation (7 causes de refus, NVIDIA), mode auto, bascule rapide et preserve (ordre exact des appels, contenu de la demande, image, réglage d'hibernation), annulation sur chaque échec, BootNext pas gardé par le firmware, retour (résultat lu, reprise reconnue, Windows jamais démarré, résultat d'une autre bascule ignoré), `cancel`, `status`, `check`, service, crochet de veille.
- `test_switch_shell.py` : **19/19** en lecture : contrat avec Linux (chemins, champs, expressions), état de sécurité attendu avant la bascule, résultat écrit avant chaque retour, démarrages bornés, aucune écriture dans les variables de démarrage, rien d'interdit, image jamais bloquante, branchement dans `compile_micro_engine.ps1`.
- `test_payload.py`, `test_agent.py` : toujours bons. La syntaxe PowerShell a été lue par tree-sitter (`tree-sitter-language-pack` < 1) : les seules erreurs signalées sont des limites connues de cette grammaire, présentes aussi dans le code de M5 et M7 (liste d'`Export-ModuleMember` sur plusieurs lignes, `$(if …)` de `compile_micro_engine.ps1`). Pas de `pwsh` sur le Mac.

## Tests sur la Victus (18/12 au soir, sans root, sans rien installer)
Copie de la branche dans `/tmp` de la Victus (en mémoire : rien écrit sur le SSD), en `rago`, sans `sudo`.
- `test_switch.py` : **42/42** (les 2 tests d'installation passent enfin). Ils ont trouvé un défaut, corrigé : sous `--root`, `setup_fast_switch.sh check` disait `MANQUE /usr/bin/rago-switch` (lien absolu, suivi hors de la fausse racine).
- `run_m6_tests.sh` : tout est bon ; `run_m7_tests.sh` : tout est bon ; tests de M1 à M5 sans root (`test_host_lib`, `test_uki_lib`, `test_crypt_lib`, `test_proton_lib`, `test_steam_config`, `test_windows_security_hook`) et `windows/tests/*.py` : OK.
- **`rago-switch check` sur le vrai firmware (lecture seule)** : il a pris **`Boot0001` « Windows EFI Boot Manager » = le Windows de Sofiene (`nvme0n1`)** comme micro-Windows, parce que c'est le seul Windows de la machine (le micro-Windows n'est pas installé). **Défaut de sûreté de `RAGO_SWITCH_WINDOWS_ENTRY=auto`, corrigé le soir même** (accord de Sofiene) : règle du même disque que RAGO-COMM. Après correction, sur la Victus : refus « RAGO-COMM introuvable » ; et avec une RAGO-COMM simulée sur le SSD de Rago (`sda2`, lecture seule) : refus « Boot0001 est sur un autre disque, sans doute le Windows du joueur ». `test_switch.py` : **47/47** sur la Victus. Rien n'a été posé dans le firmware.
- Même `check` : RAGO-COMM absente (M5 pas installé), hibernation impossible (pas de `resume=`, pas de swap disque : M3 pas installé), session Plasma comptée « chargée » (kwin, plasmashell, baloo…), donc mode auto refusé. Normal tant que M3 / M5 ne sont pas installés.
- Hors M6 : les tests Rust de [[M14 Profils par jeu]] (`cargo test --workspace`) passent, mais **2 passages sur 4 ont eu un échec différent** (`daemon_killed_mid_game…`, `hook_gets_args_env…`) : tests sensibles au minutage sur le matériel.

## Pas encore fait / limites
- **Assistant de connexion aux clients** (décision de Rago du 21/12, [[M11 Rago UI]]) : la bascule doit aussi servir à la 1re connexion de Steam / Epic / Riot, fenêtre du client au premier plan sur l'image de Rago, jamais d'écran noir ; le shell doit mettre au premier plan un client qui redemande une connexion ou se met à jour.
- **Jamais testé sur matériel**, ni Windows exécuté. Critère de test : clic → jeu plein écran sans écran noir ni connexion → fermeture → session Rago restaurée ; redémarrage inattendu de Windows → Linux.
- **Continuité visuelle partielle** : le POST et le logo du firmware restent visibles entre Linux et le shell (splash UEFI = [[M8 Optimisation switch]]). L'image de Rago est fournie par le lanceur (`--frame`) : [[M11 Rago UI]] devra la capturer.
- **Pré-conditionnement GPU** réduit à des vérifications (pilote NVIDIA prêt pour l'hibernation) ; pas de déchargement du pilote ni de « warm reset » choisi : à décider sur matériel ([[Questions ouvertes]]).
- Hibernation compressée LZ4 / zstd : réglage du noyau, pas touché ici ([[M8 Optimisation switch]]).
- Un client qui redémarre Windows lui-même (installation de Vanguard) revient sur Linux : la bascule est à relancer.

**Dépend de / relié à :** [[Fast OS Switch]], [[M0 Noyau scx_rago]], [[M3 Chiffrement LUKS]], [[M4 Updates A-B]], [[M5 Micro-Windows]], [[M7 Bibliothèque partagée]], [[M14 Profils par jeu]], [[M8 Optimisation switch]], [[M11 Rago UI]], [[Loi physique du POST]]

**Prompt complet** : `docs/plan/Rago_Prompts_Sequence.md` (M6). Détail : bible v7, module M6.
