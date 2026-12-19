#!/usr/bin/python3 -I
# SPDX-License-Identifier: GPL-2.0
#
# Rago OS — Fast OS Switch (module M6), côté Linux : logique de
# host/bin/rago-switch-to-windows.sh (installée dans /usr/lib/rago/rago_switch.py).
#
# Bascule bare-metal vers le micro-Windows (M5) pour un jeu à anti-triche strict,
# puis retour dans Rago. Pas de VM, aucune dissimulation : le micro-Windows est un
# vrai Windows démarré par le firmware, avec ses protections officielles.
#
# Design asymétrique :
#   - seul Linux garde un état. Le firmware démarre Windows UNE fois par BootNext
#     (variable EFI à usage unique, consommée par le firmware) ; l'ordre de
#     démarrage n'est jamais changé. Windows démarre à froid, lance le jeu, puis
#     redémarre (shutdown /r) : le firmware reprend son ordre normal, donc
#     systemd-boot et Linux. Un redémarrage inattendu de Windows (écran bleu,
#     coupure) retombe aussi sur Linux ;
#   - BootNext plutôt que l'entrée à usage unique de systemd-boot
#     (LoaderEntryOneShot) : M4 s'en sert pour ses essais de mise à jour et pour
#     reprendre une hibernation sur la bonne entrée ; avec BootNext, les deux ne
#     se marchent plus dessus (choix de Claude, à valider : note M6 du vault).
#
# Deux modes :
#   - rapide   : session légère (seulement le lanceur Rago, Steam, gamescope...) :
#                pas d'hibernation, Linux redémarre vers Windows et démarre à froid
#                au retour ;
#   - preserve : session chargée : hibernation de Linux sur le swap chiffré (M3)
#                avec HibernateMode=reboot (l'image écrite, la machine redémarre
#                au lieu de s'éteindre, donc vers Windows par BootNext) ; au retour,
#                systemd-boot démarre Linux qui reprend la session.
#   - auto (défaut) : rapide si la session est légère, sinon preserve si
#                l'hibernation est prête, sinon refus (rien n'est perdu sans
#                accord : --mode rapide --yes).
#
# Échanges avec Windows : RAGO-COMM (FAT32, M5), montée seulement le temps
# d'écrire, jamais pendant que Windows tourne :
#   switch/request.json  (Linux -> Windows) le jeu, le mode, les délais, un nonce
#   switch/frame.png     (Linux -> Windows) dernière image de Rago, affichée en
#                        plein écran par le shell de M6 jusqu'à ce que le jeu
#                        s'ouvre (continuité visuelle ; le splash UEFI est M8)
#   switch/result.json   (Windows -> Linux) ce qui s'est passé, avec les heures
# Le lancement passe par une requête « launch » de M7 (library/requests), prise
# par l'agent Windows dans la session du joueur, avec le client officiel.
#
# Codes de sortie : 0 fait ; 1 erreur ; 2 entrée refusée ; 3 bascule refusée
# (précondition non remplie : rien n'a été changé).

import fcntl
import importlib.util
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("rago_library", os.path.join(HERE, "rago_library.py"))
rl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rl)

CONF_DEFAULT = "/etc/rago/rago-switch.conf"
DEFAULTS = {
    # Entrée du firmware du micro-Windows : numéro Boot#### en hexadécimal
    # (ex. 0003), ou auto : la seule entrée « bootmgfw.efi » (sur la partition
    # RAGO_SWITCH_WINDOWS_ESP_PARTUUID si elle est donnée). Plusieurs Windows
    # (celui du joueur + le micro-Windows) sans réglage : refus.
    "RAGO_SWITCH_WINDOWS_ENTRY": "auto",
    "RAGO_SWITCH_WINDOWS_ESP_PARTUUID": "",
    "RAGO_SWITCH_DEFAULT_MODE": "auto",
    # Processus (nom court du noyau, /proc/PID/comm) d'une session « légère ».
    "RAGO_SWITCH_LIGHT_ALLOW": ",".join((
        "systemd", "(sd-pam)", "dbus-daemon", "dbus-broker", "dbus-broker-lau", "pipewire",
        "pipewire-pulse", "wireplumber", "gamescope", "gamescope-wl", "gamescopereaper", "Xwayland",
        "steam", "steamwebhelper", "steam-runtime-l", "srt-logger", "reaper", "pressure-vessel",
        "rago-ui", "rago-session.sh", "rago-launch.sh", "gamemoded", "mangohud", "xdg-desktop-por",
        "xdg-document-po", "xdg-permission-", "at-spi-bus-laun", "at-spi2-registr", "gvfsd",
        "gvfsd-fuse", "gnome-keyring-d", "kwalletd6", "ksecretd", "ssh-agent", "gpg-agent",
        "sshd", "sshd-session", "bash", "sh", "zsh", "sudo", "rago-switch", "python3")),
    # Délais transmis au shell Windows (secondes).
    "RAGO_SWITCH_GAME_START_TIMEOUT": "900",
    "RAGO_SWITCH_GAME_EXIT_GRACE": "20",
    # Démarrages de Windows permis pour une bascule (profil de sécurité, Vanguard).
    "RAGO_SWITCH_MAX_WINDOWS_BOOTS": "3",
    "RAGO_SWITCH_STATE_DIR": "/var/lib/rago/switch",
    "RAGO_SWITCH_SLEEP_DROPIN": "/run/systemd/sleep.conf.d/90-rago-switch.conf",
    "RAGO_SWITCH_PROFILE_DIRS": "/etc/rago/profiles:/usr/share/rago/profiles",
    "RAGO_SWITCH_EFIBOOTMGR": "/usr/bin/efibootmgr",
    "RAGO_SWITCH_SYSTEMCTL": "/usr/bin/systemctl",
    # none : étape sautée (module absent, ou tests).
    "RAGO_SWITCH_PROFILED": "/usr/bin/rago-profiled",
    "RAGO_SWITCH_LIBRARY": "/usr/bin/rago-library",
    # Racine des pseudo-systèmes de fichiers (/proc, /sys) : tests seulement.
    "RAGO_SWITCH_SYSROOT": "/",
}
MODES = ("auto", "rapide", "preserve")
LAUNCHERS = rl.LAUNCHERS
PROFILE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
EXE_RE = re.compile(r"^[A-Za-z0-9 ._()+-]{1,96}\.exe$")
ENTRY_RE = re.compile(r"^[0-9A-Fa-f]{4}$")
PARTUUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
BOOTMGFW = "\\efi\\microsoft\\boot\\bootmgfw.efi"
MAX_FRAME = 8 * 1024 * 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
CMD_TIMEOUT = 60
WRITER = "rago-switch (M6)"


class Refused(Exception):
    """Entrée refusée (code 2)."""


class Blocked(Exception):
    """Bascule refusée : précondition non remplie, rien n'a été changé (code 3)."""


class Failed(Exception):
    """Erreur d'exécution (code 1)."""


def log(msg):
    print(msg, file=sys.stderr)


def utc_now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# --- réglages -------------------------------------------------------------------------------

def load_conf(path):
    conf = dict(DEFAULTS)
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return conf
    if st.st_uid not in (0, os.geteuid()) or st.st_mode & 0o022:
        raise Failed(f"{path} doit appartenir à root et ne pas être modifiable par le groupe ou les autres")
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                raise Failed(f"{path}:{n} : ligne sans « = »")
            k, v = (x.strip() for x in line.split("=", 1))
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            if k not in DEFAULTS:
                raise Failed(f"{path}:{n} : réglage inconnu {k}")
            conf[k] = v
    if conf["RAGO_SWITCH_DEFAULT_MODE"] not in MODES:
        raise Failed("RAGO_SWITCH_DEFAULT_MODE doit valoir auto, rapide ou preserve")
    e = conf["RAGO_SWITCH_WINDOWS_ENTRY"]
    if e != "auto" and not ENTRY_RE.match(e):
        raise Failed("RAGO_SWITCH_WINDOWS_ENTRY doit valoir auto ou un numéro Boot#### (4 chiffres hexadécimaux)")
    p = conf["RAGO_SWITCH_WINDOWS_ESP_PARTUUID"].lower()
    if p and not PARTUUID_RE.match(p):
        raise Failed("RAGO_SWITCH_WINDOWS_ESP_PARTUUID : PARTUUID invalide")
    conf["RAGO_SWITCH_WINDOWS_ESP_PARTUUID"] = p
    for k in ("RAGO_SWITCH_GAME_START_TIMEOUT", "RAGO_SWITCH_GAME_EXIT_GRACE", "RAGO_SWITCH_MAX_WINDOWS_BOOTS"):
        if not conf[k].isdigit() or int(conf[k]) < 1:
            raise Failed(f"{k} doit être un entier positif")
    for k in ("RAGO_SWITCH_STATE_DIR", "RAGO_SWITCH_SLEEP_DROPIN", "RAGO_SWITCH_SYSROOT"):
        if not os.path.isabs(conf[k]):
            raise Failed(f"{k} doit être un chemin absolu")
    return conf


def sys_path(conf, *parts):
    return os.path.join(conf["RAGO_SWITCH_SYSROOT"], *parts)


def read_text(path, default=None):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return default


def run(cmd, timeout=CMD_TIMEOUT, stdin=None):
    """(code, sortie, erreurs) ; Failed si le programme manque ou dépasse le délai."""
    try:
        r = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=timeout,
                           stdin=None if stdin is not None else subprocess.DEVNULL)
    except FileNotFoundError:
        raise Failed(f"{cmd[0]} introuvable")
    except subprocess.TimeoutExpired:
        raise Failed(f"{os.path.basename(cmd[0])} : délai de {timeout} s dépassé")
    return r.returncode, r.stdout, r.stderr


def last_line(*texts):
    for t in texts:
        lines = [x for x in (t or "").strip().splitlines() if x.strip()]
        if lines:
            return lines[-1].strip()
    return ""


# --- entrées du firmware (efibootmgr) --------------------------------------------------------

def parse_efibootmgr(text):
    """{'current', 'next', 'order', 'entries': {num: {'label', 'active', 'partuuid', 'path'}}}."""
    out = {"current": None, "next": None, "order": [], "entries": {}}
    for line in text.splitlines():
        m = re.match(r"^BootCurrent:\s*([0-9A-Fa-f]{4})", line)
        if m:
            out["current"] = m.group(1).upper()
            continue
        m = re.match(r"^BootNext:\s*([0-9A-Fa-f]{4})", line)
        if m:
            out["next"] = m.group(1).upper()
            continue
        m = re.match(r"^BootOrder:\s*(.*)$", line)
        if m:
            out["order"] = [x.upper() for x in re.findall(r"[0-9A-Fa-f]{4}", m.group(1))]
            continue
        m = re.match(r"^Boot([0-9A-Fa-f]{4})(\*?)\s+(.*)$", line)
        if not m:
            continue
        rest = m.group(3)
        # efibootmgr sépare le nom du chemin par une tabulation (versions 17 et 18).
        label, _, dev = rest.partition("\t")
        pu = re.search(r"HD\([0-9]+,GPT,([0-9A-Fa-f-]{36})", dev)
        path = None
        pm = re.search(r"(\\[^\s)]*\.efi)", dev, re.I)
        if pm:
            path = pm.group(1)
        out["entries"][m.group(1).upper()] = {
            "label": label.strip(), "active": m.group(2) == "*",
            "partuuid": pu.group(1).lower() if pu else None, "path": path,
        }
    return out


def efi_state(conf):
    code, out, err = run([conf["RAGO_SWITCH_EFIBOOTMGR"], "-v"])
    if code != 0:
        raise Failed(f"efibootmgr -v : code {code} ({last_line(err, out)}) — système démarré en UEFI ?")
    return parse_efibootmgr(out)


def windows_entries(state):
    return {n: e for n, e in state["entries"].items()
            if e["path"] and e["path"].lower() == BOOTMGFW}


def in_sysroot(conf, path):
    root = conf["RAGO_SWITCH_SYSROOT"]
    if root == "/" or path.startswith(root.rstrip("/") + "/"):
        return path
    return os.path.join(root, path.lstrip("/"))


def disk_of(conf, dev):
    """Nom du disque (sda, nvme0n1…) qui porte le périphérique dev, ou None."""
    p = in_sysroot(conf, dev)
    if not os.path.exists(p):
        return None
    name = os.path.basename(os.path.realpath(p))
    node = os.path.realpath(sys_path(conf, "sys", "class", "block", name))
    if not os.path.isdir(node):
        return None
    if os.path.exists(os.path.join(node, "partition")):
        return os.path.basename(os.path.dirname(node))
    return name


def comm_device(conf):
    cc = rl.load_conf(os.environ.get("RAGO_COMM_CONF", rl.CONF_DEFAULT))
    return cc["RAGO_COMM_DEVICE"]


def resolve_windows_entry(conf, state):
    """Numéro Boot#### du micro-Windows ; Blocked si absent ou ambigu.

    En auto, seul compte un Windows dont l'ESP est sur le disque de RAGO-COMM :
    un autre Windows (celui du joueur, sur un autre disque) n'est jamais pris,
    même s'il est le seul de la machine."""
    want = conf["RAGO_SWITCH_WINDOWS_ENTRY"]
    esp = conf["RAGO_SWITCH_WINDOWS_ESP_PARTUUID"]
    wins = windows_entries(state)
    if want != "auto":
        want = want.upper()
        e = state["entries"].get(want)
        if e is None:
            raise Blocked(f"entrée Boot{want} absente du firmware (RAGO_SWITCH_WINDOWS_ENTRY)")
        if want not in wins:
            raise Blocked(f"Boot{want} ({e['label']}) ne démarre pas \\EFI\\Microsoft\\Boot\\bootmgfw.efi : "
                          "ce n'est pas un Windows Boot Manager")
        if esp and e["partuuid"] != esp:
            raise Blocked(f"Boot{want} est sur la partition {e['partuuid']}, pas sur "
                          f"RAGO_SWITCH_WINDOWS_ESP_PARTUUID={esp}")
        return want
    if esp:
        wins = {n: e for n, e in wins.items() if e["partuuid"] == esp}
    elif wins:
        dev = comm_device(conf)
        disk = disk_of(conf, dev)
        if disk is None:
            raise Blocked(f"RAGO-COMM ({dev}) introuvable : sans elle, Rago ne sait pas quel Windows "
                          "est le micro-Windows et n'en prend aucun (micro-Windows pas installé ? M5). "
                          "Sinon régler RAGO_SWITCH_WINDOWS_ESP_PARTUUID dans /etc/rago/rago-switch.conf")
        others = {n: e for n, e in wins.items()
                  if not e["partuuid"] or disk_of(conf, "/dev/disk/by-partuuid/" + e["partuuid"]) != disk}
        wins = {n: e for n, e in wins.items() if n not in others}
        if not wins:
            names = ", ".join(f"Boot{n} ({e['label']})" for n, e in sorted(others.items()))
            raise Blocked(f"aucun Windows sur le disque de RAGO-COMM ({disk}) ; {names} est sur un autre "
                          "disque, sans doute le Windows du joueur : jamais pris d'office. "
                          "Régler RAGO_SWITCH_WINDOWS_ESP_PARTUUID si c'est bien le micro-Windows")
    if not wins:
        raise Blocked("aucune entrée « Windows Boot Manager » du micro-Windows dans le firmware"
                      + (f" sur la partition {esp}" if esp else "")
                      + " (micro-Windows pas installé ? M5, windows/README.md)")
    if len(wins) > 1:
        names = ", ".join(f"Boot{n} ({e['partuuid']})" for n, e in sorted(wins.items()))
        raise Blocked(f"plusieurs Windows dans le firmware : {names}. Rago ne choisit jamais à "
                      "l'aveugle (un autre Windows peut être celui du joueur) : régler "
                      "RAGO_SWITCH_WINDOWS_ENTRY ou RAGO_SWITCH_WINDOWS_ESP_PARTUUID dans "
                      "/etc/rago/rago-switch.conf")
    return next(iter(wins))


def set_bootnext(conf, entry):
    code, out, err = run([conf["RAGO_SWITCH_EFIBOOTMGR"], "--bootnext", entry])
    if code != 0:
        raise Failed(f"efibootmgr --bootnext {entry} : code {code} ({last_line(err, out)})")
    st = efi_state(conf)
    if st["next"] != entry:
        raise Failed(f"BootNext relu = {st['next']!r} au lieu de {entry} : le firmware ne l'a pas gardé")


def clear_bootnext(conf, only_if=None):
    """Efface BootNext s'il vaut `only_if` (ou s'il est posé, si only_if est None)."""
    st = efi_state(conf)
    if st["next"] is None or (only_if is not None and st["next"] != only_if):
        return False
    code, out, err = run([conf["RAGO_SWITCH_EFIBOOTMGR"], "--delete-bootnext"])
    if code != 0:
        raise Failed(f"efibootmgr --delete-bootnext : code {code} ({last_line(err, out)})")
    return True


# --- hibernation et session ---------------------------------------------------------------------

def meminfo(conf):
    out = {}
    for line in (read_text(sys_path(conf, "proc", "meminfo"), "") or "").splitlines():
        m = re.match(r"^(\w+):\s+(\d+)\s*kB", line)
        if m:
            out[m.group(1)] = int(m.group(2)) * 1024
    return out


def disk_swap_free(conf):
    """Octets libres sur les swaps disque (zram exclu : il ne survit pas à l'extinction)."""
    free = 0
    lines = (read_text(sys_path(conf, "proc", "swaps"), "") or "").splitlines()[1:]
    for line in lines:
        f = line.split()
        if len(f) < 4 or "zram" in f[0]:
            continue
        try:
            free += (int(f[2]) - int(f[3])) * 1024
        except ValueError:
            continue
    return free


def bracketed(text):
    m = re.search(r"\[([^\]]+)\]", text or "")
    return m.group(1) if m else None


def nvidia_status(conf):
    """None sans pilote NVIDIA propriétaire, sinon (ok, détail)."""
    if not os.path.isdir(sys_path(conf, "sys", "module", "nvidia")):
        return None
    params = read_text(sys_path(conf, "proc", "driver", "nvidia", "params"), "") or ""
    keep = re.search(r"^PreserveVideoMemoryAllocations:\s*1\s*$", params, re.M) is not None
    wants = sys_path(conf, "etc", "systemd", "system", "systemd-hibernate.service.wants", "nvidia-hibernate.service")
    svc = os.path.lexists(wants)
    if keep and svc:
        return (True, "pilote NVIDIA : mémoire vidéo sauvegardée à l'hibernation (nvidia-hibernate actif)")
    miss = []
    if not keep:
        miss.append("option NVreg_PreserveVideoMemoryAllocations=1 du module nvidia")
    if not svc:
        miss.append("nvidia-hibernate.service activé")
    return (False, "pilote NVIDIA sans " + " ni ".join(miss) + " : écran noir ou image cassée à la reprise")


def hibernation_status(conf):
    """(prêt, [raisons d'échec], [notes])."""
    bad, notes = [], []
    state = read_text(sys_path(conf, "sys", "power", "state"), "") or ""
    if "disk" not in state.split():
        bad.append("le noyau ne propose pas l'hibernation (/sys/power/state sans « disk »)")
    disk = read_text(sys_path(conf, "sys", "power", "disk"), "") or ""
    if "reboot" not in disk.replace("[", " ").replace("]", " ").split():
        bad.append("mode d'hibernation « reboot » absent de /sys/power/disk (il fait redémarrer vers Windows)")
    lock = bracketed(read_text(sys_path(conf, "sys", "kernel", "security", "lockdown"), ""))
    if lock in ("integrity", "confidentiality"):
        bad.append(f"noyau verrouillé (lockdown={lock}) : l'hibernation est interdite")
    resume = (read_text(sys_path(conf, "sys", "power", "resume"), "") or "").strip()
    cmdline = read_text(sys_path(conf, "proc", "cmdline"), "") or ""
    if resume in ("", "0:0") and not re.search(r"(^|\s)resume=\S+", cmdline):
        bad.append("aucun périphérique de reprise (resume= absent, /sys/power/resume = 0:0) : M3 install")
    mi = meminfo(conf)
    need = max(0, mi.get("MemTotal", 0) - mi.get("MemAvailable", 0))
    free = disk_swap_free(conf)
    if free <= 0:
        bad.append("aucun swap disque actif (le swap chiffré rago-swap de M3)")
    elif free < need:
        bad.append(f"swap disque libre {free // 2**20} Mio < mémoire utilisée {need // 2**20} Mio")
    else:
        notes.append(f"swap disque libre {free // 2**20} Mio, mémoire utilisée {need // 2**20} Mio")
    nv = nvidia_status(conf)
    if nv is not None:
        (notes if nv[0] else bad).append(nv[1])
    return (not bad, bad, notes)


def session_processes(conf):
    """[(pid, uid, comm)] des processus des comptes de joueurs (uid 1000 à 60000)."""
    out = []
    proc = sys_path(conf, "proc")
    try:
        pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return out
    for pid in pids:
        status = read_text(os.path.join(proc, pid, "status"))
        if status is None:
            continue
        m = re.search(r"^Uid:\s+(\d+)", status, re.M)
        if not m:
            continue
        uid = int(m.group(1))
        if not 1000 <= uid < 60000:
            continue
        comm = (read_text(os.path.join(proc, pid, "comm"), "") or "").strip()
        if comm:
            out.append((int(pid), uid, comm))
    return sorted(out)


def heavy_processes(conf):
    allow = {x.strip() for x in conf["RAGO_SWITCH_LIGHT_ALLOW"].split(",") if x.strip()}
    seen = {}
    for pid, uid, comm in session_processes(conf):
        if comm not in allow:
            seen.setdefault(comm, pid)
    return sorted(seen)


def decide_mode(conf, asked, yes):
    """(mode, [explications]) ; Blocked si aucun mode sûr."""
    ready, bad, notes = hibernation_status(conf)
    heavy = heavy_processes(conf)
    why = []
    if asked == "preserve":
        if not ready:
            raise Blocked("mode preserve impossible : " + " ; ".join(bad))
        return "preserve", ["mode preserve demandé"] + notes
    if asked == "rapide":
        if heavy and not yes:
            raise Blocked("mode rapide : la session sera fermée sans être gardée, et ces programmes "
                          "sont ouverts : " + ", ".join(heavy) + ". Relancer avec --yes pour accepter, "
                          "ou --mode preserve")
        return "rapide", ["mode rapide demandé"] + ([f"programmes fermés (accepté) : {', '.join(heavy)}"] if heavy else [])
    if not heavy:
        return "rapide", ["session légère (seulement le lanceur et ses services) : pas d'hibernation"]
    why.append("session chargée : " + ", ".join(heavy))
    if ready:
        return "preserve", why + ["hibernation prête"] + notes
    raise Blocked("session chargée (" + ", ".join(heavy) + ") et hibernation impossible ("
                  + " ; ".join(bad) + ") : fermer ces programmes, ou --mode rapide --yes")


# --- profil du jeu ----------------------------------------------------------------------------

def profile_exes(conf, pid):
    """Noms .exe de [match] exe du profil `pid` (premier dossier qui l'a)."""
    for d in conf["RAGO_SWITCH_PROFILE_DIRS"].split(":"):
        if not d:
            continue
        for ext in (".json", ".toml"):
            p = os.path.join(d, pid + ext)
            if not os.path.isfile(p):
                continue
            try:
                if ext == ".json":
                    with open(p, encoding="utf-8") as f:
                        data = json.load(f)
                else:
                    import tomllib
                    with open(p, "rb") as f:
                        data = tomllib.load(f)
            except (OSError, ValueError) as e:
                log(f"avertissement : profil {p} illisible ({e}) : noms d'exécutables non repris")
                return []
            exes = ((data.get("match") or {}).get("exe") or []) if isinstance(data, dict) else []
            return [x for x in exes if isinstance(x, str) and EXE_RE.match(x)]
    return []


# --- état local ---------------------------------------------------------------------------------

def state_path(conf, name):
    return os.path.join(conf["RAGO_SWITCH_STATE_DIR"], name)


def write_state(conf, name, obj):
    os.makedirs(conf["RAGO_SWITCH_STATE_DIR"], mode=0o700, exist_ok=True)
    rl.write_json(state_path(conf, name), obj)


def read_state(conf, name):
    r = rl.read_json(state_path(conf, name))
    if isinstance(r, dict) and "_erreur" in r:
        log(f"avertissement : {r['_erreur']}")
        return None
    return r


def append_history(conf, obj):
    os.makedirs(conf["RAGO_SWITCH_STATE_DIR"], mode=0o700, exist_ok=True)
    p = state_path(conf, "history.jsonl")
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, (json.dumps(obj, ensure_ascii=True, sort_keys=True) + "\n").encode("ascii"))
        os.fsync(fd)
    finally:
        os.close(fd)


class Lock:
    """Un seul switch à la fois (/run/rago/switch.lock, ou dans le dossier d'état)."""

    def __init__(self, conf):
        d = "/run/rago" if conf["RAGO_SWITCH_SYSROOT"] == "/" else conf["RAGO_SWITCH_STATE_DIR"]
        self.path = os.path.join(d, "switch.lock")
        self.fd = None

    def __enter__(self):
        os.makedirs(os.path.dirname(self.path), mode=0o755, exist_ok=True)
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(self.fd)
            raise Blocked("un switch est déjà en cours")
        return self

    def __exit__(self, *a):
        os.close(self.fd)
        return False


def write_sleep_dropin(conf):
    p = conf["RAGO_SWITCH_SLEEP_DROPIN"]
    os.makedirs(os.path.dirname(p), mode=0o755, exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("# Rago OS (M6) : posé par rago-switch le temps d'une bascule vers le micro-Windows,\n"
                "# retiré au retour. L'image écrite, la machine redémarre (vers Windows par BootNext).\n"
                "[Sleep]\nHibernateMode=reboot\n")
    os.chmod(tmp, 0o644)
    os.replace(tmp, p)


def remove_sleep_dropin(conf):
    try:
        os.remove(conf["RAGO_SWITCH_SLEEP_DROPIN"])
        return True
    except FileNotFoundError:
        return False


# --- étapes appelées --------------------------------------------------------------------------

def step_profiled(conf, pid):
    exe = conf["RAGO_SWITCH_PROFILED"]
    if exe == "none":
        return "profil de sécurité : étape sautée (RAGO_SWITCH_PROFILED=none)"
    code, out, err = run([exe, "prepare-switch", "--id", pid])
    if code == 0:
        return "profil de sécurité écrit dans RAGO-COMM (" + (last_line(err, out) or pid) + ")"
    if code == 3:
        raise Blocked("rago-profiled injoignable (démon arrêté ?) : le profil de sécurité du jeu ne "
                      "serait pas transmis à Windows")
    raise Blocked(f"rago-profiled prepare-switch --id {pid} : code {code} ({last_line(err, out)})")


def step_library_umount(conf):
    exe = conf["RAGO_SWITCH_LIBRARY"]
    if exe == "none":
        return "RAGO-LIB : étape sautée (RAGO_SWITCH_LIBRARY=none)"
    code, out, err = run([exe, "umount"], timeout=120)
    if code != 0:
        raise Blocked("RAGO-LIB n'a pas pu être démontée (" + last_line(err, out) + ") : jamais de "
                      "bascule avec la bibliothèque ouverte par Linux (fermer ce qui l'utilise)")
    return "RAGO-LIB démontée (ou déjà absente)"


def step_library_launch(conf, launcher, lid, name):
    exe = conf["RAGO_SWITCH_LIBRARY"]
    if exe == "none":
        return None
    cmd = [exe, "launch", launcher, lid] + (["--name", name] if name else [])
    code, out, err = run(cmd, timeout=60)
    if code != 0:
        raise Blocked(f"requête de lancement M7 refusée : code {code} ({last_line(err, out)})")
    return rl.build_request("launch", launcher, lid, name)["id"]


def read_frame(path):
    if path is None:
        return None
    try:
        st = os.stat(path)
    except OSError as e:
        raise Refused(f"--frame {path} : {e.strerror}")
    if st.st_size > MAX_FRAME:
        raise Refused(f"--frame : image trop grosse ({st.st_size} octets > {MAX_FRAME})")
    with open(path, "rb") as f:
        data = f.read(MAX_FRAME + 1)
    if not data.startswith(PNG_MAGIC):
        raise Refused("--frame : ce n'est pas une image PNG")
    return data


def write_comm_request(conf, req, frame):
    with rl.Comm(rl.load_conf(os.environ.get("RAGO_COMM_CONF", rl.CONF_DEFAULT))) as comm:
        rl.ensure_layout(comm)
        sw = comm.path("switch")
        os.makedirs(sw, mode=0o700, exist_ok=True)
        for old in ("result.json", "frame.png"):
            try:
                os.remove(os.path.join(sw, old))
            except FileNotFoundError:
                pass
        if frame is not None:
            fp = os.path.join(sw, "frame.png")
            fd = os.open(fp + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            try:
                os.write(fd, frame)
                os.fsync(fd)
            finally:
                os.close(fd)
            os.replace(fp + ".tmp", fp)
        rl.write_json(os.path.join(sw, "request.json"), req)


def read_and_clear_comm(conf, nonce):
    """Résultat écrit par Windows pour ce nonce (ou None), puis nettoyage de switch/."""
    with rl.Comm(rl.load_conf(os.environ.get("RAGO_COMM_CONF", rl.CONF_DEFAULT))) as comm:
        sw = comm.path("switch")
        res = rl.read_json(os.path.join(sw, "result.json"))
        req = rl.read_json(os.path.join(sw, "request.json"))
        if isinstance(req, dict) and req.get("nonce") == nonce:
            for n in ("request.json", "frame.png"):
                try:
                    os.remove(os.path.join(sw, n))
                except FileNotFoundError:
                    pass
            rl.fsync_dir(sw)
    if isinstance(res, dict) and res.get("nonce") == nonce:
        return res
    return None


# --- commandes ------------------------------------------------------------------------------------

def linux_boot_id(conf):
    return (read_text(sys_path(conf, "proc", "sys", "kernel", "random", "boot_id"), "") or "").strip() or None


def build_comm_request(conf, nonce, mode, pid, name, launcher, lid, exes, launch_req, has_frame):
    return {
        "schema": 1,
        "kind": "rago-switch-request",
        "nonce": nonce,
        "mode": mode,
        "written_at": utc_now(),
        "t_click": round(time.time(), 3),
        "writer": WRITER,
        "linux_boot_id": linux_boot_id(conf),
        "game": {
            "profile_id": pid, "name": name or pid, "launcher": launcher, "launcher_id": lid,
            "exe": exes, "launch_request_id": launch_req,
        },
        "frame": "switch/frame.png" if has_frame else None,
        "policy": {
            "game_start_timeout_s": int(conf["RAGO_SWITCH_GAME_START_TIMEOUT"]),
            "game_exit_grace_s": int(conf["RAGO_SWITCH_GAME_EXIT_GRACE"]),
            "max_windows_boots": int(conf["RAGO_SWITCH_MAX_WINDOWS_BOOTS"]),
            "return": "reboot",
        },
    }


def check_game_args(pid, launcher, lid, exes, name):
    if not PROFILE_ID_RE.match(pid or ""):
        raise Refused(f"--profile {pid!r} : identifiant de profil invalide (minuscules, chiffres, tirets)")
    if launcher not in LAUNCHERS:
        raise Refused(f"--launcher {launcher!r} : attendu {', '.join(LAUNCHERS)}")
    if not rl.ID_RULES[launcher].match(lid or ""):
        raise Refused(f"--id {lid!r} : identifiant invalide pour {launcher}")
    for x in exes:
        if not EXE_RE.match(x):
            raise Refused(f"--exe {x!r} : nom d'exécutable Windows attendu (sans dossier, finit par .exe)")
    if name is not None and (len(name) > rl.MAX_NAME or any(ord(c) < 32 for c in name)):
        raise Refused("--name : 120 caractères au plus, sans caractère de contrôle")


def cmd_go(conf, a):
    check_game_args(a["profile"], a["launcher"], a["id"], a["exe"], a["name"])
    frame = read_frame(a["frame"])
    asked = a["mode"] or conf["RAGO_SWITCH_DEFAULT_MODE"]
    if asked not in MODES:
        raise Refused(f"--mode {asked!r} : attendu {', '.join(MODES)}")
    with Lock(conf):
        if read_state(conf, "pending.json") is not None:
            raise Blocked("une bascule précédente n'est pas soldée : rago-switch status, puis rago-switch cancel")
        st = efi_state(conf)
        entry = resolve_windows_entry(conf, st)
        if st["next"] is not None and st["next"] != entry:
            raise Blocked(f"BootNext est déjà posé sur Boot{st['next']} (pas par Rago ?) : rien changé")
        mode, why = decide_mode(conf, asked, a["yes"])
        exes = list(dict.fromkeys(a["exe"] or profile_exes(conf, a["profile"])))
        plan = [f"Windows : Boot{entry} ({st['entries'][entry]['label']}, partition {st['entries'][entry]['partuuid']})",
                f"mode : {mode} — " + " ; ".join(why),
                "exécutables du jeu surveillés : " + (", ".join(exes) if exes else "aucun (repli par lanceur)")]
        if a["dry_run"]:
            for p in plan:
                print("[dry-run] " + p)
            print("[dry-run] rien n'a été écrit")
            return 0
        for p in plan:
            log(p)
        log(step_profiled(conf, a["profile"]))
        log(step_library_umount(conf))
        launch_req = step_library_launch(conf, a["launcher"], a["id"], a["name"])
        nonce = secrets.token_hex(16)
        req = build_comm_request(conf, nonce, mode, a["profile"], a["name"], a["launcher"], a["id"],
                                 exes, launch_req, frame is not None)
        write_comm_request(conf, req, frame)
        pending = {"schema": 1, "nonce": nonce, "mode": mode, "entry": entry, "t_click": req["t_click"],
                   "written_at": req["written_at"], "game": req["game"], "phase": "armed",
                   "linux_boot_id": req["linux_boot_id"]}
        write_state(conf, "pending.json", pending)
        try:
            set_bootnext(conf, entry)
            if mode == "preserve":
                write_sleep_dropin(conf)
        except Exception:
            undo_armed(conf, entry)
            raise
        log(f"BootNext = Boot{entry} : {'hibernation' if mode == 'preserve' else 'redémarrage'} vers le micro-Windows")
    # Hors du verrou : en mode preserve, systemctl hibernate ne rend la main
    # qu'après la reprise, et rago-switch-return.service prend alors le verrou.
    sys.stdout.flush()
    verb = "hibernate" if mode == "preserve" else "reboot"
    code, out, err = run([conf["RAGO_SWITCH_SYSTEMCTL"], verb], timeout=None)
    if code != 0:
        with Lock(conf):
            undo_armed(conf, entry)
        raise Failed(f"systemctl {verb} : code {code} ({last_line(err, out)}) ; bascule annulée "
                     "(BootNext effacé). Hibernation refusée par le garde de M7 ? "
                     "journalctl -u rago-library-sleep-guard")
    if mode == "preserve":
        print("retour du micro-Windows : session reprise")
    return 0


def undo_armed(conf, entry):
    """Annule une bascule armée qui n'a pas pu partir (Linux toujours en marche)."""
    try:
        clear_bootnext(conf, only_if=entry)
    except Failed as e:
        log(f"avertissement : {e} ; à effacer à la main : efibootmgr --delete-bootnext")
    remove_sleep_dropin(conf)
    p = read_state(conf, "pending.json")
    if p is not None:
        try:
            read_and_clear_comm(conf, p.get("nonce"))
        except (rl.Failed, OSError) as e:
            log(f"avertissement : RAGO-COMM pas nettoyée ({e})")
        p["phase"] = "cancelled"
        p["ended_at"] = utc_now()
        append_history(conf, p)
        os.remove(state_path(conf, "pending.json"))


def cmd_return(conf, how):
    """Au démarrage (boot) ou après la reprise (resume) : solder la bascule."""
    removed = remove_sleep_dropin(conf)
    with Lock(conf):
        p = read_state(conf, "pending.json")
        if p is None:
            if removed:
                log("réglage d'hibernation de M6 retiré (aucune bascule en attente)")
            return 0
        nonce = p.get("nonce")
        if how == "auto":
            # Même démarrage de Linux qu'au départ = reprise d'hibernation.
            bid = linux_boot_id(conf)
            how = "resume" if bid and bid == p.get("linux_boot_id") else "boot"
        try:
            still = clear_bootnext(conf, only_if=p.get("entry"))
        except Failed as e:
            log(f"avertissement : {e}")
            still = False
        try:
            res = read_and_clear_comm(conf, nonce)
        except (rl.Failed, OSError) as e:
            log(f"avertissement : RAGO-COMM illisible ({e}) : résultat de Windows perdu")
            res = None
        now = time.time()
        p.update({"phase": "returned", "returned_by": how, "t_back": round(now, 3), "ended_at": utc_now(),
                  "windows_never_started": bool(still), "windows_result": res})
        if p.get("t_click"):
            p["door_to_door_s"] = round(now - float(p["t_click"]), 1)
        append_history(conf, p)
        os.remove(state_path(conf, "pending.json"))
    if still:
        log("retour sans passage par Windows : BootNext était encore posé (firmware qui l'ignore ?)")
    elif res is None:
        log("retour du micro-Windows : pas de résultat écrit par Windows pour cette bascule")
    else:
        log(f"retour du micro-Windows : {res.get('state')} ({p.get('door_to_door_s')} s en tout)")
    return 0


def cmd_cancel(conf):
    with Lock(conf):
        p = read_state(conf, "pending.json")
        if p is None:
            remove_sleep_dropin(conf)
            print("aucune bascule en attente")
            return 0
        undo_armed(conf, p.get("entry"))
    print("bascule annulée : BootNext effacé, demande retirée de RAGO-COMM")
    return 0


def cmd_check(conf, as_json):
    out = {"windows_entry": None, "windows_error": None, "bootnext": None, "hibernation": {},
           "session_heavy": [], "auto_mode": None, "auto_error": None, "pending": read_state(conf, "pending.json"),
           "rago_comm_device": None, "sleep_dropin": os.path.exists(conf["RAGO_SWITCH_SLEEP_DROPIN"])}
    try:
        st = efi_state(conf)
        out["bootnext"] = st["next"]
        out["windows_entry"] = resolve_windows_entry(conf, st)
    except (Blocked, Failed) as e:
        out["windows_error"] = str(e)
    ready, bad, notes = hibernation_status(conf)
    out["hibernation"] = {"ready": ready, "problems": bad, "notes": notes}
    out["session_heavy"] = heavy_processes(conf)
    try:
        out["auto_mode"] = decide_mode(conf, "auto", False)[0]
    except Blocked as e:
        out["auto_error"] = str(e)
    cdev = comm_device(conf)
    out["rago_comm_device"] = cdev if os.path.exists(in_sysroot(conf, cdev)) else None
    ok = out["windows_entry"] is not None and out["rago_comm_device"] is not None and out["pending"] is None
    if as_json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if ok else 1
    def line(good, text):
        print(("  OK      " if good else "  ÉCHEC   ") + text)
    line(out["windows_entry"] is not None, f"micro-Windows : Boot{out['windows_entry']}" if out["windows_entry"] else out["windows_error"])
    line(out["rago_comm_device"] is not None, "RAGO-COMM : " + (out["rago_comm_device"] or f"{cdev} absente (M5)"))
    line(ready, "hibernation (mode preserve) : " + ("prête" if ready else " ; ".join(bad)))
    for n in notes:
        print("  note    " + n)
    print("  info    session : " + ("légère" if not out["session_heavy"] else "chargée (" + ", ".join(out["session_heavy"]) + ")"))
    print("  info    mode auto : " + (out["auto_mode"] or "refus — " + out["auto_error"]))
    if out["bootnext"]:
        print(f"  info    BootNext posé : Boot{out['bootnext']}")
    line(out["pending"] is None, "aucune bascule en attente" if out["pending"] is None else "bascule pas soldée (rago-switch status / cancel)")
    return 0 if ok else 1


def cmd_status(conf, as_json):
    hist = []
    try:
        with open(state_path(conf, "history.jsonl"), encoding="ascii") as f:
            for line in f:
                try:
                    hist.append(json.loads(line))
                except ValueError:
                    continue
    except FileNotFoundError:
        pass
    out = {"pending": read_state(conf, "pending.json"), "last": hist[-5:]}
    if as_json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    p = out["pending"]
    print("bascule en attente : " + ("aucune" if p is None else f"{p['game']['name']} ({p['mode']}, {p['written_at']})"))
    for h in reversed(out["last"]):
        r = h.get("windows_result") or {}
        print(f"  {h.get('written_at')}  {h.get('game', {}).get('name')}  {h.get('mode')}  {h.get('phase')}"
              f"  Windows : {r.get('state', '-')}  porte-à-porte : {h.get('door_to_door_s', '-')} s")
    return 0


USAGE = """usage :
  rago-switch go --profile ID --launcher steam|epic|riot --id ID_LANCEUR
                 [--name NOM] [--exe JEU.exe]... [--mode auto|rapide|preserve]
                 [--frame IMAGE.png] [--yes] [--dry-run]
                 bascule vers le micro-Windows et y lance le jeu
  rago-switch check [--json]    n'écrit rien : Windows trouvé, RAGO-COMM, hibernation, mode auto
  rago-switch status [--json]   bascule en attente et dernières bascules (heures, porte-à-porte)
  rago-switch cancel            annule une bascule armée qui n'est pas partie
  rago-switch __return auto|boot|resume   (interne : rago-switch-return.service)
Codes : 0 fait ; 1 erreur ; 2 entrée refusée ; 3 bascule refusée (rien changé)."""


def parse_go(args):
    a = {"profile": None, "launcher": None, "id": None, "name": None, "exe": [], "mode": None,
         "frame": None, "yes": False, "dry_run": False}
    opts = {"--profile": "profile", "--launcher": "launcher", "--id": "id", "--name": "name",
            "--mode": "mode", "--frame": "frame"}
    while args:
        x = args.pop(0)
        if x in opts:
            if not args:
                raise Refused(f"{x} attend une valeur")
            a[opts[x]] = args.pop(0)
        elif x == "--exe":
            if not args:
                raise Refused("--exe attend une valeur")
            a["exe"].append(args.pop(0))
        elif x == "--yes":
            a["yes"] = True
        elif x == "--dry-run":
            a["dry_run"] = True
        else:
            raise Refused(f"option inconnue : {x}")
    for k in ("profile", "launcher", "id"):
        if not a[k]:
            raise Refused(f"--{k} manque")
    return a


def main(argv, env):
    args = list(argv[1:])
    if not args or args[0] in ("-h", "--help"):
        print(USAGE, file=sys.stdout if args else sys.stderr)
        return 0 if args else 2
    try:
        conf = load_conf(env.get("RAGO_SWITCH_CONF", CONF_DEFAULT))
        cmd = args.pop(0)
        as_json = "--json" in args
        if as_json:
            args.remove("--json")
        if cmd == "go":
            return cmd_go(conf, parse_go(args))
        if cmd == "check" and not args:
            return cmd_check(conf, as_json)
        if cmd == "status" and not args:
            return cmd_status(conf, as_json)
        if cmd == "cancel" and not args:
            return cmd_cancel(conf)
        if cmd == "__return" and len(args) == 1 and args[0] in ("auto", "boot", "resume"):
            return cmd_return(conf, args[0])
        print(USAGE, file=sys.stderr)
        return 2
    except Refused as e:
        log(f"refusé : {e}")
        return 2
    except Blocked as e:
        log(f"bascule refusée : {e}")
        return 3
    except (Failed, rl.Failed) as e:
        log(f"erreur : {e}")
        return 1
    except rl.Refused as e:
        log(f"refusé : {e}")
        return 2
    except OSError as e:
        log(f"erreur : {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv, os.environ))
