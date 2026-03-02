"""Payment model for tracking invoice payments."""
from sqlalchemy import Column, Integer, String, Numeric, Date, ForeignKey, DateTime
from sqlalchemy.orm import relationship, validates
from app import db
from decimal import Decimal
from datetime import datetime


class Payment(db.Model):
    """Payment model representing a payment transaction against an invoice.
    
    Tracks payment amounts, dates, methods, and maintains an audit trail
    of all payments received for invoices.
    """
    
    __tablename__ = 'payments'
    
    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, ForeignKey('invoices.id'), nullable=False)
    amount = Column(Numeric(10, 2), nullable=False)
    payment_date = Column(Date, nullable=False)
    payment_method = Column(String(100), nullable=True)
    notes = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Relationships
    invoice = relationship('Invoice', back_populates='payments')
    
    @validates('amount')
    def validate_amount(self, key, amount):
        """Validate that payment amount is positive.
        
        Args:
            key: Field name being validated
            amount: Payment amount to validate
            
        Returns:
            Validated amount as Decimal
            
        Raises:
            ValueError: If amount is not positive
        """
        if amount is not None:
            decimal_value = Decimal(str(amount))
            if decimal_value <= 0:
                raise ValueError("Payment amount must be positive")
            return decimal_value
        return amount
    
    def __repr__(self):
        """String representation of Payment."""
        return f"<Payment(id={self.id}, invoice_id={self.invoice_id}, amount={self.amount})>"
