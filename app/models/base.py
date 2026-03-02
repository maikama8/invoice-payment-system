"""Base model classes and mixins."""
from datetime import datetime
from sqlalchemy import Column, DateTime
from sqlalchemy.ext.declarative import declared_attr


class TimestampMixin:
    """Mixin that adds created_at and updated_at timestamp fields to models.
    
    This mixin automatically tracks when records are created and updated.
    The created_at field is set once when the record is first created.
    The updated_at field is updated every time the record is modified.
    """
    
    @declared_attr
    def created_at(cls):
        """Timestamp when the record was created."""
        return Column(DateTime, default=datetime.utcnow, nullable=False)
    
    @declared_attr
    def updated_at(cls):
        """Timestamp when the record was last updated."""
        return Column(
            DateTime,
            default=datetime.utcnow,
            onupdate=datetime.utcnow,
            nullable=False
        )
