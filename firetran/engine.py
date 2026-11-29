"""
The HFT engine (engine/run_fire.sh: the 14 variables of the pilot + eHabitat+), seen from
the app: is it installed, launch it for a fire, how is it going.

It needs GDAL, GRASS GIS and R (the environment of the eHabitat+ installer). On Windows
they run in WSL (Ubuntu), because the HFT model of eHabitat+ does not work natively
there; on macOS and Linux, directly. The engine keeps running if the app is closed:
it writes its progress in <fire>/engine_status.json and its messages in <fire>/engine.log.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
ENGINE_DIR = APP_DIR / 'engine'
WSL_DISTRO = os.environ.get('FIRETRAN_WSL_DISTRO', 'Ubuntu-24.04')
ON_WINDOWS = sys.platform.startswith('win')
# inside Linux/WSL: where the engine code and the eHabitat+ environment and code live
LINUX_CODE = '~/FIRETRAN_engine/code'
LINUX_EHABPY = '~/FIRETRAN_engine/ehabpy'
LINUX_ENV = '~/eHabitat/env'
EHABPY_FROM = '~/eHabitat/eHabpy'      # the copy of the eHabitat+ installer (pinned later)


def to_linux(path) -> str:
    """A Windows path as WSL sees it (C:\\x\\y -> /mnt/c/x/y)."""
    p = str(Path(path).resolve())
    if ON_WINDOWS and len(p) > 2 and p[1] == ':':
        return '/mnt/' + p[0].lower() + p[2:].replace('\\', '/')
    return p


def _bash(script: str, timeout: int = 120) -> subprocess.CompletedProcess:
    if ON_WINDOWS:
        cmd = ['wsl', '-d', WSL_DISTRO, '--', 'bash', '-lc', script]
        flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    else:
        cmd, flags = ['bash', '-lc', script], 0
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding='utf-8',
                          errors='replace', creationflags=flags)


def check() -> tuple[bool, str]:
    """(ready, message): is the engine available on this computer?"""
    if ON_WINDOWS and not shutil.which('wsl'):
        return False, ('The HFT engine needs WSL (Windows Subsystem for Linux) with Ubuntu on Windows. '
                       'Install it with: wsl --install -d Ubuntu-24.04')
    try:
        r = _bash(f'test -x {LINUX_ENV}/bin/python && test -x {LINUX_ENV}/bin/grass '
                  f'&& test -d {EHABPY_FROM}/segm_optim && echo OK', timeout=90)
    except Exception as e:                               # noqa: BLE001
        return False, f'The HFT engine could not be reached ({type(e).__name__}: {e}).'
    if 'OK' not in (r.stdout or ''):
        where = f'Ubuntu ({WSL_DISTRO}) in WSL' if ON_WINDOWS else 'this computer'
        return False, (f'The eHabitat+ environment (GDAL, GRASS GIS, R) is not installed in {where}. '
                       'Install eHabitat+ there (see the README).')
    return True, 'HFT engine ready' + (f' (Ubuntu in WSL)' if ON_WINDOWS else '')


def sync_code() -> None:
    """Copy engine/ (this version of the app) and the eHabitat+ code into the Linux side."""
    src = to_linux(ENGINE_DIR)
    r = _bash(f'mkdir -p {LINUX_CODE} && rsync -a --delete "{src}/" {LINUX_CODE}/ '
              f'&& sed -i "s/\\r$//" {LINUX_CODE}/run_fire.sh '
              f'&& (test -d {LINUX_EHABPY}/segm_optim || rsync -a --exclude results --exclude "inVars*" '
              f'--exclude .git {EHABPY_FROM}/ {LINUX_EHABPY}/) && echo OK', timeout=300)
    if 'OK' not in (r.stdout or ''):
        raise RuntimeError(f'the engine code could not be copied: {r.stderr[-500:]}')


def launch(fire_dir, steps: str = 'vars,hft') -> None:
    """Start the engine for a fire in the background (it outlives the app)."""
    fire_dir = Path(fire_dir)
    sync_code()
    st = fire_dir / 'engine_status.json'
    old = {}
    if st.exists():
        try:
            old = json.loads(st.read_text(encoding='utf-8'))
        except Exception:                                # noqa: BLE001
            old = {}
    keep = {k: old[k] for k in ('vars_done', 'vars_minutes') if k in old and 'vars' not in steps}
    st.write_text(json.dumps({'state': 'starting', 'step': steps, **keep}, indent=2), encoding='utf-8')
    fd = to_linux(fire_dir)
    script = (f'FIRETRAN_ENV={LINUX_ENV} FIRETRAN_EHABPY={LINUX_EHABPY} bash {LINUX_CODE}/run_fire.sh '
              f'--fire-dir "{fd}" --steps {steps} > "{fd}/engine.log" 2>&1')
    if ON_WINDOWS:
        # a detached wsl.exe that lives until the engine ends (closing the app does not stop it)
        flags = (getattr(subprocess, 'CREATE_NO_WINDOW', 0) | getattr(subprocess, 'DETACHED_PROCESS', 0)
                 | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0))
        subprocess.Popen(['wsl', '-d', WSL_DISTRO, '--', 'bash', '-lc', script],
                         creationflags=flags, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL)
    else:
        subprocess.Popen(['bash', '-lc', script], start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def status(fire_dir) -> dict:
    f = Path(fire_dir) / 'engine_status.json'
    if not f.exists():
        return {}
    try:
        return json.loads(f.read_text(encoding='utf-8'))
    except Exception:                                    # noqa: BLE001
        return {}


def log_tail(fire_dir, lines: int = 15) -> str:
    f = Path(fire_dir) / 'engine.log'
    if not f.exists():
        return ''
    text = f.read_text(encoding='utf-8', errors='replace').replace('\r', '\n')
    return '\n'.join([x for x in text.splitlines() if x.strip()][-lines:])


def results(fire_dir):
    """(info, hft array) of the HFTs of this fire, or (None, None)."""
    d = Path(fire_dir) / 'hft'
    if not ((d / 'hft.json').exists() and (d / 'hft.npz').exists()):
        return None, None
    import numpy as np
    return json.loads((d / 'hft.json').read_text(encoding='utf-8')), np.load(d / 'hft.npz')['hft']
