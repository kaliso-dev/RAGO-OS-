#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0
#
# Rago OS — Fast OS Switch (module M6), côté Linux : bascule bare-metal vers le
# micro-Windows (M5) pour un jeu à anti-triche strict, puis retour dans Rago.
# Pas de VM, aucune dissimulation.
#
# Installé dans /usr/lib/rago/rago-switch-to-windows.sh, avec le lien
# /usr/bin/rago-switch. Toute la logique est dans rago_switch.py (même dossier
# une fois installé ; host/lib/ dans le dépôt). Commandes : rago-switch --help.
#
#   1. vérifie : entrée « Windows Boot Manager » du micro-Windows (jamais un
#      autre Windows : refus si plusieurs sans réglage), mode (rapide si la
#      session est légère, preserve = hibernation sinon), RAGO-LIB démontée ;
#   2. écrit le profil de sécurité (rago-profiled prepare-switch, M14/M5), la
#      requête de lancement (rago-library launch, M7) et la demande de bascule
#      (RAGO-COMM\switch\request.json, + la dernière image de Rago) ;
#   3. pose BootNext (efibootmgr --bootnext, usage unique) puis redémarre
#      (rapide) ou hiberne avec HibernateMode=reboot (preserve) ;
#   4. au retour (rago-switch-return.service) : lit switch\result.json, note les
#      heures dans /var/lib/rago/switch/history.jsonl, nettoie.
#
# Doit tourner en root (efibootmgr, systemctl, RAGO-COMM). Réglages :
# /etc/rago/rago-switch.conf (host/rago-switch.conf) et /etc/rago/rago-comm.conf.
set -euo pipefail

self=$(readlink -f "$0")
here=$(dirname "$self")
if [ -f "$here/rago_switch.py" ]; then helper="$here/rago_switch.py"; else helper="$here/../lib/rago_switch.py"; fi
PY=${RAGO_PYTHON:-python3}

case "${1:-}" in
"" | -h | --help) exec "$PY" -I "$helper" "$@" ;;
esac
if [ "$(id -u)" -ne 0 ] && [ -z "${RAGO_SWITCH_CONF:-}" ]; then
	printf 'rago-switch : doit être lancé en root (sudo rago-switch %s)\n' "$*" >&2
	exit 2
fi
exec "$PY" -I "$helper" "$@"
