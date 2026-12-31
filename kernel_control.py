#!/usr/bin/env python3
"""Study GNU Linux-libre and the Ecne reference from a regular user account, entirely offline."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tarfile

from study import compare, config_delta, entries, inventory, parse_config, series, source_delta

ROOT = Path(__file__).resolve().parent
CONTROL = ROOT / 'control'


def check_upstream(upstream):
    if (upstream['format'] != 1 or upstream['source_control'] != 'GNU Linux-libre'
            or upstream['local_version'] is not None or upstream['first_version'] != '0.1'):
        raise ValueError('upstream must retain its GNU Linux-libre version')
    pin = upstream['verified_archive']
    if pin is not None and (not re.fullmatch('[0-9a-f]{64}', pin['sha256'])
                            or pin['version'] != upstream['study_target'] or pin['bytes'] <= 0):
        raise ValueError('invalid upstream archive record')


def source_inputs(record):
    version = record['version']
    if (record['format'] != 1 or record['control'] != 'K0' or record['source'] != 'linux'
            or record['architecture'] != 'amd64' or not re.fullmatch(r'[0-9][a-z0-9.-]+', version)):
        raise ValueError('unexpected control format')
    inputs = record['inputs']
    expected = ['linux_' + version + suffix for suffix in ('.dsc', '.tar.xz')]
    if [item['name'] for item in inputs] != expected:
        raise ValueError('require the descriptor and matching source archive')
    for item in inputs:
        if (type(item['bytes']) is not int or item['bytes'] <= 0
                or not re.fullmatch('[0-9a-f]{64}', item['sha256'])):
            raise ValueError('invalid source record')
    return inputs


def read_lock(lines, record):
    pins = {}
    for line in lines:
        if line.startswith('#'):
            continue
        group, name, version, arch, size, digest, source, source_version = line.split()
        if (group not in ('K', 'KL', 'L') or arch not in ('amd64', 'all')
                or name in pins or not re.fullmatch('[0-9a-f]{64}', digest)
                or not re.fullmatch('[1-9][0-9]{0,9}', size)
                or not all(re.fullmatch(r'[a-z0-9][a-z0-9+.-]+', value)
                           for value in (name, source))
                or not all(re.fullmatch(r'[0-9][A-Za-z0-9.+~:-]*', value)
                           for value in (version, source_version))):
            raise ValueError('invalid build input')
        filename = '%s_%s_%s.deb' % (name, version.replace(':', '%3a'), arch)
        pins[name] = {'name': filename, 'bytes': int(size), 'sha256': digest}
    image = 'linux-image-' + record['release']
    if (not {'gcc', 'make', 'dpkg-dev', image, 'squashfs-tools'} <= set(pins)
            or pins[image]['name'] != image + '_' + record['version'] + '_amd64.deb'):
        raise ValueError('missing or mismatched control inputs')
    return list(pins.values())


def sha256(stream):
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(chunk)
    return digest.hexdigest()


def archive_index(path):
    """Read regular contents and link metadata. Never follow or extract links."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    contents = {}
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('expected a regular archive')
        digest = sha256(stream)
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode='r|*') as archive:
            for name, member in entries(archive):
                if member.isdir():
                    continue
                if name in contents:
                    raise ValueError('duplicate archive entry')
                if member.isfile():
                    with archive.extractfile(member) as file:
                        contents[name] = ('file', member.mode & 0o111, sha256(file))
                elif member.issym():
                    contents[name] = ('symlink', member.linkname)
                elif member.islnk():
                    contents[name] = ('hardlink', member.linkname)
                else:
                    raise ValueError('unexpected archive member type')
    if not contents:
        raise ValueError('archive has no source files')
    return digest, contents


def checked(depot, item):
    """Return the same open regular file that was sized and hashed."""
    fd = os.open(depot / item['name'], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    stream = os.fdopen(fd, 'rb')
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size != item['bytes']:
            raise ValueError('wrong type or size for ' + item['name'])
        if sha256(stream) != item['sha256']:
            raise ValueError('digest mismatch for ' + item['name'])
        stream.seek(0)
        return stream
    except BaseException:
        stream.close()
        raise


def read_lines(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'r', encoding='utf-8') as file:
        if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
            raise ValueError('expected a regular text file')
        rows = file.read(4 * 1024 * 1024 + 1)
        if len(rows) > 4 * 1024 * 1024:
            raise ValueError('text input too large')
        return rows.splitlines()


def control_report(record, upstream, sources, packages):
    """Public reference data only. An input inventory is never a boot result."""
    pin = upstream['verified_archive']
    return {'control': upstream['source_control'], 'study_target': upstream['study_target'],
            'archive_sha256': pin['sha256'] if pin else None,
            'first_version': upstream['first_version'], 'candidate': upstream['local_version'],
            'reference': record['version'], 'release': record['release'],
            'architecture': record['architecture'], 'source_files': len(sources),
            'package_files': len(packages),
            'input_bytes': sum(item['bytes'] for item in sources + packages)}


def inventory_report(items, check):
    report = {'matched': 0, 'missing': 0, 'mismatch': 0, 'unreadable': 0}
    for item in items:
        try:
            check(item)
        except FileNotFoundError:
            report['missing'] += 1
        except ValueError:
            report['mismatch'] += 1
        except OSError:
            report['unreadable'] += 1
        else:
            report['matched'] += 1
    return report


def comparison(source_changes, config_changes):
    """Count semantic differences without disclosing paths or private settings."""
    added = sum(row[1] for row in source_changes)
    removed = sum(row[2] for row in source_changes)
    modified = sum(row[3] for row in source_changes)
    return {'source_added': added, 'source_removed': removed, 'source_modified': modified,
            'config_changes': len(config_changes),
            'different': bool(added or removed or modified or config_changes)}


def execute(args):
    record = json.loads((CONTROL / 'ecne.json').read_text('ascii'))
    upstream = json.loads((CONTROL / 'linux-libre.json').read_text('ascii'))
    check_upstream(upstream)
    sources = source_inputs(record)
    packages = read_lock(read_lines(CONTROL / 'build.lock'), record)
    if args.command == 'show' and args.json:
        print(json.dumps(control_report(record, upstream, sources, packages), sort_keys=True))
        return 0
    if args.command == 'audit':
        def verify(item):
            with checked(args.depot, item):
                pass

        report = {'source': inventory_report(sources, verify),
                  'packages': inventory_report(packages, verify)}
        if args.json:
            print(json.dumps(report, sort_keys=True))
        else:
            for label, values in report.items():
                print(('%-10s' % label) + '  '.join('%s %d' % row for row in values.items()))
            print('K0 input comparison only. Archive authentication and boot tests are separate.')
        return int(report['source']['matched'] != len(sources)
                   or report['packages']['matched'] != len(packages))
    if args.command == 'compare':
        first, control = archive_index(args.control_source)
        second, candidate = archive_index(args.candidate_source)
        configs = config_delta(parse_config(read_lines(args.control_config)),
                               parse_config(read_lines(args.candidate_config)))
        report = comparison(source_delta(control, candidate), configs)
        report.update(control_sha256=first, candidate_sha256=second)
        if args.json:
            print(json.dumps(report, sort_keys=True))
        else:
            print('Source    {source_added} added    {source_removed} removed    '
                  '{source_modified} modified'.format(**report))
            print('Effective configuration    %d changed symbols' % len(configs))
            print('Comparison only. Review parent provenance and intent before assigning a version.')
        return int(report['different'])
    if args.command == 'show':
        print('Source control   ' + upstream['source_control'])
        print('Study target     ' + upstream['study_target'])
        print('Source pin       ' + ('pending' if upstream['verified_archive'] is None
                                     else upstream['verified_archive']['sha256']))
        print('First change     system-kernel v' + upstream['first_version'])
        print()
        print('K0   %s   %s' % (record['system'], record['architecture']))
        print('Source    ' + record['version'])
        print('Release   ' + record['release'])
        print('Inputs    %d source files, %d build and bootstrap packages' %
              (len(sources), len(packages)))
        print('Reference only. No kernel build or boot is asserted.')
    elif args.command == 'verify':
        inputs = sources + (packages if args.packages else [])
        for item in inputs:
            with checked(args.depot, item):
                pass
        print('Matched %d pinned files. Verify archive provenance separately.' % len(inputs))
    elif args.command == 'map':
        with checked(args.depot, sources[0]):
            pass
        with checked(args.depot, sources[1]) as stream:
            with tarfile.open(fileobj=stream, mode='r|xz') as archive:
                groups = inventory(archive)
        print('Subsystem                     Files           Bytes')
        for row in groups:
            print('%-26s %8d %15d' % row)
    elif args.command == 'sources':
        first, control = archive_index(args.control)
        second, candidate = archive_index(args.candidate)
        changes = source_delta(control, candidate)
        print('Control SHA-256    ' + first)
        print('Candidate SHA-256  ' + second)
        print('Observed files only. Archive provenance requires independent verification.')
        print('Subsystem                     Added  Removed  Changed')
        for row in changes:
            print('%-26s %8d %8d %8d' % row)
        if changes:
            return 1
        print('No source differences found.')
    elif args.command == 'config':
        changes = config_delta(parse_config(read_lines(args.control)),
                               parse_config(read_lines(args.candidate)))
        print('%d changed symbols' % len(changes))
        for row in changes:
            print('%-48s %8s -> %-8s' % row)
        if changes:
            return 1
    elif args.command == 'measure':
        control = series(read_lines(args.control))
        candidate = series(read_lines(args.candidate))
        results = compare(control, candidate)
        print('%s    count, median [min, max]    control to candidate' % control[0])
        for metric, before, after, delta in results:
            print('%-12s  %s  ->  %s    %+.1f' %
                  (metric, summary(before), summary(after), delta))
    return 0


def summary(result):
    return '%d, %.1f [%d, %d]' % result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    show = commands.add_parser('show', help='display the pinned control')
    audit = commands.add_parser('audit', help='count all missing or divergent K0 inputs')
    audit.add_argument('depot', type=Path)
    pair = commands.add_parser('compare', help='compare two source and configuration pairs')
    for field in ('control_source', 'control_config', 'candidate_source', 'candidate_config'):
        pair.add_argument(field, type=Path)
    for command in (show, audit, pair):
        command.add_argument('--json', action='store_true')
    verify = commands.add_parser('verify', help='check the descriptor and source bytes')
    verify.add_argument('depot', type=Path)
    verify.add_argument('--packages', action='store_true', help='also check build inputs')
    commands.add_parser('map', help='count original files without extraction').add_argument(
        'depot', type=Path)
    for command, help_text in (('sources', 'compare two local source archives'),
                               ('config', 'list changed configuration symbols'),
                               ('measure', 'compare repeated measurements')):
        sub = commands.add_parser(command, help=help_text)
        sub.add_argument('control', type=Path)
        sub.add_argument('candidate', type=Path)
    try:
        return execute(parser.parse_args())
    except (OSError, tarfile.TarError, EOFError) as error:
        print('Unable to read input (%s).' % type(error).__name__, file=sys.stderr)
    except (KeyError, TypeError, ValueError) as error:
        print('Cannot compare inputs. %s' % error, file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main())
