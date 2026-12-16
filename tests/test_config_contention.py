"""Saving the configuration survives a concurrent reader, which makes Windows deny the swap."""
import threading

import pytest

from client import state
from client.state import Config, read_config, save_config


def test_save_waits_for_a_reader(tmp_path):
    save_config(tmp_path, Config(poll_seconds=1))
    reader = (tmp_path / 'config.json').open('rb')
    threading.Timer(.3, reader.close).start()
    save_config(tmp_path, Config(poll_seconds=2))
    assert read_config(tmp_path).poll_seconds == 2
    assert [p.name for p in tmp_path.iterdir()] == ['config.json']


def test_permanent_denial_is_reported_and_keeps_the_old_file(tmp_path, monkeypatch):
    save_config(tmp_path, Config(poll_seconds=1))
    monkeypatch.setattr(state.time, 'sleep', lambda _: None)
    with (tmp_path / 'config.json').open('rb'), pytest.raises(PermissionError):
        save_config(tmp_path, Config(poll_seconds=2))
    assert read_config(tmp_path).poll_seconds == 1
    assert [p.name for p in tmp_path.iterdir()] == ['config.json']
