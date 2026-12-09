"""Entrypoint code of Speaker Labels (bashcut.speaker-labels), started by bin/provider. The protocol is in
bashcut_plugin.py and the work in handlers.py and speakers.py."""
import os
import sys

# Bytecode next to the plugin would change its files, and BashCut would ask for Trust again.
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bashcut_plugin  # noqa: E402
import handlers  # noqa: E402

if __name__ == "__main__":
    bashcut_plugin.run(handlers.handle)
