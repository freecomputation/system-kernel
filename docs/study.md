# Study GNU Linux-libre

The [upstream reference](../control/linux-libre.json) records the
[GNU Linux-libre project](https://www.fsfla.org/ikiwiki/selibre/linux-libre/).
Its 20 December 2026 announcement identifies 7.4-gnu. This is an initial
study target. The archive pin is deliberately unset until the exact release
and signature are independently verified. Keep the signing key's provenance
separate from the archive. No upstream archive is bundled here.

For two locally reviewed source archives with a single enclosing directory
each, compare the source independently of packaging timestamps.

```sh
./system-kernel sources build/upstream.tar.xz build/candidate.tar.xz
```

The tool reports both observed archive SHA-256 values. It compares relative
paths, regular file contents, executable bits and literal link targets. It
ignores directory metadata, owners and timestamps. Each side can have a
different enclosing directory. Links are never followed. Counts cannot tell
you whether a change is intended. Keep the upstream comparison separate from
Ecne's distribution patches. Comparing two different Linux-libre releases
will also show upstream changes.

## The Ecne build and recovery reference

K0 tracks **Trisquel's distribution build** of GNU Linux-libre. Follow the
[original input review](https://github.com/freecomputation/trinity/blob/1bc53d56aaa81bec1260df332c3e01c1712899570234b3b6110b9139f2c6bcbc/docs/inputs.md)
for the archive, signing fingerprints and release context. This is a dated
control. Check current support and security updates before proposing a new
deployment.

### Input record

[ecne.json](../control/ecne.json) names the Debian source descriptor and
source archive. [build.lock](../control/build.lock) contains every K or KL
row plus the image and squashfs bootstrap packages from the
[original lock](https://github.com/freecomputation/trinity/blob/1bc53d56aaa81bec1260df332c3e01c1712899570234b3b6110b9139f2c6bcbc/scribe/ecne.lock).
The signed ISO supplies the initial installed set. The source descriptor,
source archive and binary packages have distinct roles.

Use a private, disposable Ecne build environment. Keep the `trinity` and
`system-kernel` checkouts side by side. In Trinity, follow the
[preparation guide](https://github.com/freecomputation/trinity/blob/1bc53d56aaa81bec1260df332c3e01c1712899570234b3b6110b9139f2c6bcbc/docs/forge.md)
and run the following as a regular user. Only the first command downloads
anything. Omit it if the depot is complete.

```sh
./trinity-build fetch kernel
./trinity-build verify kernel
```

Stop if an input is unavailable or fails verification. Review the archive
records before changing a pin. Do not substitute a similarly named file.
Return to `system-kernel` to inspect the local bytes.

```sh
make verify
make map
```

Set `DEPOT=/path/to/depot` on the make command line for a different location.
The source map reads the verified archive as a [tar stream](https://docs.python.org/3/library/tarfile.html#tarfile.open)
and counts regular files under each top-level directory. It skips links.
Counts are logical source bytes and do not predict kernel size.

### Read the Ecne source

For a working tree, use a fresh private directory inside the isolated builder.
Use the verified source from the same depot. Keep other writers out of it.
The following creates a new directory and stops if it exists.

```sh
set -eu
umask 077
depot=../trinity/build/depot
./system-kernel verify "$depot"
mkdir -p build
mkdir build/k0
tar -xJf "$depot/linux_6.8.0-155.155trisquel39.tar.xz" -C build/k0 --strip-components=1
```

Start with `debian.master/changelog` and the distribution configuration.
Trace one topic through its code, configuration and tests. The scheduler
is under `kernel/sched`, memory management under `mm`, and power management
under `kernel/power` and the relevant device drivers. Keep this copy clean.
Use a separate copy for experiments and a separate output tree for each build.
Never add extracted source, generated files or local results to this repository.

### Build boundary

The [two recipes](../builder/) were imported byte for byte from
[Trinity's K0 guest](https://github.com/freecomputation/trinity/tree/1bc53d56aaa81bec1260df332c3e01c1712899570234b3b6110b9139f2c6bcbc/kernel).
Only the dedicated disposable guest may invoke them. They depend on its
specific drives, read-only inputs, build user and private checkpoints.
Never run either script on the host. For the unchanged build, use
`./trinity-build status` and then `./trinity-build run kernel` in Trinity.
Retain the prior job directory if a build was interrupted.

The tool reports 0 for success, 1 for source or configuration differences and 2
for invalid or unavailable input. A source match alone provides no evidence
of a successful build, a bootable package or active protection.
