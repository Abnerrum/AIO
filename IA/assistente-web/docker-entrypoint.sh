#!/bin/sh
set -eu

mkdir -p "${AIO_DATA_DIR:-/data}" "${CLAUDE_CONFIG_DIR:-/home/aio/.claude}"
chown -R aio:aio "${AIO_DATA_DIR:-/data}" "${CLAUDE_CONFIG_DIR:-/home/aio/.claude}"
exec gosu aio "$@"
