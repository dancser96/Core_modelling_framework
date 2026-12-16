"""Lifecycle: the registered tier (lifecycle.md). `register.py` turns a trained, evaluated and
signed-off run into a registered version; `versions.py` is the version store on the shared root:
the next version's number, a staged folder published whole as a version, and a version opened,
listed or fetched, each checked against its `registration.json`.

Public (D-024): `register`, `list_registered` and `fetch_registered`; inference imports
`open_version` from the module.
"""

from core_modelling.lifecycle.register import register
from core_modelling.lifecycle.versions import fetch_registered, list_registered

__all__ = ["fetch_registered", "list_registered", "register"]
