# Shell du Fast OS Switch (M6), micro-Windows

Installé dans `C:\Rago\shell` par `windows/compile_micro_engine.ps1` (paramètre
`-ShellPath`) ; Winlogon le lance à la place d'`explorer.exe` (valeur `Shell`,
`micro-engine.json`, reposée à chaque démarrage par `rago-boot.ps1`).

**Jamais exécuté sur Windows** à ce jour : validé seulement par lecture
(`windows/tests/test_switch_shell.py`, `windows/tests/test_payload.py`).

## Fichiers
- `rago-shell.ps1` : le shell. Avec une demande de bascule de Linux, il lance
  le jeu et revient à Linux à sa fermeture ; sinon il passe la main au shell de
  maintenance de M5 (`C:\Rago\bin\rago-shell.ps1`).
- `RagoSwitch.psm1` : lecture de la demande, compte des démarrages, suivi du
  jeu, résultat, retour à Linux.
- `rago-splash.ps1` : image de continuité plein écran (dernière image de Rago).

## Déroulé d'une bascule
1. Linux (`rago-switch go`, `host/lib/rago_switch.py`) écrit dans RAGO-COMM :
   `security/profile.json` (M5), `library/requests/launch-….json` (M7),
   `switch/request.json` et `switch/frame.png`, pose BootNext sur l'entrée du
   micro-Windows, puis redémarre (mode rapide) ou hiberne en redémarrant (mode
   preserve).
2. Le firmware démarre Windows une fois (BootNext est consommé). La tâche
   `\Rago\Boot` applique le profil de sécurité (au besoin, un redémarrage de
   Windows sur lui-même) et met RAGO-LIB en ligne (M7).
3. Le shell attend l'état de sécurité de ce démarrage, compte le démarrage
   (`C:\ProgramData\Rago\switch-state.json`, au plus `max_windows_boots`),
   affiche l'image, réduit sa console et ouvre la fenêtre de l'agent M7, qui
   lance le jeu par son client officiel.
4. Il attend le jeu : noms d'exécutables du profil, sinon `RunningAppID` de
   Steam, sinon les fichiers principaux du produit Riot (`launchers.json`).
   L'image se ferme dès que le jeu tourne, ou dès que le client attend le
   joueur (état `waiting_user` de la requête M7), au plus tard après 90 s.
   Échap ou un clic la ferment aussi.
5. À la fermeture du jeu (avec `game_exit_grace_s` de marge pour un jeu qui se
   relance), il écrit `switch/result.json` et redémarre : le firmware reprend
   son ordre normal, donc systemd-boot et Linux.
6. Linux (`rago-switch-return.service`) lit le résultat, note les heures dans
   `/var/lib/rago/switch/history.jsonl` et nettoie.

## États écrits dans `switch/result.json`
`started`, `running`, `game_exited` (retour normal), `no_game` (le jeu ne s'est
pas ouvert : retour à Linux après 30 s, touche M pour rester), `error` (pas de
requête M7 ou agent absent : shell de maintenance), `launched_unwatched` (jeu
lancé mais impossible à suivre, par exemple Epic sans exécutable connu : retour
par le menu), `abandoned` (trop de démarrages de Windows pour cette bascule).

## Limites connues (à vérifier sur la machine)
- Le POST et le logo du firmware restent visibles avant le shell : le splash
  UEFI est le travail de M8.
- Un client qui redémarre Windows lui-même (installation de Vanguard) revient
  sur Linux : BootNext a déjà servi. La bascule est alors à relancer.
- Écran gris de la Victus (kwin / amdgpu) et reprise du GPU NVIDIA : voir le
  vault.

Aucune dissimulation : le shell lance le jeu par son client officiel et regarde
seulement si ses processus tournent. Il n'écrit jamais dans les variables de
démarrage et ne touche à aucune protection de Windows.
