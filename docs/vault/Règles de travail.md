---
type: règle
tags: [règle]
maj: 2026-12-18
---
# Règles de travail

Retour à [[Projet]]. Détail daté dans [[Décisions]].

1. **Un module à la fois**, dans l'ordre de [[Prochaines étapes]], **testé sur vrai matériel avant le suivant**. Ne jamais balancer tous les prompts d'un coup. **Exception du 13/11 (pas de machine de test) :** on avance sur les modules testables sans matériel dédié (conteneur / VM), un à la fois, chacun sur feu vert de Sofiene ; ils restent « jamais testé sur matériel » ([[Décisions]]). Depuis le 12/12, il y a une machine de test, la VictusHP ([[Prérequis matériel]]) : seul M0 y a été testé ; M1, M14 et M2 sont les suivants ([[Prochaines étapes]]).
2. **Sur matériel, Claude teste seulement la machine de test, en SSH et à la demande de Sofiene** (depuis le 12/12 : la VictusHP). Ce qui demande quelqu'un devant la machine (BIOS, MokManager, Secure Boot, écran) est fait par Sofiene. Tout ce qui n'a pas tourné sur la machine reste marqué « jamais testé sur matériel ».
3. **Aucun secret** dans le chat, un commit ou une capture — seulement des noms de variables.
4. **Ne jamais affirmer une action sans preuve** (sortie de commande, log, test).
5. **Aucune dissimulation / masquage anti-triche** : hors périmètre, refusé. Tout est bare-metal légitime.
6. **Chaque note du vault est reliée à son code** : les fichiers de code que crée un module sont listés dans sa note (chemins en `backticks`).
7. **Règle n°1 : le vault correspond en tout point à l'état réel.** Le lire avant, détecter tout changement pendant, le mettre à jour à la fin de chaque tâche : [[Mettre à jour le vault]].
8. Français simple. Le public (si site/app un jour) sera en anglais US.
9. **Sur la machine de test** (consignes de Sofiene, [[Décisions]]) :
   - ne jamais toucher `nvme0n1` (son Windows) ;
   - `pacman -S --needed` uniquement, jamais `pacman -Sy` seul ni `-Syu` ;
   - pas de redémarrage, ni de changement EFI / BIOS / MOK, sans sa demande ;
   - rien de modifié ni de poussé sans sa demande explicite ;
   - build en `rago`, jamais en root ;
   - tâches longues en `nohup` sous `systemd-inhibit`.
   - Reconnexion : [[Reprendre le projet]].

## PR et commits
- Branche de travail, PR vers `main`. « fusionne » de Sofiene = accord pour fusionner.
- Commits : phrases qui décrivent l'effet.
