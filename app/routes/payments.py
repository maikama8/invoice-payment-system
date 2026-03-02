"""Payment management routes for recording and viewing payments."""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from app.auth import login_required
from app.services.payment_tracker import PaymentTracker
from app.models.invoice import Invoice
from app import db
from datetime import datetime, date
from decimal import Decimal

payments_bp = Blueprint('payments', __name__, url_prefix='/payments')
payment_tracker = PaymentTracker()


@payments_bp.route('/invoice/<int:invoice_id>/record', methods=['GET', 'POST'])
@login_required
def record_payment(invoice_id):
    """Display payment recording form and handle submission.
    
    Args:
        invoice_id: ID of the invoice to record payment for
    
    GET: Display payment form with invoice details
    POST: Process payment and update invoice status
    """
    invoice = Invoice.query.get_or_404(invoice_id)
    
    # Calculate remaining balance
    remaining_balance = payment_tracker.calculate_balance(invoice_id)
    
    if request.method == 'POST':
        # Extract form data
        amount_str = request.form.get('amount', '').strip()
        payment_date_str = request.form.get('payment_date', '').strip()
        payment_method = request.form.get('payment_method', '').strip()
        notes = request.form.get('notes', '').strip()
        
        # Validate required fields
        errors = []
        if not amount_str:
            errors.append('Payment amount is required.')
        if not payment_date_str:
            errors.append('Payment date is required.')
        
        if errors:
            for error in errors:
                flash(error, 'error')
            return render_template(
                'payments/record.html',
                invoice=invoice,
                remaining_balance=remaining_balance,
                form_data=request.form
            )
        
        # Parse and validate amount
        try:
            amount = Decimal(amount_str)
            if amount <= 0:
                raise ValueError("Payment amount must be positive")
            if amount > remaining_balance:
                raise ValueError(f"Payment amount cannot exceed remaining balance of {invoice.currency} {remaining_balance:,.2f}")
        except (ValueError, TypeError) as e:
            flash(str(e), 'error')
            return render_template(
                'payments/record.html',
                invoice=invoice,
                remaining_balance=remaining_balance,
                form_data=request.form
            )
        
        # Parse payment date
        try:
            payment_date = datetime.strptime(payment_date_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format. Use YYYY-MM-DD.', 'error')
            return render_template(
                'payments/record.html',
                invoice=invoice,
                remaining_balance=remaining_balance,
                form_data=request.form
            )
        
        # Record payment
        try:
            payment = payment_tracker.record_payment(
                invoice_id=invoice_id,
                amount=amount,
                payment_date=payment_date,
                payment_method=payment_method,
                notes=notes
            )
            
            # Calculate new balance
            new_balance = payment_tracker.calculate_balance(invoice_id)
            
            if new_balance == 0:
                flash(f'Payment of {invoice.currency} {amount:,.2f} recorded successfully! Invoice is now fully paid.', 'success')
            else:
                flash(f'Payment of {invoice.currency} {amount:,.2f} recorded successfully! Remaining balance: {invoice.currency} {new_balance:,.2f}', 'success')
            
            return redirect(url_for('payments.payment_history', invoice_id=invoice_id))
            
        except ValueError as e:
            flash(str(e), 'error')
            return render_template(
                'payments/record.html',
                invoice=invoice,
                remaining_balance=remaining_balance,
                form_data=request.form
            )
    
    # GET request - display payment form
    return render_template(
        'payments/record.html',
        invoice=invoice,
        remaining_balance=remaining_balance,
        form_data=None
    )


@payments_bp.route('/invoice/<int:invoice_id>/history')
@login_required
def payment_history(invoice_id):
    """Display payment history for an invoice.
    
    Args:
        invoice_id: ID of the invoice to view payment history for
    
    Shows all payments made against the invoice with running balance.
    """
    invoice = Invoice.query.get_or_404(invoice_id)
    
    # Get payment history
    payments = payment_tracker.get_payment_history(invoice_id)
    
    # Calculate remaining balance
    remaining_balance = payment_tracker.calculate_balance(invoice_id)
    
    # Calculate total paid
    total_paid = invoice.total_amount - remaining_balance
    
    return render_template(
        'payments/history.html',
        invoice=invoice,
        payments=payments,
        remaining_balance=remaining_balance,
        total_paid=total_paid
    )
