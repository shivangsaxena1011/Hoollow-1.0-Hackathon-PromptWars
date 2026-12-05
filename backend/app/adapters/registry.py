from app.adapters.base import DomainAdapterRuntime
from app.adapters.config import DomainAdapterConfig


class AdapterRegistryError(ValueError):
    """Raised when adapter registration or lookup fails."""


class DomainAdapterRegistry:
    """Central registry for domain adapter configs and runtime implementations."""

    def __init__(self) -> None:
        self._adapters: dict[str, DomainAdapterRuntime] = {}

    def register(self, adapter: DomainAdapterRuntime) -> None:
        if not isinstance(adapter, DomainAdapterRuntime):
            raise AdapterRegistryError(
                "Adapter must implement DomainAdapterRuntime protocol"
            )
        self.validate_config(adapter.config)
        domain_id = adapter.config.domain_id
        if domain_id in self._adapters:
            raise AdapterRegistryError(f"Domain '{domain_id}' is already registered")
        self._adapters[domain_id] = adapter

    def get(self, domain_id: str) -> DomainAdapterRuntime:
        if domain_id not in self._adapters:
            raise AdapterRegistryError(f"Unknown domain: '{domain_id}'")
        return self._adapters[domain_id]

    def list_domains(self) -> list[DomainAdapterConfig]:
        return [adapter.config for adapter in self._adapters.values()]

    def validate_domain(self, domain_id: str) -> bool:
        return domain_id in self._adapters

    @staticmethod
    def validate_config(config: DomainAdapterConfig) -> DomainAdapterConfig:
        return DomainAdapterConfig.model_validate(config.model_dump())


def build_default_registry() -> DomainAdapterRegistry:
    from app.adapters.civic.adapter import CivicAdapter
    from app.adapters.disaster.adapter import DisasterAdapter
    from app.adapters.healthcare.adapter import HealthcareAdapter

    registry = DomainAdapterRegistry()
    registry.register(CivicAdapter())
    registry.register(DisasterAdapter())
    registry.register(HealthcareAdapter())
    return registry


_DEFAULT_REGISTRY = build_default_registry()


def get_adapter(domain_id: str) -> DomainAdapterRuntime:
    return _DEFAULT_REGISTRY.get(domain_id)
