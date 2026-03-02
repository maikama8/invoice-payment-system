"""RecurringSchedule and RecurringLineItem models for automated invoice generation."""
from sqlalchemy import Column, Integer, String, Date, Boolean, ForeignKey, Numeric, Enum as SQLEnum
from sqlalchemy.orm import relationship, validates
from app import db
from app.models.base import TimestampMixin
from decimal import Decimal
import enum


class RecurringFrequency(enum.Enum):
    """Enumeration of possible recurring invoice frequencies."""
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    YEARLY = "yearly"


class RecurringSchedule(db.Model, TimestampMixin):
    """RecurringSchedule model for managing recurring invoice generation.
    
    Defines schedules for automatically generating invoices at regular
    intervals (daily, weekly, monthly, quarterly, yearly).
    """
    
    __tablename__ = 'recurring_schedules'
    
    id = Column(Integer, primary_key=True)
    client_id = Column(Integer, ForeignKey('clients.id'), nullable=False)
    frequency = Column(SQLEnum(RecurringFrequency), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=True)
    max_occurrences = Column(Integer, nullable=True)
    current_occurrences = Column(Integer, nullable=False, default=0)
    next_execution_date = Column(Date, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    notes = Column(String(1000), nullable=True)
    
    # Relationships
    client = relationship('Client', back_populates='recurring_schedules')
    line_items = relationship('RecurringLineItem', back_populates='schedule',
                            cascade='all, delete-orphan', lazy='joined')
    
    def __repr__(self):
        """String representation of RecurringSchedule."""
        return f"<RecurringSchedule(id={self.id}, client_id={self.client_id}, frequency='{self.frequency}')>"


class RecurringLineItem(db.Model):
    """RecurringLineItem model representing template items for recurring invoices.
    
    Stores line item templates that are used to generate line items
    when a recurring invoice is automatically created.
    """
    
    __tablename__ = 'recurring_line_items'
    
    id = Column(Integer, primary_key=True)
    schedule_id = Column(Integer, ForeignKey('recurring_schedules.id'), nullable=False)
    description = Column(String(500), nullable=False)
    quantity = Column(Numeric(10, 2), nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    sort_order = Column(Integer, nullable=False, default=0)
    
    # Relationships
    schedule = relationship('RecurringSchedule', back_populates='line_items')
    
    @validates('quantity', 'unit_price')
    def validate_amounts(self, key, value):
        """Validate that amounts are positive.
        
        Args:
            key: Field name being validated
            value: Amount to validate
            
        Returns:
            Validated amount as Decimal
            
        Raises:
            ValueError: If amount is not positive
        """
        if value is not None:
            decimal_value = Decimal(str(value))
            if decimal_value <= 0:
                raise ValueError(f"{key} must be positive")
            return decimal_value
        return value
    
    @validates('description')
    def validate_description(self, key, description):
        """Validate that description is not empty.
        
        Args:
            key: Field name being validated
            description: Description to validate
            
        Returns:
            Validated description
            
        Raises:
            ValueError: If description is empty
        """
        if not description or not description.strip():
            raise ValueError("Line item description is required")
        
        return description.strip()
    
    def __repr__(self):
        """String representation of RecurringLineItem."""
        return f"<RecurringLineItem(id={self.id}, schedule_id={self.schedule_id}, description='{self.description[:30]}...')>"
