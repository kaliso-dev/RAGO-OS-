---
type: règle
tags: [décisions]
maj: 2026-12-21
---
# Décisions

Chaque décision de Sofiene, datée. Retour à [[Projet]]. La plus récente prime.

## Architecture
- **12/11 — Deux couches, pas de VM.** La couche VM est abandonnée : les jeux qui tolèrent une VM tournent déjà sur Proton, ceux qui la refusent refusent aussi la VM. Le Fast OS Switch (bare-metal) remplace la VM pour l'anti-triche. Voir [[Fast OS Switch]].
- **12/11 — Aucune dissimulation / aucun masquage d'hyperviseur.** Hors périmètre, non développé. Tout est bare-metal légitime.
- **12/11 — BYOL (Bring Your Own License).** Rago ne distribue pas Windows ; l'utilisateur fournit son ISO + sa licence. Voir [[Micro-Windows]].

## Méthode
- **13/11 — Avancer sans machine de test.** « M0 (noyau + scx_rago) est codé […] mais JAMAIS testé sur vrai matériel (pas de machine de test pour l'instant). On avance donc sur les modules qui se testent sans matériel dédié, en commençant par M1. M0 reste « jamais testé sur matériel » dans le vault. » Puis M1, « et lui seul (M2 attend mon feu vert) ». Remplace, en attendant la machine, la règle « testé sur vrai matériel avant le suivant » ([[Règles de travail]]).

- **13/11 — M14 ensuite, et lui seul.** « Prochain module : M14. […] développe le Module M14, et lui seul » ; « les horloges GPU (M9) et le profil de sécurité Windows (M5) ne sont pas encore codés → câble-les comme des hooks/stubs clairs, à activer quand M9/M5 existeront » ; « Cohérent avec M1 (M1 = réglage de base, M14 = surcharge par jeu) ». Voir [[M14 Profils par jeu]].

- **13/11 — M2 ensuite, et lui seul.** « Prochain module : M2 » ; « développe le Module M2, et lui seul » ; « Hook de lancement : au démarrage d'un jeu, applique son profil via rago-profiled (M14) et appelle le hint scheduler via rago-sched-hint (M0). Cohérent avec M1 (base) et M14 (surcharge par jeu) » ; « Teste ce qui est testable sans matériel […] ; marque clairement les parties affichage/VRR/HDR/FPS comme « en attente de matériel » ». Voir [[M2 Couche Proton]].

- **13/11 — M3 ensuite, et lui seul.** « Développe le Module M3, et lui seul » ; « Détecte AES-NI/AVX2 (avertit sinon) ; luksFormat luks2 aes-xts-plain64 key-size 512 sha512 argon2id ; enrôle le TPM via systemd-cryptenroll --tpm2-pcrs=0+7 ET une passphrase de secours obligatoire ; met à jour /etc/crypttab (tpm2-device=auto) et l'initramfs (détecte dracut/mkinitcpio) » ; « Compatible avec le swap d'hibernation chiffré du switch (M6, déverrouillé avant resume) et les deux slots A/B (M4) » ; « Avertit du risque PCR7 après update firmware (d'où la passphrase de secours) ». Sécurité : « Teste UNIQUEMENT sur des disques virtuels (loop devices / VM avec swtpm pour émuler le TPM). JAMAIS sur un vrai disque. La passphrase de secours est OBLIGATOIRE (ne jamais laisser le TPM comme seul moyen de déverrouillage). » ; « Marque le vrai auto-unlock TPM matériel comme « en attente de matériel » ». Voir [[M3 Chiffrement LUKS]].

- **13/11 — M4 ensuite, et lui seul ; la protection « devant la machine » passe par une UKI signée.** Dans le fil de M3 : « oui, il faut une image UKI signée » (réponse à la question « UKI signée ou PCR 9 / 12 »). Puis : « Tu peux lancer M4 » ; « Racine immuable en A/B : deux sous-volumes/partitions root, mise à jour atomique (on écrit le slot inactif, on bascule au reboot, rollback si échec). Default = le dernier slot bon connu » ; « UKI signée par slot (RÉSOUT la question ouverte du vault) : chaque slot A/B embarque une Unified Kernel Image (noyau M0 + initramfs + cmdline) signée avec la clé MOK de M0. Secure Boot doit refuser une UKI trafiquée. But : fermer le trou evil-maid » ; « TPM re-scellé à la mesure de l'UKI : étends l'enrôlement M3 pour lier aussi PCR 11 (mesure UKI via systemd-stub), SANS jamais retirer la passphrase de secours. Un changement de slot (donc d'UKI) doit lancer `reseal` […] Si le re-scellement échoue : on retombe proprement sur la passphrase, jamais de machine verrouillée » ; « Dégradation gracieuse partout : si l'UKI/PCR 11 ne peut pas être produit sur une plateforme, le système démarre quand même avec la base M3 (PCR 0+7 + passphrase) et la limite est journalisée. Jamais de brique. » Contraintes : « BYOL inchangé. Ne touche jamais aux clés de signature au-delà de l'usage MOK défini en M0. Tests sur disques virtuels / VM UEFI avec TPM émulé UNIQUEMENT — aucun test sur vrai matériel » ; « Une seule PR vers main pour tout M4 » ; « je relis la PR avant M5 ». Voir [[M4 Updates A-B]].

- **14/11 — M5 ensuite ; ordre M5 → M7 → M6 → M8 → M9 → M10 → M11 → M12 → M13.** « M4 est fusionné dans main (PR #7). main = M0+M1+M2+M3+M4+M14. Tu peux lancer M5. » ; « l'ordre retenu est M5 → M7 → M6 → M8 → M9 → M10 → M11 → M12 → M13 (M7 passe AVANT M6 : le switch doit être bâti contre une bibliothèque partagée déjà figée) ». Pour M5 : « Rago ne distribue JAMAIS Windows » ; « GARDER impérativement actifs Secure Boot, TPM, VBS, HVCI, IOMMU (exigence Vanguard On-Demand 2026) + noyau NT, DirectX, .NET, VC++, réseau. C'est l'inverse d'un masquage : on respecte l'anti-triche, on ne le contourne pas » ; « NE TOUCHE PAS à la pile de sécurité (Defender/VBS/HVCI/TPM restent) — coupe seulement le bruit/UI, jamais la sécurité exigée par l'anti-triche » ; services : « couper le bruit/UI (Windows Update UI, indexeur de recherche, télémétrie, spouleur d'impression, fax) » ; « Hibernation conservée (le switch M6 s'en sert) ; pagefile minimal » (hibernation : remplacé le même jour, voir plus bas) ; « Ne promets aucune taille non mesurée » ; « Une seule PR vers main pour tout M5 » ; « je relis la PR avant M7 ». Conséquence : **Defender reste dans le micro-Windows** (question fermée). Voir [[M5 Micro-Windows]].

- **14/11 — Base du micro-Windows : Windows 11 Pro 25H2 ou plus.** Choix sur la carte de décision (« Windows 11 Pro 25H2 ou plus »), après le constat que « Windows 11 IoT Enterprise LTSC 25H2 » n'existe pas (dernière LTSC : 2024 = 24H2, sans Vanguard On-Demand). Remplace la base « IoT Enterprise LTSC 25H2 » de la bible et de l'étude. Voir [[Micro-Windows]], [[Vanguard On-Demand]].

- **14/11 — Windows Update du micro-Windows : pas de mise à jour en ligne, correctifs à la construction.** Avant la fusion de M5 : « Windows Update : DÉCIDÉ. Pas de mise à jour en ligne au runtime (wuauserv + NoAutoUpdate), on GARDE UsoSvc + le réparateur WU (guide IoT Microsoft), et on patche au build via -UpdatePath. EXIGENCE ajoutée sur M13 et M4 : passer les cumulatifs courants via -UpdatePath à chaque reconstruction de l'image. » Remplace la coupure de `UsoSvc` et `WaaSMedicSvc` faite d'abord par M5. Voir [[M5 Micro-Windows]], [[M13 Build ISO]], [[M4 Updates A-B]].

- **14/11 — Hibernation du micro-Windows : coupée par défaut.** « Hibernation micro-Windows : DÉCIDÉ off par défaut » ; « Le micro-Windows est sans état (cold boot + shutdown /r pour revenir), il n'hiberne jamais lui-même ; l'hibernation du switch est celle de Linux (M6). hiberfil.sys = ~40 % de la RAM sur le disque, gaspillés pour rien » ; « Le « resume-from-hibernate Windows » devient un arbitrage disque/vitesse à étudier en M8, pas le défaut. » Remplace « Hibernation conservée (le switch M6 s'en sert) » de la demande de M5. Voir [[M5 Micro-Windows]], [[M6 Fast OS Switch]], [[M8 Optimisation switch]].

- **Décembre (avant le 12/12 ; date exacte à confirmer) — Machine de test : la VictusHP de Sofiene, avec Arch sur un SSD externe.** Consignes de Sofiene pour le test, transmises par le chef :
  - « nvme0n1 476.9G = le WINDOWS de Sofiene. NE JAMAIS Y TOUCHER : ni écriture, ni montage, ni formatage, ni bootloader » ;
  - « Pour installer un paquet : uniquement pacman -S --needed, jamais -Sy seul ni -Syu » ;
  - ne rien modifier ni pousser sans sa demande explicite ;
  - pas de redémarrage, et aucune modification EFI / BIOS / MOK sans sa demande.
  - Voir [[Prérequis matériel]] et [[Reprendre le projet]].

- **12/12 — Secure Boot : option A.** Option A retenue : shim-signed-bin (shim signé Microsoft) + MOK, Rago OS par défaut.
  - Mots transmis par Sofiene le 12/12/2026 à 20:39 : « Décision du chef : option A, et Rago OS par défaut. » La date vient de l'historique du fil de Claude, comme le chef l'a demandé le 18/12.
  - Appliquée le soir même :
    - `shim-signed-bin` d'AUR installé à 20:41 ;
    - `bootloader` et l'entrée Boot0005 « Rago OS » à 20:42.
  - `shimx64.efi` (Fedora 16.1-7) porte deux signatures, Microsoft Corporation UEFI CA 2011 et Microsoft UEFI CA 2023. Les deux autorités sont dans la db du firmware (`mokutil --db`, 12/12).
  - « Rago OS par défaut » est vérifié le 18/12 : Boot0005 est en tête de l'ordre et `BootCurrent` vaut 0005.
  - Le 16/12, avec Secure Boot actif, le firmware HP refuse pourtant ce shim (« authentication failed »). Cause trouvée le 19/12 : ce n'était pas le firmware, mais shim qui refusait systemd-boot (clé MOK « modules seulement », voir le 19/12 plus bas). La suite reste dans l'option A, d'après le résumé du chef du 18/12 :
    - l'étape B, un diagnostic sans rien installer (`makepkg`, quelle autorité Microsoft, comparaison avec la db HP) ;
    - puis un shim plus récent du même paquet.
  - Voir [[Sécurité et boot]].

- **16/12 — Veille masquée pendant les tests.** Demande transmise par le chef : `systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target` « pendant toute la durée du test », à défaire au nettoyage final (`unmask`). Raison : capot fermé = veille = arrêt sale du SSD externe. Effet de bord constaté le 18/12 : la boucle de logind, réglée le même jour (voir plus bas).

- **18/12 — Remettre le vault à jour pour reprendre le projet sur Claude Desktop.** Mots de Sofiene : « analyse exactement ce qui est fait ou pas mets à jours le vault correctement donc tout se qu'on a fait et ou on en est pour que je puisse reprendre le projet sur claude desktop ».
  - Interdits pour cette tâche : l'EFI / l'ESP, la MOK, le BIOS, `nvme0n1`, toute installation, tout fichier hors de `docs/vault/` ; ne pas fusionner la PR.
  - Voir [[Reprendre le projet]].

- **19/12 — Secure Boot : la clé MOK est remplacée, sans changer de shim.** Rago, après le diagnostic : « non tu peux tout faire direct si tu est sur de toi ». Appliqué : EKU `codeSigning` seul pour toute clé MOK (`mok-gen`), nouvelle clé sur la Victus (`mok-rotate`), ancienne retirée (`mok-delete-old`). Le shim Fedora 16.1-7 de l'option A reste. Pas de push sans sa demande. Voir [[Sécurité et boot]].

- **18/12 — Le chef tranche les questions techniques.** Message du chef pour Sofiene : « Sofiene ne peut pas répondre aux questions techniques, je tranche. »

- **18/12 — Boucle de logind : le capot est ignoré pendant les tests (option b).** Mots du chef : « applique l'option b. Mets HandleLidSwitch=ignore (et HandleLidSwitchExternalPower=ignore) dans un drop-in /etc/systemd/logind.conf.d/, redémarre systemd-logind, vérifie que la boucle s'arrête (CPU de logind ≈ 0) et réduis le journal (journalctl --vacuum-size=200M). Note-le comme réglage temporaire, à annuler au nettoyage final avec le démasquage de la veille. »
  - Fait le 18/12 vers 18:05. Détail et contrôles dans [[État actuel]].
- **18/12 — Fusion des PR #12 et #9, puis M6.** Mots du chef : « Fusionne d'abord #12, puis remets #9 à jour sur main et fusionne-la. Ensuite, attaque M6 (Fast OS Switch). » Règles rappelées : « Ne modifie et ne pousse rien sans ma demande. » et « Mets le vault à jour à chaque tâche terminée. » Fait le 18/12 : commits de fusion `0c4506e` (#12) et `1420497` (#9). Voir [[Journal]].

- **20/12 — Micro-Windows ([[M5 Micro-Windows]]) construit dans une VM sur la Victus, `sda2` réduit, image posée à la main.** Mots de Rago : « pour le point trois tu peux réduire sda2 et poser l'image à la main comme tu dis », puis « oui ça me vas pour la vm vu que y a pas d'autre solution ce ssd est entièrement dédié à rago os ». Construction dans une VM qemu sur l'Arch de la Victus (le Mac est en arm64) ; `sda2` (ext4, racine, 237,5 Go dont 104 utilisés le 20/12) réduit hors ligne depuis une clé GParted Live, la place libérée reçoit le micro-Windows et RAGO-COMM ; pose manuelle de l'image (Windows Setup refuse les disques USB). Taille gardée pour `sda2` : 150 Go proposés par Claude, pas encore confirmés par Rago dans ce fil.

## Choix techniques de Claude (M0, 12/11) — à valider par Sofiene
Ce ne sont pas des décisions de Sofiene : choix d'implémentation faits pendant M0, modifiables.
- **Noyau 6.18 LTS** comme base (≥ 6.12 demandé ; LTS = correctifs longtemps). Version exacte épinglée dans `kernel/patches/sources.lock`.
- **Canal launcher → ordonnanceur = socket Unix** servi par scx_rago (root:rago, 0660), pas un binaire `setcap` : un binaire à capacités casserait `LD_PRELOAD` (MangoHud, Steam Runtime) dans le jeu.
- **X3D : affinité dure + routage BPF** (le jeu reste sur le CCD à cache même si scx_rago tombe). **Hybride : préférence douce** (le jeu peut déborder sur les E-cores si les P-cores sont pleins), rendu toujours sur P-cores.
- **Lockdown non imposé** : le mode integrity interdit l'hibernation du [[Fast OS Switch]].
- **Clang ≥ 20 pour le BPF** de scx_rago (Clang 18 produit un code refusé par le vérifieur).
- **Modules du noyau signés par une clé de build** (hors dépôt) intégrée au noyau ; la **clé MOK** signe noyau, systemd-boot et modules DKMS. Le build reste non privilégié.
- **Groupe `rago`** : seul un membre peut taguer ses jeux (le joueur y est ajouté par `scx-install --user`).

## Choix techniques de Claude (M1, 13/11) — à valider par Sofiene
- **C-states : `deep` par défaut** (aucune limite) ; `shallow` (= latency-performance, C1 max) et `poll` en option (`--cstates`). Raison : sur portable et sur X3D, bloquer les C-states profonds chauffe et peut baisser le boost des cœurs actifs. À trancher par la mesure 1 % low ([[M1 Tuning hôte]]).
  - **Tranché le 19/12 par Claude**, à la demande de Sofiene (« faut la meilleur config la plus optimiser pas seulement pour moi mais les autres machines ») : **`deep` reste le défaut pour toutes les machines**. Mesuré sur la Victus le 19/12 : latence identique en `deep` et en `shallow` (pics de 3,3 ms inchangés). `shallow` ne sert que par jeu, via un profil [[M14 Profils par jeu]], si le 1 % low (avec [[M2 Couche Proton]]) le justifie. Victus remise en `deep` le 19/12 à 01:33.
- **19/12/2026 — Économie d'énergie du Wi-Fi coupée par défaut dans [[M1 Tuning hôte]].** Décision de Rago (« let's go oui on le fait », 19/12 à 10:25), sur la proposition de Claude. Raison : sur la Victus, elle causait tous les pics de ≈ 3,3 ms (≈ 220 par passe) ; coupée, 0 pic > 1 ms au protocole M0 ([[Pics de latence Victus]]). Pour toutes les cartes, pas seulement rtw89. Coût accepté : un peu de batterie au repos. `--wifi-powersave keep` pour ne pas y toucher. Code : branche `claude/m1-wifi-economie-energie` (commit `1a7f900`), poussée le 19/12 avec l'accord de Rago, PR #18 fusionnée le 19/12 (« fusionne » de Rago, `078e83b`) ; installé sur la Victus le 19/12 à 10:33 (`verify` 37 OK).
- **swappiness = 10 gardé** (demandé) malgré zram : zram reste un dernier recours.
- **zram = moitié de la RAM, 8 Gio max, zstd, priorité 100** ; **zswap coupé** quand zram est actif (pas de double compression).
- **HDD → bfq**, SSD SATA / eMMC → mq-deadline, NVMe → none (`--nvme-scheduler mq-deadline` possible).
- **threadirqs passe par `RAGO_CMDLINE_EXTRA` de `/etc/rago/kernel.conf`** (mécanisme de M0, code de M0 inchangé) plutôt que par le plugin bootloader de tuned (pensé pour GRUB, pas systemd-boot).
- **IRQ : irqbalance réparti sur tous les CPU par défaut** ; `--irq-ban` optionnel. Pas d'isolation.
- **power-profiles-daemon arrêté** à l'installation (il change le gouverneur derrière tuned), remis à la désinstallation ; `--keep-ppd` pour le garder.
- **`vm.max_map_count = 2147483642`** (valeur SteamOS).

## Choix techniques de Claude (M14, 13/11) — à valider par Sofiene
- **Démon root + socket** `/run/rago-profiled/profiled.sock` (root:rago 0660, même groupe que M0) plutôt qu'un outil à droits : le launcher (joueur) ne fait que **nommer** le jeu, les profils viennent de dossiers root.
- **Session = connexion** : le profil tient tant que le launcher est vivant ; s'il meurt, la base revient. Plusieurs jeux : le dernier lancé gagne.
- **Champ absent = base M1** ; seul ce que M14 a changé est remis à la fin ; photo de la base dans `/run` (reprise après arrêt brutal, vidée au reboot).
- **C-states par PM QoS** (`/dev/cpu_dma_latency`, comme tuned) : un profil ne peut qu'**ajouter** une limite à M1, jamais la relâcher. Champ `cstates` ajouté au profil, même vocabulaire que M1.
- **Mitigations jamais changées par M14** : réglage global du noyau et choix de sécurité du joueur ; le démon compare et signale.
- **Profil sûr par défaut intégré au code** (pas un fichier) : rien ne change côté Linux, hint M0 normal, `compat_max` côté switch.
- **Hooks** `/usr/lib/rago/hooks/gpu-clocks` (M9) et `windows-security` (M5/M6) : exécutables root, environnement vidé, 15 s max ; absent = « en attente ».
- **Base communautaire = fichiers du dépôt** (`profiles/community/`, installés dans `/usr/share/rago/profiles/`), surchargés par `/etc/rago/profiles/`. Pas de synchronisation en ligne pour l'instant. Formats TOML **et** JSON acceptés.
- **Jeu de couche switch lancé par `launch`** : avertissement, aucun réglage Linux, le jeu est lancé quand même.

## Choix techniques de Claude (M2, 13/11) — à valider par Sofiene
- **Hook = `rago-launch %command%`** (et non `rago-profiled launch` directement) : il ajoute caches de shaders, gamemode, MangoHud et runtimes EAC/BattlEye hors Steam, puis passe par `rago-profiled launch` (M14) qui passe par `rago-sched-hint run` (M0). Chaque maillon absent est sauté, le jeu se lance toujours.
- **Steam n'a pas d'option de lancement globale** : `rago-steam-config` écrit le hook dans chaque jeu installé, **seulement Steam fermé** (il réécrit sa config en quittant), en gardant l'option du joueur ; un jeu dont le joueur retire le hook n'est plus touché. La session Rago le refait avant chaque démarrage de Steam.
- **gamemode réduit** : pas de gouverneur (M14/M1), pas d'épinglage / parking des cœurs (M0), pas de renice ni temps réel (M0), pas de split lock (M1), pas de GPU (M9). Règle polkit `40-rago-gamemode.rules` qui refuse ses 4 assistants (passe avant `gamemode.rules` du paquet ; prouvé avec un vrai polkitd). Réponse de Claude à la question « gamemode change aussi le gouverneur ».
- **Proton-GE installé pour tout le système** (`/usr/share/steam/compatibilitytools.d/`), épinglé par empreinte, mis par défaut **seulement si le joueur n'a rien choisi** ; `--default-proton keep` pour ne rien toucher.
- **Cache de shaders par GPU** (`<pilote>-<vendor>-<device>`) **et par jeu**, sous `~/.local/share/rago/shader-cache` ; seules les variables que Steam / Proton n'ont pas posées sont ajoutées (le cache de Steam reste maître pour ses jeux).
- **Pré-chauffage** : `fossilize-replay` en priorité basse, en fond (`background`, défaut), pause pendant les jeux, tampon par base, tout refait si le pilote Vulkan change ; `before` (avant le jeu) et `off` en option.
- **HUD** : dans la session gamescope, mangoapp (réglable depuis Steam) ; hors session, MangoHud par jeu ; jamais les deux. `/etc/MangoHud.conf` compact (FPS, 1 % low, temps d'image), Shift droit + F12 pour cacher.
- **Session** : VRR, HDR, tearing en jeu, `--rt` activés par défaut (gamescope reçoit `cap_sys_nice`), mode natif de l'écran ; tout se coupe dans `/etc/rago/proton-layer.conf`.

## Choix techniques de Claude (M3, 13/11) — à valider par Sofiene
- **Trois volumes LUKS2** : `rago-a` et `rago-b` (racine de chaque slot de [[M4 Updates A-B]]) et `rago-swap` (swap d'hibernation). La racine s'ouvre **toujours sous le nom `rago-root`** : chaque slot a sa crypttab (et donc son initramfs) qui nomme son propre volume, et la ligne de commande du noyau est la même pour les deux slots (`root=/dev/mapper/rago-root resume=/dev/mapper/rago-swap`). Conséquence pour M4 : une initramfs par slot.
- **Dans l'initramfs, seulement les volumes du démarrage** (racine + swap) : `/etc/crypttab.initramfs`, lue telle quelle par le hook sd-encrypt de mkinitcpio, mise dans l'image dracut par le module `91rago-crypttab`. Les autres volumes du joueur s'ouvrent après, depuis `/etc/crypttab`.
- **dracut ou mkinitcpio seulement** : initramfs-tools (Debian / Ubuntu par défaut) est refusé, il ne sait pas déverrouiller par TPM2 ; `deps` installe dracut.
- **PCR jamais mesurés refusés** (tout à zéro : le TPM ne protégerait rien) ; `--allow-zero-pcrs` pour forcer. PCR enregistrés à l'enrôlement pour dire ensuite lequel a changé.
- **Passphrase de secours : 12 caractères au moins**, jamais dans les arguments (fichier en mode 600 ou saisie au terminal), vérifiée avant et après chaque enrôlement ; un volume sans passphrase est refusé, et `verify` affiche « DANGER » si elle a disparu. Pas de PIN TPM : la machine intègre démarre sans rien taper.
- **Un seul enrôlement TPM par volume** sans M4 : chaque `enroll-tpm` / `reseal` remplace l'ancien (`--wipe-slot=tpm2`). Avec [[M4 Updates A-B]] : un jeton par entrée de démarrage (voir plus bas).
- **Options des volumes** : `discard` (TRIM du SSD ; révèle seulement quels blocs sont libres), `no-read-workqueue,no-write-workqueue` (latence plus basse sur NVMe), aussi gardées dans l'en-tête LUKS.
- **Ligne de commande par `/etc/rago/kernel.conf` de M0** : `root=` dans `RAGO_CMDLINE`, `resume=` dans `RAGO_CMDLINE_EXTRA` (code de M0 inchangé).
- **Swap chiffré en priorité 10**, sous le zram de [[M1 Tuning hôte]] (priorité 100) : zram d'abord, le disque sert à l'hibernation.
- **Contrôle `rago-tpm-check` une minute après le démarrage** (minuterie, ne retarde pas le démarrage) : écrit `/run/rago/encryption-status` pour [[M11 Rago UI]] et le journal ; ne change rien tout seul (le `reseal` reste une commande du joueur).

## Choix techniques de Claude (M4, 13/11) — à valider par Sofiene
- **Slots = les deux volumes LUKS de M3** (partitions `rago-a` / `rago-b`), pas des sous-volumes btrfs : chaque slot garde son chiffrement et sa crypttab. Nouveau système de fichiers du même type que la racine en marche (ext4, btrfs ou xfs).
- **« Immuable » = jamais modifié par une mise à jour** : `rago-update` n'écrit jamais le slot en marche (ni le dernier bon connu tant que le démarrage n'est pas confirmé). Le slot en marche reste en lecture-écriture pour l'instant (racine en lecture seule : [[Questions ouvertes]]).
- **UKI construite sur la machine** par `ukify` (initramfs fraîche du slot, ligne de commande de `kernel.conf`, systemd-stub du slot), **signée par la clé MOK de M0** : aucune nouvelle clé. Le noyau embarqué n'est pas signé à part (signature MOK retirée s'il en a une) ; en mode A/B, M0 ne signe plus de noyau nu, et celui de M0 est retiré de l'ESP à la confirmation.
- **PCR 11 prédit puis enrôlé** (`--tpm2-pcrs=0+7+11:sha256=…`), pas de politique signée : pas de clé de plus sur la machine, mais la passphrase de secours à chaque nouvelle UKI (sinon demandée au démarrage suivant, puis `reseal`). Barrière `enter-initrd` de systemd-pcrphase : le système démarré ne peut plus redemander la clé.
- **Un jeton TPM par entrée de démarrage** (racine A ← entrées du slot A, racine B ← du slot B, swap ← toutes), ajoutés avec la passphrase, retirés sans elle seulement quand chaque entrée a déjà le sien. Seules les UKI signées par la clé MOK comptent.
- **Essai = entrée à usage unique de systemd-boot** (`bootctl set-oneshot`) + chien de garde systemd armé par un générateur seulement pendant l'essai (`multi-user.target` en 900 s, `JobTimeoutAction=reboot-force` ; mode de secours = redémarrage). Pas le compteur d'essais de systemd-boot (`+3-0`, `systemd-bless-boot`) : le défaut ne bouge qu'à la confirmation. **Confirmé = `multi-user.target` atteint** (pas une session graphique ni un jeu).
- **Défaut écrit deux fois** : variable EFI (`bootctl set-default`) et `loader.conf` (si la NVRAM est effacée). `editor no` dans `loader.conf`.
- **Ligne de commande des UKI + `rd.shell=0 rd.emergency=reboot`** (`RAGO_AB_CMDLINE_EXTRA`) : pas de shell dans l'initramfs après un déverrouillage par le TPM ; une initramfs en panne redémarre (sur un slot confirmé qui ne démarre plus, choisir l'autre slot au menu de systemd-boot).
- **Pendant la mise en place**, l'entrée de M0 (`rago.conf`) reste le repli jusqu'à la confirmation de la première UKI.
- **`apply --clone`** pour les mises à jour faites sur la machine (paquets, noyau M0 via `--run`) ; **`apply --image`** pour [[M13 Build ISO]] : archive tar + signature (`openssl dgst -sha256`) vérifiée avec les clés publiques de `/etc/rago/update-keys/` ; aucune clé livrée, donc refusé pour l'instant ; fichiers propres à la machine gardés (`RAGO_AB_KEEP`) ; refusé si `/home` est dans la racine.
- **Pas de `panic=`** ajouté (question ouverte) ; **hibernation hors de l'entrée par défaut** : le crochet de systemd-sleep arme la même entrée pour la reprise, sans toucher un choix déjà fait par un autre (M6).

- **14/11 — M5 fusionné par Claude, puis M7 en solo ; M6 avec Sofiene.** « Vérifie que la PR #8 ne contient que M5 + vault (pas de M7 dedans) et qu'elle est "mergeable". Fusionne toi-même la PR #8 dans main en squash » ; « Crée une branche NEUVE à partir de main pour M7 (ne réutilise JAMAIS la branche de M5). M7 = une PR séparée vers main. » Pour M7 : « Partition NTFS « RAGO-LIB » partagée : Linux écrit via le pilote noyau ntfs3 (jamais ntfs-3g FUSE), Windows lit/écrit en natif » ; « INVARIANT DE SÛRETÉ : jamais d'accès simultané des deux OS à RAGO-LIB […]. Côté Linux, ne monte RAGO-LIB en écriture que si Windows est éteint ; au doute, lecture seule » ; « L'install réelle d'un jeu Windows se fait TOUJOURS côté Windows ; Linux ne fait que gérer/lister/déclencher » ; « Pas de Microsoft Store / Game Pass (Store retiré par M5). Contraintes fermes : pas de VM, aucun masquage (les launchers sont les clients officiels). BYOL inchangé. Ne touche pas aux clés de signature » ; tests : côté Linux en conteneur, côté Windows « validation statique seulement — marque « jamais exécuté (Windows, conteneur Linux) » » ; « Puis ARRÊTE-TOI : ne commence pas M6 (module dur, à faire avec Sofiene). Laisse la PR de M7 ouverte pour relecture. » Voir [[M7 Bibliothèque partagée]].

## Choix techniques de Claude (M5, 14/11) — à valider par Sofiene
- **Construction sur un PC Windows** (Windows PowerShell 5.1 + DISM, aucun outil à installer) ; le dépôt ne contient ni Windows ni clé ; le script refuse sans l'ISO du joueur.
- **Ordre de l'ablation** différent de la liste demandée : nettoyage du magasin de composants (`ResetBase`) après les retraits et avant .NET 3.5 (sinon 0x800F0806, doc Microsoft) ; hibernation et pagefile au premier démarrage (ils ne se règlent pas dans l'image).
- **Pas de purge totale de WinSxS** (contrairement à la bible et à l'étude : « purge agressive », « non-serviçabilité assumée ») : elle casse comctl32 v6, VC++ 2005/2008 et .NET. Gain plus petit, système qui marche.
- **FOD préinstallées gardées** (IE, OpenSSH client, WordPad, PowerShell ISE…) : la doc Microsoft dit de ne pas les retirer ; **Lecteur Windows Media hérité gardé** (vidéos de jeux anciens) ; **polices toujours gardées** ; pilotes Ethernet / Wi-Fi gardés (matériel inconnu à la construction).
- **Appx** : tout retiré sauf Sécurité Windows, extensions vidéo et connexion Xbox (`XboxIdentityProvider`, `Xbox.TCUI`) ; Store retiré → jeux Store / Game Pass non pris en charge.
- **Windows Update, mise en œuvre de la décision du 14/11** : `wuauserv` et `DoSvc` (optimisation de distribution) coupés, stratégie `NoAutoUpdate=1` ; `UsoSvc` et `WaaSMedicSvc` dans `never_touch`. **Garde au démarrage** (ajout, pas demandé) : si le réparateur a rallumé `wuauserv` ou si `NoAutoUpdate` a disparu, `rago-boot.ps1` les remet (`wuauserv` par le gestionnaire de services, effet immédiat ; arrêt borné à 30 s) et l'écrit (`windows-update-guard.json`, champ `windows_update` du rapport) ; il ne touche ni `UsoSvc` ni le réparateur. La construction **avertit** quand `-UpdatePath` manque, passe à DISM le fichier de la cumulative de Windows la plus récente (DISM prend les « checkpoint » dans le même dossier) et applique celle de .NET (« ndp ») **après** .NET 3.5 (ordre de Microsoft). Définitions de Defender par `MpCmdRun -SignatureUpdate -MMPC` à chaque démarrage.
- **Services des anti-triche laissés à leur installateur** (pas « forcés en automatique » comme le disait la bible) : ils n'existent pas dans l'image, et Vanguard On-Demand ne doit justement pas démarrer au boot.
- **Profil `perf` = hyperviseur coupé** (`hypervisorlaunchtype Off`), la configuration VBS / HVCI du registre restant celle de `compat_max`, **sans verrou UEFI** (sinon le profil `perf` serait impossible). Changement de profil = un redémarrage de Windows de plus, par BootNext (à usage unique) ; garde-fou contre les boucles.
- **Profil sans demande lisible = `compat_max`** (comme le profil sûr de M14).
- **Compte local `RagoPlayer`, administrateur avec UAC, mot de passe vide**, ouverture de session automatique permanente : aucun écran de connexion ; administrateur pour installer jeux et anti-triche. Pas de compte Microsoft.
- **Setup demande le disque** (aucun partitionnement dans autounattend.xml : rien n'est effacé sans le joueur) ; option `-InstallToDisk/-InstallToPartition` pour une partition existante.
- **Fin d'installation par trois chemins** (specialize, SetupComplete.cmd, tâche de démarrage) : SetupComplete.cmd ne tourne pas avec une clé OEM hors Enterprise (doc Microsoft).
- **`C:\Rago` et `C:\ProgramData\Rago` verrouillés** (SYSTEM et Administrateurs seuls en écriture) : les scripts tournent en SYSTEM.
- **RAGO-COMM** : FAT32 de type « Microsoft basic data », montée par Linux à la demande par une unité systemd (`run-rago-comm.mount`), jamais au démarrage ni pendant une veille ; JSON en ASCII, écrit par fichier temporaire. Le hook passe par systemd : pas de `ReadWritePaths=` dans le service de M14.
- **Mesure plutôt qu'estimation** : la taille est lue après application réelle de l'image (VHDX) et sur la machine (`rago-report.ps1`) ; aucune taille n'est écrite tant qu'elle n'est pas mesurée.
- **Horloge en UTC** côté Windows (`RealTimeIsUniversal`), comme Linux ; **WinRE retiré**, pas de réparation automatique, redémarrage sur écran bleu (retour à Linux).
- **Shell provisoire** en PowerShell (menu de maintenance) en attendant le lanceur de M6.

## Choix techniques de Claude (M7, 14/11) — à valider par Sofiene
- **Écriture Linux à deux conditions** (plus stricte que « Windows éteint ») : état `off` de Windows dans RAGO-COMM avec RAGO-LIB hors ligne (ou certificat du joueur lié au fichier d'état vu) **et** volume propre sur le disque (bit sale, `$LogFile` relu par Rago avec la règle de ntfs-3g, car ntfs3 ne détecte pas l'hibernation de Windows). Le reste du temps : montage en lecture seule (`mount` sans option) ou refus (`mount --rw`). Jamais `force`, jamais `-t ntfs` (alias ou autre pilote selon le noyau), `mount -i` (pas d'assistant `mount.ntfs` de ntfs-3g).
- **Pas de repère écrit par Linux dans RAGO-COMM** pour dire « Linux a RAGO-LIB » : il serait périmé après un simple redémarrage et ne pourrait pas être effacé pendant une hibernation. À la place, **Linux refuse d'hiberner** tant qu'un NTFS est monté (garde systemd), et M6 démonte avant de basculer.
- **Côté Windows, RAGO-LIB hors ligne hors des sessions** (`mountvol /P` au script d'arrêt, remis en ligne au démarrage par un point de montage sur `L:` après avoir écrit `running`) ; « hors ligne » confirmé à Windows par `IOCTL_VOLUME_IS_OFFLINE` (petit code C# compilé par `Add-Type`), pas par un test de lecture (Windows PowerShell 5.1 refuse les chemins `\\?\` dans .NET, ce qui ferait croire le volume hors ligne). Sans RAGO-COMM, RAGO-LIB n'est pas mise en ligne.
- **Script d'arrêt par la stratégie de groupe locale** (`scripts.ini` + `gpt.ini`, extension Scripts) : seul moyen documenté de lancer un script SYSTEM à chaque arrêt / redémarrage ; actif au plus tard au démarrage suivant sa pose (posé dès l'installation par `rago-boot.ps1 -SettingsOnly`).
- **Lettre fixe `L:`** (`agent.json`) : les clients gardent des chemins complets (bibliothèque Steam, `.item` d'Epic, métadonnées Riot) ; si `L:` est prise, RAGO-LIB n'est pas mise en ligne (message clair).
- **Le joueur choisit le dossier dans le client** : aucun client n'a d'option documentée pour installer ailleurs sans lui ; l'agent ouvre le bon écran, attend, vérifie que le jeu est bien sur RAGO-LIB (sinon échec, rien n'est déplacé).
- **Installateurs des clients** téléchargés chez l'éditeur seulement si le client manque, **signature Authenticode vérifiée** (sujet Valve / Epic Games / Riot Games) avant de les lancer ; Steam en `/S`, MSI d'Epic par `msiexec /qn`, installateur Riot en fenêtre (choix du dossier). Adresses et formats dans `launchers.json`, chacun avec sa source.
- **Finalisation limitée à ce que Rago peut faire honnêtement** : VC++ 2015-2022 vérifié (registre) et installé depuis `C:\Rago\redist` (fourni par le joueur à la construction) ; prérequis propres au jeu laissés au client officiel ; après reconstruction de Windows, métadonnées d'Epic / Riot remises depuis `L:\.rago\cache` (non officiel, signalé) ; finalisation notée par installation de Windows (`MachineGuid`).
- **Requêtes prises dans la session du joueur** (pas par SYSTEM) : les clients tournent sous son compte ; fenêtre « Rago - bibliothèque » ouverte par le shell, fermée seule quand plus rien n'est en cours ; abandon par le menu `[B]`. Délai maximal d'une requête : 48 h (`agent.json`).
- **Linux n'écrit dans RAGO-LIB que `.rago\`** (arborescence, jamais les dossiers des jeux) ; montage `noatime`, `windows_names`, `nosuid,nodev,noexec`, propriétaire root.
- **Après la relecture indépendante (14/11)** : « monté » se juge au périphérique (ouverture exclusive refusée = encore tenu, quel que soit l'espace de noms) ; verrou `flock` partagé par `mount` et le garde ; lecture du journal NTFS plus stricte que ntfs-3g (une page CHKD n'importe où, une version autre que 1.1 / 2.0 ou un en-tête incohérent = lecture seule). Côté Windows : verrou `Global\RagoLibraryVolume` + marque d'arrêt entre `-Boot` et `-Shutdown` ; volume « sale » réparé par `Repair-Volume -OfflineScanAndFix` avant toute écriture, sinon laissé hors ligne ; **SYSTEM ne lit ni n'écrit rien dans RAGO-LIB sauf les droits de la racine** (finalisation et arborescence dans la session du joueur) ; une seule lettre `L:` ; signataire des installateurs comparé en entier (CN). Délai d'une requête compté dans Windows seulement ; client rouvert une fois par session pour une installation reprise.

## Choix techniques de Claude (M6, 18/12) — à valider par Sofiene
- **`BootNext` du firmware** (`efibootmgr --bootnext`) pour aller une fois vers Windows, plutôt que l'entrée à usage unique de systemd-boot (`bootctl set-oneshot`) : M4 se sert déjà de celle-ci (essais de mise à jour, reprise d'hibernation sur la bonne entrée), et les deux se marchaient dessus ([[Questions ouvertes]]). Effet : systemd-boot ne voit pas le passage par Windows. Comme M5 le fait déjà pour son redémarrage de sécurité (`bcdedit /set {fwbootmgr} bootsequence`), c'est une écriture à usage unique, jamais l'ordre de démarrage.
- **Plusieurs Windows dans le firmware sans réglage = refus** : Rago ne choisit jamais l'entrée à l'aveugle (le Windows de Sofiene sur `nvme0n1` a aussi un « Windows Boot Manager »). Réglage : `RAGO_SWITCH_WINDOWS_ENTRY` ou `RAGO_SWITCH_WINDOWS_ESP_PARTUUID`.
- **Mode preserve = `HibernateMode=reboot`** dans un réglage temporaire de `/run/systemd/sleep.conf.d/`, retiré au retour (et au réveil par le crochet de veille) : sans lui, l'hibernation éteindrait la machine au lieu de démarrer Windows.
- **Mode auto** : rapide seulement si la session ne contient que des programmes d'une liste connue (lanceur, Steam, gamescope, services) ; sinon preserve si l'hibernation est prête ; sinon **refus** plutôt que de perdre du travail (forcer : `--mode rapide --yes`).
- **Le lancement passe par la requête « launch » de M7** (agent Windows, client officiel) au lieu d'un second mécanisme ; le shell de M6 ne fait que suivre le jeu (exécutables du profil, `RunningAppID` de Steam, fichiers principaux de Riot).
- **Retour = simple `shutdown /r`** quand le jeu se ferme (20 s de marge) ; au plus 3 démarrages de Windows par bascule ; jeu qui ne s'ouvre pas en 15 min → retour à Linux (touche M pour rester).
- **Image de continuité fournie par le lanceur** (`--frame`, PNG) plutôt que capturée par M6 : la capture dépend du compositeur (gamescope, KDE), elle reviendra à [[M11 Rago UI]].
- **Pré-conditionnement GPU limité à des vérifications** (NVIDIA : `NVreg_PreserveVideoMemoryAllocations=1` et `nvidia-hibernate`, sinon le mode preserve est refusé). Déchargement du pilote et type de redémarrage (« warm reset ») : à décider sur matériel.
- **systemd-boot `timeout 0`** posé par `setup_fast_switch.sh` dans `loader.conf` (copie d'origine gardée) : pas de menu au retour ; il reste joignable en tenant Espace.

## Choix techniques de Claude (test matériel de M0, 16/12) — à valider par Sofiene
- **Mesure « fiable »** (≈ 36 min), à la place du critère de `m0_hardware_test.sh` (2 × 60 s, max et moyenne entière) :
  1. `hwlatdetect` 5 min, seuil 50 µs, sans charge ;
  2. puis 3 paires rt / other de 5 min chacune sous la charge `fake_game -t 12 -s 100000 -n bg` (compilé depuis `kernel/tests/fake_game.c`).
  - cyclictest `-m -q -D 300s -i 1000 -d 0 -t 12 -a` :
    - rt : `-p 90` (SCHED_FIFO) ;
    - other : par `rago-sched-hint -q run --confine off -- cyclictest … --policy=other -p 0`, la commande du script.
  - Histogrammes au µs (`--histogram=10000 --histofall=10000`), qui donnent la moyenne exacte, p99, p99.9, max et le nombre de réveils > 1 ms.
  - scx_rago est vérifié avant et après chaque passe ; s'il manque, la mesure s'arrête.
- **Où vivent les scripts** : `runner.sh` et `analyse.py` sont copiés dans chaque dossier `~/m0-mesure-*/` de la Victus, pas dans le dépôt. À verser dans `kernel/tests/` par PR, avec accord.
- **hwlatdetect dans un espace de montage privé** (`unshare -m`, tracefs monté sur `/sys/kernel/debug/tracing`), parce que le noyau Rago n'active pas `CONFIG_TRACEFS_AUTOMOUNT_DEPRECATED`.

## Abandonné
- **VM gaming (passthrough/Looking Glass)** — 12/11, remplacé par le Fast OS Switch. Ne pas relancer.
- **Masquage anti-détection d'hyperviseur** — refusé, inutile sans VM. Ne pas relancer.
- **Base « Windows 11 IoT Enterprise LTSC 25H2 » pour le micro-Windows** — 14/11 : cette édition n'existe pas (dernière LTSC : 2024 = 24H2, sans Vanguard On-Demand) ; remplacée par Windows 11 Pro 25H2 ou plus. Ne pas relancer.
- **Couper `UsoSvc` et `WaaSMedicSvc` dans le micro-Windows** — 14/11 : Sofiene les garde (guide Microsoft des services d'IoT Enterprise) ; côté Windows Update, seuls `wuauserv` (avec `NoAutoUpdate`) et `DoSvc` (optimisation de distribution) sont coupés. Ne pas relancer.
- **Hibernation de Windows gardée par défaut** — 14/11 : coupée par défaut (le micro-Windows est sans état, seul Linux hiberne au switch) ; reprendre Windows depuis l'hibernation n'est plus qu'une étude de [[M8 Optimisation switch]]. Ne pas relancer comme défaut.
- **18/12 (soir) — Correction du choix automatique du Windows de M6, et rien d'autre.** « ok c'est parti code la correction mais ne code pas les autres parti du plan on le fait dans des fil distinct ». En `auto`, `rago-switch` ne prend qu'un Windows dont l'ESP est sur le disque de RAGO-COMM ; sinon refus. Voir [[M6 Fast OS Switch]].
- **18/12 (nuit) — Le vault est la source de vérité.** « il faut absolument que l'entierté du projet sois constamment mis à jour dans le vault pour garder le vault à jour c'est la source de vérité ». Chaque fil met le vault à jour au fil de l'eau (état, journal, décisions, questions ouvertes), pas seulement en fin de tâche.
