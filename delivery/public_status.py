"""Secret-free status that ordinary users may read, for the startup notice.

The folder is created by Enable-Notice.ps1 only. Without it nothing is written.
"""
from datetime import datetime, timezone
import json
from pathlib import Path

from common.notice import Probe
from delivery.state import atomic_json
from updates import VERSION


def status_path(data_dir):
    base = Path(data_dir).parent
    return base.parent / (base.name + '-Status') / 'status.json'


def _is_link(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


def publish(data_dir, state):
    try:
        target = status_path(data_dir)
        if not target.parent.is_dir() or _is_link(target.parent) or _is_link(target):
            return
        atomic_json(target, {'state': state, 'at': datetime.now(timezone.utc).isoformat(), 'version': VERSION})
    except Exception:
        pass  # Informational only; delivery never depends on it.


def delivery_probe(path, started_at, now):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        at = datetime.fromisoformat(data['at'])
        age = (now - at).total_seconds()
        return Probe(connected=data['state'] == 'ok' and at >= started_at and -5 <= age <= 60)
    except (OSError, ValueError, TypeError, KeyError):
        return Probe(connected=False)
