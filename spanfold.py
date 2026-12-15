"""Calculate elapsed and self time for parent-linked spans in a JSONL trace."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys
from typing import Iterable, TextIO


@dataclass(frozen=True)
class Span:
    id: str
    parent: str | None
    start_ns: int
    end_ns: int


def load_spans(lines: Iterable[str]) -> list[Span]:
    spans = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError('expected a JSON object')
            ident = row['id']
            parent = row.get('parent')
            start, end = row['start_ns'], row['end_ns']
            if not isinstance(ident, str) or not ident.strip():
                raise ValueError('id must be a non-empty string')
            if parent is not None and (not isinstance(parent, str) or not parent.strip()):
                raise ValueError('parent must be null or a non-empty string')
            if type(start) is not int or type(end) is not int or not 0 <= start <= end:
                raise ValueError('expected integer timestamps with 0 <= start_ns <= end_ns')
            spans.append(Span(ident, parent, start, end))
        except (ValueError, KeyError) as exc:
            raise ValueError(f'line {number}: {exc}') from exc
    return spans


def covered_time(intervals: Iterable[tuple[int, int]]) -> int:
    total = 0
    left = right = 0
    for start, end in sorted(intervals):
        if start > right:
            total += right - left
            left, right = start, end
        else:
            right = max(right, end)
    return total + right - left


def summarize(spans: Iterable[Span]) -> list[dict[str, str | int | None]]:
    by_id: dict[str, Span] = {}
    for span in spans:
        if span.id in by_id:
            raise ValueError(f'duplicate span: {span.id}')
        by_id[span.id] = span
    children: dict[str, list[tuple[int, int]]] = {key: [] for key in by_id}
    for span in by_id.values():
        if span.parent is None:
            continue
        if span.parent not in by_id:
            raise ValueError(f'{span.id}: unknown parent {span.parent}')
        parent = by_id[span.parent]
        if not parent.start_ns <= span.start_ns <= span.end_ns <= parent.end_ns:
            raise ValueError(f'{span.id}: interval lies outside parent {span.parent}')
        children[parent.id].append((span.start_ns, span.end_ns))

    done: set[str] = set()
    for key in by_id:
        current = key
        chain: set[str] = set()
        while current is not None and current not in done:
            if current in chain:
                raise ValueError(f'parent cycle at {current}')
            chain.add(current)
            current = by_id[current].parent
        done.update(chain)

    results = []
    for span in sorted(by_id.values(), key=lambda s: (s.start_ns, s.id)):
        elapsed = span.end_ns - span.start_ns
        results.append(dict(id=span.id, parent=span.parent, elapsed_ns=elapsed,
                            self_ns=elapsed - covered_time(children[span.id])))
    return results


def report(source: TextIO, output: TextIO) -> None:
    for row in summarize(load_spans(source)):
        print(json.dumps(row, ensure_ascii=False), file=output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', nargs='?', default='-', help='JSONL input, or - for stdin')
    args = parser.parse_args(argv)
    try:
        if args.file == '-':
            report(sys.stdin, sys.stdout)
        else:
            with Path(args.file).open(encoding='utf-8') as handle:
                report(handle, sys.stdout)
    except (ValueError, OSError) as exc:
        print(f'spanfold: {exc}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
