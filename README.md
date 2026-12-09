# StackIndent

StackIndent inspects layered test pieces using recorded loading and return paths. It tracks test pieces, physical anvils, release decisions, and the evidence available when reopening a release. Send one JSON object per line to the terminal and use the same SQLite path across shifts.

```sh
python3.11 -m stack_indent --archive shift.sqlite < fixtures/shift.ndjson
python3.11 -m unittest discover -s tests -v
```

The [terminal contract](SPEC.md) lists measurements and operations. [Archived evidence](docs/ARCHIVE.md) describes original reports and later audits. To generate a full test session, run `python3.11 -m stack_indent.workload --max-frame`.
