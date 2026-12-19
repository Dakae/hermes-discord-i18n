#!/bin/sh
set -eu
cd -P "$(dirname "$0")"
exec python3 -EsB setup_i18n.py "$@"
