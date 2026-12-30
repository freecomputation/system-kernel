"""Pure comparisons for a Linux-libre study. No host probing or changes."""

import re


def parse_config(lines):
    """Compare effective settings, keeping absent symbols distinct from n."""
    symbols = {}
    for index, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
        disabled = line.startswith('# CONFIG_') and line.endswith(' is not set')
        if disabled:
            name, value = line[2:-11], 'n'
        elif line.startswith('#'):
            continue
        else:
            name, marker, value = line.partition('=')
            if not marker or not value:
                raise ValueError('invalid setting on line %d' % index)
        if not re.fullmatch(r'CONFIG_[a-zA-Z0-9_]+', name) or name in symbols:
            raise ValueError('invalid or repeated symbol on line %d' % index)
        symbols[name] = value
    if not symbols:
        raise ValueError('empty configuration')
    return symbols


def describe(value):
    # Do not publish paths, certificate names, host names or command lines.
    if value is None:
        return 'absent'
    return value if value in ('y', 'm', 'n') else 'value'


def config_delta(control, candidate):
    """List only differing symbols, in stable order, with private values omitted."""
    changes = []
    for name in sorted(set(control) | set(candidate)):
        before, after = control.get(name), candidate.get(name)
        if before != after:
            changes.append((name, describe(before), describe(after)))
    return changes


def entries(members):
    """Ignore only the archive's enclosing directory."""
    top = None
    for member in members:
        name = member.name.rstrip('/')
        if name.startswith('./'):
            name = name[2:]
        if not name or name == '.':
            continue
        parts = name.split('/')
        if any(part in ('', '.', '..') for part in parts):
            raise ValueError('unexpected archive path')
        if top is None:
            top = parts[0]
        if parts[0] != top:
            raise ValueError('expected one source directory')
        if len(parts) < 2:
            if member.isfile():
                raise ValueError('missing source directory')
            continue
        yield '/'.join(parts[1:]), member


def subsystem(path):
    if '/' not in path:
        return '(root)'
    group = path.split('/', 1)[0]
    if not re.fullmatch(r'[A-Za-z0-9_.+-]+', group):
        raise ValueError('unexpected directory name')
    return group


def inventory(members):
    """Group byte counts by subsystem inside a single source directory."""
    groups = {}
    for path, member in entries(members):
        if not member.isfile():
            continue
        group = subsystem(path)
        count, size = groups.get(group, (0, 0))
        groups[group] = (count + 1, size + member.size)
    if not groups:
        raise ValueError('empty source archive')
    return sorted((key, count, size) for key, (count, size) in groups.items())


def source_delta(control, candidate):
    """Compare file identities after normalizing each top directory."""
    groups = {}
    for path in set(control) | set(candidate):
        if control.get(path) == candidate.get(path):
            continue
        counts = groups.setdefault(subsystem(path), [0, 0, 0])
        if path not in control:
            counts[0] += 1
        elif path not in candidate:
            counts[1] += 1
        else:
            counts[2] += 1
    return [(name,) + tuple(groups[name]) for name in sorted(groups)]


METRICS = ('login_ms', 'idle_mib', 'launch_ms', 'resume_ms', 'power_mw')


def series(lines):
    """Read one set of repeated measurements in a single environment."""
    values = {}
    environment = None
    for number, row in enumerate(lines, 1):
        row = row.strip()
        if not row or row.startswith('#'):
            continue
        record = row.split()
        if len(record) != 3:
            raise ValueError('expected environment, metric and integer on line %d' % number)
        kind, metric, raw = record
        if kind not in ('guest', 'hardware') or metric not in METRICS:
            raise ValueError('unknown environment or metric on line %d' % number)
        if environment is not None and environment != kind:
            raise ValueError('keep guest and hardware trials separate')
        if not re.fullmatch('[0-9]{1,10}', raw) or int(raw) == 0:
            raise ValueError('expected a positive measurement on line %d' % number)
        environment = kind
        values.setdefault(metric, []).append(int(raw))
    if not values:
        raise ValueError('no measurements')
    return environment, values


def stats(observations):
    if len(observations) < 3:
        raise ValueError('repeat each measurement at least three times')
    values = sorted(observations)
    count = len(values)
    median = (values[(count - 1) // 2] + values[count // 2]) / 2
    return count, median, values[0], values[-1]


def compare(control, candidate):
    if control[0] != candidate[0]:
        raise ValueError('guest and hardware trials cannot be paired')
    if set(control[1]) != set(candidate[1]):
        raise ValueError('missing matching measurements')
    rows = []
    for metric in sorted(control[1]):
        before = stats(control[1][metric])
        after = stats(candidate[1][metric])
        rows.append((metric, before, after, after[1] - before[1]))
    return rows
