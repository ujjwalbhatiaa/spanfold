import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

from spanfold import Span, load_spans, report, summarize


class SpanFoldTests(unittest.TestCase):
    def test_overlapping_children_are_subtracted_once(self):
        spans = [Span('read', 'root', 10, 60), Span('root', None, 0, 100),
                 Span('parse', 'root', 40, 85), Span('nested', 'read', 20, 25)]
        rows = {r['id']: r for r in summarize(spans)}
        self.assertEqual(rows['root']['self_ns'], 25)
        self.assertEqual(rows['read']['self_ns'], 45)
        self.assertEqual(rows['nested']['self_ns'], 5)

    def test_disjoint_touching_and_zero_spans(self):
        spans = [Span('r', None, 1, 30), Span('a', 'r', 3, 5), Span('b', 'r', 5, 6),
                 Span('c', 'r', 12, 14), Span('d', 'r', 19, 19)]
        self.assertEqual(summarize(spans)[0]['self_ns'], 24)

    def test_multi_root_and_stable_order(self):
        rows = summarize([Span('z', None, 5, 8), Span('a', None, 5, 6)])
        self.assertEqual([r['id'] for r in rows], ['a', 'z'])

    def test_missing_parent(self):
        with self.assertRaisesRegex(ValueError, 'unknown parent'):
            summarize([Span('a', 'absent', 1, 3)])

    def test_child_outside_parent(self):
        with self.assertRaisesRegex(ValueError, 'outside parent'):
            summarize([Span('a', None, 1, 3), Span('b', 'a', 1, 4)])

    def test_equal_interval_cycle(self):
        with self.assertRaisesRegex(ValueError, 'cycle'):
            summarize([Span('a', 'b', 1, 3), Span('b', 'a', 1, 3)])

    def test_duplicate_id(self):
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            summarize([Span('a', None, 1, 2), Span('a', None, 3, 4)])

    def test_parser_line_number_and_boolean(self):
        sample = '\n{"id":"a","start_ns":true,"end_ns":3}\n'
        with self.assertRaisesRegex(ValueError, 'line 2.*integer'):
            load_spans(io.StringIO(sample))

    def test_cli_malformed_input_is_nonzero_and_has_no_partial_output(self):
        program = Path(__file__).with_name('spanfold.py')
        result = subprocess.run([sys.executable, str(program)],
                                input='{"id":"a","start_ns":0,"end_ns":1}\ninvalid\n',
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')
        self.assertIn('line 2', result.stderr)

    def test_empty_and_json_output(self):
        self.assertEqual(summarize([]), [])
        out = io.StringIO()
        report(io.StringIO('{"id":"read","start_ns":3,"end_ns":5}\n'), out)
        self.assertEqual(json.loads(out.getvalue()),
                         dict(id='read', parent=None, elapsed_ns=2, self_ns=2))


if __name__ == '__main__':
    unittest.main()
