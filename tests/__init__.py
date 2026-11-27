"""Test support package.

An explicit package (this file) so tests import their helpers by absolute path,
`from tests.support import ...`, instead of relying on pytest's rootdir
insertion order. No `sys.path` surgery anywhere in this repository.
"""
