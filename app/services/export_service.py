"""Export service for generating CSV files from system data."""
from typing import Optional, List
from pathlib import Path
from datetime import date
from decimal import Decimal
import csv
import tempfile
from app import db
from app.models import Invoice, Payment, Client, PaymentStatus


class ExportService:
    """Generates CSV exports of system data with filtering capabilities.
    
    Provides methods for exporting invoices, payments, and clients to CSV format
    with proper headers, UTF-8 encoding, and performance optimization for large datasets.
    """
    
    def __init__(self, export_dir: Optional[Path] = None):
        """Initialize ExportService with optional custom export directory.
        
        Args:
            export_dir: Directory for storing export files. If None, uses temp directory.
        """
        self.export_dir = export_dir or Path(tempfile.gettempdir())
        self.export_dir.mkdir(parents=True, exist_ok=True)
    
    def export_invoices(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        client_id: Optional[int] = None,
        status: Optional[PaymentStatus] = None
    ) -> Path:
        """Export invoice data to CSV with optional filters.
        
        Generates a CSV file containing all invoice fields with filtering by
        date range, client, and payment status. Optimized for datasets up to 10,000 records.
        
        Args:
            start_date: Filter invoices from this date (inclusive)
            end_date: Filter invoices to this date (inclusive)
            client_id: Filter invoices for specific client
            status: Filter invoices by payment status
            
        Returns:
            Path to generated CSV file
        """
        # Build query with filters
        query = db.session.query(Invoice).join(Client)
        
        if start_date:
            query = query.filter(Invoice.invoice_date >= start_date)
        if end_date:
            query = query.filter(Invoice.invoice_date <= end_date)
        if client_id:
            query = query.filter(Invoice.client_id == client_id)
        if status:
            query = query.filter(Invoice.status == status)
        
        # Order by invoice date for consistent output
        query = query.order_by(Invoice.invoice_date.desc(), Invoice.invoice_number)
        
        # Generate filename with timestamp
        timestamp = date.today().strftime('%Y%m%d')
        filename = f"invoices_export_{timestamp}.csv"
        filepath = self.export_dir / filename
        
        # Write CSV with UTF-8 encoding
        with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            
            # Write header
            writer.writerow([
                'Invoice Number',
                'Client Name',
                'Client Email',
                'Invoice Date',
                'Due Date',
                'Subtotal',
                'Tax Amount',
                'Total Amount',
                'Currency',
                'Original Currency',
                'Original Amount',
                'Status',
                'Notes',
                'Created At',
                'Updated At'
            ])
            
            # Write data rows in batches for performance
            batch_size = 1000
            offset = 0
            
            while True:
                invoices = query.limit(batch_size).offset(offset).all()
                if not invoices:
                    break
                
                for invoice in invoices:
                    writer.writerow([
                        invoice.invoice_number,
                        invoice.client.name,
                        invoice.client.email,
                        invoice.invoice_date.isoformat(),
                        invoice.due_date.isoformat(),
                        str(invoice.subtotal),
                        str(invoice.tax_amount),
                        str(invoice.total_amount),
                        invoice.currency,
                        invoice.original_currency or '',
                        str(invoice.original_amount) if invoice.original_amount else '',
                        invoice.status.value,
                        invoice.notes or '',
                        invoice.created_at.isoformat() if invoice.created_at else '',
                        invoice.updated_at.isoformat() if invoice.updated_at else ''
                    ])
                
                offset += batch_size
        
        return filepath

    def export_payments(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None
    ) -> Path:
        """Export payment transaction data to CSV with date range filtering.
        
        Generates a CSV file containing all payment fields with optional
        date range filtering. Optimized for datasets up to 10,000 records.
        
        Args:
            start_date: Filter payments from this date (inclusive)
            end_date: Filter payments to this date (inclusive)
            
        Returns:
            Path to generated CSV file
        """
        # Build query with filters
        query = db.session.query(Payment).join(Invoice).join(Client)
        
        if start_date:
            query = query.filter(Payment.payment_date >= start_date)
        if end_date:
            query = query.filter(Payment.payment_date <= end_date)
        
        # Order by payment date for consistent output
        query = query.order_by(Payment.payment_date.desc(), Payment.id)
        
        # Generate filename with timestamp
        timestamp = date.today().strftime('%Y%m%d')
        filename = f"payments_export_{timestamp}.csv"
        filepath = self.export_dir / filename
        
        # Write CSV with UTF-8 encoding
        with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            
            # Write header
            writer.writerow([
                'Payment ID',
                'Invoice Number',
                'Client Name',
                'Client Email',
                'Payment Amount',
                'Payment Date',
                'Payment Method',
                'Invoice Total',
                'Currency',
                'Notes',
                'Created At'
            ])
            
            # Write data rows in batches for performance
            batch_size = 1000
            offset = 0
            
            while True:
                payments = query.limit(batch_size).offset(offset).all()
                if not payments:
                    break
                
                for payment in payments:
                    writer.writerow([
                        payment.id,
                        payment.invoice.invoice_number,
                        payment.invoice.client.name,
                        payment.invoice.client.email,
                        str(payment.amount),
                        payment.payment_date.isoformat(),
                        payment.payment_method or '',
                        str(payment.invoice.total_amount),
                        payment.invoice.currency,
                        payment.notes or '',
                        payment.created_at.isoformat() if payment.created_at else ''
                    ])
                
                offset += batch_size
        
        return filepath
    
    def export_clients(self) -> Path:
        """Export all client data to CSV.
        
        Generates a CSV file containing all client fields, excluding deleted clients.
        Optimized for datasets up to 10,000 records.
        
        Returns:
            Path to generated CSV file
        """
        # Query all non-deleted clients
        query = db.session.query(Client).filter(Client.is_deleted == False)
        
        # Order by name for consistent output
        query = query.order_by(Client.name)
        
        # Generate filename with timestamp
        timestamp = date.today().strftime('%Y%m%d')
        filename = f"clients_export_{timestamp}.csv"
        filepath = self.export_dir / filename
        
        # Write CSV with UTF-8 encoding
        with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            
            # Write header
            writer.writerow([
                'Client ID',
                'Name',
                'Email',
                'Phone',
                'Address',
                'Tax ID',
                'Created At',
                'Updated At'
            ])
            
            # Write data rows in batches for performance
            batch_size = 1000
            offset = 0
            
            while True:
                clients = query.limit(batch_size).offset(offset).all()
                if not clients:
                    break
                
                for client in clients:
                    writer.writerow([
                        client.id,
                        client.name,
                        client.email,
                        client.phone or '',
                        client.address or '',
                        client.tax_id or '',
                        client.created_at.isoformat() if client.created_at else '',
                        client.updated_at.isoformat() if client.updated_at else ''
                    ])
                
                offset += batch_size
        
        return filepath
