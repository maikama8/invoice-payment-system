"""EmailDelivery model for tracking email notifications."""
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, DateTime, Enum as SQLEnum
from sqlalchemy.orm import relationship, validates
from app import db
from datetime import datetime
import enum


class EmailType(enum.Enum):
    """Enumeration of possible email types."""
    INVOICE = "invoice"
    REMINDER = "reminder"


class EmailDelivery(db.Model):
    """EmailDelivery model for tracking email notification status.
    
    Tracks email delivery attempts, success/failure status, retry counts,
    and error messages for invoice and reminder emails.
    """
    
    __tablename__ = 'email_deliveries'
    
    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, ForeignKey('invoices.id'), nullable=False)
    recipient_email = Column(String(200), nullable=False)
    email_type = Column(SQLEnum(EmailType), nullable=False)
    sent_at = Column(DateTime, nullable=True)
    is_successful = Column(Boolean, nullable=False, default=False)
    retry_count = Column(Integer, nullable=False, default=0)
    error_message = Column(String(1000), nullable=True)
    
    # Relationships
    invoice = relationship('Invoice', backref='email_deliveries')
    
    @validates('recipient_email')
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
            raise ValueError("Recipient email address is required")
        
        # Basic email validation
        import re
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            raise ValueError(f"Invalid email format: {email}")
        
        return email.lower()
    
    @validates('retry_count')
    def validate_retry_count(self, key, retry_count):
        """Validate that retry count is non-negative.
        
        Args:
            key: Field name being validated
            retry_count: Retry count to validate
            
        Returns:
            Validated retry count
            
        Raises:
            ValueError: If retry count is negative
        """
        if retry_count is not None and retry_count < 0:
            raise ValueError("Retry count cannot be negative")
        
        return retry_count
    
    def __repr__(self):
        """String representation of EmailDelivery."""
        return f"<EmailDelivery(id={self.id}, invoice_id={self.invoice_id}, type='{self.email_type}', successful={self.is_successful})>"
