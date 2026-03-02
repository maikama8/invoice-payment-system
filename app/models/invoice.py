"""Invoice and LineItem models for billing management."""
from sqlalchemy import Column, Integer, String, Numeric, Date, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship, validates
from app import db
from app.models.base import TimestampMixin
from decimal import Decimal
from datetime import date
import enum


class PaymentStatus(enum.Enum):
    """Enumeration of possible payment statuses for invoices."""
    UNPAID = "Unpaid"
    PARTIALLY_PAID = "Partially_Paid"
    PAID = "Paid"
    OVERDUE = "Overdue"


class Invoice(db.Model, TimestampMixin):
    """Invoice model representing a billing document.
    
    Tracks invoice details, amounts, payment status, and relationships
    to clients and line items. Supports currency conversion tracking.
    """
    
    __tablename__ = 'invoices'
    
    id = Column(Integer, primary_key=True)
    invoice_number = Column(String(50), unique=True, nullable=False, index=True)
    client_id = Column(Integer, ForeignKey('clients.id'), nullable=False)
    invoice_date = Column(Date, nullable=False, default=date.today)
    due_date = Column(Date, nullable=False)
    subtotal = Column(Numeric(10, 2), nullable=False)
    tax_amount = Column(Numeric(10, 2), nullable=False, default=0)
    total_amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), nullable=False, default='NGN')
    original_currency = Column(String(3), nullable=True)
    original_amount = Column(Numeric(10, 2), nullable=True)
    status = Column(SQLEnum(PaymentStatus), nullable=False, default=PaymentStatus.UNPAID)
    pdf_path = Column(String(500), nullable=True)
    notes = Column(String(1000), nullable=True)
    
    # Relationships
    client = relationship('Client', back_populates='invoices')
    line_items = relationship('LineItem', back_populates='invoice', 
                            cascade='all, delete-orphan', lazy='joined')
    payments = relationship('Payment', back_populates='invoice', 
                          cascade='all, delete-orphan', lazy='dynamic')
    
    @validates('due_date')
    def validate_due_date(self, key, due_date):
        """Validate that due date is not before invoice date.
        
        Args:
            key: Field name being validated
            due_date: Due date to validate
            
        Returns:
            Validated due date
            
        Raises:
            ValueError: If due_date is before invoice_date
        """
        if hasattr(self, 'invoice_date') and self.invoice_date:
            if due_date < self.invoice_date:
                raise ValueError("Due date cannot be before invoice date")
        
        return due_date
    
    @validates('subtotal', 'tax_amount', 'total_amount')
    def validate_amounts(self, key, value):
        """Validate that monetary amounts are non-negative.
        
        Args:
            key: Field name being validated
            value: Amount to validate
            
        Returns:
            Validated amount as Decimal
            
        Raises:
            ValueError: If amount is negative
        """
        if value is not None:
            decimal_value = Decimal(str(value))
            if decimal_value < 0:
                raise ValueError(f"{key} cannot be negative")
            return decimal_value
        return value
    
    @validates('currency', 'original_currency')
    def validate_currency(self, key, currency):
        """Validate currency code format.
        
        Args:
            key: Field name being validated
            currency: Currency code to validate
            
        Returns:
            Validated currency code in uppercase
            
        Raises:
            ValueError: If currency code is invalid
        """
        if currency:
            currency = currency.upper()
            # Basic validation - 3 letter currency code
            if len(currency) != 3 or not currency.isalpha():
                raise ValueError(f"Invalid currency code: {currency}")
            return currency
        return currency
    
    def __repr__(self):
        """String representation of Invoice."""
        return f"<Invoice(id={self.id}, number='{self.invoice_number}', total={self.total_amount} {self.currency})>"


class LineItem(db.Model):
    """LineItem model representing individual items on an invoice.
    
    Each line item contains a description, quantity, unit price,
    and calculated total for a single item or service on an invoice.
    """
    
    __tablename__ = 'line_items'
    
    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, ForeignKey('invoices.id'), nullable=False)
    description = Column(String(500), nullable=False)
    quantity = Column(Numeric(10, 2), nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)
    total = Column(Numeric(10, 2), nullable=False)
    sort_order = Column(Integer, nullable=False, default=0)
    
    # Relationships
    invoice = relationship('Invoice', back_populates='line_items')
    
    @validates('quantity', 'unit_price', 'total')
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
        """String representation of LineItem."""
        return f"<LineItem(id={self.id}, description='{self.description[:30]}...', total={self.total})>"
