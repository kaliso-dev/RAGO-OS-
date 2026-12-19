#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0
#
# Rago OS — côté Linux du Fast OS Switch (module M6) : commande rago-switch,
# retour automatique du micro-Windows, menu de systemd-boot sans attente.
#
# Usage :
#   sudo setup_fast_switch.sh install     pose rago-switch, le service de retour (activé), le crochet
#                                         de veille, les réglages ; systemd-boot « timeout 0 »
#   sudo setup_fast_switch.sh uninstall   retire tout cela (garde /etc/rago/rago-switch.conf,
#                                         l'historique et loader.conf)
#   sudo setup_fast_switch.sh check       n'écrit rien : fichiers posés + rago-switch check
#
# Options :
#   --root DIR       installe sous une fausse racine (tests ; pas de systemctl ni de bootctl,
#                    service activé par lien)
#   --esp DIR        partition EFI de systemd-boot (défaut : bootctl --print-esp-path)
#   --keep-timeout   ne touche pas au délai du menu de systemd-boot
#   --dry-run        affiche ce qui serait fait
#
# Ce qui est installé :
#   /usr/lib/rago/rago-switch-to-windows.sh              (host/bin/)
#   /usr/lib/rago/rago_switch.py                         (host/lib/)
#   /usr/bin/rago-switch -> /usr/lib/rago/rago-switch-to-windows.sh
#   /usr/lib/systemd/system/rago-switch-return.service   (host/systemd/), activé
#   /usr/lib/systemd/system-sleep/rago-switch            (host/systemd/system-sleep/)
#   /etc/rago/rago-switch.conf                           (host/rago-switch.conf) seulement s'il n'existe pas
#   /var/lib/rago/switch/                                (état et historique, root 0700)
#   <ESP>/loader/loader.conf : « timeout 0 » (copie d'origine gardée une fois :
#                              loader.conf.rago-m6.orig). Le menu reste joignable en
#                              tenant Espace (ou une flèche) au démarrage.
#
# Rien n'est écrit dans les variables EFI ici : BootNext n'est posé qu'au moment
# d'une bascule, par rago-switch go.
#
# Prérequis : M5 (RAGO-COMM : host/setup_windows_security.sh install), M7
# (rago_library.py : host/setup_library.sh install), M3 (swap chiffré et resume=,
# pour le mode preserve), M14 (rago-profiled, profil de sécurité) ; python3 ;
# efibootmgr. Le micro-Windows doit avoir son démarrage rapide coupé (M5 le fait).
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/.." && pwd)
# shellcheck source=lib/rago_uki_lib.sh
. "$repo/host/lib/rago_uki_lib.sh"
R=""
ESP=""
keep_timeout=0
dry_run=0
cmd=""
LIBEXEC=/usr/lib/rago
UNIT=rago-switch-return.service
UNIT_DST=/usr/lib/systemd/system/$UNIT
HOOK_DST=/usr/lib/systemd/system-sleep/rago-switch
CONF_DST=/etc/rago/rago-switch.conf
STATE_DIR=/var/lib/rago/switch
BIN_LINK=/usr/bin/rago-switch

log() { printf '\033[1;32m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!!\033[0m %s\n' "$*" >&2; }
die() { printf '\033[1;31mERREUR :\033[0m %s\n' "$*" >&2; exit 1; }
run() {
	if [ "$dry_run" = 1 ]; then
		printf '[dry-run] %s\n' "$*"
	else
		"$@"
	fi
}
need_root() { [ "$(id -u)" -eq 0 ] || [ "$dry_run" = 1 ] || [ -n "$R" ] || die "« $1 » doit être lancé en root (sudo)"; }

while [ $# -gt 0 ]; do
	case "$1" in
	--root) R=${2%/}; shift 2 ;;
	--esp) ESP=${2%/}; shift 2 ;;
	--keep-timeout) keep_timeout=1; shift ;;
	--dry-run) dry_run=1; shift ;;
	-h | --help) sed -n '3,40p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
	-*) die "option inconnue : $1" ;;
	*) [ -z "$cmd" ] || die "une seule commande"; cmd=$1; shift ;;
	esac
done

find_esp() {
	[ -n "$ESP" ] && { printf '%s\n' "$R$ESP"; return 0; }
	if [ -n "$R" ]; then
		local d
		for d in /efi /boot /boot/efi; do
			[ -d "$R$d/loader" ] && { printf '%s\n' "$R$d"; return 0; }
		done
		return 1
	fi
	command -v bootctl >/dev/null || return 1
	bootctl --print-esp-path 2>/dev/null
}

set_loader_timeout() {
	local esp f tmp
	if ! esp=$(find_esp) || [ -z "$esp" ]; then
		warn "partition EFI de systemd-boot introuvable (--esp DIR) : délai du menu pas réglé"
		return 0
	fi
	f="$esp/loader/loader.conf"
	if [ ! -d "$esp/loader" ]; then
		warn "$esp/loader absent (systemd-boot pas installé ? M0 : build_rago_kernel.sh bootloader) : délai pas réglé"
		return 0
	fi
	if [ "$(rago_loader_conf_get "$f" timeout)" = 0 ]; then
		log "loader.conf : timeout 0 déjà en place"
		return 0
	fi
	if [ -f "$f" ] && [ ! -e "$f.rago-m6.orig" ]; then run cp -p "$f" "$f.rago-m6.orig"; fi
	if [ "$dry_run" = 1 ]; then printf '[dry-run] %s : timeout 0\n' "$f"; return 0; fi
	tmp=$(mktemp "$esp/loader/.loader.conf.XXXXXX")
	rago_loader_conf_set "$f" timeout 0 > "$tmp"
	sync "$tmp" 2>/dev/null || sync
	mv -f "$tmp" "$f"
	log "loader.conf : timeout 0 (menu : tenir Espace au démarrage ; copie d'origine : loader.conf.rago-m6.orig)"
}

step_install() {
	need_root install
	command -v python3 >/dev/null || [ -n "$R" ] || die "python3 absent (rago_switch.py)"
	[ -e "$R$LIBEXEC/rago_library.py" ] || [ "$dry_run" = 1 ] ||
		die "$LIBEXEC/rago_library.py absent : installer d'abord M7 (host/setup_library.sh install)"
	run install -d -m 0755 "$R$LIBEXEC" "$R/usr/bin" "$R/usr/lib/systemd/system-sleep"
	run install -d -m 0700 "$R$STATE_DIR"
	run install -m 0755 "$repo/host/bin/rago-switch-to-windows.sh" "$R$LIBEXEC/rago-switch-to-windows.sh"
	run install -m 0755 "$repo/host/lib/rago_switch.py" "$R$LIBEXEC/rago_switch.py"
	run ln -sfn "$LIBEXEC/rago-switch-to-windows.sh" "$R$BIN_LINK"
	run install -Dm 0644 "$repo/host/systemd/$UNIT" "$R$UNIT_DST"
	run install -m 0755 "$repo/host/systemd/system-sleep/rago-switch" "$R$HOOK_DST"
	if [ -e "$R$CONF_DST" ]; then
		log "$CONF_DST existe : gardé tel quel"
	else
		run install -Dm 0644 "$repo/host/rago-switch.conf" "$R$CONF_DST"
	fi
	if [ -n "$R" ]; then
		run install -d -m 0755 "$R/etc/systemd/system/multi-user.target.wants"
		run ln -sfn "$UNIT_DST" "$R/etc/systemd/system/multi-user.target.wants/$UNIT"
	else
		run systemctl daemon-reload
		run systemctl enable "$UNIT"
	fi
	[ "$keep_timeout" = 1 ] || set_loader_timeout
	if [ -z "$R" ]; then
		command -v efibootmgr >/dev/null || warn "efibootmgr absent (pacman -S --needed efibootmgr) : BootNext impossible"
		[ -e /usr/lib/systemd/system/run-rago-comm.mount ] || warn "RAGO-COMM (M5) pas installée : host/setup_windows_security.sh install"
		[ -x /usr/bin/rago-profiled ] || warn "rago-profiled (M14) absent : régler RAGO_SWITCH_PROFILED=none pour basculer sans profil de sécurité"
	fi
	log "rago-switch installé (rago-switch --help ; état : sudo rago-switch check)"
}

step_uninstall() {
	need_root uninstall
	if [ -n "$R" ]; then
		run rm -f "$R/etc/systemd/system/multi-user.target.wants/$UNIT"
	else
		run systemctl disable "$UNIT" || true
	fi
	run rm -f "$R$LIBEXEC/rago-switch-to-windows.sh" "$R$LIBEXEC/rago_switch.py" "$R$BIN_LINK" "$R$UNIT_DST" "$R$HOOK_DST" \
		"$R/run/systemd/sleep.conf.d/90-rago-switch.conf"
	[ -n "$R" ] || run systemctl daemon-reload
	log "retiré. Gardés : $CONF_DST, $STATE_DIR (historique), loader.conf (copie d'origine : loader.conf.rago-m6.orig)"
}

step_check() {
	local bad=0 f
	for f in "$LIBEXEC/rago-switch-to-windows.sh" "$LIBEXEC/rago_switch.py" "$LIBEXEC/rago_library.py" "$UNIT_DST" "$HOOK_DST" "$BIN_LINK"; do
		# Un lien absolu (/usr/bin/rago-switch) se résout hors de la fausse
		# racine : sous --root, on suit sa cible à l'intérieur de $R.
		if [ -e "$R$f" ] || { [ -n "$R" ] && [ -L "$R$f" ] && [ -e "$R$(readlink "$R$f")" ]; }; then printf '  OK      %s\n' "$f"; else printf '  MANQUE  %s\n' "$f"; bad=1; fi
	done
	local esp
	if esp=$(find_esp) && [ -n "$esp" ]; then
		if [ "$(rago_loader_conf_get "$esp/loader/loader.conf" timeout)" = 0 ]; then
			printf '  OK      %s : timeout 0\n' "$esp/loader/loader.conf"
		else
			printf '  NOTE    %s : délai du menu différent de 0 (menu visible à chaque retour)\n' "$esp/loader/loader.conf"
		fi
	fi
	if [ -n "$R" ]; then
		printf '  --      firmware, hibernation, RAGO-COMM : non vérifiés sous une fausse racine\n'
		return "$bad"
	fi
	if [ -x "$LIBEXEC/rago-switch-to-windows.sh" ]; then "$LIBEXEC/rago-switch-to-windows.sh" check || bad=1; fi
	return "$bad"
}

case "$cmd" in
install) step_install ;;
uninstall) step_uninstall ;;
check) step_check ;;
"") sed -n '3,40p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
*) die "commande inconnue : $cmd (install | uninstall | check)" ;;
esac
