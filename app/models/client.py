"""Client model for managing customer information."""
from sqlalchemy import Column, Integer, String, Boolean
from sqlalchemy.orm import relationship, validates
from app import db
from app.models.base import TimestampMixin
import re


class Client(db.Model, TimestampMixin):
    """Client model representing a customer in the invoice system.
    
    Stores client contact information and billing details.
    Supports soft deletion to preserve historical invoice records.
    """
    
    __tablename__ = 'clients'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    email = Column(String(200), unique=True, nullable=False, index=True)
    phone = Column(String(50), nullable=True)
    address = Column(String(500), nullable=True)
    tax_id = Column(String(100), nullable=True)
    is_deleted = Column(Boolean, default=False, nullable=False)
    
    # Relationships
    invoices = relationship('Invoice', back_populates='client', lazy='dynamic')
    recurring_schedules = relationship('RecurringSchedule', back_populates='client', lazy='dynamic')
    
    @validates('email')
    def validate_email(self, key, email):
        """Validate email format.
        
        Args:
            key: Field name being validated
            email: Email address to validate
            
        Returns:
            Validated email address in lowercase
            
        Raises:
            ValueError: If email format is invalid
        """
        if not email:
            raise ValueError("Email address is required")
        
        # Basic email validation pattern
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            raise ValueError(f"Invalid email format: {email}")
        
        return email.lower()
    
    @validates('name')
    def validate_name(self, key, name):
        """Validate client name is not empty.
        
        Args:
            key: Field name being validated
            name: Client name to validate
            
        Returns:
            Validated name
            
        Raises:
            ValueError: If name is empty
        """
        if not name or not name.strip():
            raise ValueError("Client name is required")
        
        return name.strip()
    
    def __repr__(self):
        """String representation of Client."""
        return f"<Client(id={self.id}, name='{self.name}', email='{self.email}')>"
