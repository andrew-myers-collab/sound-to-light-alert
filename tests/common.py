"""Shared fixture: build the synthetic set once and cache every analysis."""
import atexit
import os
import shutil
import tempfile

from soundlight import cli, synth, wavio

_cache = {}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def folder():
    """Folder with the sample WAV files and bell_template.json (seed 1)."""
    if "dir" not in _cache:
        d = tempfile.mkdtemp(prefix="soundlight-test-")
        atexit.register(shutil.rmtree, d, True)
        _cache["dir"] = d
        _cache["tpl"] = cli.make_set(d, 1)
    return _cache["dir"]


def template():
    folder()
    return _cache["tpl"]


def path(name):
    return os.path.join(folder(), name)


def all_events(name):
    """All engine events of one sample file, with the learned template loaded."""
    key = ("ev", name)
    if key not in _cache:
        _cache[key] = cli.analyze(wavio.read(path(name)), [template()])
    return _cache[key]
