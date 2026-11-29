#!/bin/bash
# Runs engine/run_fire.py inside the eHabitat+ environment (GDAL, GRASS GIS, R), activated
# as conda/micromamba would do it: without that, GDAL cannot open the PROJ database.
#   bash run_fire.sh --fire-dir <fire folder> [--steps vars,hft]
# FIRETRAN_ENV: the environment (default ~/eHabitat/env, the one of the eHabitat+ installer).
set -o pipefail
ENV_DIR="${FIRETRAN_ENV:-$HOME/eHabitat/env}"
if [ ! -x "$ENV_DIR/bin/python" ]; then
	echo "ERROR: no environment with GDAL, GRASS GIS and R in $ENV_DIR (set FIRETRAN_ENV)" >&2
	exit 2
fi
export CONDA_PREFIX="$ENV_DIR" PATH="$ENV_DIR/bin:$PATH" PYTHONNOUSERSITE=1
export PROJ_DATA="$ENV_DIR/share/proj" GDAL_DATA="$ENV_DIR/share/gdal"
for f in "$ENV_DIR"/etc/conda/activate.d/*.sh; do
	[ -f "$f" ] && . "$f" >/dev/null 2>&1
done
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python "$HERE/run_fire.py" "$@"
