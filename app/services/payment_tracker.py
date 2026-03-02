"""Payment tracking service for invoice payment management."""
from typing import List
from decimal import Decimal
from datetime import date
from sqlalchemy.exc import IntegrityError
from app import db
from app.models.payment import Payment
from app.models.invoice import Invoice, PaymentStatus


class PaymentTracker:
    """Manages payment tracking and invoice status updates.
    
    Provides methods for recording payments, tracking payment history,
    calculating balances, and identifying overdue invoices with automatic
    status transitions.
    """
    
    def record_payment(
        self,
        invoice_id: int,
        amount: Decimal,
        payment_date: date,
        payment_method: str = "",
        notes: str = ""
    ) -> Payment:
        """Record a payment and update invoice status.
        
        Validates payment amount against remaining balance, creates payment
        record, and automatically updates invoice status based on payment
        amount (Unpaid → Partially_Paid → Paid).
        
        Args:
            invoice_id: ID of invoice receiving payment
            amount: Payment amount (must be positive and not exceed balance)
            payment_date: Date payment was received
            payment_method: Method of payment (optional)
            notes: Additional payment notes (optional)
            
        Returns:
            Created Payment instance
            
        Raises:
            ValueError: If invoice not found, amount invalid, or exceeds balance
        """
        # Retrieve invoice
        invoice = db.session.get(Invoice, invoice_id)
        if not invoice:
            raise ValueError(f"Invoice with ID {invoice_id} not found")
        
        # Convert amount to Decimal if needed
        if not isinstance(amount, Decimal):
            amount = Decimal(str(amount))
        
        # Validate amount is positive
        if amount <= 0:
            raise ValueError("Payment amount must be positive")
        
        # Calculate remaining balance
        remaining_balance = self.calculate_balance(invoice_id)
        
        # Validate payment doesn't exceed balance
        if amount > remaining_balance:
            raise ValueError(
                f"Payment amount {amount} exceeds remaining balance {remaining_balance}"
            )
        
        # Create payment record
        payment = Payment(
            invoice_id=invoice_id,
            amount=amount,
            payment_date=payment_date,
            payment_method=payment_method,
            notes=notes
        )
        
        try:
            db.session.add(payment)
            
            # Update invoice status based on new balance
            new_balance = remaining_balance - amount
            
            if new_balance == 0:
                invoice.status = PaymentStatus.PAID
            elif new_balance < invoice.total_amount:
                invoice.status = PaymentStatus.PARTIALLY_PAID
            
            db.session.commit()
            return payment
            
        except IntegrityError as e:
            db.session.rollback()
            raise ValueError(f"Database error: {str(e)}")
        except Exception as e:
            db.session.rollback()
            raise
    
    def get_payment_status(self, invoice_id: int) -> PaymentStatus:
        """Return current payment status for an invoice.
        
        Args:
            invoice_id: ID of invoice to check
            
        Returns:
            Current PaymentStatus enum value
            
        Raises:
            ValueError: If invoice not found
        """
        invoice = db.session.get(Invoice, invoice_id)
        if not invoice:
            raise ValueError(f"Invoice with ID {invoice_id} not found")
        
        return invoice.status
    
    def get_payment_history(self, invoice_id: int) -> List[Payment]:
        """Return all payments for an invoice.
        
        Returns payments ordered by payment date (oldest first) to provide
        a chronological audit trail.
        
        Args:
            invoice_id: ID of invoice to get payment history for
            
        Returns:
            List of Payment instances ordered by payment_date
            
        Raises:
            ValueError: If invoice not found
        """
        invoice = db.session.get(Invoice, invoice_id)
        if not invoice:
            raise ValueError(f"Invoice with ID {invoice_id} not found")
        
        return Payment.query.filter_by(
            invoice_id=invoice_id
        ).order_by(Payment.payment_date.asc()).all()
    
    def get_overdue_invoices(self) -> List[Invoice]:
        """Return all invoices past due date without full payment.
        
        Identifies invoices where:
        - Due date has passed (due_date < today)
        - Payment status is not PAID
        
        Also automatically updates status to OVERDUE for qualifying invoices.
        
        Returns:
            List of overdue Invoice instances
        """
        today = date.today()
        
        # Find invoices past due date that aren't fully paid
        overdue_invoices = Invoice.query.filter(
            Invoice.due_date < today,
            Invoice.status != PaymentStatus.PAID
        ).all()
        
        # Update status to OVERDUE for any that aren't already marked
        for invoice in overdue_invoices:
            if invoice.status != PaymentStatus.OVERDUE:
                invoice.status = PaymentStatus.OVERDUE
        
        if overdue_invoices:
            db.session.commit()
        
        return overdue_invoices
    
    def calculate_balance(self, invoice_id: int) -> Decimal:
        """Calculate remaining balance for an invoice.
        
        Computes the difference between invoice total and sum of all
        payments received.
        
        Args:
            invoice_id: ID of invoice to calculate balance for
            
        Returns:
            Remaining balance as Decimal
            
        Raises:
            ValueError: If invoice not found
        """
        invoice = db.session.get(Invoice, invoice_id)
        if not invoice:
            raise ValueError(f"Invoice with ID {invoice_id} not found")
        
        # Calculate total payments
        total_payments = db.session.query(
            db.func.coalesce(db.func.sum(Payment.amount), 0)
        ).filter(
            Payment.invoice_id == invoice_id
        ).scalar()
        
        # Convert to Decimal for precision
        total_payments = Decimal(str(total_payments))
        
        # Calculate remaining balance
        remaining = invoice.total_amount - total_payments
        
        return remaining
