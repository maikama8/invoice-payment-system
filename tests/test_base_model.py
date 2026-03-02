"""Tests for base model and mixins."""
import pytest
from datetime import datetime
from time import sleep
from sqlalchemy import Column, Integer, String
from app import db
from app.models.base import TimestampMixin


class TestModel(TimestampMixin, db.Model):
    """Test model for verifying TimestampMixin functionality."""
    __tablename__ = 'test_model'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100))


def test_timestamp_mixin_created_at(app):
    """Test that created_at is set automatically."""
    with app.app_context():
        db.create_all()
        
        # Create a test record
        record = TestModel(name='Test')
        db.session.add(record)
        db.session.commit()
        
        # Verify created_at is set
        assert record.created_at is not None
        assert isinstance(record.created_at, datetime)
        
        db.drop_all()


def test_timestamp_mixin_updated_at(app):
    """Test that updated_at is set and updated automatically."""
    with app.app_context():
        db.create_all()
        
        # Create a test record
        record = TestModel(name='Test')
        db.session.add(record)
        db.session.commit()
        
        # Verify updated_at is set
        assert record.updated_at is not None
        assert isinstance(record.updated_at, datetime)
        
        # Store original timestamps
        original_created_at = record.created_at
        original_updated_at = record.updated_at
        
        # Wait a moment to ensure timestamp difference
        sleep(0.01)
        
        # Update the record
        record.name = 'Updated'
        db.session.commit()
        
        # Verify created_at hasn't changed
        assert record.created_at == original_created_at
        
        # Verify updated_at has changed
        assert record.updated_at > original_updated_at
        
        db.drop_all()


def test_timestamp_mixin_both_fields_present(app):
    """Test that both timestamp fields are present on the model."""
    with app.app_context():
        db.create_all()
        
        # Verify the model has both timestamp columns
        inspector = db.inspect(db.engine)
        columns = [col['name'] for col in inspector.get_columns('test_model')]
        
        assert 'created_at' in columns
        assert 'updated_at' in columns
        
        db.drop_all()
