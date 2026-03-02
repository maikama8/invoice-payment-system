"""Unit tests for InvoiceGenerator service."""
import pytest
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from app.services.invoice_generator import InvoiceGenerator
from app.services.client_manager import ClientManager
from app.models.invoice import Invoice, LineItem, PaymentStatus


@pytest.fixture
def invoice_generator(app):
    """Create InvoiceGenerator instance for testing."""
    with app.app_context():
        yield InvoiceGenerator()


@pytest.fixture
def client_manager(app):
    """Create ClientManager instance for testing."""
    with app.app_context():
        yield ClientManager()


@pytest.fixture
def sample_client(app, client_manager):
    """Create a sample client for testing."""
    with app.app_context():
        client = client_manager.create_client(
            name="Test Client",
            email="client@example.com",
            phone="+1234567890",
            address="123 Test St, Test City",
            tax_id="TAX123"
        )
        yield client


@pytest.fixture
def sample_line_items():
    """Create sample line items for testing."""
    return [
        {
            'description': 'Web Development Services',
            'quantity': 10,
            'unit_price': 100.00
        },
        {
            'description': 'Consulting Hours',
            'quantity': 5,
            'unit_price': 150.00
        }
    ]


class TestInvoiceCreation:
    """Tests for create_invoice method."""
    
    def test_create_invoice_with_single_line_item(self, app, invoice_generator, sample_client):
        """Test creating an invoice with a single line item."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 2, 'unit_price': 50.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=due_date
            )
            
            assert invoice.id is not None
            assert invoice.invoice_number.startswith('INV-')
            assert invoice.client_id == sample_client.id
            assert invoice.subtotal == Decimal('100.00')
            assert invoice.tax_amount == Decimal('0.00')
            assert invoice.total_amount == Decimal('100.00')
            assert invoice.currency == 'NGN'
            assert invoice.status == PaymentStatus.UNPAID
            assert len(invoice.line_items) == 1
    
    def test_create_invoice_with_multiple_line_items(self, app, invoice_generator, sample_client, sample_line_items):
        """Test creating an invoice with multiple line items."""
        with app.app_context():
            due_date = date.today() + timedelta(days=30)
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=sample_line_items,
                due_date=due_date
            )
            
            assert invoice.id is not None
            assert invoice.subtotal == Decimal('1750.00')  # (10*100) + (5*150)
            assert len(invoice.line_items) == 2
            
            # Verify line items
            items = sorted(invoice.line_items, key=lambda x: x.sort_order)
            assert items[0].description == 'Web Development Services'
            assert items[0].quantity == Decimal('10')
            assert items[0].unit_price == Decimal('100.00')
            assert items[0].total == Decimal('1000.00')
    
    def test_create_invoice_with_tax(self, app, invoice_generator, sample_client):
        """Test creating an invoice with tax calculation."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=due_date,
                tax_rate=0.075  # 7.5% tax
            )
            
            assert invoice.subtotal == Decimal('100.00')
            assert invoice.tax_amount == Decimal('7.50')
            assert invoice.total_amount == Decimal('107.50')
    
    def test_create_invoice_with_custom_currency(self, app, invoice_generator, sample_client):
        """Test creating an invoice with a custom currency."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=due_date,
                currency='USD'
            )
            
            assert invoice.currency == 'USD'
    
    def test_create_invoice_with_notes(self, app, invoice_generator, sample_client):
        """Test creating an invoice with notes."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            notes = "Payment due within 30 days"
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=due_date,
                notes=notes
            )
            
            assert invoice.notes == notes
    
    def test_create_invoice_sequential_numbering(self, app, invoice_generator, sample_client):
        """Test that invoice numbers are sequential."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            invoice1 = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=due_date
            )
            
            invoice2 = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=due_date
            )
            
            # Extract numbers from invoice numbers
            num1 = int(invoice1.invoice_number.split('-')[1])
            num2 = int(invoice2.invoice_number.split('-')[1])
            
            assert num2 == num1 + 1
    
    def test_create_invoice_with_missing_client_raises_error(self, app, invoice_generator):
        """Test that creating an invoice with non-existent client raises ValueError."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            with pytest.raises(ValueError, match="Client with ID 99999 not found"):
                invoice_generator.create_invoice(
                    client_id=99999,
                    line_items=line_items,
                    due_date=due_date
                )
    
    def test_create_invoice_with_empty_line_items_raises_error(self, app, invoice_generator, sample_client):
        """Test that creating an invoice with empty line items raises ValueError."""
        with app.app_context():
            due_date = date.today() + timedelta(days=30)
            
            with pytest.raises(ValueError, match="at least one line item"):
                invoice_generator.create_invoice(
                    client_id=sample_client.id,
                    line_items=[],
                    due_date=due_date
                )
    
    def test_create_invoice_with_invalid_due_date_raises_error(self, app, invoice_generator, sample_client):
        """Test that due date before invoice date raises ValueError."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            invoice_date = date.today()
            due_date = invoice_date - timedelta(days=1)
            
            with pytest.raises(ValueError, match="Due date cannot be before invoice date"):
                invoice_generator.create_invoice(
                    client_id=sample_client.id,
                    line_items=line_items,
                    due_date=due_date,
                    invoice_date=invoice_date
                )
    
    def test_create_invoice_with_negative_quantity_raises_error(self, app, invoice_generator, sample_client):
        """Test that negative quantity raises ValueError."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': -1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            with pytest.raises(ValueError, match="quantity must be positive"):
                invoice_generator.create_invoice(
                    client_id=sample_client.id,
                    line_items=line_items,
                    due_date=due_date
                )
    
    def test_create_invoice_with_negative_price_raises_error(self, app, invoice_generator, sample_client):
        """Test that negative unit price raises ValueError."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': -100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            with pytest.raises(ValueError, match="unit_price must be positive"):
                invoice_generator.create_invoice(
                    client_id=sample_client.id,
                    line_items=line_items,
                    due_date=due_date
                )
    
    def test_create_invoice_with_missing_description_raises_error(self, app, invoice_generator, sample_client):
        """Test that missing description raises ValueError."""
        with app.app_context():
            line_items = [
                {'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            with pytest.raises(ValueError, match="description is required"):
                invoice_generator.create_invoice(
                    client_id=sample_client.id,
                    line_items=line_items,
                    due_date=due_date
                )
    
    def test_create_invoice_with_invalid_tax_rate_raises_error(self, app, invoice_generator, sample_client):
        """Test that invalid tax rate raises ValueError."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            with pytest.raises(ValueError, match="Tax rate must be between 0 and 1"):
                invoice_generator.create_invoice(
                    client_id=sample_client.id,
                    line_items=line_items,
                    due_date=due_date,
                    tax_rate=1.5
                )


class TestPDFGeneration:
    """Tests for generate_pdf method."""
    
    def test_generate_pdf_creates_file(self, app, invoice_generator, sample_client):
        """Test that PDF generation creates a file."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=due_date
            )
            
            pdf_path = invoice_generator.generate_pdf(invoice)
            
            assert pdf_path.exists()
            assert pdf_path.suffix == '.pdf'
            assert invoice.invoice_number in pdf_path.name
            
            # Cleanup
            pdf_path.unlink()
    
    def test_generate_pdf_updates_invoice_path(self, app, invoice_generator, sample_client):
        """Test that PDF generation updates invoice.pdf_path."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=due_date
            )
            
            assert invoice.pdf_path is None
            
            pdf_path = invoice_generator.generate_pdf(invoice)
            
            assert invoice.pdf_path is not None
            assert invoice.pdf_path == str(pdf_path)
            
            # Cleanup
            pdf_path.unlink()
    
    def test_generate_pdf_with_multiple_line_items(self, app, invoice_generator, sample_client, sample_line_items):
        """Test PDF generation with multiple line items."""
        with app.app_context():
            due_date = date.today() + timedelta(days=30)
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=sample_line_items,
                due_date=due_date,
                tax_rate=0.075
            )
            
            pdf_path = invoice_generator.generate_pdf(invoice)
            
            assert pdf_path.exists()
            assert pdf_path.stat().st_size > 0  # File has content
            
            # Cleanup
            pdf_path.unlink()
    
    def test_generate_pdf_with_notes(self, app, invoice_generator, sample_client):
        """Test PDF generation includes notes."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            notes = "Payment terms: Net 30"
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=due_date,
                notes=notes
            )
            
            pdf_path = invoice_generator.generate_pdf(invoice)
            
            assert pdf_path.exists()
            
            # Cleanup
            pdf_path.unlink()
    
    def test_generate_pdf_with_none_invoice_raises_error(self, app, invoice_generator):
        """Test that generating PDF with None invoice raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="Invoice is required"):
                invoice_generator.generate_pdf(None)


class TestInvoiceSerialization:
    """Tests for serialize_invoice method."""
    
    def test_serialize_invoice_returns_json(self, app, invoice_generator, sample_client):
        """Test that serialize_invoice returns valid JSON."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=due_date
            )
            
            json_str = invoice_generator.serialize_invoice(invoice)
            
            # Verify it's valid JSON
            data = json.loads(json_str)
            
            assert data['invoice_number'] == invoice.invoice_number
            assert data['client_id'] == sample_client.id
            assert data['client_name'] == sample_client.name
            assert data['subtotal'] == '100.00'
            assert data['total_amount'] == '100.00'
            assert len(data['line_items']) == 1
    
    def test_serialize_invoice_includes_all_fields(self, app, invoice_generator, sample_client, sample_line_items):
        """Test that serialization includes all invoice fields."""
        with app.app_context():
            due_date = date.today() + timedelta(days=30)
            notes = "Test notes"
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=sample_line_items,
                due_date=due_date,
                tax_rate=0.075,
                currency='USD',
                notes=notes
            )
            
            json_str = invoice_generator.serialize_invoice(invoice)
            data = json.loads(json_str)
            
            assert 'id' in data
            assert 'invoice_number' in data
            assert 'client_id' in data
            assert 'client_name' in data
            assert 'invoice_date' in data
            assert 'due_date' in data
            assert 'subtotal' in data
            assert 'tax_amount' in data
            assert 'total_amount' in data
            assert 'currency' in data
            assert 'status' in data
            assert 'notes' in data
            assert 'line_items' in data
            
            assert data['currency'] == 'USD'
            assert data['notes'] == notes
            assert len(data['line_items']) == 2
    
    def test_serialize_invoice_with_none_raises_error(self, app, invoice_generator):
        """Test that serializing None invoice raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="Invoice is required"):
                invoice_generator.serialize_invoice(None)


class TestInvoiceDeserialization:
    """Tests for deserialize_invoice method."""
    
    def test_deserialize_valid_json(self, app, invoice_generator):
        """Test deserializing valid invoice JSON."""
        with app.app_context():
            json_data = json.dumps({
                'invoice_number': 'INV-0001',
                'client_id': 1,
                'invoice_date': '2024-01-01',
                'due_date': '2024-01-31',
                'subtotal': '100.00',
                'tax_amount': '7.50',
                'total_amount': '107.50',
                'currency': 'NGN',
                'status': 'Unpaid',
                'line_items': [
                    {
                        'description': 'Service A',
                        'quantity': '1',
                        'unit_price': '100.00',
                        'total': '100.00'
                    }
                ]
            })
            
            data = invoice_generator.deserialize_invoice(json_data)
            
            assert data['invoice_number'] == 'INV-0001'
            assert data['client_id'] == 1
            assert data['subtotal'] == '100.00'
            assert len(data['line_items']) == 1
    
    def test_deserialize_with_empty_string_raises_error(self, app, invoice_generator):
        """Test that deserializing empty string raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="JSON data is required"):
                invoice_generator.deserialize_invoice("")
    
    def test_deserialize_with_invalid_json_raises_error(self, app, invoice_generator):
        """Test that deserializing invalid JSON raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="Invalid JSON format"):
                invoice_generator.deserialize_invoice("not valid json")
    
    def test_deserialize_with_missing_required_fields_raises_error(self, app, invoice_generator):
        """Test that missing required fields raises ValueError."""
        with app.app_context():
            json_data = json.dumps({
                'invoice_number': 'INV-0001',
                'client_id': 1
                # Missing other required fields
            })
            
            with pytest.raises(ValueError, match="Missing required fields"):
                invoice_generator.deserialize_invoice(json_data)
    
    def test_deserialize_with_missing_line_items_raises_error(self, app, invoice_generator):
        """Test that missing line_items raises ValueError."""
        with app.app_context():
            json_data = json.dumps({
                'invoice_number': 'INV-0001',
                'client_id': 1,
                'invoice_date': '2024-01-01',
                'due_date': '2024-01-31',
                'subtotal': '100.00',
                'tax_amount': '0.00',
                'total_amount': '100.00',
                'currency': 'NGN',
                'status': 'Unpaid'
                # Missing line_items
            })
            
            with pytest.raises(ValueError, match="line_items"):
                invoice_generator.deserialize_invoice(json_data)
    
    def test_deserialize_with_empty_line_items_raises_error(self, app, invoice_generator):
        """Test that empty line_items array raises ValueError."""
        with app.app_context():
            json_data = json.dumps({
                'invoice_number': 'INV-0001',
                'client_id': 1,
                'invoice_date': '2024-01-01',
                'due_date': '2024-01-31',
                'subtotal': '100.00',
                'tax_amount': '0.00',
                'total_amount': '100.00',
                'currency': 'NGN',
                'status': 'Unpaid',
                'line_items': []
            })
            
            with pytest.raises(ValueError, match="at least one line item"):
                invoice_generator.deserialize_invoice(json_data)


class TestInvoiceFormatting:
    """Tests for format_invoice method."""
    
    def test_format_invoice_returns_text(self, app, invoice_generator, sample_client):
        """Test that format_invoice returns human-readable text."""
        with app.app_context():
            line_items = [
                {'description': 'Service A', 'quantity': 1, 'unit_price': 100.00}
            ]
            due_date = date.today() + timedelta(days=30)
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=due_date
            )
            
            formatted = invoice_generator.format_invoice(invoice)
            
            assert isinstance(formatted, str)
            assert invoice.invoice_number in formatted
            assert sample_client.name in formatted
            assert 'Service A' in formatted
            assert '100.00' in formatted
    
    def test_format_invoice_includes_all_sections(self, app, invoice_generator, sample_client, sample_line_items):
        """Test that formatted invoice includes all sections."""
        with app.app_context():
            due_date = date.today() + timedelta(days=30)
            notes = "Payment terms: Net 30"
            
            invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=sample_line_items,
                due_date=due_date,
                tax_rate=0.075,
                notes=notes
            )
            
            formatted = invoice_generator.format_invoice(invoice)
            
            # Check for key sections
            assert 'INVOICE:' in formatted
            assert 'Invoice Date:' in formatted
            assert 'Due Date:' in formatted
            assert 'BILL TO:' in formatted
            assert 'ITEMS:' in formatted
            assert 'Subtotal:' in formatted
            assert 'Tax:' in formatted
            assert 'TOTAL:' in formatted
            assert 'NOTES:' in formatted
            assert notes in formatted
    
    def test_format_invoice_with_none_raises_error(self, app, invoice_generator):
        """Test that formatting None invoice raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="Invoice is required"):
                invoice_generator.format_invoice(None)
