from typing import Dict, Optional, Type
from core.base_engine import BaseEngine


_registry: Dict[str, Type[BaseEngine]] = {}


def register(engine_id: str, engine_class: Type[BaseEngine]) -> None:
    _registry[engine_id] = engine_class


def get_engine(engine_id: str) -> Optional[BaseEngine]:
    cls = _registry.get(engine_id)
    if cls is None:
        return None
    return cls()


def _register_defaults() -> None:
    try:
        from engines.ac.ac_engine import ACEngine
        register("assetto_corsa", ACEngine)
    except ImportError:
        pass


_register_defaults()
