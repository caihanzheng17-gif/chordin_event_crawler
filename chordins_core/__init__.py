"""chordins_core — unified core package for ChordinEngine event discovery.

Modular monolith: ``models`` (frozen Event V1.1), ``pipeline`` (stateless
computation), ``sources`` (per-source adapters), ``fixtures`` (offline /
test resources).

This package only carries an identity/version marker. It intentionally does
NOT import the sub-packages here so that no cross-layer code is loaded at
import time (keeps the dependency graph acyclic; sub-packages stay importable
on demand).
"""

__version__ = "0.1.0"

__all__ = ["models", "pipeline", "sources", "fixtures"]
