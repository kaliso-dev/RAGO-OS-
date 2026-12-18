---
type: carte
tags: [architecture]
maj: 2026-12-18
---
# Sécurité et boot

Retour à [[Architecture]]. Modules : [[M3 Chiffrement LUKS]], [[M0 Noyau scx_rago]], [[M4 Updates A-B]].

**Secure Boot** : exigé par l'anti-triche, donc **activé en global** sur la machine. Comme c'est global, le noyau Linux custom **doit être signé** (clé MOK : `openssl`/`sbsign`/`mokutil`, gratuit). Sinon le switch casse.

**Chaîne signée Rago (M0, code écrit ; testée sur matériel sauf Secure Boot actif, voir plus bas)** : clé MOK propre à chaque machine, créée par `build_rago_kernel.sh mok-gen` dans `/etc/rago/secureboot/` (jamais dans le dépôt), inscrite par `mok-enroll` puis MokManager au redémarrage. Chaîne : firmware (clé Microsoft) → shim → systemd-boot signé MOK → noyau signé MOK (`sbsign`). Modules DKMS (NVIDIA) signés MOK. Sans shim, la clé devrait être dans la db UEFI.

**Sur la machine de test (VictusHP, du 12 au 18/12/2026 ; Secure Boot pas encore validé)** :
- **Chaîne en place** (vérifiée par `efibootmgr -v`, `sbverify` et `mokutil` le 16/12) :
  - Boot0005 « Rago OS », premier dans l'ordre de démarrage → `\EFI\rago\shimx64.efi` (shim Fedora 16.1, paquet AUR `shim-signed-bin 16.1+fedora+7-1`) ;
  - → `\EFI\rago\grubx64.efi`, qui est systemd-boot signé MOK (shim charge ce nom) ;
  - → `vmlinuz-linux-rago` signé MOK.
- **Clé MOK** « CN=Rago OS Secure Boot MOK (machine) » (SHA1 `18:35:1c:3f:…:f9:94`), dans `/etc/rago/secureboot/` de la Victus, jamais dans le dépôt. Elle est inscrite, et `mokutil --list-new` est vide.
- **Les autres entrées UEFI sont intactes** : Boot0001 « Windows EFI Boot Manager » (sur `nvme0n1`), Boot0003 / Boot0004 (systemd-boot direct, sans shim). Pas de `BootNext`.
- **Avec Secure Boot actif, le firmware HP refuse le shim** (écran bleu « authentication failed », constaté par Sofiene). Le BIOS n'a pas d'option « MS UEFI CA » (l'autorité Microsoft des tiers). **Secure Boot est désactivé** pour le diagnostic (`mokutil --sb-state` : « SecureBoot disabled »).
- **Option A retenue le 12/12** ([[Décisions]]) : shim-signed-bin (shim signé Microsoft) + MOK, Rago OS par défaut.
  - Le shim installé le 12/12 (Fedora 16.1-7) porte deux signatures, Microsoft Corporation UEFI CA 2011 et Microsoft UEFI CA 2023.
  - Les deux autorités sont dans la db du firmware (`mokutil --db`, 12/12).
  - La cause du refus du 16/12 reste donc à trouver ([[Questions ouvertes]]).
  - Suite prévue dans l'option A : un shim plus récent du même paquet AUR.
  - Avant toute installation, **étape B (diagnostic), pas finie** : `makepkg` sans installer, trouver l'autorité Microsoft du shim (UEFI CA 2011 ou 2023), comparer avec la db HP, lue en lecture seule.
- Lockdown `[none]` sur le vrai noyau Rago (Secure Boot inactif). L'hibernation avec Secure Boot actif reste à vérifier ([[Questions ouvertes]]).

**Chaîne avec [[M4 Updates A-B]] (code écrit le 13/11, testé en VM seulement, jamais sur matériel)** : firmware → shim → systemd-boot signé MOK → **UKI signée MOK par slot** (`EFI/Linux/rago-a.efi`, `rago-b.efi` : noyau + initramfs du slot + ligne de commande, faite par `ukify`, signée par `sbsign` avec la même clé MOK, aucune nouvelle clé). Éditeur de systemd-boot coupé (`editor no`). Le noyau nu n'est plus signé ni posé sur l'ESP. Prouvé en VM avec Secure Boot actif (clé MOK de test dans la db, sans shim) : une UKI modifiée d'un octet (`rd.shell=0` → `rd.shell=1`) est refusée au démarrage.

**Lockdown non imposé** (`LOCK_DOWN_KERNEL_FORCE_NONE`) : le mode « integrity » interdit l'hibernation, dont le [[Fast OS Switch]] a besoin.

**TPM 2.0 + VBS + HVCI + IOMMU** : activés côté [[Micro-Windows]] (exigés par [[Vanguard On-Demand]]). [[M5 Micro-Windows]] (code du 14/11, jamais exécuté) : base VBS + HVCI dans le registre sans verrou UEFI, liste de blocage des pilotes vulnérables, Defender et pare-feu dans les deux profils ; `perf` coupe seulement l'hyperviseur ; l'état réel est renvoyé à Linux. Pas de mise à jour en ligne dans le micro-Windows (décision du 14/11 : `wuauserv` coupé + `NoAutoUpdate`, `UsoSvc` et le réparateur gardés), donc pas de mise à jour de la dbx / SBAT poussée en ligne (elle changerait PCR 7, voir plus bas) ; une image reconstruite avec les cumulatifs (`-UpdatePath`, exigé à chaque reconstruction) peut l'apporter, à la reconstruction suivante (cadence à décider ; À VÉRIFIER : que Windows applique la dbx / SBAT d'un cumulatif intégré hors ligne sans activation à la main, [[Questions ouvertes]]).

**Chiffrement hôte ([[M3 Chiffrement LUKS]], code écrit le 13/11, testé sur disques virtuels seulement, jamais sur matériel)** : LUKS2 (aes-xts-plain64, clé 512 bits, sha512, argon2id) pour la racine de chaque slot A / B et le swap d'hibernation. Le TPM rend la clé au démarrage si PCR 0 (firmware) et PCR 7 (état et clés Secure Boot) sont ceux de l'enrôlement ; sinon la **passphrase de secours, obligatoire**, est demandée. Le swap chiffré est ouvert dans l'initramfs **avant** le resume du [[Fast OS Switch]] (prouvé en VM : hibernation puis reprise). Avec [[M4 Updates A-B]] : un jeton TPM par entrée de démarrage, lié aussi à **PCR 11** (mesure de l'UKI par systemd-stub, valeur prédite depuis le fichier) ; la passphrase de secours n'est jamais retirée.

**Risque PCR 7** : une mise à jour du BIOS / UEFI, de la liste dbx ou l'activation de Secure Boot change PCR 0 / 7 ; au démarrage suivant le TPM refuse, la passphrase de secours est demandée (rien n'est perdu), puis `sudo rago-encryption reseal`. Le contrôle `rago-tpm-check` le signale après chaque démarrage. Prouvé en VM (Secure Boot activé avec les clés de test d'OVMF). Avec M4, chaque nouvelle UKI change PCR 11 : `rago-update` relance `reseal` lui-même ; s'il ne peut pas (pas de passphrase sous la main), la passphrase est demandée au premier démarrage de la nouvelle UKI, jamais de machine verrouillée.

**Limite « devant la machine » : résolue par [[M4 Updates A-B]]** (décision de Sofiene le 13/11 : « oui, il faut une image UKI signée », voir [[Décisions]]). Sans M4, PCR 0+7 ne couvrent ni l'initramfs (fichier non signé sur l'ESP) ni la ligne de commande (modifiable au menu systemd-boot) de l'entrée `rago.conf` de [[M0 Noyau scx_rago]] : quelqu'un devant la machine pourrait obtenir la clé du TPM sans passphrase. Avec M4 : tout est dans l'UKI signée, l'éditeur est coupé, PCR 11 lie chaque jeton à son UKI. Restent : l'entrée de repli sans UKI (si `ukify` ou la clé manquent : PCR 0+7 seulement, signalé), et un **ancien noyau nu signé MOK** (de M0 avant M4) gardé ailleurs, qui pourrait rejouer la mesure PCR 11 d'une UKI (À DÉCIDER, [[Questions ouvertes]]).
