# spanfold

A dependency-free Python CLI that turns a local JSON Lines trace into elapsed and self time per span. Overlapping child spans count once, so parallel work cannot subtract more time than the parent actually spent waiting on its children.

## Example

```sh
python3 spanfold.py example.jsonl
```

```jsonl
{"id": "request", "parent": null, "elapsed_ns": 100, "self_ns": 30}
{"id": "read", "parent": "request", "elapsed_ns": 50, "self_ns": 50}
{"id": "parse", "parent": "request", "elapsed_ns": 40, "self_ns": 40}
```

Input rows contain `id`, an optional `parent` ID, and integer `start_ns` and `end_ns` timestamps on a common clock. Multiple roots and out-of-order rows are supported. Self time means elapsed time minus the union of immediate children's intervals; it is not CPU time. Results sort by start time and then ID. Spans with unknown parents, duplicate IDs, invalid timestamps, cycles, or child intervals outside their parent cause a diagnostic and exit status 2 with no partial output. The full trace is kept in memory. This tool reads files or stdin and makes no network requests.

Python 3.10 or later. Run tests with `python3 -m unittest -v`.
