"""Regression checks on synthetic observations, without a running kernel."""

import unittest

from study import compare, config_delta, inventory, parse_config, series, source_delta, stats


class Entry:
    def __init__(self, name, size=0, regular=True):
        self.name = name
        self.size = size
        self.regular = regular

    def isfile(self):
        return self.regular


class StudyTests(unittest.TestCase):
    def test_no_semantic_change(self):
        before = ['# generated', 'CONFIG_A=y', '# CONFIG_B is not set']
        after = ['CONFIG_B=n', '', 'CONFIG_A=y']
        self.assertEqual(config_delta(parse_config(before), parse_config(after)), [])

    def test_distinguish_absent_and_disabled(self):
        old = parse_config(['# CONFIG_A is not set', 'CONFIG_C=m'])
        new = parse_config(['CONFIG_B=n', 'CONFIG_C=y'])
        self.assertEqual(config_delta(old, new), [
            ('CONFIG_A', 'n', 'absent'), ('CONFIG_B', 'absent', 'n'),
            ('CONFIG_C', 'm', 'y')])

    def test_private_values_do_not_appear(self):
        before = parse_config(['CONFIG_CMDLINE="x=y"', 'CONFIG_HZ=250'])
        after = parse_config(['CONFIG_CMDLINE="z"', 'CONFIG_HZ=500'])
        self.assertEqual(config_delta(before, after), [
            ('CONFIG_CMDLINE', 'value', 'value'), ('CONFIG_HZ', 'value', 'value')])

    def test_invalid_or_duplicated_config(self):
        for lines in ([], ['# none'], ['BAD=y'], ['CONFIG_A'], ['CONFIG_A='],
                      ['CONFIG_A=y', '# CONFIG_A is not set']):
            self.assertRaises(ValueError, parse_config, lines)

    def test_inventory_ignores_links_and_groups_files(self):
        entries = [Entry('linux/', regular=False), Entry('./linux/Makefile', 5),
                   Entry('linux/arch/x86/test.c', 8), Entry('linux/arch/a', 1),
                   Entry('linux/link', regular=False), Entry('linux/kernel/sub/b.c', 6)]
        self.assertEqual(inventory(entries), [
            ('(root)', 1, 5), ('arch', 2, 9), ('kernel', 1, 6)])

    def test_unexpected_archive_shape(self):
        for entries in ([], [Entry('x/a'), Entry('y/a')], [Entry('x')],
                        [Entry('/x/y')], [Entry('x/../y')], [Entry('x/a\tb/c')]):
            self.assertRaises(ValueError, inventory, entries)

    def test_source_changes_by_subsystem(self):
        first = {'arch/a': 'v1', 'mm/m.c': 'v1', 'mm/n.c': 'v2', 'kernel/b': 'v1'}
        second = {'arch/a': 'v2', 'mm/m.c': 'v1', 'mm/o.c': 'v2', 'Makefile': 'v2'}
        self.assertEqual(source_delta(first, first), [])
        self.assertEqual(source_delta(first, second), [
            ('(root)', 1, 0, 0), ('arch', 0, 0, 1), ('kernel', 0, 1, 0), ('mm', 1, 1, 0)])

    def test_even_and_odd_medians(self):
        self.assertEqual(stats([10, 12, 1]), (3, 10, 1, 12))
        self.assertEqual(stats([12, 3, 6, 8]), (4, 7, 3, 12))
        self.assertEqual(stats([3, 4, 10, 7]), (4, 5.5, 3, 10))

    def test_repeated_guest_measurements(self):
        left = series(['# trial', 'guest login_ms 11', 'guest login_ms 8', 'guest login_ms 9'])
        right = series(['guest login_ms 7'] * 3)
        self.assertEqual(compare(left, right), [
            ('login_ms', (3, 9, 8, 11), (3, 7, 7, 7), -2)])

    def test_incomplete_trials(self):
        control = series(['guest login_ms 10'] * 3)
        self.assertRaises(ValueError, compare, control, series(['guest login_ms 5'] * 2))
        self.assertRaises(ValueError, compare, control, series(['guest launch_ms 5'] * 3))

    def test_never_pool_guest_and_hardware(self):
        self.assertRaises(ValueError, series, ['guest power_mw 50', 'hardware power_mw 60'])
        self.assertRaises(ValueError, compare, series(['guest power_mw 50'] * 3),
                          series(['hardware power_mw 60'] * 3))

    def test_malformed_measurements(self):
        for rows in ([], ['bad'], ['guest idle_mib -3'], ['guest idle_mib 0'],
                     ['guest login_ms 1.5'], ['hardware unknown 8'], ['laptop resume_ms 6']):
            self.assertRaises(ValueError, series, rows)


if __name__ == '__main__':
    unittest.main()
