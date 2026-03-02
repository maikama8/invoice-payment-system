"""Invoice management routes for CRUD operations and PDF handling."""
from flask import Blueprint, render_template, request, redirect, url_for, flash, send_file, current_app
from app.auth import login_required
from app.services.invoice_generator import InvoiceGenerator
from app.services.notification_service import NotificationService
from app.services.payment_tracker import PaymentTracker
from app.models.invoice import Invoice, PaymentStatus
from app.models.client import Client
from app import db
from datetime import datetime, date
from decimal import Decimal
from pathlib import Path

invoices_bp = Blueprint('invoices', __name__, url_prefix='/invoices')
invoice_generator = InvoiceGenerator()
notification_service = NotificationService()
payment_tracker = PaymentTracker()


@invoices_bp.route('/')
@login_required
def list_invoices():
    """Display list of invoices with search, filters, sorting, and pagination.
    
    GET parameters:
        q: Search query for invoice number or client name
        status: Filter by payment status
        date_from: Filter by start date (YYYY-MM-DD)
        date_to: Filter by end date (YYYY-MM-DD)
        sort: Sort field (date, amount, client)
        order: Sort order (asc, desc)
        page: Page number for pagination (default: 1)
    """
    # Get query parameters
    search_query = request.args.get('q', '').strip()
    status_filter = request.args.get('status', '').strip()
    date_from = request.args.get('date_from', '').strip()
    date_to = request.args.get('date_to', '').strip()
    sort_by = request.args.get('sort', 'date').strip()
    sort_order = request.args.get('order', 'desc').strip()
    page = request.args.get('page', 1, type=int)
    
    # Start with base query
    query = Invoice.query.join(Client)
    
    # Apply search filter
    if search_query:
        query = query.filter(
            db.or_(
                Invoice.invoice_number.ilike(f'%{search_query}%'),
                Client.name.ilike(f'%{search_query}%')
            )
        )
    
    # Apply status filter
    if status_filter:
        try:
            status_enum = PaymentStatus[status_filter.upper()]
            query = query.filter(Invoice.status == status_enum)
        except KeyError:
            flash(f'Invalid status filter: {status_filter}', 'error')
    
    # Apply date range filters
    if date_from:
        try:
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d').date()
            query = query.filter(Invoice.invoice_date >= date_from_obj)
        except ValueError:
            flash('Invalid date_from format. Use YYYY-MM-DD.', 'error')
    
    if date_to:
        try:
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d').date()
            query = query.filter(Invoice.invoice_date <= date_to_obj)
        except ValueError:
            flash('Invalid date_to format. Use YYYY-MM-DD.', 'error')
    
    # Apply sorting
    if sort_by == 'amount':
        sort_column = Invoice.total_amount
    elif sort_by == 'client':
        sort_column = Client.name
    else:  # default to date
        sort_column = Invoice.invoice_date
    
    if sort_order == 'asc':
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())
    
    # Apply pagination (25 per page as per requirements)
    pagination = query.paginate(page=page, per_page=25, error_out=False)
    invoices = pagination.items
    
    return render_template(
        'invoices/list.html',
        invoices=invoices,
        pagination=pagination,
        search_query=search_query,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
        sort_order=sort_order,
        payment_statuses=PaymentStatus
    )


@invoices_bp.route('/new', methods=['GET', 'POST'])
@login_required
def create_invoice():
    """Display invoice creation form and handle submission.
    
    GET: Display empty form with client selection
    POST: Process form data and create new invoice
    """
    if request.method == 'POST':
        # Extract form data
        client_id = request.form.get('client_id', type=int)
        invoice_date_str = request.form.get('invoice_date', '').strip()
        due_date_str = request.form.get('due_date', '').strip()
        tax_rate = request.form.get('tax_rate', '0', type=float)
        currency = request.form.get('currency', 'NGN').strip()
        notes = request.form.get('notes', '').strip()
        send_email = request.form.get('send_email') == 'on'
        
        # Extract line items
        line_items = []
        item_count = 0
        while True:
            description = request.form.get(f'item_description_{item_count}', '').strip()
            if not description:
                break
            
            quantity_str = request.form.get(f'item_quantity_{item_count}', '').strip()
            unit_price_str = request.form.get(f'item_unit_price_{item_count}', '').strip()
            
            if quantity_str and unit_price_str:
                try:
                    line_items.append({
                        'description': description,
                        'quantity': Decimal(quantity_str),
                        'unit_price': Decimal(unit_price_str)
                    })
                except (ValueError, TypeError):
                    flash(f'Invalid numeric value in line item {item_count + 1}', 'error')
                    return redirect(url_for('invoices.create_invoice'))
            
            item_count += 1
        
        # Validate required fields
        errors = []
        if not client_id:
            errors.append('Client is required.')
        if not invoice_date_str:
            errors.append('Invoice date is required.')
        if not due_date_str:
            errors.append('Due date is required.')
        if not line_items:
            errors.append('At least one line item is required.')
        
        if errors:
            for error in errors:
                flash(error, 'error')
            clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
            return render_template('invoices/form.html', 
                                 invoice=None,
                                 clients=clients,
                                 form_data=request.form)
        
        # Parse dates
        try:
            invoice_date = datetime.strptime(invoice_date_str, '%Y-%m-%d').date()
            due_date = datetime.strptime(due_date_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format. Use YYYY-MM-DD.', 'error')
            clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
            return render_template('invoices/form.html',
                                 invoice=None,
                                 clients=clients,
                                 form_data=request.form)
        
        # Create invoice
        try:
            invoice = invoice_generator.create_invoice(
                client_id=client_id,
                line_items=line_items,
                due_date=due_date,
                tax_rate=tax_rate / 100,  # Convert percentage to decimal
                currency=currency,
                notes=notes,
                invoice_date=invoice_date
            )
            
            # Generate PDF
            pdf_path = invoice_generator.generate_pdf(invoice)
            
            # Send email if requested
            if send_email and invoice.client.email:
                try:
                    notification_service.send_invoice(
                        invoice=invoice,
                        pdf_path=pdf_path,
                        recipient_email=invoice.client.email
                    )
                    flash(f'Invoice {invoice.invoice_number} created and sent to {invoice.client.email}!', 'success')
                except Exception as e:
                    flash(f'Invoice {invoice.invoice_number} created but email failed: {str(e)}', 'warning')
            else:
                flash(f'Invoice {invoice.invoice_number} created successfully!', 'success')
            
            return redirect(url_for('invoices.view_invoice', invoice_id=invoice.id))
            
        except ValueError as e:
            flash(str(e), 'error')
            clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
            return render_template('invoices/form.html',
                                 invoice=None,
                                 clients=clients,
                                 form_data=request.form)
    
    # GET request - display empty form
    clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
    return render_template('invoices/form.html', invoice=None, clients=clients, form_data=None)


@invoices_bp.route('/<int:invoice_id>')
@login_required
def view_invoice(invoice_id):
    """Display invoice detail view.
    
    Args:
        invoice_id: ID of the invoice to view
    """
    invoice = Invoice.query.get_or_404(invoice_id)
    
    # Calculate remaining balance for display
    remaining_balance = payment_tracker.calculate_balance(invoice_id)
    total_paid = invoice.total_amount - remaining_balance
    
    return render_template(
        'invoices/detail.html', 
        invoice=invoice,
        remaining_balance=remaining_balance,
        total_paid=total_paid
    )


@invoices_bp.route('/<int:invoice_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_invoice(invoice_id):
    """Display invoice edit form and handle submission.
    
    Args:
        invoice_id: ID of the invoice to edit
    
    GET: Display form with current invoice data
    POST: Process form data and update invoice
    """
    invoice = Invoice.query.get_or_404(invoice_id)
    
    if request.method == 'POST':
        # Extract form data
        due_date_str = request.form.get('due_date', '').strip()
        notes = request.form.get('notes', '').strip()
        
        # Validate required fields
        if not due_date_str:
            flash('Due date is required.', 'error')
            clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
            return render_template('invoices/form.html',
                                 invoice=invoice,
                                 clients=clients,
                                 form_data=request.form)
        
        # Parse date
        try:
            due_date = datetime.strptime(due_date_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format. Use YYYY-MM-DD.', 'error')
            clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
            return render_template('invoices/form.html',
                                 invoice=invoice,
                                 clients=clients,
                                 form_data=request.form)
        
        # Update invoice
        try:
            if due_date < invoice.invoice_date:
                raise ValueError("Due date cannot be before invoice date")
            
            invoice.due_date = due_date
            invoice.notes = notes
            
            db.session.commit()
            
            # Regenerate PDF with updated information
            invoice_generator.generate_pdf(invoice)
            
            flash(f'Invoice {invoice.invoice_number} updated successfully!', 'success')
            return redirect(url_for('invoices.view_invoice', invoice_id=invoice.id))
            
        except ValueError as e:
            db.session.rollback()
            flash(str(e), 'error')
            clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
            return render_template('invoices/form.html',
                                 invoice=invoice,
                                 clients=clients,
                                 form_data=request.form)
    
    # GET request - display form with current data
    clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
    return render_template('invoices/form.html', invoice=invoice, clients=clients, form_data=None)


@invoices_bp.route('/<int:invoice_id>/delete', methods=['POST'])
@login_required
def delete_invoice(invoice_id):
    """Delete an invoice.
    
    Args:
        invoice_id: ID of the invoice to delete
    
    POST: Delete the invoice and redirect to list
    """
    invoice = Invoice.query.get_or_404(invoice_id)
    invoice_number = invoice.invoice_number
    
    try:
        # Delete associated PDF file if it exists
        if invoice.pdf_path:
            pdf_path = Path(invoice.pdf_path)
            if pdf_path.exists():
                pdf_path.unlink()
        
        db.session.delete(invoice)
        db.session.commit()
        
        flash(f'Invoice {invoice_number} deleted successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Failed to delete invoice: {str(e)}', 'error')
    
    return redirect(url_for('invoices.list_invoices'))


@invoices_bp.route('/<int:invoice_id>/download')
@login_required
def download_pdf(invoice_id):
    """Download invoice PDF.
    
    Args:
        invoice_id: ID of the invoice to download
    
    Returns:
        PDF file download
    """
    invoice = Invoice.query.get_or_404(invoice_id)
    
    if not invoice.pdf_path:
        flash('PDF not found for this invoice.', 'error')
        return redirect(url_for('invoices.view_invoice', invoice_id=invoice_id))
    
    pdf_path = Path(invoice.pdf_path)
    
    if not pdf_path.exists():
        flash('PDF file not found on disk.', 'error')
        return redirect(url_for('invoices.view_invoice', invoice_id=invoice_id))
    
    return send_file(
        pdf_path,
        as_attachment=True,
        download_name=f'{invoice.invoice_number}.pdf',
        mimetype='application/pdf'
    )


@invoices_bp.route('/<int:invoice_id>/send', methods=['POST'])
@login_required
def send_email(invoice_id):
    """Send invoice email to client.
    
    Args:
        invoice_id: ID of the invoice to send
    
    POST: Send email and redirect back to invoice detail
    """
    invoice = Invoice.query.get_or_404(invoice_id)
    
    if not invoice.client.email:
        flash('Client does not have an email address.', 'error')
        return redirect(url_for('invoices.view_invoice', invoice_id=invoice_id))
    
    if not invoice.pdf_path:
        flash('PDF not found. Generating PDF...', 'info')
        try:
            pdf_path = invoice_generator.generate_pdf(invoice)
        except Exception as e:
            flash(f'Failed to generate PDF: {str(e)}', 'error')
            return redirect(url_for('invoices.view_invoice', invoice_id=invoice_id))
    else:
        pdf_path = Path(invoice.pdf_path)
    
    try:
        success = notification_service.send_invoice(
            invoice=invoice,
            pdf_path=pdf_path,
            recipient_email=invoice.client.email
        )
        
        if success:
            flash(f'Invoice sent to {invoice.client.email} successfully!', 'success')
        else:
            flash(f'Failed to send invoice to {invoice.client.email}.', 'error')
            
    except Exception as e:
        flash(f'Error sending invoice: {str(e)}', 'error')
    
    return redirect(url_for('invoices.view_invoice', invoice_id=invoice_id))
