<div align="center">

# system-kernel

**Independent kernel research for [Trinity](https://github.com/freecomputation/trinity)**

[Linux-libre](control/linux-libre.json) · [Ecne](control/ecne.json) · [Source study](docs/study.md) · [Experiments](docs/experiments.md) · [Build inputs](control/build.lock)

</div>

**GNU Linux-libre is the source control.** Unchanged kernels keep their
upstream version. The first deliberate change to the source or effective
kernel configuration starts **system-kernel v0.1**. Always record the parent
Linux-libre release and its digest.

We keep a second reference for Trinity. Trisquel's distribution kernel,
**K0**, includes distribution patches. It gives us a known comparison for
packaging, compatibility and recovery.

| Reference | Current state |
| --- | --- |
| [GNU Linux-libre](https://www.fsfla.org/ikiwiki/selibre/linux-libre/) | `7.4-gnu` study target · archive verification pending |
| `system-kernel` | [No local patches](patches/series) · v0.1 reserved |
| Trisquel 12 Ecne · amd64 | `linux` · `6.8.0-155.155trisquel39` |
| K0 distribution release | `6.8.0-155-generic` · build and boot evidence pending |

## Start here

Python 3 on GNU/Linux is sufficient to explore the records and run the tests.
No kernel checkout, network access or administrator privileges are needed.

```sh
make check
./system-kernel show
```

If you already have Trinity's verified Ecne depot next to this checkout,
run `make verify` to compare the two source files and 191 package inputs.
Run `make map` to count files and bytes by subsystem inside the archive.
Both commands read the depot in place. A matching hash establishes that
the inputs agree with this record. See [provenance and setup](docs/study.md)
for the signed archive checks.

Use `./system-kernel show --json` for a machine-readable control record.
`./system-kernel audit ../trinity/build/depot --json` checks all 193 K0
inputs and groups missing, mismatched and unreadable files. It prints no
local paths. A complete match covers input bytes only.

## Run an experiment

To compare both sources and effective configurations together, run

```sh
./system-kernel compare control.tar.xz control.config candidate.tar.xz candidate.config --json
```

A comparison exits 0 for equal inputs after normalization, 1 for observed
differences and 2 for an input error. It leaves the parent version and the
reserved first local version untouched.

- Compare two source archives with `system-kernel sources`. See added, removed
  and changed files by subsystem without unpacking either tree to disk.
- Compare two resolved kernel configurations with `system-kernel config`. A
  module, a disabled option and an absent symbol are distinct. Private
  values stay out of the report.
- Compare repeated trials with `system-kernel measure`. The report gives the
  count, median, range and change for each metric. Keep guest and hardware
  observations in separate files.
- Follow the [experiment guide](docs/experiments.md) for the first local
  patch, review and return to the control.

## Project boundary

This project maintains the kernel reference, [guest recipes](builder/), patches and
experiments. Trinity selects an exact `system-kernel` revision and owns guest orchestration,
distribution integration, boot and recovery. Trinity's workstation installer
handles the desktop transition. No command in this study tool installs a
kernel, changes the boot menu or selects a default.

The project tools and imported Trinity recipes use the existing [GNU AGPL
v3](LICENSE). Kernel sources remain external and retain their own licenses.
Keep all original source notices when preparing a change.

## Trinity projects

[trinity](https://github.com/freecomputation/trinity) · [workstation-installer](https://github.com/freecomputation/workstation-installer) · [desktop-terminal](https://github.com/freecomputation/desktop-terminal) · **system-kernel** · [system-coordinator](https://github.com/freecomputation/system-coordinator) · [security-guardian](https://github.com/freecomputation/security-guardian)
