"""Parsers for the reference dictionaries that no longer change, one module per source.

Every module has one public function:

    records(path) -> iterator of (keys, entry)

`path` is the downloaded source (a file or a folder, the module's docstring says which). `keys` are the headwords the
entry is found under, as written in the source: the headword first, then variant spellings and other words that must
lead to the same entry. `entry` has the shape of an entry in docs/pack-format.md and is made with common.entry().

All texts are plain Unicode without any mark-up of the source. The parsers use only the standard library.
"""
