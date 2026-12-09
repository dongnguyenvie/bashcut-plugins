#!/bin/sh
# Runs a plugin's tests against its packaged archive instead of the source folder, so a file package.py leaves out
# fails here and not on users' Macs (#98, #99). The release workflow runs it after packaging, before publishing:
#
#     scripts/test-archive.sh <slug> dist/<id>-<version>.zip
#
# The archive is unpacked into a scratch copy of the repo layout (plugins/<slug>/ beside a copy of scripts/), the
# plugin's tests/ (never shipped) are copied next to the unpacked files, and the tests run there: they find the
# plugin from their own location, so they exercise exactly what ships. It also checks that the files plugin.json runs
# (entrypoint, probes, install commands) are in the archive and executable.
set -eu
slug="${1:?usage: test-archive.sh <slug> <archive.zip>}"
archive="${2:?usage: test-archive.sh <slug> <archive.zip>}"
root="$(cd "$(dirname "$0")/.." && pwd)"
case "$archive" in /*) ;; *) archive="$PWD/$archive" ;; esac
[ -f "$archive" ] || { echo "No archive at $archive" >&2; exit 1; }

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/unpacked" "$work/plugins"
cp -R "$root/scripts" "$work/scripts"
ditto -x -k "$archive" "$work/unpacked"
count="$(find "$work/unpacked" -mindepth 1 -maxdepth 1 ! -name __MACOSX | wc -l | tr -d ' ')"
if [ "$count" != 1 ]; then
    echo "$archive must hold exactly one top folder, found $count" >&2
    exit 1
fi
top="$(find "$work/unpacked" -mindepth 1 -maxdepth 1 ! -name __MACOSX)"
plugin="$work/plugins/$slug"
mv "$top" "$plugin"
echo "Testing $(basename "$archive") unpacked at $plugin"

python3 - "$plugin" <<'EOF'
import json, os, sys
plugin = sys.argv[1]
manifest = json.load(open(os.path.join(plugin, "plugin.json")))
paths = [("entrypoint", manifest.get("entrypoint"))]
for dependency in manifest.get("dependencies", []):
    paths.append((f'dependency {dependency.get("id")} probe', dependency.get("probe", {}).get("executable")))
    paths.append((f'dependency {dependency.get("id")} install',
                  (dependency.get("install") or {}).get("command", {}).get("executable")))
problems = []
for what, path in paths:
    # Bare names (sh, curl…) are found on PATH; paths are relative to the plugin folder.
    if not path or "/" not in path:
        continue
    full = os.path.join(plugin, path)
    if not os.path.isfile(full):
        problems.append(f"{what}: {path} is not in the archive")
    elif not os.access(full, os.X_OK):
        problems.append(f"{what}: {path} is not executable in the archive")
for problem in problems:
    print(f"::error::{problem}")
sys.exit(1 if problems else 0)
EOF

source="$root/plugins/$slug/tests"
if [ ! -d "$source" ]; then
    echo "plugins/$slug has no tests/; only the manifest's files were checked"
    exit 0
fi
if [ -e "$plugin/tests" ]; then
    echo "$archive ships a tests/ folder; package.py should leave it out" >&2
    exit 1
fi
cp -R "$source" "$plugin/tests"
if ls "$plugin"/tests/test_*.py >/dev/null 2>&1; then
    python3 -m unittest discover -s "$plugin/tests" -v
fi
if ls "$plugin"/tests/*.test.mjs >/dev/null 2>&1; then
    (cd "$plugin" && node --test tests/*.test.mjs)
fi
