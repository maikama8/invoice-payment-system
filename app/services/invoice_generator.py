"""Invoice generation service for creating and managing invoices."""
from typing import List, Dict, Any
from decimal import Decimal
from datetime import date
from pathlib import Path
import json
from sqlalchemy.exc import IntegrityError
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_RIGHT, TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from flask import current_app

from app import db
from app.models.invoice import Invoice, LineItem, PaymentStatus
from app.models.client import Client


class InvoiceGenerator:
    """Manages invoice creation, PDF generation, and serialization.
    
    Provides methods for creating invoices with validation, generating PDF documents,
    and serializing/deserializing invoice data.
    """
    
    def create_invoice(
        self,
        client_id: int,
        line_items: List[Dict[str, Any]],
        due_date: date,
        tax_rate: float = 0.0,
        currency: str = "NGN",
        notes: str = "",
        invoice_date: date = None
    ) -> Invoice:
        """Create a new invoice with validation and sequential numbering.
        
        Args:
            client_id: ID of the client for this invoice
            line_items: List of line item dicts with 'description', 'quantity', 'unit_price'
            due_date: Payment due date
            tax_rate: Tax rate as decimal (e.g., 0.075 for 7.5%)
            currency: Currency code (default: NGN)
            notes: Optional notes for the invoice
            invoice_date: Invoice date (default: today)
            
        Returns:
            Created Invoice instance
            
        Raises:
            ValueError: If validation fails
        """
        # Validate client exists
        client = Client.query.filter_by(id=client_id, is_deleted=False).first()
        if not client:
            raise ValueError(f"Client with ID {client_id} not found")
        
        # Validate line items
        if not line_items or len(line_items) == 0:
            raise ValueError("Invoice must have at least one line item")
        
        # Set invoice date
        if invoice_date is None:
            invoice_date = date.today()
        
        # Validate dates
        if due_date < invoice_date:
            raise ValueError("Due date cannot be before invoice date")
        
        # Validate tax rate
        if tax_rate < 0 or tax_rate > 1:
            raise ValueError("Tax rate must be between 0 and 1")
        
        # Generate sequential invoice number
        invoice_number = self._generate_invoice_number()
        
        # Calculate totals
        subtotal = Decimal('0')
        validated_items = []
        
        for idx, item in enumerate(line_items):
            # Validate line item fields
            if 'description' not in item or not item['description']:
                raise ValueError(f"Line item {idx + 1}: description is required")
            
            if 'quantity' not in item:
                raise ValueError(f"Line item {idx + 1}: quantity is required")
            
            if 'unit_price' not in item:
                raise ValueError(f"Line item {idx + 1}: unit_price is required")
            
            try:
                quantity = Decimal(str(item['quantity']))
                unit_price = Decimal(str(item['unit_price']))
            except (ValueError, TypeError) as e:
                raise ValueError(f"Line item {idx + 1}: invalid numeric value - {str(e)}")
            
            # Validate positive values
            if quantity <= 0:
                raise ValueError(f"Line item {idx + 1}: quantity must be positive")
            
            if unit_price <= 0:
                raise ValueError(f"Line item {idx + 1}: unit_price must be positive")
            
            # Calculate line total
            line_total = quantity * unit_price
            subtotal += line_total
            
            validated_items.append({
                'description': item['description'].strip(),
                'quantity': quantity,
                'unit_price': unit_price,
                'total': line_total,
                'sort_order': idx
            })
        
        # Calculate tax and total
        tax_amount = subtotal * Decimal(str(tax_rate))
        total_amount = subtotal + tax_amount
        
        # Create invoice
        invoice = Invoice(
            invoice_number=invoice_number,
            client_id=client_id,
            invoice_date=invoice_date,
            due_date=due_date,
            subtotal=subtotal,
            tax_amount=tax_amount,
            total_amount=total_amount,
            currency=currency.upper(),
            status=PaymentStatus.UNPAID,
            notes=notes.strip() if notes else ""
        )
        
        try:
            db.session.add(invoice)
            db.session.flush()  # Get invoice ID
            
            # Create line items
            for item_data in validated_items:
                line_item = LineItem(
                    invoice_id=invoice.id,
                    description=item_data['description'],
                    quantity=item_data['quantity'],
                    unit_price=item_data['unit_price'],
                    total=item_data['total'],
                    sort_order=item_data['sort_order']
                )
                db.session.add(line_item)
            
            db.session.commit()
            return invoice
            
        except IntegrityError as e:
            db.session.rollback()
            raise ValueError(f"Database error: {str(e)}")
        except Exception as e:
            db.session.rollback()
            raise
    
    def _generate_invoice_number(self) -> str:
        """Generate sequential invoice number in format INV-0001.
        
        Returns:
            Sequential invoice number string
        """
        # Get the last invoice number
        last_invoice = Invoice.query.order_by(Invoice.id.desc()).first()
        
        if last_invoice and last_invoice.invoice_number:
            # Extract number from last invoice (e.g., "INV-0001" -> 1)
            try:
                last_number = int(last_invoice.invoice_number.split('-')[1])
                next_number = last_number + 1
            except (IndexError, ValueError):
                # If parsing fails, start from 1
                next_number = 1
        else:
            next_number = 1
        
        return f"INV-{next_number:04d}"
    
    def generate_pdf(self, invoice: Invoice) -> Path:
        """Generate a PDF document for the invoice using ReportLab.
        
        Args:
            invoice: Invoice instance to generate PDF for
            
        Returns:
            Path to the generated PDF file
            
        Raises:
            ValueError: If invoice is invalid or PDF generation fails
        """
        if not invoice:
            raise ValueError("Invoice is required")
        
        if not invoice.client:
            raise ValueError("Invoice must have a client")
        
        # Ensure PDF storage directory exists
        pdf_dir = current_app.config['PDF_STORAGE_PATH']
        pdf_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename
        filename = f"{invoice.invoice_number}.pdf"
        pdf_path = pdf_dir / filename
        
        # Create PDF document
        doc = SimpleDocTemplate(
            str(pdf_path),
            pagesize=letter,
            rightMargin=0.75*inch,
            leftMargin=0.75*inch,
            topMargin=0.75*inch,
            bottomMargin=0.75*inch
        )
        
        # Container for PDF elements
        elements = []
        styles = getSampleStyleSheet()
        
        # Custom styles
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#2C3E50'),
            spaceAfter=30,
            alignment=TA_CENTER
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor('#34495E'),
            spaceAfter=12
        )
        
        # Company branding
        company_name = current_app.config.get('COMPANY_NAME', 'Your Company Name')
        company_address = current_app.config.get('COMPANY_ADDRESS', '')
        company_phone = current_app.config.get('COMPANY_PHONE', '')
        company_email = current_app.config.get('COMPANY_EMAIL', '')
        
        elements.append(Paragraph(company_name, title_style))
        
        if company_address:
            elements.append(Paragraph(company_address, styles['Normal']))
        if company_phone:
            elements.append(Paragraph(f"Phone: {company_phone}", styles['Normal']))
        if company_email:
            elements.append(Paragraph(f"Email: {company_email}", styles['Normal']))
        
        elements.append(Spacer(1, 0.3*inch))
        
        # Invoice header
        elements.append(Paragraph("INVOICE", heading_style))
        
        header_data = [
            ['Invoice Number:', invoice.invoice_number],
            ['Invoice Date:', invoice.invoice_date.strftime('%Y-%m-%d')],
            ['Due Date:', invoice.due_date.strftime('%Y-%m-%d')],
            ['Status:', invoice.status.value]
        ]
        
        header_table = Table(header_data, colWidths=[2*inch, 3*inch])
        header_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#34495E')),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        
        elements.append(header_table)
        elements.append(Spacer(1, 0.3*inch))
        
        # Client information
        elements.append(Paragraph("Bill To:", heading_style))
        
        client_info = [invoice.client.name]
        if invoice.client.email:
            client_info.append(f"Email: {invoice.client.email}")
        if invoice.client.phone:
            client_info.append(f"Phone: {invoice.client.phone}")
        if invoice.client.address:
            client_info.append(invoice.client.address)
        if invoice.client.tax_id:
            client_info.append(f"Tax ID: {invoice.client.tax_id}")
        
        for line in client_info:
            elements.append(Paragraph(line, styles['Normal']))
        
        elements.append(Spacer(1, 0.3*inch))
        
        # Line items table
        elements.append(Paragraph("Items:", heading_style))
        
        # Table header
        table_data = [['Description', 'Quantity', 'Unit Price', 'Total']]
        
        # Currency symbol
        currency_symbol = self._get_currency_symbol(invoice.currency)
        
        # Add line items
        for item in invoice.line_items:
            table_data.append([
                item.description,
                str(item.quantity),
                f"{currency_symbol}{item.unit_price:,.2f}",
                f"{currency_symbol}{item.total:,.2f}"
            ])
        
        # Create table
        items_table = Table(table_data, colWidths=[3.5*inch, 1*inch, 1.25*inch, 1.25*inch])
        items_table.setStyle(TableStyle([
            # Header row
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#34495E')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            
            # Data rows
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('ALIGN', (1, 1), (-1, -1), 'RIGHT'),
            ('ALIGN', (0, 1), (0, -1), 'LEFT'),
            
            # Grid
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            
            # Alternating row colors
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#F8F9FA')])
        ]))
        
        elements.append(items_table)
        elements.append(Spacer(1, 0.2*inch))
        
        # Totals section
        totals_data = [
            ['Subtotal:', f"{currency_symbol}{invoice.subtotal:,.2f}"],
            ['Tax:', f"{currency_symbol}{invoice.tax_amount:,.2f}"],
            ['Total:', f"{currency_symbol}{invoice.total_amount:,.2f}"]
        ]
        
        totals_table = Table(totals_data, colWidths=[5*inch, 2*inch])
        totals_table.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTNAME', (1, 0), (1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#34495E')),
            
            # Make total row stand out
            ('FONTNAME', (0, 2), (-1, 2), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 2), (-1, 2), 12),
            ('TEXTCOLOR', (0, 2), (-1, 2), colors.HexColor('#2C3E50')),
            ('LINEABOVE', (0, 2), (-1, 2), 1, colors.HexColor('#34495E')),
        ]))
        
        elements.append(totals_table)
        
        # Notes section
        if invoice.notes:
            elements.append(Spacer(1, 0.3*inch))
            elements.append(Paragraph("Notes:", heading_style))
            elements.append(Paragraph(invoice.notes, styles['Normal']))
        
        # Build PDF
        try:
            doc.build(elements)
            
            # Update invoice with PDF path
            invoice.pdf_path = str(pdf_path)
            db.session.commit()
            
            return pdf_path
            
        except Exception as e:
            raise ValueError(f"PDF generation failed: {str(e)}")
    
    def _get_currency_symbol(self, currency: str) -> str:
        """Get currency symbol for a currency code.
        
        Args:
            currency: Currency code (e.g., 'NGN', 'USD')
            
        Returns:
            Currency symbol string
        """
        symbols = {
            'NGN': '₦',
            'USD': '$',
            'EUR': '€',
            'GBP': '£'
        }
        return symbols.get(currency.upper(), currency.upper() + ' ')
    
    def serialize_invoice(self, invoice: Invoice) -> str:
        """Convert invoice object to JSON string.
        
        Args:
            invoice: Invoice instance to serialize
            
        Returns:
            JSON string representation of the invoice
            
        Raises:
            ValueError: If invoice is invalid
        """
        if not invoice:
            raise ValueError("Invoice is required")
        
        # Build invoice data dictionary
        invoice_data = {
            'id': invoice.id,
            'invoice_number': invoice.invoice_number,
            'client_id': invoice.client_id,
            'client_name': invoice.client.name if invoice.client else None,
            'invoice_date': invoice.invoice_date.isoformat(),
            'due_date': invoice.due_date.isoformat(),
            'subtotal': str(invoice.subtotal),
            'tax_amount': str(invoice.tax_amount),
            'total_amount': str(invoice.total_amount),
            'currency': invoice.currency,
            'status': invoice.status.value,
            'notes': invoice.notes,
            'line_items': []
        }
        
        # Add line items
        for item in invoice.line_items:
            invoice_data['line_items'].append({
                'description': item.description,
                'quantity': str(item.quantity),
                'unit_price': str(item.unit_price),
                'total': str(item.total)
            })
        
        return json.dumps(invoice_data, indent=2)
    
    def deserialize_invoice(self, json_data: str) -> Dict[str, Any]:
        """Convert JSON string to invoice data dictionary.
        
        Note: This returns a dictionary, not an Invoice object, as it's meant
        for data transfer and validation purposes.
        
        Args:
            json_data: JSON string to deserialize
            
        Returns:
            Dictionary containing invoice data
            
        Raises:
            ValueError: If JSON is invalid or missing required fields
        """
        if not json_data or not json_data.strip():
            raise ValueError("JSON data is required")
        
        try:
            data = json.loads(json_data)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON format: {str(e)}")
        
        # Validate required fields
        required_fields = [
            'invoice_number', 'client_id', 'invoice_date', 'due_date',
            'subtotal', 'tax_amount', 'total_amount', 'currency', 'status'
        ]
        
        missing_fields = [field for field in required_fields if field not in data]
        if missing_fields:
            raise ValueError(f"Missing required fields: {', '.join(missing_fields)}")
        
        # Validate line items
        if 'line_items' not in data or not isinstance(data['line_items'], list):
            raise ValueError("Invoice must have line_items array")
        
        if len(data['line_items']) == 0:
            raise ValueError("Invoice must have at least one line item")
        
        # Validate each line item
        for idx, item in enumerate(data['line_items']):
            required_item_fields = ['description', 'quantity', 'unit_price', 'total']
            missing_item_fields = [field for field in required_item_fields if field not in item]
            if missing_item_fields:
                raise ValueError(
                    f"Line item {idx + 1} missing fields: {', '.join(missing_item_fields)}"
                )
        
        return data
    
    def format_invoice(self, invoice: Invoice) -> str:
        """Format invoice as human-readable text.
        
        Args:
            invoice: Invoice instance to format
            
        Returns:
            Human-readable text representation of the invoice
            
        Raises:
            ValueError: If invoice is invalid
        """
        if not invoice:
            raise ValueError("Invoice is required")
        
        lines = []
        lines.append("=" * 70)
        lines.append(f"INVOICE: {invoice.invoice_number}")
        lines.append("=" * 70)
        lines.append("")
        
        # Invoice details
        lines.append(f"Invoice Date: {invoice.invoice_date.strftime('%Y-%m-%d')}")
        lines.append(f"Due Date:     {invoice.due_date.strftime('%Y-%m-%d')}")
        lines.append(f"Status:       {invoice.status.value}")
        lines.append("")
        
        # Client information
        if invoice.client:
            lines.append("BILL TO:")
            lines.append(f"  {invoice.client.name}")
            if invoice.client.email:
                lines.append(f"  {invoice.client.email}")
            if invoice.client.phone:
                lines.append(f"  {invoice.client.phone}")
            if invoice.client.address:
                lines.append(f"  {invoice.client.address}")
            lines.append("")
        
        # Line items
        lines.append("ITEMS:")
        lines.append("-" * 70)
        lines.append(f"{'Description':<35} {'Qty':>8} {'Price':>12} {'Total':>12}")
        lines.append("-" * 70)
        
        currency_symbol = self._get_currency_symbol(invoice.currency)
        
        for item in invoice.line_items:
            lines.append(
                f"{item.description:<35} "
                f"{item.quantity:>8.2f} "
                f"{currency_symbol}{item.unit_price:>10,.2f} "
                f"{currency_symbol}{item.total:>10,.2f}"
            )
        
        lines.append("-" * 70)
        
        # Totals
        lines.append(f"{'Subtotal:':<58} {currency_symbol}{invoice.subtotal:>10,.2f}")
        lines.append(f"{'Tax:':<58} {currency_symbol}{invoice.tax_amount:>10,.2f}")
        lines.append("=" * 70)
        lines.append(f"{'TOTAL:':<58} {currency_symbol}{invoice.total_amount:>10,.2f}")
        lines.append("=" * 70)
        
        # Notes
        if invoice.notes:
            lines.append("")
            lines.append("NOTES:")
            lines.append(invoice.notes)
        
        return "\n".join(lines)
