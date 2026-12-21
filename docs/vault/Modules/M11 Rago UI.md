---
type: module
tags: [module, phase-C]
maj: 2026-12-21
statut: À FAIRE
---
# M11 Rago UI

> Phase C. Statut : **À FAIRE** (aucun code écrit). Retour à [[Projet]], carte [[Architecture]].

**Objectif.** Le launcher unique : bibliothèque, lancement, profils, switch.

**Fichiers de code** (dans `kaliso-dev/rago-os-`) :
- `rago-ui/src-tauri/` — backend Rust Tauri v2
- `rago-ui/src/App.tsx` — frontend React

**Ce qu'il fait.** Tauri v2. Commandes : launch_native_game (Proton + profil M14 + hint M0), launch_switch_game (switch M6 + profil sécurité), install_game (M7), get_system_stats. Écrans : Dashboard, Bibliothèque unifiée (Proton + switch), Réglages (mode de switch, profils). Thème sombre/néon.

**Accroche prête (M14, 13/11).** `launch_native_game` → `rago-profiled launch --id <jeu> -- <commande>` ; `launch_switch_game` → `rago-profiled prepare-switch --id <jeu>` avant le switch ; écran des profils → `rago-profiled list`, `show --json`, `validate` (profils locaux dans `/etc/rago/profiles/`).

**Accroche prête (M7, 14/11).** `install_game` → `rago-library install steam|epic|riot <id> [--name <nom>]` (requête prise au prochain démarrage du micro-Windows) ; bibliothèque Windows → `rago-library list --json` (jeux de RAGO-LIB, fiches écrites par Windows) et `status --json` (état de Windows, requêtes, résultats) ; `cancel` / `forget` pour une requête. Commandes en root : l'UI passera par un service ou polkit (à décider). Codes de sortie : 0 fait, 1 erreur, 2 refusé, 3 lecture seule (doute). Voir [[M7 Bibliothèque partagée]].

**Dépend de / relié à :** [[M2 Couche Proton]], [[M6 Fast OS Switch]], [[M7 Bibliothèque partagée]], [[M14 Profils par jeu]], [[M0 Noyau scx_rago]]

**Critère de test.** cargo tauri build OK ; lance Proton + switch ; profils visibles ; bibliothèque unifiée.

**Prompt complet** : `docs/plan/Rago_Prompts_Sequence.md` (M11). Détail : bible v7, module M11.

## Assistant de connexion aux clients (décision de Rago du 21/12)
« il faut cet assistant pour le faire d'une manière propre depuis une interface rago l'utilisateur nos dois jamais avoir l'impression de quitter rago os » ([[Décisions]]).
- **Première configuration** : un assistant de Rago UI connecte une fois Steam, Epic et Riot côté micro-Windows ([[M5 Micro-Windows]]). Il passe par la bascule ([[M6 Fast OS Switch]]) et l'agent de [[M7 Bibliothèque partagée]] : la fenêtre officielle du client s'affiche au premier plan sur l'image de Rago, habillée comme une étape de Rago (jamais de bureau Windows ni d'écran noir), le joueur se connecte (« se souvenir de moi »), puis retour à Rago.
- **Ensuite** : lancement direct par URI ; si un client redemande une connexion ou se met à jour, sa fenêtre passe au premier plan dans le même habillage.
- **Après une reconstruction de l'image** (cumulatifs du mois) : les connexions doivent être gardées (solution à trouver, [[Questions ouvertes]]).
- Jamais : saisie ou stockage des identifiants par Rago ; le joueur se connecte dans le client officiel.

