import pytest
from pydantic import ValidationError

from app.adapters.base import DomainAdapterRuntime
from app.adapters.civic.adapter import CivicAdapter
from app.adapters.config import DomainAdapterConfig
from app.adapters.registry import (
    AdapterRegistryError,
    DomainAdapterRegistry,
    build_default_registry,
)


def test_three_initial_adapters_register():
    registry = build_default_registry()
    domains = {cfg.domain_id for cfg in registry.list_domains()}
    assert domains == {"civic", "disaster", "healthcare"}
    for domain_id in domains:
        assert registry.validate_domain(domain_id) is True
        assert isinstance(registry.get(domain_id), DomainAdapterRuntime)


def test_duplicate_registration_rejected():
    registry = DomainAdapterRegistry()
    registry.register(CivicAdapter())
    with pytest.raises(AdapterRegistryError, match="already registered"):
        registry.register(CivicAdapter())


def test_unknown_domain_rejected():
    registry = build_default_registry()
    assert registry.validate_domain("unknown_domain") is False
    with pytest.raises(AdapterRegistryError, match="Unknown domain"):
        registry.get("unknown_domain")


def test_invalid_adapter_configuration_rejected():
    with pytest.raises(ValidationError):
        DomainAdapterConfig(
            domain_id="INVALID-ID",
            display_name="X",
            adapter_version="1.0",
            action_templates=[],
        )


def test_non_protocol_adapter_rejected():
    registry = DomainAdapterRegistry()
    with pytest.raises(AdapterRegistryError, match="DomainAdapterRuntime"):
        registry.register(object())  # type: ignore[arg-type]
