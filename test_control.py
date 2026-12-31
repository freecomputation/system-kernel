"""Check provenance records and file handling with temporary inputs."""

import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from kernel_control import CONTROL, archive_index, check_upstream, checked, read_lines, read_lock, source_inputs
from kernel_control import comparison, control_report, inventory_report
from study import inventory


def record():
    return json.loads((CONTROL / 'ecne.json').read_text('ascii'))


def upstream():
    return json.loads((CONTROL / 'linux-libre.json').read_text('ascii'))


def build_lock():
    return read_lines(CONTROL / 'build.lock')


class PinTests(unittest.TestCase):
    def test_pinned_control(self):
        base = record()
        self.assertEqual(base['release'], '6.8.0-155-generic')
        self.assertEqual([item['bytes'] for item in source_inputs(base)], [8334, 147267864])
        pins = read_lock(build_lock(), base)
        self.assertEqual(len(pins), 191)
        self.assertTrue(any('%3a' in pin['name'] for pin in pins))

    def test_local_version_begins_only_at_divergence(self):
        base = upstream()
        check_upstream(base)
        self.assertEqual(base['first_version'], '0.1')
        self.assertTrue(base['local_version'] is None)
        base['local_version'] = '0.1'
        self.assertRaises(ValueError, check_upstream, base)

    def test_descriptor_and_archive_are_a_pair(self):
        base = record()
        base['inputs'].pop()
        self.assertRaises(ValueError, source_inputs, base)
        base = record()
        base['inputs'][0]['name'] = '../file'
        self.assertRaises(ValueError, source_inputs, base)
        base = record()
        base['inputs'][1]['sha256'] = 'bad'
        self.assertRaises(ValueError, source_inputs, base)

    def test_missing_bootstrap_or_duplicate_pin(self):
        rows = [row for row in build_lock() if not row.startswith('#')]
        self.assertRaises(ValueError, read_lock, rows + rows[:1], record())
        self.assertRaises(ValueError, read_lock,
                          [row for row in rows if ' squashfs-tools ' not in row], record())

    def test_wrong_image_version(self):
        base = record()
        base['version'] = '6.8.0-0'
        self.assertRaises(ValueError, read_lock, build_lock(), base)


class ReportTests(unittest.TestCase):
    def test_all_inputs_counted_even_after_a_mismatch(self):
        def check(item):
            errors = {'gone': FileNotFoundError, 'different': ValueError, 'denied': OSError}
            if item in errors:
                raise errors[item]('private path')

        result = inventory_report(['gone', 'ok', 'different', 'denied', 'ok'], check)
        self.assertEqual(result, {'matched': 2, 'missing': 1, 'mismatch': 1, 'unreadable': 1})

    def test_comparison_preserves_private_settings(self):
        before = comparison([], [])
        self.assertFalse(before['different'])
        changed = comparison([('private', 1, 2, 3)], [('private', 'm', 'n')])
        self.assertEqual(changed, {'source_added': 1, 'source_removed': 2,
                                   'source_modified': 3, 'config_changes': 1, 'different': True})
        self.assertTrue(comparison([], [('CONFIG_TEST', 'y', 'n')])['different'])
        self.assertTrue(comparison([('kernel', 0, 0, 1)], [])['different'])

    def test_pending_upstream_stays_pending(self):
        pin = {'source_control': 'GNU Linux-libre', 'study_target': 'fixture',
               'first_version': '0.1', 'verified_archive': None, 'local_version': None}
        base = {'version': 'example', 'release': 'example', 'architecture': 'amd64'}
        view = control_report(base, pin, [{'bytes': 17}], [{'bytes': 23}])
        self.assertEqual(view['input_bytes'], 40)
        self.assertIsNone(view['candidate'])
        self.assertIsNone(view['archive_sha256'])


class InputTests(unittest.TestCase):
    def test_file_type_hash_length_and_rewind(self):
        with tempfile.TemporaryDirectory() as tmp:
            depot = Path(tmp)
            data = b'control'
            item = dict(name='source', bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
            path = depot / 'source'
            path.write_bytes(data)
            with checked(depot, item) as handle:
                self.assertEqual(handle.read(), data)
            for bad in (b'X', b'changed'):
                path.write_bytes(bad)
                self.assertRaises(ValueError, checked, depot, item)
            path.rename(depot / 'other')
            path.symlink_to('other')
            self.assertRaises(OSError, checked, depot, item)
            self.assertRaises(OSError, read_lines, path)

    def test_archive_map_without_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'fixture.tar.xz'
            with tarfile.open(source, mode='w:xz') as archive:
                info = tarfile.TarInfo('linux/kernel/example.c')
                info.size = 7
                archive.addfile(info, io.BytesIO(b'fixture'))
            item = dict(name=source.name, bytes=source.stat().st_size,
                        sha256=hashlib.sha256(source.read_bytes()).hexdigest())
            with checked(source.parent, item) as stream:
                with tarfile.open(fileobj=stream, mode='r|xz') as archive:
                    self.assertEqual(inventory(archive), [('kernel', 1, 7)])
            digest, contents = archive_index(source)
            self.assertEqual(digest, item['sha256'])
            self.assertEqual(contents['kernel/example.c'],
                             ('file', 0, hashlib.sha256(b'fixture').hexdigest()))
            self.assertEqual(list(source.parent.iterdir()), [source])


if __name__ == '__main__':
    unittest.main()
