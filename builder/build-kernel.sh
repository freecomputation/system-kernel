#!/bin/bash
# Called as the unprivileged builder by the isolated K0 task.
test "$(id -un)" = builder || exit 1
test "$(cat /sys/block/vda/serial)" = trinity-workspace || exit 1
set -eu
export KBUILD_BUILD_USER=trinity
export KBUILD_BUILD_HOST=forge
export SOURCE_DATE_EPOCH=$(date -u -d "$(dpkg-parsechangelog -l debian.master/changelog -S Date)" +%s)
export KBUILD_BUILD_TIMESTAMP="$(date -u -d "@$SOURCE_DATE_EPOCH")"
if ! test -e ../prepared; then
    fakeroot debian/rules clean
    touch ../prepared
fi
if ! test -e ../headers-ready; then
    fakeroot debian/rules do_tools=false binary-headers
    touch ../headers-ready
    sync
fi
fakeroot debian/rules do_tools=false binary-generic
