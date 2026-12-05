from typing import Any, Protocol, runtime_checkable

from app.adapters.config import DomainAdapterConfig


@runtime_checkable
class DomainAdapterRuntime(Protocol):
    """Runtime contract separating domain behavior from declarative config."""

    config: DomainAdapterConfig

    def evaluate_domain_rules(self, claims: list[Any]) -> list[dict[str, Any]]:
        """Return domain-specific evaluation findings (e.g., review triggers)."""
        ...

    def compile_payload(
        self,
        claims: list[Any],
        verifications: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Compile a structured domain action payload from claims and verifications."""
        ...

    def validate_output(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Validate a compiled domain payload against its strict output schema."""
        ...


def claim_value_text(value: Any) -> str:
    if isinstance(value, dict):
        if "text" in value:
            return str(value["text"])
        return ", ".join(f"{k}={v}" for k, v in value.items())
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return str(value)


def extract_claim_value(
    claims: list[Any],
    predicates: tuple[str, ...],
    fallback: str,
) -> str:
    for c in claims:
        pred = str(getattr(c, "predicate", "")).strip().lower()
        status = str(getattr(c, "verification_status", "")).strip().lower()
        if status == "superseded":
            continue
        if pred in predicates:
            text = claim_value_text(getattr(c, "value", "")).strip()
            if text:
                return text
    return fallback
