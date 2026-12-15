"""The version of an installed library, read from the imported module.

Inside the bank a library can import and still have no package metadata under its name
(`xgboost`, seen 2026-12-14), so `importlib.metadata.version` is no safe way to ask: the module
that will do the work is asked instead. Training records these versions, a bundle carries its
model library's, scoring compares them and the environment check lists them
(`docs/context/environment.md`).
"""

from importlib import import_module

# A library whose module is not named as the library is
MODULE_BY_LIBRARY = {"scikit-learn": "sklearn", "pyyaml": "yaml"}


def library_version(name: str) -> str:
    """The installed version of the library `name` (its package name, as in
    `requirements.txt`), from its module's `__version__`; a module without one (a stray folder
    of that name on the path, say) is an `ImportError` naming where it was imported from."""
    module = import_module(MODULE_BY_LIBRARY.get(name, name))
    version = getattr(module, "__version__", None)
    if version is None:
        origin = getattr(module, "__file__", None) or list(getattr(module, "__path__", []))
        raise ImportError(
            f"{name}: the module {module.__name__} imported from {origin} has no __version__, "
            "so it is not the installed library"
        )
    return str(version)
