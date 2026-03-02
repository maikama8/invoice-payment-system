"""Unit tests for ExportService."""
import pytest
import csv
from pathlib import Path
from datetime import date, timedelta
from decimal import Decimal
from app.services.export_service import ExportService
from app.services.client_manager import ClientManager
from app.services.invoice_generator import InvoiceGenerator
from app.services.payment_tracker import PaymentTracker
from app.models import PaymentStatus


@pytest.fixture
def export_service(app, tmp_path):
    """Create ExportService instance with temporary directory."""
    with app.app_context():
        yield ExportService(export_dir=tmp_path)


@pytest.fixture
def client_manager(app):
    """Create ClientManager instance for testing."""
    with app.app_context():
        yield ClientManager()


@pytest.fixture
def invoice_generator(app):
    """Create InvoiceGenerator instance for testing."""
    with app.app_context():
        yield InvoiceGenerator()


@pytest.fixture
def payment_tracker(app):
    """Create PaymentTracker instance for testing."""
    with app.app_context():
        yield PaymentTracker()


@pytest.fixture
def sample_client(app, client_manager):
    """Create a sample client for testing."""
    with app.app_context():
        client = client_manager.create_client(
            name="Test Client",
            email="test@example.com",
            phone="+1234567890",
            address="123 Test St"
        )
        yield client


@pytest.fixture
def sample_invoice(app, invoice_generator, sample_client):
    """Create a sample invoice for testing."""
    with app.app_context():
        line_items = [
            {
                'description': 'Service 1',
                'quantity': 2,
                'unit_price': 100.00
            }
        ]
        invoice = invoice_generator.create_invoice(
            client_id=sample_client.id,
            line_items=line_items,
            due_date=date.today() + timedelta(days=30),
            tax_rate=0.1
        )
        yield invoice


class TestExportInvoices:
    """Tests for export_invoices method."""
    
    def test_export_invoices_creates_csv_file(self, app, export_service, sample_invoice, tmp_path):
        """Test that export_invoices creates a CSV file."""
        with app.app_context():
            filepath = export_service.export_invoices()
            
            assert filepath.exists()
            assert filepath.suffix == '.csv'
            assert filepath.parent == tmp_path
    
    def test_export_invoices_contains_headers(self, app, export_service, sample_invoice):
        """Test that exported CSV contains proper headers."""
        with app.app_context():
            filepath = export_service.export_invoices()
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                headers = next(reader)
                
                assert 'Invoice Number' in headers
                assert 'Client Name' in headers
                assert 'Client Email' in headers
                assert 'Invoice Date' in headers
                assert 'Due Date' in headers
                assert 'Subtotal' in headers
                assert 'Tax Amount' in headers
                assert 'Total Amount' in headers
                assert 'Currency' in headers
                assert 'Status' in headers
    
    def test_export_invoices_contains_data(self, app, export_service, sample_invoice):
        """Test that exported CSV contains invoice data."""
        with app.app_context():
            filepath = export_service.export_invoices()
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                assert len(rows) == 1
                row = rows[0]
                assert sample_invoice.invoice_number in row
                assert sample_invoice.client.name in row
                assert sample_invoice.client.email in row
    
    def test_export_invoices_with_date_range_filter(self, app, export_service, invoice_generator, sample_client):
        """Test filtering invoices by date range."""
        with app.app_context():
            # Create invoices with different dates
            line_items = [
                {
                    'description': 'Service',
                    'quantity': 1,
                    'unit_price': 100.00
                }
            ]
            
            # Invoice from 10 days ago
            invoice1 = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=date.today() + timedelta(days=30)
            )
            invoice1.invoice_date = date.today() - timedelta(days=10)
            from app import db
            db.session.commit()
            
            # Invoice from today
            invoice2 = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=date.today() + timedelta(days=30)
            )
            
            # Export with date range filter
            start_date = date.today() - timedelta(days=5)
            filepath = export_service.export_invoices(start_date=start_date)
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                # Should only include invoice2
                assert len(rows) == 1
                assert invoice2.invoice_number in rows[0]

    def test_export_invoices_with_client_filter(self, app, export_service, invoice_generator, client_manager):
        """Test filtering invoices by client."""
        with app.app_context():
            # Create two clients
            client1 = client_manager.create_client(name="Client 1", email="client1@example.com")
            client2 = client_manager.create_client(name="Client 2", email="client2@example.com")
            
            line_items = [
                {
                    'description': 'Service',
                    'quantity': 1,
                    'unit_price': 100.00
                }
            ]
            
            # Create invoices for both clients
            invoice1 = invoice_generator.create_invoice(
                client_id=client1.id,
                line_items=line_items,
                due_date=date.today() + timedelta(days=30)
            )
            invoice2 = invoice_generator.create_invoice(
                client_id=client2.id,
                line_items=line_items,
                due_date=date.today() + timedelta(days=30)
            )
            
            # Export with client filter
            filepath = export_service.export_invoices(client_id=client1.id)
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                # Should only include invoice1
                assert len(rows) == 1
                assert invoice1.invoice_number in rows[0]
                assert client1.name in rows[0]
    
    def test_export_invoices_with_status_filter(self, app, export_service, invoice_generator, payment_tracker, sample_client):
        """Test filtering invoices by payment status."""
        with app.app_context():
            line_items = [
                {
                    'description': 'Service',
                    'quantity': 1,
                    'unit_price': 100.00
                }
            ]
            
            # Create unpaid invoice
            invoice1 = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=date.today() + timedelta(days=30)
            )
            
            # Create paid invoice
            invoice2 = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                due_date=date.today() + timedelta(days=30)
            )
            payment_tracker.record_payment(
                invoice_id=invoice2.id,
                amount=invoice2.total_amount,
                payment_date=date.today()
            )
            
            # Export only paid invoices
            filepath = export_service.export_invoices(status=PaymentStatus.PAID)
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                # Should only include invoice2
                assert len(rows) == 1
                assert invoice2.invoice_number in rows[0]
    
    def test_export_invoices_empty_result(self, app, export_service):
        """Test exporting when no invoices match filters."""
        with app.app_context():
            # Export with date range that has no invoices
            start_date = date.today() + timedelta(days=100)
            filepath = export_service.export_invoices(start_date=start_date)
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                # Should have no data rows
                assert len(rows) == 0
    
    def test_export_invoices_utf8_encoding(self, app, export_service, invoice_generator, client_manager):
        """Test that CSV uses UTF-8 encoding for international characters."""
        with app.app_context():
            # Create client with international characters
            client = client_manager.create_client(
                name="José García",
                email="jose@example.com"
            )
            
            line_items = [
                {
                    'description': 'Servicio de consultoría',
                    'quantity': 1,
                    'unit_price': 100.00
                }
            ]
            
            invoice = invoice_generator.create_invoice(
                client_id=client.id,
                line_items=line_items,
                due_date=date.today() + timedelta(days=30)
            )
            
            filepath = export_service.export_invoices()
            
            # Read with UTF-8 encoding
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
                assert "José García" in content


class TestExportPayments:
    """Tests for export_payments method."""
    
    def test_export_payments_creates_csv_file(self, app, export_service, sample_invoice, payment_tracker, tmp_path):
        """Test that export_payments creates a CSV file."""
        with app.app_context():
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("100.00"),
                payment_date=date.today()
            )
            
            filepath = export_service.export_payments()
            
            assert filepath.exists()
            assert filepath.suffix == '.csv'
            assert filepath.parent == tmp_path
    
    def test_export_payments_contains_headers(self, app, export_service, sample_invoice, payment_tracker):
        """Test that exported CSV contains proper headers."""
        with app.app_context():
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("100.00"),
                payment_date=date.today()
            )
            
            filepath = export_service.export_payments()
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                headers = next(reader)
                
                assert 'Payment ID' in headers
                assert 'Invoice Number' in headers
                assert 'Client Name' in headers
                assert 'Client Email' in headers
                assert 'Payment Amount' in headers
                assert 'Payment Date' in headers
                assert 'Payment Method' in headers
                assert 'Invoice Total' in headers
                assert 'Currency' in headers
    
    def test_export_payments_contains_data(self, app, export_service, sample_invoice, payment_tracker):
        """Test that exported CSV contains payment data."""
        with app.app_context():
            payment = payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("100.00"),
                payment_date=date.today(),
                payment_method="Credit Card"
            )
            
            filepath = export_service.export_payments()
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                assert len(rows) == 1
                row = rows[0]
                assert str(payment.id) in row
                assert sample_invoice.invoice_number in row
                assert sample_invoice.client.name in row
                assert "100.00" in row
                assert "Credit Card" in row
    
    def test_export_payments_with_date_range_filter(self, app, export_service, sample_invoice, payment_tracker):
        """Test filtering payments by date range."""
        with app.app_context():
            # Create payment from 10 days ago
            payment1 = payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("50.00"),
                payment_date=date.today() - timedelta(days=10)
            )
            
            # Create payment from today
            payment2 = payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("50.00"),
                payment_date=date.today()
            )
            
            # Export with date range filter
            start_date = date.today() - timedelta(days=5)
            filepath = export_service.export_payments(start_date=start_date)
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                # Should only include payment2
                assert len(rows) == 1
                assert str(payment2.id) in rows[0]
    
    def test_export_payments_empty_result(self, app, export_service):
        """Test exporting when no payments match filters."""
        with app.app_context():
            # Export with date range that has no payments
            start_date = date.today() + timedelta(days=100)
            filepath = export_service.export_payments(start_date=start_date)
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                # Should have no data rows
                assert len(rows) == 0


class TestExportClients:
    """Tests for export_clients method."""
    
    def test_export_clients_creates_csv_file(self, app, export_service, sample_client, tmp_path):
        """Test that export_clients creates a CSV file."""
        with app.app_context():
            filepath = export_service.export_clients()
            
            assert filepath.exists()
            assert filepath.suffix == '.csv'
            assert filepath.parent == tmp_path
    
    def test_export_clients_contains_headers(self, app, export_service, sample_client):
        """Test that exported CSV contains proper headers."""
        with app.app_context():
            filepath = export_service.export_clients()
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                headers = next(reader)
                
                assert 'Client ID' in headers
                assert 'Name' in headers
                assert 'Email' in headers
                assert 'Phone' in headers
                assert 'Address' in headers
                assert 'Tax ID' in headers
                assert 'Created At' in headers
                assert 'Updated At' in headers
    
    def test_export_clients_contains_data(self, app, export_service, sample_client):
        """Test that exported CSV contains client data."""
        with app.app_context():
            filepath = export_service.export_clients()
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                assert len(rows) == 1
                row = rows[0]
                assert str(sample_client.id) in row
                assert sample_client.name in row
                assert sample_client.email in row
                assert sample_client.phone in row
    
    def test_export_clients_excludes_deleted(self, app, export_service, client_manager):
        """Test that deleted clients are excluded from export."""
        with app.app_context():
            # Create two clients
            client1 = client_manager.create_client(name="Client 1", email="client1@example.com")
            client2 = client_manager.create_client(name="Client 2", email="client2@example.com")
            
            # Delete first client
            client_manager.delete_client(client1.id)
            
            filepath = export_service.export_clients()
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                # Should only include client2
                assert len(rows) == 1
                assert client2.name in rows[0]
    
    def test_export_clients_empty_result(self, app, export_service):
        """Test exporting when no clients exist."""
        with app.app_context():
            filepath = export_service.export_clients()
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                # Should have no data rows
                assert len(rows) == 0
    
    def test_export_clients_ordered_by_name(self, app, export_service, client_manager):
        """Test that clients are ordered by name."""
        with app.app_context():
            # Create clients in non-alphabetical order
            client_manager.create_client(name="Zebra Corp", email="zebra@example.com")
            client_manager.create_client(name="Alpha Inc", email="alpha@example.com")
            client_manager.create_client(name="Beta LLC", email="beta@example.com")
            
            filepath = export_service.export_clients()
            
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                
                # Should be ordered alphabetically
                assert len(rows) == 3
                assert "Alpha Inc" in rows[0]
                assert "Beta LLC" in rows[1]
                assert "Zebra Corp" in rows[2]


class TestExportPerformance:
    """Tests for export performance with large datasets."""
    
    def test_export_invoices_performance_with_large_dataset(self, app, export_service, invoice_generator, sample_client):
        """Test that export completes within 5 seconds for large datasets."""
        with app.app_context():
            import time
            
            # Create 100 invoices (simulating larger dataset)
            line_items = [
                {
                    'description': 'Service',
                    'quantity': 1,
                    'unit_price': 100.00
                }
            ]
            
            for i in range(100):
                invoice_generator.create_invoice(
                    client_id=sample_client.id,
                    line_items=line_items,
                    due_date=date.today() + timedelta(days=30)
                )
            
            # Measure export time
            start_time = time.time()
            filepath = export_service.export_invoices()
            end_time = time.time()
            
            elapsed_time = end_time - start_time
            
            # Should complete quickly (well under 5 seconds for 100 records)
            assert elapsed_time < 5.0
            
            # Verify all invoices were exported
            with open(filepath, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader)  # Skip headers
                rows = list(reader)
                assert len(rows) == 100
