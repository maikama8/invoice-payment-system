"""Unit tests for NotificationService."""
import pytest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal

from app import db
from app.models.client import Client
from app.models.invoice import Invoice, LineItem, PaymentStatus
from app.models.email_delivery import EmailDelivery, EmailType
from app.services.notification_service import NotificationService


@pytest.fixture
def notification_service():
    """Create NotificationService instance."""
    return NotificationService()


@pytest.fixture
def sample_client(app):
    """Create a sample client for testing."""
    with app.app_context():
        client = Client(
            name="Test Client",
            email="client@example.com",
            phone="123-456-7890",
            address="123 Test St"
        )
        db.session.add(client)
        db.session.commit()
        yield client


@pytest.fixture
def sample_invoice(app, sample_client):
    """Create a sample invoice for testing."""
    with app.app_context():
        invoice = Invoice(
            invoice_number="INV-0001",
            client_id=sample_client.id,
            invoice_date=date(2024, 1, 1),
            due_date=date(2024, 1, 31),
            subtotal=Decimal('100.00'),
            tax_amount=Decimal('7.50'),
            total_amount=Decimal('107.50'),
            currency='NGN',
            status=PaymentStatus.UNPAID
        )
        db.session.add(invoice)
        db.session.flush()
        
        line_item = LineItem(
            invoice_id=invoice.id,
            description="Test Service",
            quantity=Decimal('1'),
            unit_price=Decimal('100.00'),
            total=Decimal('100.00'),
            sort_order=0
        )
        db.session.add(line_item)
        db.session.commit()
        yield invoice


@pytest.fixture
def sample_pdf_path(tmp_path):
    """Create a temporary PDF file for testing."""
    pdf_file = tmp_path / "test_invoice.pdf"
    pdf_file.write_text("Mock PDF content")
    return pdf_file


class TestSendInvoice:
    """Tests for send_invoice method."""
    
    def test_send_invoice_with_valid_inputs(self, app, notification_service, sample_invoice, sample_pdf_path):
        """Test sending invoice email with valid inputs."""
        with app.app_context():
            with patch.object(notification_service, '_send_email', return_value=True):
                result = notification_service.send_invoice(
                    invoice=sample_invoice,
                    pdf_path=sample_pdf_path,
                    recipient_email="recipient@example.com"
                )
                
                assert result is True
                
                # Check that EmailDelivery record was created
                delivery = EmailDelivery.query.filter_by(invoice_id=sample_invoice.id).first()
                assert delivery is not None
                assert delivery.recipient_email == "recipient@example.com"
                assert delivery.email_type == EmailType.INVOICE
                assert delivery.is_successful is True
                assert delivery.sent_at is not None
    
    def test_send_invoice_creates_email_delivery_record(self, app, notification_service, sample_invoice, sample_pdf_path):
        """Test that EmailDelivery record is created."""
        with app.app_context():
            with patch.object(notification_service, '_send_email', return_value=True):
                notification_service.send_invoice(
                    invoice=sample_invoice,
                    pdf_path=sample_pdf_path,
                    recipient_email="test@example.com"
                )
                
                delivery = EmailDelivery.query.filter_by(invoice_id=sample_invoice.id).first()
                assert delivery is not None
                assert delivery.email_type == EmailType.INVOICE
                assert delivery.retry_count == 0
    
    def test_send_invoice_with_none_invoice_raises_error(self, app, notification_service, sample_pdf_path):
        """Test that None invoice raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="Invoice is required"):
                notification_service.send_invoice(
                    invoice=None,
                    pdf_path=sample_pdf_path,
                    recipient_email="test@example.com"
                )
    
    def test_send_invoice_with_missing_pdf_raises_error(self, app, notification_service, sample_invoice):
        """Test that missing PDF file raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="PDF file not found"):
                notification_service.send_invoice(
                    invoice=sample_invoice,
                    pdf_path=Path("/nonexistent/file.pdf"),
                    recipient_email="test@example.com"
                )
    
    def test_send_invoice_with_empty_recipient_raises_error(self, app, notification_service, sample_invoice, sample_pdf_path):
        """Test that empty recipient email raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="Recipient email is required"):
                notification_service.send_invoice(
                    invoice=sample_invoice,
                    pdf_path=sample_pdf_path,
                    recipient_email=""
                )
    
    def test_send_invoice_retry_on_failure(self, app, notification_service, sample_invoice, sample_pdf_path):
        """Test that send_invoice retries on failure."""
        with app.app_context():
            # Mock _send_email to fail twice then succeed
            with patch.object(notification_service, '_send_email', side_effect=[
                Exception("Network error"),
                Exception("Network error"),
                True
            ]):
                with patch('time.sleep'):  # Mock sleep to speed up test
                    result = notification_service.send_invoice(
                        invoice=sample_invoice,
                        pdf_path=sample_pdf_path,
                        recipient_email="test@example.com"
                    )
                    
                    assert result is True
                    
                    # Check retry count
                    delivery = EmailDelivery.query.filter_by(invoice_id=sample_invoice.id).first()
                    assert delivery.retry_count == 2  # Failed twice, succeeded on third
    
    def test_send_invoice_fails_after_max_retries(self, app, notification_service, sample_invoice, sample_pdf_path):
        """Test that send_invoice fails after max retries."""
        with app.app_context():
            # Mock _send_email to always fail
            with patch.object(notification_service, '_send_email', side_effect=Exception("Network error")):
                with patch('time.sleep'):  # Mock sleep to speed up test
                    result = notification_service.send_invoice(
                        invoice=sample_invoice,
                        pdf_path=sample_pdf_path,
                        recipient_email="test@example.com"
                    )
                    
                    assert result is False
                    
                    # Check retry count
                    delivery = EmailDelivery.query.filter_by(invoice_id=sample_invoice.id).first()
                    assert delivery.retry_count == 3
                    assert delivery.is_successful is False
                    assert delivery.error_message is not None


class TestSendPaymentReminder:
    """Tests for send_payment_reminder method."""
    
    def test_send_payment_reminder_with_valid_inputs(self, app, notification_service, sample_invoice):
        """Test sending payment reminder with valid inputs."""
        with app.app_context():
            with patch.object(notification_service, '_send_email', return_value=True):
                result = notification_service.send_payment_reminder(
                    invoice=sample_invoice,
                    recipient_email="recipient@example.com",
                    days_overdue=5
                )
                
                assert result is True
                
                # Check that EmailDelivery record was created
                delivery = EmailDelivery.query.filter_by(
                    invoice_id=sample_invoice.id,
                    email_type=EmailType.REMINDER
                ).first()
                assert delivery is not None
                assert delivery.recipient_email == "recipient@example.com"
                assert delivery.is_successful is True
    
    def test_send_payment_reminder_creates_email_delivery_record(self, app, notification_service, sample_invoice):
        """Test that EmailDelivery record is created for reminder."""
        with app.app_context():
            with patch.object(notification_service, '_send_email', return_value=True):
                notification_service.send_payment_reminder(
                    invoice=sample_invoice,
                    recipient_email="test@example.com",
                    days_overdue=3
                )
                
                delivery = EmailDelivery.query.filter_by(
                    invoice_id=sample_invoice.id,
                    email_type=EmailType.REMINDER
                ).first()
                assert delivery is not None
                assert delivery.email_type == EmailType.REMINDER
    
    def test_send_payment_reminder_with_none_invoice_raises_error(self, app, notification_service):
        """Test that None invoice raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="Invoice is required"):
                notification_service.send_payment_reminder(
                    invoice=None,
                    recipient_email="test@example.com",
                    days_overdue=5
                )
    
    def test_send_payment_reminder_with_empty_recipient_raises_error(self, app, notification_service, sample_invoice):
        """Test that empty recipient email raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="Recipient email is required"):
                notification_service.send_payment_reminder(
                    invoice=sample_invoice,
                    recipient_email="",
                    days_overdue=5
                )
    
    def test_send_payment_reminder_includes_days_overdue(self, app, notification_service, sample_invoice):
        """Test that reminder email includes days overdue information."""
        with app.app_context():
            with patch.object(notification_service, '_send_email', return_value=True) as mock_send:
                notification_service.send_payment_reminder(
                    invoice=sample_invoice,
                    recipient_email="test@example.com",
                    days_overdue=7
                )
                
                # Check that _send_email was called with content containing days overdue
                call_args = mock_send.call_args
                html_content = call_args[1]['html_content']
                assert '7 days' in html_content


class TestRetryFailedDelivery:
    """Tests for retry_failed_delivery method."""
    
    def test_retry_failed_delivery_with_valid_id(self, app, notification_service, sample_invoice, sample_pdf_path):
        """Test retrying a failed delivery."""
        with app.app_context():
            # Create a failed delivery record
            sample_invoice.pdf_path = str(sample_pdf_path)
            db.session.commit()
            
            delivery = EmailDelivery(
                invoice_id=sample_invoice.id,
                recipient_email="test@example.com",
                email_type=EmailType.INVOICE,
                is_successful=False,
                retry_count=1,
                error_message="Previous error"
            )
            db.session.add(delivery)
            db.session.commit()
            
            delivery_id = delivery.id
            
            # Retry the delivery
            with patch.object(notification_service, '_send_email', return_value=True):
                result = notification_service.retry_failed_delivery(delivery_id)
                
                assert result is True
                
                # Check that delivery was updated
                updated_delivery = EmailDelivery.query.get(delivery_id)
                assert updated_delivery.is_successful is True
    
    def test_retry_failed_delivery_with_invalid_id_raises_error(self, app, notification_service):
        """Test that invalid delivery ID raises ValueError."""
        with app.app_context():
            with pytest.raises(ValueError, match="EmailDelivery with ID 99999 not found"):
                notification_service.retry_failed_delivery(99999)
    
    def test_retry_failed_delivery_with_successful_delivery_raises_error(self, app, notification_service, sample_invoice):
        """Test that retrying successful delivery raises ValueError."""
        with app.app_context():
            # Create a successful delivery record
            delivery = EmailDelivery(
                invoice_id=sample_invoice.id,
                recipient_email="test@example.com",
                email_type=EmailType.INVOICE,
                is_successful=True,
                sent_at=datetime.utcnow()
            )
            db.session.add(delivery)
            db.session.commit()
            
            with pytest.raises(ValueError, match="was already successful"):
                notification_service.retry_failed_delivery(delivery.id)
    
    def test_retry_failed_delivery_for_reminder(self, app, notification_service, sample_invoice):
        """Test retrying a failed reminder delivery."""
        with app.app_context():
            # Create a failed reminder delivery
            delivery = EmailDelivery(
                invoice_id=sample_invoice.id,
                recipient_email="test@example.com",
                email_type=EmailType.REMINDER,
                is_successful=False,
                retry_count=1
            )
            db.session.add(delivery)
            db.session.commit()
            
            delivery_id = delivery.id
            
            # Retry the delivery
            with patch.object(notification_service, '_send_email', return_value=True):
                result = notification_service.retry_failed_delivery(delivery_id)
                
                assert result is True


class TestSendEmail:
    """Tests for _send_email method."""
    
    def test_send_email_with_sendgrid_success(self, app, notification_service, sample_pdf_path):
        """Test successful email sending via SendGrid."""
        with app.app_context():
            # Set up SendGrid config
            app.config['SENDGRID_API_KEY'] = 'test_api_key'
            app.config['SENDGRID_FROM_EMAIL'] = 'test@example.com'
            
            # Mock SendGrid API
            mock_response = Mock()
            mock_response.status_code = 202
            
            with patch('app.services.notification_service.SendGridAPIClient') as mock_sg:
                mock_sg.return_value.send.return_value = mock_response
                
                result = notification_service._send_email(
                    subject="Test Subject",
                    html_content="<p>Test content</p>",
                    recipient_email="test@example.com",
                    pdf_path=sample_pdf_path
                )
                
                assert result is True
    
    def test_send_email_without_pdf_attachment(self, app, notification_service):
        """Test sending email without PDF attachment."""
        with app.app_context():
            # Set up SendGrid config
            app.config['SENDGRID_API_KEY'] = 'test_api_key'
            app.config['SENDGRID_FROM_EMAIL'] = 'test@example.com'
            
            # Mock SendGrid API
            mock_response = Mock()
            mock_response.status_code = 202
            
            with patch('app.services.notification_service.SendGridAPIClient') as mock_sg:
                mock_sg.return_value.send.return_value = mock_response
                
                result = notification_service._send_email(
                    subject="Test Subject",
                    html_content="<p>Test content</p>",
                    recipient_email="test@example.com",
                    pdf_path=None
                )
                
                assert result is True
    
    def test_send_email_with_missing_api_key_raises_error(self, app, notification_service):
        """Test that missing API key raises ValueError."""
        with app.app_context():
            # Temporarily remove API key
            original_key = app.config.get('SENDGRID_API_KEY')
            app.config['SENDGRID_API_KEY'] = None
            
            try:
                with pytest.raises(ValueError, match="SENDGRID_API_KEY is not configured"):
                    notification_service._send_email(
                        subject="Test",
                        html_content="<p>Test</p>",
                        recipient_email="test@example.com"
                    )
            finally:
                app.config['SENDGRID_API_KEY'] = original_key
    
    def test_send_email_with_missing_from_email_raises_error(self, app, notification_service):
        """Test that missing from email raises ValueError."""
        with app.app_context():
            # Set up API key but not from email
            app.config['SENDGRID_API_KEY'] = 'test_api_key'
            app.config['SENDGRID_FROM_EMAIL'] = None
            
            with pytest.raises(ValueError, match="SENDGRID_FROM_EMAIL is not configured"):
                notification_service._send_email(
                    subject="Test",
                    html_content="<p>Test</p>",
                    recipient_email="test@example.com"
                )
    
    def test_send_email_with_sendgrid_error_raises_exception(self, app, notification_service):
        """Test that SendGrid API error raises exception."""
        with app.app_context():
            # Set up SendGrid config
            app.config['SENDGRID_API_KEY'] = 'test_api_key'
            app.config['SENDGRID_FROM_EMAIL'] = 'test@example.com'
            
            # Mock SendGrid API to raise exception
            with patch('app.services.notification_service.SendGridAPIClient') as mock_sg:
                mock_sg.return_value.send.side_effect = Exception("SendGrid API error")
                
                with pytest.raises(Exception, match="SendGrid API error"):
                    notification_service._send_email(
                        subject="Test",
                        html_content="<p>Test</p>",
                        recipient_email="test@example.com"
                    )


class TestExponentialBackoff:
    """Tests for exponential backoff retry logic."""
    
    def test_exponential_backoff_delays(self, app, notification_service, sample_invoice, sample_pdf_path):
        """Test that exponential backoff uses correct delays."""
        with app.app_context():
            with patch.object(notification_service, '_send_email', side_effect=Exception("Error")):
                with patch('time.sleep') as mock_sleep:
                    notification_service.send_invoice(
                        invoice=sample_invoice,
                        pdf_path=sample_pdf_path,
                        recipient_email="test@example.com"
                    )
                    
                    # Check that sleep was called with exponential delays
                    # First retry: 1s, Second retry: 2s (no sleep after third attempt)
                    assert mock_sleep.call_count == 2
                    assert mock_sleep.call_args_list[0][0][0] == 1  # 2^0 = 1
                    assert mock_sleep.call_args_list[1][0][0] == 2  # 2^1 = 2


class TestCurrencySymbol:
    """Tests for _get_currency_symbol method."""
    
    def test_get_currency_symbol_ngn(self, notification_service):
        """Test NGN currency symbol."""
        assert notification_service._get_currency_symbol('NGN') == '₦'
    
    def test_get_currency_symbol_usd(self, notification_service):
        """Test USD currency symbol."""
        assert notification_service._get_currency_symbol('USD') == '$'
    
    def test_get_currency_symbol_eur(self, notification_service):
        """Test EUR currency symbol."""
        assert notification_service._get_currency_symbol('EUR') == '€'
    
    def test_get_currency_symbol_gbp(self, notification_service):
        """Test GBP currency symbol."""
        assert notification_service._get_currency_symbol('GBP') == '£'
    
    def test_get_currency_symbol_unknown(self, notification_service):
        """Test unknown currency returns code with space."""
        assert notification_service._get_currency_symbol('XYZ') == 'XYZ '
