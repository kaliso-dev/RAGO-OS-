---
type: carte
tags: [architecture]
maj: 2026-12-18
---
# Prérequis matériel

Retour à [[Architecture]]. Détail : `docs/plan/Rago_OS_Pro_Build_Bible.md` (Partie 4).

**Machine cible / test** : UEFI + Secure Boot activable, TPM 2.0, NVMe, RAM ≥16 Go (32+ pour compiler le noyau). **1 seul GPU suffit** (plus de passthrough → le switch utilise le GPU en natif). **Portable OK.**

**Tester sans risque** : SSD externe (~50-60 €) pour installer Rago sans toucher le disque interne ; tout le non-matériel en VM jetable. Aucune machine louée ne teste tout (un cloud est une VM, ne fait pas le switch bare-metal).

**À fournir par l'utilisateur** : ISO **Windows 11 Pro 25H2 ou plus** (décision du 14/11), téléchargée chez Microsoft, et sa licence. BYOL : le client fournit son ISO/licence → Rago ne paie rien par client. Les éditions IoT LTSC ne sont plus la base (pas de LTSC 25H2, donc pas de Vanguard On-Demand ; licence prévue pour des appareils à usage fixe) : voir [[Micro-Windows]].

**Réglages du firmware pour le [[Micro-Windows]]** ([[M5 Micro-Windows]]) : UEFI, Secure Boot, TPM 2.0 (fTPM AMD / PTT Intel ; pour un compte Riot restreint, seul un fTPM convient), virtualisation (VT-x / SVM), IOMMU (VT-d / AMD-Vi). Une place libre sur le disque pour Windows.

À décider : un ou deux NVMe ([[Questions ouvertes]]).

## Machine de test (depuis le 12/12/2026) : la VictusHP de Sofiene
Vérifié le 18/12 par la DMI, `lscpu`, `lspci`, `lsblk` et `efibootmgr`, sauf mention contraire.
- **Modèle** : HP « Victus by HP Laptop 16-e0xxx ».
  - BIOS **AMI F.18 du 25/07/2023**, vérifié par `dmidecode` le 18/12 : `bios-vendor` AMI, `bios-version` F.18, `bios-release-date` 07/25/2023. Ce n'est donc pas un BIOS « HP Insyde », comme on le pensait.
  - F10 = BIOS, F9 = menu de démarrage. Code de confirmation HP : rangée de chiffres du haut, sans Maj, puis Entrée (constaté par Sofiene).
- **CPU** : AMD Ryzen 5 5600H, 6 cœurs / 12 threads, **symétrique** (ni X3D ni hybride) : le routage de [[M0 Noyau scx_rago]] ne s'y vérifie pas, seul le boost s'applique. x86-64-v3.
- **GPU** : iGPU AMD Radeon (Cezanne, `amdgpu`) + **NVIDIA GeForce RTX 3060 Mobile** (`nouveau` chargé, aucun pilote propriétaire).
- **RAM** : 14 Gio vus par Linux. **TPM 2.0** présent (`/sys/class/tpm/tpm0`).
- **Disques** :
  - **`nvme0n1`** (476,9 Go, Micron) = le **Windows de Sofiene**, avec une partition BitLocker et une entrée UEFI « kali » (Boot0000, sur `nvme0n1p8`). **JAMAIS touché** : ni écriture, ni montage, ni formatage, ni bootloader.
  - **`sda`** = SSD NVMe KIOXIA KBG40ZNS256G (256 Go) dans un boîtier USB externe :
    - `sda1` = ESP (vfat, UUID `B079-AA8B`, montée sur `/boot`) ;
    - `sda2` = ext4 (`/`).
- **Système** : Arch Linux. Noyau d'origine `linux 7.3.8.arch1-1` (entrée systemd-boot `2026-12-12_14-32-42_linux.conf`) et noyau Rago `6.18.13-rago` (entrée `rago.conf`). Bureau KDE Plasma (kwin_wayland, plasmalogin). Profil plateforme `balanced`.
- **Réseau** : hôte `RAGO-TEST`, IP 192.168.1.180 (Wi-Fi `wlo1`), utilisateur `rago`, sshd actif. Pilotée en SSH depuis le MacBook. Le mot de passe n'est jamais écrit dans le vault ; Sofiene le change et coupe sshd à la fin des tests. Reconnexion : [[Reprendre le projet]].
- **Limites vues** :
  - fermer le capot met la machine en veille, et la reprise a fini en arrêt sale (16/12). Pendant les tests, la veille est masquée et logind ignore le capot (réglage temporaire du 18/12) ;
  - Tctl à 100 °C sous charge sur 12 threads ;
  - écran gris à la connexion (kwin / amdgpu) ;
  - pics de latence de la plateforme de 2 à 3,3 ms.
  - Détail dans [[État actuel]].

