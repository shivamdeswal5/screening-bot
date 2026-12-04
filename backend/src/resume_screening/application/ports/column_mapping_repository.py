"""Repository port for saved Excel column mapping templates."""

from typing import Protocol

from resume_screening.domain.entities.column_mapping_template import (
    ColumnMappingTemplate,
)


class ColumnMappingRepository(Protocol):
    """Tenant-scoped persistence port for saved Excel layout mappings."""

    def get_by_signature(
        self,
        tenant_id: str,
        layout_signature: str,
    ) -> ColumnMappingTemplate | None:
        """Fetch a saved mapping matching tenant and layout signature."""
        ...

    def list_all(self, tenant_id: str) -> tuple[ColumnMappingTemplate, ...]:
        """Return all saved layout mappings for the given tenant."""
        ...

    def upsert(self, template: ColumnMappingTemplate) -> ColumnMappingTemplate:
        """Create or update a saved mapping template for a tenant layout."""
        ...
