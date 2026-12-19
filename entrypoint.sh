#!/bin/sh
# The data folder is a bind mount that Docker may create as root: hand it to the app user, then drop root.
set -e
mkdir -p /data
[ "$(stat -c %u /data)" = "1000" ] || chown -R 1000:1000 /data
exec setpriv --reuid=1000 --regid=1000 --init-groups "$@"
