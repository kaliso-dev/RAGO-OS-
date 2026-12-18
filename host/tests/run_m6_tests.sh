#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0
#
# Rago OS — lance d'un coup les tests de M6 (Fast OS Switch) qui tournent sans
# matériel. Rien n'est écrit dans le firmware, rien ne redémarre ni n'hiberne :
# faux efibootmgr / systemctl, faux /proc et /sys, RAGO-COMM dans un dossier.
# Le shell Windows n'est JAMAIS exécuté : il est seulement lu (contrat avec
# Linux, ordre de sûreté) ; sa syntaxe PowerShell est vérifiée par
# windows/tests/test_payload.py (pwsh, ou tree-sitter-language-pack < 1).
#
# Usage : host/tests/run_m6_tests.sh
# Le vrai test (clic → jeu plein écran → retour dans la session) se fait sur la
# machine de test : note M6 du vault.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
py=${PYTHON:-python3}
fails=0
run() { # run <nom> <commande...>
	local n=$1
	shift
	printf '==> %s\n' "$n"
	if "$@"; then printf '    OK\n'; else printf '    ÉCHEC\n'; fails=$((fails + 1)); fi
}

run "switch côté Linux (test_switch.py)" "$py" -I "$here/test_switch.py"
run "shell du micro-Windows (windows/tests/test_switch_shell.py)" "$py" -I "$repo/windows/tests/test_switch_shell.py"
run "charge utile Windows (windows/tests/test_payload.py)" "$py" -I "$repo/windows/tests/test_payload.py"
run "agent M7 toujours branché (windows/tests/test_agent.py)" "$py" -I "$repo/windows/tests/test_agent.py"
if [ "$fails" -eq 0 ]; then echo "==> tout est bon"; else echo "==> $fails suite(s) en échec"; fi
[ "$fails" -eq 0 ]
