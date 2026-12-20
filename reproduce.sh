#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# A local package directory also works in Colab images without ensurepip.
py=""
for candidate in "${PYTHON:-python3.12}" python3 python3.13 python3.11; do
    if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys; sys.exit(not ((3,11) <= sys.version_info[:2] <= (3,13)))'; then
        py="$candidate"
        break
    fi
done
if [[ -z "$py" ]]; then echo "Python 3.11-3.13 is required" >&2; exit 1; fi
deps="$PWD/work/python-$("$py" -c 'import sys; print(sys.implementation.cache_tag)')"
mkdir -p "$deps"
if ! cmp -s requirements.txt "$deps/requirements.installed"; then
    "$py" -m pip install --quiet --disable-pip-version-check --upgrade --target "$deps" -r requirements.txt
    cp requirements.txt "$deps/requirements.installed"
fi
export XDG_CACHE_HOME="$PWD/work/cache"
export MPLCONFIGDIR="$PWD/work/matplotlib" MPLBACKEND=Agg PYTHONPATH="$deps" PYTHONNOUSERSITE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
exec "$py" -S pipeline.py
