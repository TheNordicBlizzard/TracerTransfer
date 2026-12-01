"""Support contact sent by the server, kept locally so it is known while offline."""
import json
import os
from pathlib import Path


def _clean(value):
    if not isinstance(value, str):
        return ''
    value = value.strip()
    return value if 1 <= len(value) <= 80 and value.isprintable() else ''


def load_contact(data_dir):
    try:
        data = json.loads((Path(data_dir) / 'support.json').read_text(encoding='utf-8'))
        return _clean(data.get('contact'))
    except (OSError, ValueError, AttributeError):
        return ''


def save_contact(data_dir, value):
    value = _clean(value)
    if not value or value == load_contact(data_dir):
        return
    target = Path(data_dir) / 'support.json'
    temp = target.with_suffix('.tmp')
    temp.write_text(json.dumps({'contact': value}), encoding='utf-8')
    os.replace(temp, target)
