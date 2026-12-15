"""Library versions are read from the imported module, never from package metadata."""

import sys
from importlib.metadata import PackageNotFoundError, version
from types import ModuleType

import pytest
import sklearn

from core_modelling.libraries import library_version


def test_a_module_without_package_metadata_still_gives_its_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Inside the bank `xgboost` imports with no package metadata under its name: the version
    comes from the module, and a library named unlike its module is found too."""
    module = ModuleType("library_without_metadata")
    module.__version__ = "1.2.3"
    monkeypatch.setitem(sys.modules, "library_without_metadata", module)
    with pytest.raises(PackageNotFoundError):
        version("library_without_metadata")
    assert library_version("library_without_metadata") == "1.2.3"
    assert library_version("scikit-learn") == sklearn.__version__
