"""Domain entities and value objects."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TenantContext:
    """Identifies the current tenant and user for a request or task.

    Attributes:
        tenant_id: Tenant identifier used to scope all repository queries.
        user_id: Identifier of the HR user performing the action.
    """

    tenant_id: str
    user_id: str
