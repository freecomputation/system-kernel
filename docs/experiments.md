# One kernel change at a time

## Versioning

The control keeps its GNU Linux-libre version. K0 keeps its Trisquel package version. Rebuilding
the same source, recording measurements or changing this tool does not
consume a project version. A different timestamp or binary hash alone cannot
identify a kernel change.

**system-kernel v0.1** begins with the first deliberate divergence in source or
effective kernel configuration. Keep both control records reproducible. Record the
candidate's local version, parent Linux-libre release and digest, ordered patches,
resolved configuration, build environment and package identifiers separately.
Retain the exact base even when the project version moves forward. A new upstream
reference advances the control independently.

## Branches and trials

Keep `main` current with reviewed tools, baselines and accepted changes.
Use a short-lived `study/<topic>` branch for each hypothesis. Preserve the
control revision and cite it in the study. Keep one purpose per patch and
record its upstream origin, affected subsystems, predicted result, cost,
testing and revert path. Put accepted patches in [series](../patches/series)
in application order. Keep configuration deltas distinct from source changes.
Complete the [kernel review](https://github.com/freecomputation/trinity/blob/main/docs/kernel.md)
before changing internals or boot behavior.

Compare two complete generated configurations from equivalent builds.

```sh
./system-kernel config build/k0-output/.config build/study-output/.config
```

The report is ordered by symbol. Values other than y, m and n appear as
`value` to keep local strings out of the summary. A `value -> value` row
means the underlying values differ. Check them locally. Use the
[kernel configuration tools](https://docs.kernel.org/kbuild/kconfig.html)
to inspect dependencies and new symbols. A difference is a finding to
explain before declaring a divergence intentional.

## Measurements

Use the same machine, power settings, memory, workload, software, compiler
and measurement boundaries. Record these conditions privately. Repeat
each measurement at least three times per kernel. Record one observation
per line. These figures are **synthetic**.

```text
guest login_ms 12000
guest login_ms 12300
guest login_ms 12100
```

Use `guest` or `hardware` and a positive integer. Pair the same metrics
across both files. Leave unavailable measures out of both and note them
in the study. Do not fill missing observations with zero.

| Metric | Measurement |
| --- | --- |
| `login_ms` | Cold power-on to usable greeter, in milliseconds |
| `idle_mib` | Memory in use after a fixed idle interval, in MiB |
| `launch_ms` | Same application start to usable window, in milliseconds |
| `resume_ms` | Wake request to usable desktop, in milliseconds |
| `power_mw` | Average power over the same interval, in milliwatts |

```sh
./system-kernel measure results/control.txt results/candidate.txt
```

The last column is candidate median minus control median in the original
units. Range and sample count matter. Keep raw logs and host details out
of Git. Record failed boots, degraded devices and missing tests separately.

## Integration

A candidate must coexist with the working Trisquel kernel, headers and
modules. Test a normal firmware and GRUB boot of both entries in an isolated
guest. Verify recovery, encrypted root, networking, graphics, input, sound,
suspend and `security-guardian`. A good timing result cannot compensate for lost protection
or an unbootable fallback. Distribution integration and any hardware trial
belong to Trinity. The first version number grants no installation authority.
