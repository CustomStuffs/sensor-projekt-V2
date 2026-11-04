"""Read and write config.json (the only user-editable file)."""

import json
import os

PATH = "config.json"


def load():
    with open(PATH) as f:
        return json.load(f)


def save(cfg):
    """Write via a temp file and rename, so a power cut never leaves half a config."""
    tmp = PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(cfg, f)
    os.rename(tmp, PATH)
