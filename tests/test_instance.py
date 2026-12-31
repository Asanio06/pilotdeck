"""Verrou d'instance unique (POSIX : flock)."""

import pytest

from pilotdeck import instance


def test_single_instance_lock(monkeypatch, tmp_path):
    monkeypatch.setattr("pilotdeck.config.config_dir", lambda: tmp_path)
    instance.release_single_instance()
    assert instance.acquire_single_instance() is True
    first = instance._handle
    # deuxième « process » simulé : nouveau descripteur sur le même fichier
    instance._handle = None
    assert instance.acquire_single_instance() is False
    # on rend la main : libération du verrou
    instance._handle = first
    instance.release_single_instance()
    assert instance.acquire_single_instance() is True
    instance.release_single_instance()
