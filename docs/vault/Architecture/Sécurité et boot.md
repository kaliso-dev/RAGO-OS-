---
type: carte
tags: [architecture]
maj: 2026-12-19
---
# Sécurité et boot

Retour à [[Architecture]]. Modules : [[M3 Chiffrement LUKS]], [[M0 Noyau scx_rago]], [[M4 Updates A-B]].

**Secure Boot** : exigé par l'anti-triche, donc **activé en global** sur la machine. Comme c'est global, le noyau Linux custom **doit être signé** (clé MOK : `openssl`/`sbsign`/`mokutil`, gratuit). Sinon le switch casse.

**Chaîne signée Rago (M0, code écrit ; testée sur matériel avec Secure Boot actif le 19/12, voir plus bas)** : clé MOK propre à chaque machine, créée par `build_rago_kernel.sh mok-gen` dans `/etc/rago/secureboot/` (jamais dans le dépôt), inscrite par `mok-enroll` puis MokManager au redémarrage. Chaîne : firmware (clé Microsoft) → shim → systemd-boot signé MOK → noyau signé MOK (`sbsign`). Modules DKMS (NVIDIA) signés MOK. Sans shim, la clé devrait être dans la db UEFI.

**Sur la machine de test (VictusHP, du 12 au 19/12/2026 ; Secure Boot validé le 19/12)** :
- **Chaîne en place** (vérifiée par `efibootmgr -v`, `sbverify` et `mokutil` le 16/12) :
  - Boot0005 « Rago OS », premier dans l'ordre de démarrage → `\EFI\rago\shimx64.efi` (shim Fedora 16.1, paquet AUR `shim-signed-bin 16.1+fedora+7-1`) ;
  - → `\EFI\rago\grubx64.efi`, qui est systemd-boot signé MOK (shim charge ce nom) ;
  - → `vmlinuz-linux-rago` signé MOK.
- **Clé MOK** « CN=Rago OS Secure Boot MOK (machine) » (SHA1 `18:35:1c:3f:…:f9:94`), dans `/etc/rago/secureboot/` de la Victus, jamais dans le dépôt. Elle est inscrite, et `mokutil --list-new` est vide.
- **Les autres entrées UEFI sont intactes** : Boot0001 « Windows EFI Boot Manager » (sur `nvme0n1`), Boot0003 / Boot0004 (systemd-boot direct, sans shim). Pas de `BootNext`.
- **Secure Boot validé le 19/12/2026** : Secure Boot actif, la Victus démarre « Rago OS » sur le noyau Rago, et `m0_hardware_test.sh` répond **PASS** (journal `~/m0-secureboot-20261219.log` sur la Victus).
- **Latence avec Secure Boot actif (19/12, 18:54–19:31, même protocole que M0 et M1, économie d'énergie du Wi-Fi coupée)** : moyenne 4,01–4,04 µs, p99 4–5 µs, **0 réveil au-dessus de 1 ms**, max 175–182 µs en rt et 343–352 µs en other ; hwlatdetect : 0 dépassement. Identique à la référence sans Secure Boot (0 pic > 1 ms, max ≈ 0,37 ms) : Secure Boot ne coûte rien en latence (lockdown `[none]`). Dossier `~/sb-mesure-20261219-1854` sur la Victus.
- **Cause du refus du 16/12, trouvée le 19/12 (étape B)** : ce n'était **ni le firmware HP ni le shim**, mais **notre clé MOK**.
  - `mok-gen` créait la clé avec l'EKU `codeSigning,1.3.6.1.4.1.2312.16.1.2`. Ce second OID veut dire « signature de modules du noyau seulement ». **shim refuse toute clé qui le porte** pour vérifier un chargeur ou un noyau (fonction `verify_eku` de shim).
  - Avec Secure Boot actif, shim refusait donc systemd-boot (`grubx64.efi`), signé par cette clé : écran bleu de shim « Verification failed: (0x1A) Security Violation », puis MokManager. Photo de Rago du 19/12. Le « authentication failed » du 16/12 était ce même écran.
  - Pourquoi les tests en VM de [[M4 Updates A-B]] n'ont rien vu : la clé y était dans la db UEFI, sans shim.
  - Corrigé dans `kernel/build_rago_kernel.sh` (PR #20, fusionnée le 19/12) : EKU `codeSigning` seul ; `mok-gen` refuse de garder une clé « modules seulement » ; nouvelles étapes `mok-rotate` (range l'ancienne clé dans `retiree-<date>/`, en crée une nouvelle, demande son inscription) et `mok-delete-old` (demande le retrait des anciennes clés) ; `sign` retire l'ancienne signature avant de signer de nouveau ; `secureboot-status` et `m0_hardware_test.sh` signalent une clé « modules seulement ». La clé de signature des modules du noyau (`module_key`, dans le build) garde l'EKU « modules », c'est son rôle.
  - Second défaut trouvé pendant le test : le `mokutil` 0.7.2 de la Victus sort en code non nul même quand la clé est inscrite. Sous `set -o pipefail`, `mokutil --test-key | grep -q` échouait toujours (faux « clé non inscrite »). Corrigé : fonction `rago_mok_enrolled` dans `kernel/lib/rago_kernel_lib.sh`.
- **Ce qui a été écarté le 19/12, en lecture seule** :
  - la db HP contient bien « Microsoft Corporation UEFI CA 2011 » **et** « Microsoft UEFI CA 2023 » (plus « Windows UEFI CA 2023 », « Option ROM UEFI CA 2023 », « Windows Production PCA 2011 », « HP UEFI Secure Boot DB 2017 ») ;
  - `shimx64.efi` (Fedora 16.1-7) porte les deux signatures Microsoft, 2011 d'abord, 2023 ensuite ; le firmware l'accepte ;
  - son empreinte Authenticode n'est pas dans la dbx (454 empreintes ; la dbx révoque aussi les certificats de signature de Canonical et de Debian) ;
  - SBAT : `sbat,1,2021030218` ; systemd-boot 262.2 a sa section `.sbat` ; aucune révocation de shim ne touche systemd-boot.
  - Il n'existe **pas de shim Fedora plus récent** que 16.1-7 (16.1-8 à -10 supprimés de Koji, paquet AUR inchangé) : le « shim plus récent » prévu n'était pas nécessaire.
- **Clés MOK sur la Victus depuis le 19/12** : nouvelle clé « CN=Rago OS Secure Boot MOK (machine) », EKU `codeSigning` seul, SHA1 `8b:56:cd:fe:62:da:89:be:b7:33:fd:9c:04:48:12:bb:cb:b6:9a:d9`, inscrite. Ancienne clé (SHA1 `18:35:1c:3f:…:f9:94`) rangée dans `/etc/rago/secureboot/retiree-20261219-182253/` et **retirée de la MokList le 19/12** (`mok-delete-old`, confirmé dans MokManager ; vérifié à 18:50 : seules restent la nouvelle clé et « fedoraca »). La clé « fedoraca » listée par `mokutil` est celle intégrée au shim Fedora.
- **Reste signé par l'ancienne clé** : `\EFI\systemd\systemd-bootx64.efi` et `\EFI\BOOT\BOOTX64.EFI` (entrées Boot0003 / Boot0004 et repli), hors de la chaîne shim. Avec Secure Boot actif, le firmware les refuse ; « Rago OS » (Boot0005) est en tête, donc sans effet tant que Boot0005 marche.
- **Clavier dans MokManager et l'écran de confirmation HP** : ils lisent le clavier en QWERTY. Sur un clavier AZERTY, taper les chiffres sur la rangée du haut sans Maj, ou au pavé numérique pour le code HP.
- Pour activer ou couper Secure Boot, le firmware HP demande un code affiché à l'écran (« Operating System Boot Mode Change »).
- Lockdown `[none]` sur le vrai noyau Rago, aussi avec Secure Boot actif (19/12). L'hibernation avec Secure Boot actif reste à vérifier ([[Questions ouvertes]]).

**Chaîne avec [[M4 Updates A-B]] (code écrit le 13/11, testé en VM seulement, jamais sur matériel)** : firmware → shim → systemd-boot signé MOK → **UKI signée MOK par slot** (`EFI/Linux/rago-a.efi`, `rago-b.efi` : noyau + initramfs du slot + ligne de commande, faite par `ukify`, signée par `sbsign` avec la même clé MOK, aucune nouvelle clé). Éditeur de systemd-boot coupé (`editor no`). Le noyau nu n'est plus signé ni posé sur l'ESP. Prouvé en VM avec Secure Boot actif (clé MOK de test dans la db, sans shim) : une UKI modifiée d'un octet (`rd.shell=0` → `rd.shell=1`) est refusée au démarrage.

**Lockdown non imposé** (`LOCK_DOWN_KERNEL_FORCE_NONE`) : le mode « integrity » interdit l'hibernation, dont le [[Fast OS Switch]] a besoin.

**TPM 2.0 + VBS + HVCI + IOMMU** : activés côté [[Micro-Windows]] (exigés par [[Vanguard On-Demand]]). [[M5 Micro-Windows]] (code du 14/11, jamais exécuté) : base VBS + HVCI dans le registre sans verrou UEFI, liste de blocage des pilotes vulnérables, Defender et pare-feu dans les deux profils ; `perf` coupe seulement l'hyperviseur ; l'état réel est renvoyé à Linux. Pas de mise à jour en ligne dans le micro-Windows (décision du 14/11 : `wuauserv` coupé + `NoAutoUpdate`, `UsoSvc` et le réparateur gardés), donc pas de mise à jour de la dbx / SBAT poussée en ligne (elle changerait PCR 7, voir plus bas) ; une image reconstruite avec les cumulatifs (`-UpdatePath`, exigé à chaque reconstruction) peut l'apporter, à la reconstruction suivante (cadence à décider ; À VÉRIFIER : que Windows applique la dbx / SBAT d'un cumulatif intégré hors ligne sans activation à la main, [[Questions ouvertes]]).

**Chiffrement hôte ([[M3 Chiffrement LUKS]], code écrit le 13/11, testé sur disques virtuels seulement, jamais sur matériel)** : LUKS2 (aes-xts-plain64, clé 512 bits, sha512, argon2id) pour la racine de chaque slot A / B et le swap d'hibernation. Le TPM rend la clé au démarrage si PCR 0 (firmware) et PCR 7 (état et clés Secure Boot) sont ceux de l'enrôlement ; sinon la **passphrase de secours, obligatoire**, est demandée. Le swap chiffré est ouvert dans l'initramfs **avant** le resume du [[Fast OS Switch]] (prouvé en VM : hibernation puis reprise). Avec [[M4 Updates A-B]] : un jeton TPM par entrée de démarrage, lié aussi à **PCR 11** (mesure de l'UKI par systemd-stub, valeur prédite depuis le fichier) ; la passphrase de secours n'est jamais retirée.

**Risque PCR 7** : une mise à jour du BIOS / UEFI, de la liste dbx ou l'activation de Secure Boot change PCR 0 / 7 ; au démarrage suivant le TPM refuse, la passphrase de secours est demandée (rien n'est perdu), puis `sudo rago-encryption reseal`. Le contrôle `rago-tpm-check` le signale après chaque démarrage. Prouvé en VM (Secure Boot activé avec les clés de test d'OVMF). Avec M4, chaque nouvelle UKI change PCR 11 : `rago-update` relance `reseal` lui-même ; s'il ne peut pas (pas de passphrase sous la main), la passphrase est demandée au premier démarrage de la nouvelle UKI, jamais de machine verrouillée.

**Limite « devant la machine » : résolue par [[M4 Updates A-B]]** (décision de Sofiene le 13/11 : « oui, il faut une image UKI signée », voir [[Décisions]]). Sans M4, PCR 0+7 ne couvrent ni l'initramfs (fichier non signé sur l'ESP) ni la ligne de commande (modifiable au menu systemd-boot) de l'entrée `rago.conf` de [[M0 Noyau scx_rago]] : quelqu'un devant la machine pourrait obtenir la clé du TPM sans passphrase. Avec M4 : tout est dans l'UKI signée, l'éditeur est coupé, PCR 11 lie chaque jeton à son UKI. Restent : l'entrée de repli sans UKI (si `ukify` ou la clé manquent : PCR 0+7 seulement, signalé), et un **ancien noyau nu signé MOK** (de M0 avant M4) gardé ailleurs, qui pourrait rejouer la mesure PCR 11 d'une UKI (À DÉCIDER, [[Questions ouvertes]]).
