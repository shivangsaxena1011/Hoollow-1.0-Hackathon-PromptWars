from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class RequiredFieldRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_key: str = Field(min_length=1, max_length=128)
    subject: str = Field(min_length=1, max_length=128)
    predicate: str = Field(min_length=1, max_length=128)
    severity: Literal["critical", "recommended"] = "critical"
    prompt_question: str = Field(min_length=5, max_length=500)


class FreshnessPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_nature: Literal["persistent", "transient", "point_in_time"]
    ttl_hours: int | None = Field(default=None, ge=1)
    auto_supersede_allowed: bool = False


class ActionTemplate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action_type: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1, max_length=1000)


class DomainAdapterConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain_id: str = Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")
    display_name: str = Field(min_length=2, max_length=128)
    adapter_version: str = Field(min_length=1, max_length=32)
    entity_schemas: dict[str, Any] = Field(default_factory=dict)
    required_fields: list[RequiredFieldRule] = Field(default_factory=list)
    freshness_policies: dict[str, FreshnessPolicy] = Field(default_factory=dict)
    action_templates: list[ActionTemplate] = Field(min_length=1)
    approval_roles: dict[str, list[str]] = Field(default_factory=dict)
