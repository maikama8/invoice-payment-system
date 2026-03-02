"""Export routes for generating CSV downloads."""
from flask import Blueprint, request, send_file, flash, redirect, url_for
from app.auth import login_required
from app.services.export_service import ExportService
from app.models.invoice import PaymentStatus
from datetime import datetime
from pathlib import Path

exports_bp = Blueprint('exports', __name__, url_prefix='/exports')
export_service = ExportService()


@exports_bp.route('/invoices')
@login_required
def export_invoices():
    """Export invoices to CSV with optional filters.
    
    GET parameters:
        date_from: Start date filter (YYYY-MM-DD)
        date_to: End date filter (YYYY-MM-DD)
        client_id: Client ID filter
        status: Payment status filter
    
    Returns:
        CSV file download
    """
    # Get query parameters
    date_from = request.args.get('date_from', '').strip()
    date_to = request.args.get('date_to', '').strip()
    client_id = request.args.get('client_id', type=int)
    status_filter = request.args.get('status', '').strip()
    
    # Parse dates
    start_date = None
    end_date = None
    
    if date_from:
        try:
            start_date = datetime.strptime(date_from, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date_from format. Use YYYY-MM-DD.', 'error')
            return redirect(url_for('invoices.list_invoices'))
    
    if date_to:
        try:
            end_date = datetime.strptime(date_to, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date_to format. Use YYYY-MM-DD.', 'error')
            return redirect(url_for('invoices.list_invoices'))
    
    # Parse status
    status = None
    if status_filter:
        try:
            status = PaymentStatus[status_filter.upper()]
        except KeyError:
            flash(f'Invalid status filter: {status_filter}', 'error')
            return redirect(url_for('invoices.list_invoices'))
    
    # Generate export
    try:
        filepath = export_service.export_invoices(
            start_date=start_date,
            end_date=end_date,
            client_id=client_id,
            status=status
        )
        
        return send_file(
            filepath,
            as_attachment=True,
            download_name=filepath.name,
            mimetype='text/csv'
        )
    except Exception as e:
        flash(f'Failed to export invoices: {str(e)}', 'error')
        return redirect(url_for('invoices.list_invoices'))


@exports_bp.route('/payments')
@login_required
def export_payments():
    """Export payments to CSV with optional date range filter.
    
    GET parameters:
        date_from: Start date filter (YYYY-MM-DD)
        date_to: End date filter (YYYY-MM-DD)
    
    Returns:
        CSV file download
    """
    # Get query parameters
    date_from = request.args.get('date_from', '').strip()
    date_to = request.args.get('date_to', '').strip()
    
    # Parse dates
    start_date = None
    end_date = None
    
    if date_from:
        try:
            start_date = datetime.strptime(date_from, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date_from format. Use YYYY-MM-DD.', 'error')
            return redirect(url_for('payments.payment_history'))
    
    if date_to:
        try:
            end_date = datetime.strptime(date_to, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date_to format. Use YYYY-MM-DD.', 'error')
            return redirect(url_for('payments.payment_history'))
    
    # Generate export
    try:
        filepath = export_service.export_payments(
            start_date=start_date,
            end_date=end_date
        )
        
        return send_file(
            filepath,
            as_attachment=True,
            download_name=filepath.name,
            mimetype='text/csv'
        )
    except Exception as e:
        flash(f'Failed to export payments: {str(e)}', 'error')
        return redirect(url_for('payments.payment_history'))


@exports_bp.route('/clients')
@login_required
def export_clients():
    """Export all clients to CSV.
    
    Returns:
        CSV file download
    """
    try:
        filepath = export_service.export_clients()
        
        return send_file(
            filepath,
            as_attachment=True,
            download_name=filepath.name,
            mimetype='text/csv'
        )
    except Exception as e:
        flash(f'Failed to export clients: {str(e)}', 'error')
        return redirect(url_for('clients.list_clients'))
