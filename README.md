# Fixed JSON record validation

A small Python study of validating synthetic JSON records with JSON Schema Draft 2020-12.
The function accepts a JSON list of up to 50 rows. Each valid row has a nonempty string
`id`, a boolean `active`, and no additional properties. Results report zero-based
indices and generic error codes.

Install the dependency with `python -m pip install -r requirements.txt`, then run
`python -B -m unittest -v` with the same interpreter. The tests use in-memory
synthetic fixtures and a process-local socket tripwire.

The study uses [python-jsonschema](https://github.com/python-jsonschema/jsonschema)
4.26.0 as an installed dependency. The upstream API reference was inspected at
[commit a7277432b0f7](https://github.com/python-jsonschema/jsonschema/commit/a7277432b0f7bcd0551f6e589d30457017125df4).
Upstream is MIT-licensed. Its source and distribution are separate from this study.
