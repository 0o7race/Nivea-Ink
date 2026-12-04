"""Windowless Task Scheduler action. Keep the task alive for the launcher's lifetime."""
from contextlib import closing
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import subprocess
import sys

EVENTS = {
    b'NIVEA:waiting-wlan', b'NIVEA:child-started', b'NIVEA:stopped',
    b'NIVEA:port-in-use', b'NIVEA:wlan-changed', b'NIVEA:child-exited',
    b'NIVEA:pairing-unavailable', b'NIVEA:cli-unavailable', b'NIVEA:startup-failed',
}


def run(settings):
    root = Path(__file__).resolve().parent
    folder = settings.parent / 'logs'
    folder.mkdir(exist_ok=True, parents=True)
    with closing(RotatingFileHandler(folder / 'background.log', maxBytes=128 * 1024,
                                     backupCount=3, encoding='utf-8', delay=True)) as handler:
        logger = logging.getLogger('nivea.background')
        logger.setLevel(logging.INFO)
        handler.setFormatter(logging.Formatter('%(asctime)s %(message)s'))
        logger.addHandler(handler)
        try:
            logger.info('launcher-start')
            powershell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
            command = [str(powershell), '-NoLogo', '-NoProfile', '-NonInteractive',
                       '-File', str(root / 'Start-NiveaBridge.ps1'), '-Background', '-Settings', str(settings)]
            with subprocess.Popen(command, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW) as proc:
                for line in proc.stdout:
                    event = line.strip()
                    if event in EVENTS:
                        logger.info('%s', event[6:].decode('ascii'))
                code = proc.wait()
            logger.info('launcher-exit code=%d', code)
            return 1 if code else 0
        except OSError:
            logger.error('launcher-os-error')
            return 1
        finally:
            logger.removeHandler(handler)


if __name__ == '__main__':
    sys.exit(run(Path(sys.argv[1]).resolve()))
