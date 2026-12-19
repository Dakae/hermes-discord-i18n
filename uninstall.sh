#!/bin/sh
set -eu
cd -P "$(dirname "$0")"
exec ./install.sh --uninstall "$@"
