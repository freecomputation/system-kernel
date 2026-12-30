#!/bin/bash
# K0 has a private, disposable root. Never use the running host as that root.
set -euo pipefail
test "$(id -u)" = 0
test "$(cat /sys/block/vda/serial)" = trinity-workspace
test "$(cat /sys/block/vdc/serial)" = trinity-medium
test "$(cat /sys/block/vdc/ro)" = 1
cd /mnt
sha256sum --check --quiet --strict kernel.sha256
echo 'Trinity K0 builder launched'
df -h /
if ! test -f /media/ready; then
    test "$(cat /usr/sbin/policy-rc.d)" = "exit 101"
    mkdir -p /tmp/build-locales
    mount --bind /tmp/build-locales /var/lib/locales/supported.d
    trap 'umount /var/lib/locales/supported.d' EXIT
    if test -s /media/tools.log; then
        echo "Recovering interrupted configuration in guest"
        dpkg --configure -a > /media/recover.log 2>&1 || { tail -25 /media/recover.log; exit 1; }
    fi
    apt-get -o Dir::Etc::sourcelist=/dev/null -o Dir::Etc::sourceparts=- \
        -o Acquire::Retries=0 --no-remove --no-install-recommends -y \
        install /mnt/pkgs/*.deb >/media/tools.log 2>&1 ||
        { tail -30 /media/tools.log; exit 1; }
    umount /var/lib/locales/supported.d
    trap - EXIT
    test -z "$(dpkg --audit)"
    dpkg-query -W > /media/toolchain.tsv
    id builder >/dev/null 2>&1 || useradd --create-home --shell /bin/bash builder
    mkdir -p /home/builder/k0
    chown builder:builder /home/builder/k0
    touch /media/ready
fi
cd /home/builder/k0
if ! test -d linux; then
    tmp=$(runuser -u builder -- mktemp -d ./extract.XXXXXX)
    runuser -u builder -- tar --extract --xz --file /mnt/linux_6.8.0-155.155trisquel39.tar.xz -C "$tmp"
    mv "$tmp"/linux-* linux
    rmdir "$tmp"
fi
cd linux
test "$(dpkg-parsechangelog -l debian.master/changelog -S Version)" = '6.8.0-155.155trisquel39'
if test -f /media/kernel.log; then
    mv /media/kernel.log "/media/kernel-$(date +%s).log"
fi
echo "Trinity K0 compiling"
runuser -u builder -- env -i HOME=/home/builder PATH=/usr/bin:/bin:/usr/sbin:/sbin \
    LANG=C.UTF-8 DEB_BUILD_OPTIONS=parallel=2 /usr/bin/time -v bash /mnt/build-kernel.sh 2>&1 |
    tee /media/kernel.log | awk 'NR % 100 == 0 {print NR, $0; fflush()}' ||
    { tail -55 /media/kernel.log; exit 1; }
ls -lh ../*.deb
sha256sum ../*.deb >/media/kernel.sha256
echo 'Trinity K0 compiled'
