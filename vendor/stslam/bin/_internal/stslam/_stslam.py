"""Runtime entry point for the stslam engine.

The native engine is shipped as a binary image inside the package. This module
asks ``_stslam_rt`` to prepare the engine, then loads it through the standard
import machinery (the engine uses PEP 489 multi-phase initialisation) and
re-exports everything the engine defines.

In a development install the compiled extension ``_stslam`` is imported
directly instead (extension modules take precedence over this file).
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import atexit

from . import _stslam_rt

ENGINE_MODULE_NAME = "stslam._stslam"


def _load_engine():
    path = _stslam_rt.unseal(os.path.dirname(__file__))
    if not path.startswith("/proc/self/fd/"):
        def cleanup():
            try:
                os.unlink(path)
            except OSError:
                # Windows can retain a mapped DLL until process teardown.
                pass
        atexit.register(cleanup)
    loader = importlib.machinery.ExtensionFileLoader(ENGINE_MODULE_NAME, path)
    spec = importlib.util.spec_from_loader(ENGINE_MODULE_NAME, loader)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_engine = _load_engine()

for _name, _value in vars(_engine).items():
    if not _name.startswith("__"):
        globals()[_name] = _value
del _name, _value

__all__ = [name for name in globals() if not name.startswith("_")]
