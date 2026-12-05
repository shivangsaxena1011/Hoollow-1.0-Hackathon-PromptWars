from functools import lru_cache

from app.adapters.registry import DomainAdapterRegistry, build_default_registry


@lru_cache(maxsize=1)
def get_adapter_registry() -> DomainAdapterRegistry:
    return build_default_registry()
