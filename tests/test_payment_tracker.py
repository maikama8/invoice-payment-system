"""Unit tests for PaymentTracker service."""
import pytest
from decimal import Decimal
from datetime import date, timedelta
from app.services.payment_tracker import PaymentTracker
from app.services.client_manager import ClientManager
from app.services.invoice_generator import InvoiceGenerator
from app.models.invoice import PaymentStatus
from app.models.payment import Payment


@pytest.fixture
def payment_tracker(app):
    """Create PaymentTracker instance for testing."""
    with app.app_context():
        yield PaymentTracker()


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
def sample_client(app, client_manager):
    """Create a sample client for testing."""
    with app.app_context():
        client = client_manager.create_client(
            name="Test Client",
            email="test@example.com"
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
            due_date=date.today() + timedelta(days=30)
        )
        yield invoice


class TestRecordPayment:
    """Tests for record_payment method."""
    
    def test_record_full_payment_on_unpaid_invoice(self, app, payment_tracker, sample_invoice):
        """Test recording a full payment updates status to PAID."""
        with app.app_context():
            payment = payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("200.00"),
                payment_date=date.today(),
                payment_method="Bank Transfer",
                notes="Full payment received"
            )
            
            assert payment.id is not None
            assert payment.invoice_id == sample_invoice.id
            assert payment.amount == Decimal("200.00")
            assert payment.payment_method == "Bank Transfer"
            assert payment.notes == "Full payment received"
            
            # Check invoice status updated to PAID
            status = payment_tracker.get_payment_status(sample_invoice.id)
            assert status == PaymentStatus.PAID
    
    def test_record_partial_payment(self, app, payment_tracker, sample_invoice):
        """Test recording a partial payment updates status to PARTIALLY_PAID."""
        with app.app_context():
            payment = payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("100.00"),
                payment_date=date.today()
            )
            
            assert payment.amount == Decimal("100.00")
            
            # Check invoice status updated to PARTIALLY_PAID
            status = payment_tracker.get_payment_status(sample_invoice.id)
            assert status == PaymentStatus.PARTIALLY_PAID
            
            # Check remaining balance
            balance = payment_tracker.calculate_balance(sample_invoice.id)
            assert balance == Decimal("100.00")
    
    def test_record_multiple_partial_payments(self, app, payment_tracker, sample_invoice):
        """Test recording multiple partial payments."""
        with app.app_context():
            # First payment
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("50.00"),
                payment_date=date.today()
            )
            
            status = payment_tracker.get_payment_status(sample_invoice.id)
            assert status == PaymentStatus.PARTIALLY_PAID
            
            # Second payment
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("100.00"),
                payment_date=date.today()
            )
            
            status = payment_tracker.get_payment_status(sample_invoice.id)
            assert status == PaymentStatus.PARTIALLY_PAID
            
            # Third payment (completes the invoice)
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("50.00"),
                payment_date=date.today()
            )
            
            status = payment_tracker.get_payment_status(sample_invoice.id)
            assert status == PaymentStatus.PAID
            
            balance = payment_tracker.calculate_balance(sample_invoice.id)
            assert balance == Decimal("0.00")
    
    def test_record_payment_with_minimal_fields(self, app, payment_tracker, sample_invoice):
        """Test recording a payment with only required fields."""
        with app.app_context():
            payment = payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("200.00"),
                payment_date=date.today()
            )
            
            assert payment.payment_method == ""
            assert payment.notes == ""
    
    def test_record_payment_exceeding_balance_raises_error(self, app, payment_tracker, sample_invoice):
        """Test that payment exceeding balance raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="exceeds remaining balance"):
                payment_tracker.record_payment(
                    invoice_id=sample_invoice.id,
                    amount=Decimal("300.00"),
                    payment_date=date.today()
                )
    
    def test_record_payment_exceeding_partial_balance_raises_error(self, app, payment_tracker, sample_invoice):
        """Test that payment exceeding remaining balance after partial payment raises error."""
        with app.app_context():
            # Record partial payment
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("100.00"),
                payment_date=date.today()
            )
            
            # Try to pay more than remaining balance
            with pytest.raises(ValueError, match="exceeds remaining balance"):
                payment_tracker.record_payment(
                    invoice_id=sample_invoice.id,
                    amount=Decimal("150.00"),
                    payment_date=date.today()
                )
    
    def test_record_payment_with_zero_amount_raises_error(self, app, payment_tracker, sample_invoice):
        """Test that zero payment amount raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="must be positive"):
                payment_tracker.record_payment(
                    invoice_id=sample_invoice.id,
                    amount=Decimal("0.00"),
                    payment_date=date.today()
                )
    
    def test_record_payment_with_negative_amount_raises_error(self, app, payment_tracker, sample_invoice):
        """Test that negative payment amount raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="must be positive"):
                payment_tracker.record_payment(
                    invoice_id=sample_invoice.id,
                    amount=Decimal("-50.00"),
                    payment_date=date.today()
                )
    
    def test_record_payment_for_nonexistent_invoice_raises_error(self, app, payment_tracker):
        """Test that recording payment for non-existent invoice raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="not found"):
                payment_tracker.record_payment(
                    invoice_id=99999,
                    amount=Decimal("100.00"),
                    payment_date=date.today()
                )
    
    def test_record_payment_converts_float_to_decimal(self, app, payment_tracker, sample_invoice):
        """Test that payment amount is converted to Decimal."""
        with app.app_context():
            payment = payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=100.50,  # Float instead of Decimal
                payment_date=date.today()
            )
            
            assert isinstance(payment.amount, Decimal)
            assert payment.amount == Decimal("100.50")


class TestGetPaymentStatus:
    """Tests for get_payment_status method."""
    
    def test_get_status_for_unpaid_invoice(self, app, payment_tracker, sample_invoice):
        """Test getting status for an unpaid invoice."""
        with app.app_context():
            status = payment_tracker.get_payment_status(sample_invoice.id)
            assert status == PaymentStatus.UNPAID
    
    def test_get_status_for_partially_paid_invoice(self, app, payment_tracker, sample_invoice):
        """Test getting status for a partially paid invoice."""
        with app.app_context():
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("100.00"),
                payment_date=date.today()
            )
            
            status = payment_tracker.get_payment_status(sample_invoice.id)
            assert status == PaymentStatus.PARTIALLY_PAID
    
    def test_get_status_for_paid_invoice(self, app, payment_tracker, sample_invoice):
        """Test getting status for a fully paid invoice."""
        with app.app_context():
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("200.00"),
                payment_date=date.today()
            )
            
            status = payment_tracker.get_payment_status(sample_invoice.id)
            assert status == PaymentStatus.PAID
    
    def test_get_status_for_nonexistent_invoice_raises_error(self, app, payment_tracker):
        """Test that getting status for non-existent invoice raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="not found"):
                payment_tracker.get_payment_status(99999)


class TestGetPaymentHistory:
    """Tests for get_payment_history method."""
    
    def test_get_payment_history_for_unpaid_invoice(self, app, payment_tracker, sample_invoice):
        """Test getting payment history for invoice with no payments."""
        with app.app_context():
            history = payment_tracker.get_payment_history(sample_invoice.id)
            assert len(history) == 0
    
    def test_get_payment_history_with_single_payment(self, app, payment_tracker, sample_invoice):
        """Test getting payment history with one payment."""
        with app.app_context():
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("200.00"),
                payment_date=date.today()
            )
            
            history = payment_tracker.get_payment_history(sample_invoice.id)
            assert len(history) == 1
            assert history[0].amount == Decimal("200.00")
    
    def test_get_payment_history_with_multiple_payments(self, app, payment_tracker, sample_invoice):
        """Test getting payment history with multiple payments."""
        with app.app_context():
            # Record payments on different dates
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("50.00"),
                payment_date=date.today() - timedelta(days=2)
            )
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("100.00"),
                payment_date=date.today() - timedelta(days=1)
            )
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("50.00"),
                payment_date=date.today()
            )
            
            history = payment_tracker.get_payment_history(sample_invoice.id)
            assert len(history) == 3
            
            # Verify chronological order (oldest first)
            assert history[0].amount == Decimal("50.00")
            assert history[1].amount == Decimal("100.00")
            assert history[2].amount == Decimal("50.00")
    
    def test_get_payment_history_for_nonexistent_invoice_raises_error(self, app, payment_tracker):
        """Test that getting history for non-existent invoice raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="not found"):
                payment_tracker.get_payment_history(99999)


class TestGetOverdueInvoices:
    """Tests for get_overdue_invoices method."""
    
    def test_get_overdue_invoices_with_no_overdue(self, app, payment_tracker, sample_invoice):
        """Test getting overdue invoices when none are overdue."""
        with app.app_context():
            overdue = payment_tracker.get_overdue_invoices()
            assert len(overdue) == 0
    
    def test_get_overdue_invoices_with_past_due_unpaid(self, app, payment_tracker, invoice_generator, sample_client):
        """Test getting overdue invoices with past due date."""
        with app.app_context():
            # Create invoice with past due date
            line_items = [
                {
                    'description': 'Service',
                    'quantity': 1,
                    'unit_price': 100.00
                }
            ]
            overdue_invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                invoice_date=date.today() - timedelta(days=10),
                due_date=date.today() - timedelta(days=5)
            )
            
            overdue = payment_tracker.get_overdue_invoices()
            assert len(overdue) == 1
            assert overdue[0].id == overdue_invoice.id
            assert overdue[0].status == PaymentStatus.OVERDUE
    
    def test_get_overdue_invoices_excludes_paid(self, app, payment_tracker, invoice_generator, sample_client):
        """Test that paid invoices are not included in overdue list."""
        with app.app_context():
            # Create invoice with past due date
            line_items = [
                {
                    'description': 'Service',
                    'quantity': 1,
                    'unit_price': 100.00
                }
            ]
            overdue_invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                invoice_date=date.today() - timedelta(days=10),
                due_date=date.today() - timedelta(days=5)
            )
            
            # Pay the invoice
            payment_tracker.record_payment(
                invoice_id=overdue_invoice.id,
                amount=Decimal("100.00"),
                payment_date=date.today()
            )
            
            overdue = payment_tracker.get_overdue_invoices()
            assert len(overdue) == 0
    
    def test_get_overdue_invoices_includes_partially_paid(self, app, payment_tracker, invoice_generator, sample_client):
        """Test that partially paid overdue invoices are included."""
        with app.app_context():
            # Create invoice with past due date
            line_items = [
                {
                    'description': 'Service',
                    'quantity': 1,
                    'unit_price': 100.00
                }
            ]
            overdue_invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                invoice_date=date.today() - timedelta(days=10),
                due_date=date.today() - timedelta(days=5)
            )
            
            # Partial payment
            payment_tracker.record_payment(
                invoice_id=overdue_invoice.id,
                amount=Decimal("50.00"),
                payment_date=date.today()
            )
            
            overdue = payment_tracker.get_overdue_invoices()
            assert len(overdue) == 1
            assert overdue[0].status == PaymentStatus.OVERDUE
    
    def test_get_overdue_invoices_updates_status(self, app, payment_tracker, invoice_generator, sample_client):
        """Test that get_overdue_invoices automatically updates status to OVERDUE."""
        with app.app_context():
            from app.models.invoice import Invoice
            # Create invoice with past due date
            line_items = [
                {
                    'description': 'Service',
                    'quantity': 1,
                    'unit_price': 100.00
                }
            ]
            overdue_invoice = invoice_generator.create_invoice(
                client_id=sample_client.id,
                line_items=line_items,
                invoice_date=date.today() - timedelta(days=10),
                due_date=date.today() - timedelta(days=5)
            )
            
            # Verify initial status is UNPAID
            assert overdue_invoice.status == PaymentStatus.UNPAID
            
            # Call get_overdue_invoices
            overdue = payment_tracker.get_overdue_invoices()
            
            # Verify status was updated to OVERDUE
            from app import db
            updated_invoice = db.session.get(Invoice, overdue_invoice.id)
            assert updated_invoice.status == PaymentStatus.OVERDUE


class TestCalculateBalance:
    """Tests for calculate_balance method."""
    
    def test_calculate_balance_for_unpaid_invoice(self, app, payment_tracker, sample_invoice):
        """Test calculating balance for unpaid invoice."""
        with app.app_context():
            balance = payment_tracker.calculate_balance(sample_invoice.id)
            assert balance == Decimal("200.00")
    
    def test_calculate_balance_after_partial_payment(self, app, payment_tracker, sample_invoice):
        """Test calculating balance after partial payment."""
        with app.app_context():
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("75.00"),
                payment_date=date.today()
            )
            
            balance = payment_tracker.calculate_balance(sample_invoice.id)
            assert balance == Decimal("125.00")
    
    def test_calculate_balance_after_multiple_payments(self, app, payment_tracker, sample_invoice):
        """Test calculating balance after multiple payments."""
        with app.app_context():
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("50.00"),
                payment_date=date.today()
            )
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("100.00"),
                payment_date=date.today()
            )
            
            balance = payment_tracker.calculate_balance(sample_invoice.id)
            assert balance == Decimal("50.00")
    
    def test_calculate_balance_for_fully_paid_invoice(self, app, payment_tracker, sample_invoice):
        """Test calculating balance for fully paid invoice."""
        with app.app_context():
            payment_tracker.record_payment(
                invoice_id=sample_invoice.id,
                amount=Decimal("200.00"),
                payment_date=date.today()
            )
            
            balance = payment_tracker.calculate_balance(sample_invoice.id)
            assert balance == Decimal("0.00")
    
    def test_calculate_balance_for_nonexistent_invoice_raises_error(self, app, payment_tracker):
        """Test that calculating balance for non-existent invoice raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="not found"):
                payment_tracker.calculate_balance(99999)
