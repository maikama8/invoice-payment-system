"""Tests for scheduler jobs."""
import pytest
from datetime import date, timedelta, datetime
from unittest.mock import patch
from app.scheduler import execute_payment_reminders
from app.models.client import Client
from app.models.invoice import Invoice, LineItem, PaymentStatus
from app.models.email_delivery import EmailDelivery, EmailType
from app import db
from decimal import Decimal


@pytest.fixture
def sample_client(app):
    """Create a sample client for testing."""
    with app.app_context():
        client = Client(
            name="Test Client",
            email="test@example.com",
            phone="1234567890",
            address="123 Test St"
        )
        db.session.add(client)
        db.session.commit()
        yield client


@pytest.fixture
def overdue_invoice_3_days(app, sample_client):
    """Create an invoice that's 3 days overdue."""
    with app.app_context():
        invoice = Invoice(
            client_id=sample_client.id,
            invoice_number="INV-0001",
            invoice_date=date.today() - timedelta(days=33),
            due_date=date.today() - timedelta(days=3),
            subtotal=Decimal("100.00"),
            tax_amount=Decimal("10.00"),
            total_amount=Decimal("110.00"),
            currency="USD",
            status=PaymentStatus.OVERDUE,
            pdf_path="storage/invoices/INV-0001.pdf"
        )
        db.session.add(invoice)
        
        line_item = LineItem(
            invoice=invoice,
            description="Test Service",
            quantity=Decimal("1"),
            unit_price=Decimal("100.00"),
            total=Decimal("100.00"),
            sort_order=1
        )
        db.session.add(line_item)
        db.session.commit()
        yield invoice


class TestExecutePaymentReminders:
    """Tests for execute_payment_reminders job function."""
    
    def test_execute_payment_reminders_with_no_overdue_invoices(self, app):
        """Test payment reminder job when no overdue invoices exist."""
        with app.app_context():
            # Execute the job (should complete without errors)
            execute_payment_reminders()
            
            # Verify no email deliveries were created
            deliveries = EmailDelivery.query.filter_by(
                email_type=EmailType.REMINDER
            ).all()
            assert len(deliveries) == 0
    
    @patch('app.services.notification_service.NotificationService._send_email')
    def test_execute_payment_reminders_sends_reminder_at_3_days(
        self, mock_send_email, app, overdue_invoice_3_days
    ):
        """Test that reminder is sent for invoice 3 days overdue."""
        with app.app_context():
            # Mock the email sending to return success
            mock_send_email.return_value = True
            
            # Execute the job
            execute_payment_reminders()
            
            # Verify reminder email delivery was created
            deliveries = EmailDelivery.query.filter_by(
                invoice_id=overdue_invoice_3_days.id,
                email_type=EmailType.REMINDER,
                is_successful=True
            ).all()
            
            assert len(deliveries) == 1
            assert deliveries[0].recipient_email == overdue_invoice_3_days.client.email
    
    @patch('app.services.notification_service.NotificationService._send_email')
    def test_execute_payment_reminders_does_not_duplicate(
        self, mock_send_email, app, overdue_invoice_3_days
    ):
        """Test that reminder is not sent twice for the same interval."""
        with app.app_context():
            # Mock the email sending to return success
            mock_send_email.return_value = True
            
            # Create a successful reminder delivery from today
            delivery = EmailDelivery(
                invoice_id=overdue_invoice_3_days.id,
                recipient_email=overdue_invoice_3_days.client.email,
                email_type=EmailType.REMINDER,
                sent_at=datetime.now(),
                is_successful=True,
                retry_count=0
            )
            db.session.add(delivery)
            db.session.commit()
            
            # Execute the job
            execute_payment_reminders()
            
            # Verify no new reminder was sent (should still be just 1)
            deliveries = EmailDelivery.query.filter_by(
                invoice_id=overdue_invoice_3_days.id,
                email_type=EmailType.REMINDER,
                is_successful=True
            ).all()
            
            assert len(deliveries) == 1
    
    @patch('app.services.notification_service.NotificationService._send_email')
    def test_execute_payment_reminders_sends_at_multiple_intervals(
        self, mock_send_email, app, sample_client
    ):
        """Test that reminders are sent at 3, 7, and 14 day intervals."""
        with app.app_context():
            # Mock the email sending to return success
            mock_send_email.return_value = True
            
            # Create three invoices at different overdue intervals
            for days in [3, 7, 14]:
                invoice = Invoice(
                    client_id=sample_client.id,
                    invoice_number=f"INV-000{days}",
                    invoice_date=date.today() - timedelta(days=30 + days),
                    due_date=date.today() - timedelta(days=days),
                    subtotal=Decimal("100.00"),
                    tax_amount=Decimal("10.00"),
                    total_amount=Decimal("110.00"),
                    currency="USD",
                    status=PaymentStatus.OVERDUE,
                    pdf_path=f"storage/invoices/INV-000{days}.pdf"
                )
                db.session.add(invoice)
            
            db.session.commit()
            
            # Execute the job
            execute_payment_reminders()
            
            # Verify reminders were sent for all three invoices
            deliveries = EmailDelivery.query.filter_by(
                email_type=EmailType.REMINDER,
                is_successful=True
            ).all()
            
            assert len(deliveries) == 3
    
    @patch('app.services.notification_service.NotificationService._send_email')
    def test_execute_payment_reminders_skips_paid_invoices(
        self, mock_send_email, app, overdue_invoice_3_days
    ):
        """Test that reminders are not sent for paid invoices."""
        with app.app_context():
            # Mock the email sending to return success
            mock_send_email.return_value = True
            
            # Update invoice to be paid
            invoice = db.session.get(Invoice, overdue_invoice_3_days.id)
            invoice.status = PaymentStatus.PAID
            db.session.commit()
            
            # Execute the job
            execute_payment_reminders()
            
            # Verify no reminder was sent
            deliveries = EmailDelivery.query.filter_by(
                invoice_id=overdue_invoice_3_days.id,
                email_type=EmailType.REMINDER
            ).all()
            
            assert len(deliveries) == 0

