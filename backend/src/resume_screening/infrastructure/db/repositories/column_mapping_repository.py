"""SQLAlchemy repository for saved Excel column mapping templates."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from resume_screening.domain.column_mapping import ColumnField
from resume_screening.domain.entities.column_mapping_template import (
    ColumnMappingTemplate,
)
from resume_screening.infrastructure.db.models.column_mapping import (
    ColumnMappingModel,
)


def _to_domain(model: ColumnMappingModel) -> ColumnMappingTemplate:
    """Translate ORM row into a ColumnMappingTemplate domain entity."""
    typed_mapping: dict[ColumnField, str] = {
        ColumnField(key): value for key, value in model.mapping.items()
    }
    return ColumnMappingTemplate(
        id=model.id,
        tenant_id=model.tenant_id,
        layout_signature=model.layout_signature,
        mapping=typed_mapping,
        header_row_index=model.header_row_index,
        sheet_name=model.sheet_name,
        name=model.name,
    )


class SqlAlchemyColumnMappingRepository:
    """Tenant-scoped SQLAlchemy implementation of ColumnMappingRepository."""

    def __init__(self, session: Session) -> None:
        """Initialize repository with an active SQLAlchemy session."""
        self._session = session

    def get_by_signature(
        self,
        tenant_id: str,
        layout_signature: str,
    ) -> ColumnMappingTemplate | None:
        """Fetch saved column mapping for a tenant and layout signature."""
        stmt = select(ColumnMappingModel).where(
            ColumnMappingModel.tenant_id == tenant_id,
            ColumnMappingModel.layout_signature == layout_signature,
        )
        row = self._session.scalars(stmt).first()
        return _to_domain(row) if row is not None else None

    def list_all(self, tenant_id: str) -> tuple[ColumnMappingTemplate, ...]:
        """List all saved column mappings owned by tenant_id."""
        stmt = (
            select(ColumnMappingModel)
            .where(ColumnMappingModel.tenant_id == tenant_id)
            .order_by(ColumnMappingModel.updated_at.desc())
        )
        return tuple(
            _to_domain(row) for row in self._session.scalars(stmt).all()
        )

    def upsert(self, template: ColumnMappingTemplate) -> ColumnMappingTemplate:
        """Insert or update a tenant's saved mapping for a layout."""
        stmt = select(ColumnMappingModel).where(
            ColumnMappingModel.tenant_id == template.tenant_id,
            ColumnMappingModel.layout_signature == template.layout_signature,
        )
        existing = self._session.scalars(stmt).first()
        serialized = {
            field.value: header for field, header in template.mapping.items()
        }

        if existing is not None:
            existing.mapping = serialized
            existing.header_row_index = template.header_row_index
            existing.sheet_name = template.sheet_name
            if template.name is not None:
                existing.name = template.name
            self._session.flush()
            return _to_domain(existing)

        model = ColumnMappingModel(
            id=template.id,
            tenant_id=template.tenant_id,
            layout_signature=template.layout_signature,
            name=template.name,
            sheet_name=template.sheet_name,
            header_row_index=template.header_row_index,
            mapping=serialized,
        )
        self._session.add(model)
        self._session.flush()
        return _to_domain(model)
