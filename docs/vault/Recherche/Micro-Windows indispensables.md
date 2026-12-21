---
type: recherche
tags: [recherche, M5, allègement, anti-triche]
maj: 2026-12-21
statut: PROPOSÉE
---
# Micro-Windows : ce qui doit rester (liste des indispensables)

> Liste demandée par Rago le 21/12 avant l'allègement profond du cœur de Windows (« il faut que tu analyse windows en profondeur … et que tu sache exactement de quoi il y a besoin pour les anti cheat de sorte à ne pas supprimer les composant nécessaire à leur bon fonctionnement », et : « il faut être attentif à tout ça tout ce qui est nécessaire pour ne pas se retrouver avec des bug car il manque des trucs »). **Proposée** par Claude d'après la doc et la connaissance générale de Windows : rien ici n'est encore vérifié sur la machine. À confronter à l'inventaire de l'image ([[M5 Micro-Windows]]) puis à des essais réels (démarrage, client, jeu, anti-triche). Retour à [[M5 Micro-Windows]], [[Décisions]].

**Règle** : rien de cette liste n'est retiré ni coupé. Jamais de fichier système signé modifié. Chaque étape d'allègement est essayée seule, puis vérifiée (démarrage, Steam / Epic / Riot, un jeu par anti-triche) ; un manque se voit tout de suite et l'étape est annulée.

## 1. Anti-triche (Vanguard, Easy Anti-Cheat, BattlEye, FACEIT…)
| Élément | Pourquoi |
|---|---|
| Secure Boot, TPM 2.0 (`TPM`, `tpm`), démarrage mesuré | Exigés par Vanguard sous Windows 11 et par plusieurs jeux (Battlefield 6, Call of Duty) |
| VBS, HVCI, hyperviseur (`hvservice`, `hvcrash`), Code Integrity (`CI.dll`), liste de blocage des pilotes | Sécurité exigée ou vérifiée par les anti-triche ; base de sécurité de M5 |
| Pilotes et services des anti-triche (`vgk`, `vgc`, `EasyAntiCheat*`, `BEService`, `BEDaisy`) | Installés avec les jeux, type de démarrage laissé à leur installateur |
| Defender (`WinDefend`, `WdFilter`, `WdBoot`, `WdNis*`), Sécurité Windows (`SecurityHealthService`, `wscsvc`, Appx `SecHealthUI`), pare-feu (`mpssvc`, `BFE`) | Certains anti-triche lisent l'état de sécurité ; décision de garder la sécurité active |
| WMI (`Winmgmt`), planificateur (`Schedule`), journaux (`EventLog`) | Les anti-triche et leurs installateurs s'en servent (inventaire matériel, tâches) |
| Chiffrement et certificats (`CryptSvc`, `KeyIso`, CNG), heure (`W32Time`) | Vérification des signatures des pilotes et des mises à jour des anti-triche ; TLS |
| Windows Installer (`msiserver`), élévation (`Appinfo`) | Installateurs des anti-triche et des clients (UAC, MSI) — **pas encore dans `never_touch`** |

## 2. Jeux
| Élément | Pourquoi |
|---|---|
| DirectX 9 à 12 (`d3d*`, `dxgi`, `dxgkrnl`), Vulkan et OpenGL (fournis par le pilote GPU), DirectML | Rendu |
| Runtimes VC++ 2015-2022 (x64 + x86), .NET Framework 4.8 et 3.5 | Prérequis courants (déjà posés par M5) |
| Audio (`Audiosrv`, `AudioEndpointBuilder`, MMDevice, WASAPI, XAudio2) | Son |
| Entrées : HID (`hidserv`), XInput, GameInput (`GameInputSvc`), Bluetooth (`BthServ`, `BTAGService`), manettes Xbox (`XboxGipSvc`), installation des périphériques (`DeviceInstall`, `DsmSvc`) | Manettes, claviers, souris — **`GameInputSvc`, `DeviceInstall`, `DsmSvc` pas encore dans `never_touch`** |
| Media Foundation + extensions vidéo (AV1, HEVC, VP9, MPEG-2, WebM) | Cinématiques |
| Jeux Microsoft sur Steam : `XboxIdentityProvider`, `Xbox.TCUI`, `XblAuthManager`, `XblGameSave`, `XboxNetApiSvc`, connexion compte Microsoft (`wlidsvc`, `TokenBroker`) | Connexion Xbox Live de ces jeux — **`XblAuthManager`, `XblGameSave`, `XboxNetApiSvc`, `wlidsvc` pas encore dans `never_touch`** |
| Polices (`Windows\Fonts`, `FontCache`) | Textes des jeux et des clients |

## 3. Clients (Steam, Epic, Riot) et assistant de connexion ([[M11 Rago UI]])
| Élément | Pourquoi |
|---|---|
| Edge + WebView2 | Pages de connexion et boutiques (Epic, Riot, EA) ; navigateur de maintenance |
| Ce qu'utilise le CEF de Steam (`steamwebhelper`) : pile graphique (D3D11, DWM), polices, réseau, `CoreMessagingRegistrar`, saisie de texte (`TextInputManagementService`) | Sinon pages noires ou champs de connexion inutilisables — **`TextInputManagementService`, `CoreMessagingRegistrar` pas encore dans `never_touch`** |
| Pilotes graphiques (NVIDIA / AMD / Intel), DWM | Accélération graphique des pages de connexion et des jeux |
| Réseau : `Dhcp`, `Dnscache`, `NlaSvc`, `netprofm`, `nsi`, `WlanSvc`, `WinHttpAutoProxySvc`, `iphlpsvc`, `Wcmsvc` | Téléchargements, connexion |
| Magasin de certificats racine, mise à jour des racines | TLS des clients et des anti-triche |
| `BITS` | Téléchargements de certains installateurs |
| Base des apps modernes (`StateRepository`, `AppXSvc`, `ClipSVC`, `camsvc`), `EventSystem`, `SENS`, `BrokerInfrastructure`, `TimeBrokerSvc`, `SystemEventsBroker` | Composants dont dépendent WebView2, Sécurité Windows et la connexion Xbox |

## 4. Système et maintenance
| Élément | Pourquoi |
|---|---|
| Démarrage, noyau, pilotes de stockage et de la machine (NVMe, USB, chipset) | Démarrer |
| Pile de maintenance : `TrustedInstaller`, CBS, `WinSxS` (après nettoyage), DISM | Intégrer chaque mois les cumulatifs de Microsoft à la reconstruction ; sans elle l'image ne se met plus à jour |
| Profils et session (`ProfSvc`, `LSM`, `gpsvc`, `UserManager`) | Ouverture de session automatique du joueur |
| Licence (`sppsvc`, `LicenseManager`, `ClipSVC`) | Activation (BYOL) |
| Shell et agent de Rago (`C:\Rago`), PowerShell 5.1 | Moteur de M5, M6, M7 |
| Diagnostic minimal (`DPS`, `WdiServiceHost`, `WdiSystemHost`) | Gardés par décision (dans `never_touch`) |

## Ce que ça change pour le code (à faire, fil de l'allègement)
- Ajouter à `services.never_touch` de `windows/micro_engine_plan.json` : `Appinfo`, `msiserver`, `GameInputSvc`, `DeviceInstall`, `DsmSvc`, `XblAuthManager`, `XblGameSave`, `XboxNetApiSvc`, `wlidsvc`, `TextInputManagementService`, `CoreMessagingRegistrar`, `FontCache`, `WinHttpAutoProxySvc`, `Wcmsvc`, `StateRepository`, `AppXSvc`, `camsvc`, `EventSystem`, `SENS`, `BrokerInfrastructure`, `TimeBrokerSvc`, `SystemEventsBroker`, `UserManager` (noms à vérifier dans `services.csv` de l'inventaire).
- Ajouter une liste de **dossiers et paquets CBS intouchables** (Edge, WebView2, Fonts, DirectX, Media Foundation, pile de maintenance) que le script refuse de retirer, comme `never_touch`.
