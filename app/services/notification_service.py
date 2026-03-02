"""Notification service for sending invoice and reminder emails."""
from typing import Optional
from pathlib import Path
from datetime import datetime
import time
import logging
from flask import current_app
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail, Attachment, FileContent, FileName, FileType, Disposition
import base64

from app import db
from app.models.invoice import Invoice
from app.models.email_delivery import EmailDelivery, EmailType


# Configure logging
logger = logging.getLogger(__name__)


class NotificationService:
    """Manages email notifications for invoices and payment reminders.
    
    Provides methods for sending invoice emails with PDF attachments,
    payment reminder emails, and retry logic with exponential backoff.
    Tracks all delivery attempts using EmailDelivery model.
    """
    
    def __init__(self):
        """Initialize the notification service."""
        self.max_retries = 3
        self.base_delay = 1  # Base delay in seconds for exponential backoff
    
    def send_invoice(
        self,
        invoice: Invoice,
        pdf_path: Path,
        recipient_email: str
    ) -> bool:
        """Send invoice email with PDF attachment.
        
        Sends an email to the recipient with the invoice PDF attached.
        Implements exponential backoff retry logic (3 attempts).
        Creates EmailDelivery record to track delivery status.
        
        Args:
            invoice: Invoice instance to send
            pdf_path: Path to the PDF file to attach
            recipient_email: Email address of the recipient
            
        Returns:
            True if email was sent successfully, False otherwise
            
        Raises:
            ValueError: If invoice, pdf_path, or recipient_email is invalid
        """
        # Validate inputs
        if not invoice:
            raise ValueError("Invoice is required")
        
        if not pdf_path or not Path(pdf_path).exists():
            raise ValueError(f"PDF file not found: {pdf_path}")
        
        if not recipient_email:
            raise ValueError("Recipient email is required")
        
        # Create email delivery record
        delivery = EmailDelivery(
            invoice_id=invoice.id,
            recipient_email=recipient_email,
            email_type=EmailType.INVOICE,
            is_successful=False,
            retry_count=0
        )
        
        try:
            db.session.add(delivery)
            db.session.commit()
        except Exception as e:
            logger.error(f"Failed to create EmailDelivery record: {str(e)}")
            db.session.rollback()
            raise
        
        # Prepare email content
        subject = f"Invoice {invoice.invoice_number} from {current_app.config.get('COMPANY_NAME', 'Invoice Payment System')}"
        
        # Get currency symbol
        currency_symbol = self._get_currency_symbol(invoice.currency)
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <h2 style="color: #2C3E50;">Invoice {invoice.invoice_number}</h2>
                
                <p>Dear {invoice.client.name},</p>
                
                <p>Please find attached invoice <strong>{invoice.invoice_number}</strong> for your review.</p>
                
                <div style="background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 20px 0;">
                    <table style="width: 100%; border-collapse: collapse;">
                        <tr>
                            <td style="padding: 5px;"><strong>Invoice Number:</strong></td>
                            <td style="padding: 5px;">{invoice.invoice_number}</td>
                        </tr>
                        <tr>
                            <td style="padding: 5px;"><strong>Invoice Date:</strong></td>
                            <td style="padding: 5px;">{invoice.invoice_date.strftime('%B %d, %Y')}</td>
                        </tr>
                        <tr>
                            <td style="padding: 5px;"><strong>Due Date:</strong></td>
                            <td style="padding: 5px;">{invoice.due_date.strftime('%B %d, %Y')}</td>
                        </tr>
                        <tr>
                            <td style="padding: 5px;"><strong>Amount Due:</strong></td>
                            <td style="padding: 5px; font-size: 18px; color: #2C3E50;">
                                <strong>{currency_symbol}{invoice.total_amount:,.2f}</strong>
                            </td>
                        </tr>
                    </table>
                </div>
                
                <p>Please remit payment by the due date. If you have any questions about this invoice, please contact us.</p>
                
                <p style="margin-top: 30px;">
                    Best regards,<br>
                    <strong>{current_app.config.get('COMPANY_NAME', 'Invoice Payment System')}</strong><br>
                    {current_app.config.get('COMPANY_EMAIL', '')}
                </p>
            </div>
        </body>
        </html>
        """
        
        # Attempt to send with retry logic
        return self._send_with_retry(
            delivery=delivery,
            subject=subject,
            html_content=html_content,
            recipient_email=recipient_email,
            pdf_path=pdf_path
        )
    
    def send_payment_reminder(
        self,
        invoice: Invoice,
        recipient_email: str,
        days_overdue: int
    ) -> bool:
        """Send payment reminder for overdue invoice.
        
        Sends a reminder email to the recipient about an overdue invoice.
        Implements exponential backoff retry logic (3 attempts).
        Creates EmailDelivery record to track delivery status.
        
        Args:
            invoice: Overdue Invoice instance
            recipient_email: Email address of the recipient
            days_overdue: Number of days the invoice is overdue
            
        Returns:
            True if email was sent successfully, False otherwise
            
        Raises:
            ValueError: If invoice or recipient_email is invalid
        """
        # Validate inputs
        if not invoice:
            raise ValueError("Invoice is required")
        
        if not recipient_email:
            raise ValueError("Recipient email is required")
        
        # Create email delivery record
        delivery = EmailDelivery(
            invoice_id=invoice.id,
            recipient_email=recipient_email,
            email_type=EmailType.REMINDER,
            is_successful=False,
            retry_count=0
        )
        
        try:
            db.session.add(delivery)
            db.session.commit()
        except Exception as e:
            logger.error(f"Failed to create EmailDelivery record: {str(e)}")
            db.session.rollback()
            raise
        
        # Prepare email content
        subject = f"Payment Reminder: Invoice {invoice.invoice_number} is {days_overdue} days overdue"
        
        # Get currency symbol
        currency_symbol = self._get_currency_symbol(invoice.currency)
        
        # Determine urgency level
        urgency_color = "#E74C3C" if days_overdue >= 14 else "#F39C12" if days_overdue >= 7 else "#E67E22"
        
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                <div style="background-color: {urgency_color}; color: white; padding: 15px; border-radius: 5px; margin-bottom: 20px;">
                    <h2 style="margin: 0; color: white;">Payment Reminder</h2>
                </div>
                
                <p>Dear {invoice.client.name},</p>
                
                <p>This is a friendly reminder that invoice <strong>{invoice.invoice_number}</strong> is now <strong>{days_overdue} days overdue</strong>.</p>
                
                <div style="background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 20px 0;">
                    <table style="width: 100%; border-collapse: collapse;">
                        <tr>
                            <td style="padding: 5px;"><strong>Invoice Number:</strong></td>
                            <td style="padding: 5px;">{invoice.invoice_number}</td>
                        </tr>
                        <tr>
                            <td style="padding: 5px;"><strong>Original Due Date:</strong></td>
                            <td style="padding: 5px;">{invoice.due_date.strftime('%B %d, %Y')}</td>
                        </tr>
                        <tr>
                            <td style="padding: 5px;"><strong>Days Overdue:</strong></td>
                            <td style="padding: 5px; color: {urgency_color};"><strong>{days_overdue} days</strong></td>
                        </tr>
                        <tr>
                            <td style="padding: 5px;"><strong>Amount Due:</strong></td>
                            <td style="padding: 5px; font-size: 18px; color: #2C3E50;">
                                <strong>{currency_symbol}{invoice.total_amount:,.2f}</strong>
                            </td>
                        </tr>
                    </table>
                </div>
                
                <p><strong>Payment Instructions:</strong></p>
                <p>Please remit payment as soon as possible to avoid any late fees or service interruptions. 
                If you have already sent payment, please disregard this notice.</p>
                
                <p>If you have any questions or concerns about this invoice, please contact us immediately.</p>
                
                <p style="margin-top: 30px;">
                    Best regards,<br>
                    <strong>{current_app.config.get('COMPANY_NAME', 'Invoice Payment System')}</strong><br>
                    {current_app.config.get('COMPANY_EMAIL', '')}
                </p>
            </div>
        </body>
        </html>
        """
        
        # Attempt to send with retry logic (no attachment for reminders)
        return self._send_with_retry(
            delivery=delivery,
            subject=subject,
            html_content=html_content,
            recipient_email=recipient_email,
            pdf_path=None
        )
    
    def retry_failed_delivery(self, delivery_id: int) -> bool:
        """Retry a failed email delivery.
        
        Attempts to resend a previously failed email delivery.
        Uses the same retry logic with exponential backoff.
        
        Args:
            delivery_id: ID of the EmailDelivery record to retry
            
        Returns:
            True if email was sent successfully, False otherwise
            
        Raises:
            ValueError: If delivery_id is invalid or delivery was already successful
        """
        # Get the delivery record
        delivery = EmailDelivery.query.get(delivery_id)
        
        if not delivery:
            raise ValueError(f"EmailDelivery with ID {delivery_id} not found")
        
        if delivery.is_successful:
            raise ValueError(f"EmailDelivery {delivery_id} was already successful")
        
        # Get the invoice
        invoice = delivery.invoice
        
        if not invoice:
            raise ValueError(f"Invoice not found for EmailDelivery {delivery_id}")
        
        # Prepare email content based on email type
        if delivery.email_type == EmailType.INVOICE:
            # For invoice emails, we need the PDF
            if not invoice.pdf_path or not Path(invoice.pdf_path).exists():
                raise ValueError(f"PDF file not found for invoice {invoice.invoice_number}")
            
            subject = f"Invoice {invoice.invoice_number} from {current_app.config.get('COMPANY_NAME', 'Invoice Payment System')}"
            currency_symbol = self._get_currency_symbol(invoice.currency)
            
            html_content = f"""
            <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <h2 style="color: #2C3E50;">Invoice {invoice.invoice_number}</h2>
                    
                    <p>Dear {invoice.client.name},</p>
                    
                    <p>Please find attached invoice <strong>{invoice.invoice_number}</strong> for your review.</p>
                    
                    <div style="background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin: 20px 0;">
                        <table style="width: 100%; border-collapse: collapse;">
                            <tr>
                                <td style="padding: 5px;"><strong>Invoice Number:</strong></td>
                                <td style="padding: 5px;">{invoice.invoice_number}</td>
                            </tr>
                            <tr>
                                <td style="padding: 5px;"><strong>Amount Due:</strong></td>
                                <td style="padding: 5px; font-size: 18px; color: #2C3E50;">
                                    <strong>{currency_symbol}{invoice.total_amount:,.2f}</strong>
                                </td>
                            </tr>
                        </table>
                    </div>
                    
                    <p>Best regards,<br>
                    <strong>{current_app.config.get('COMPANY_NAME', 'Invoice Payment System')}</strong></p>
                </div>
            </body>
            </html>
            """
            
            pdf_path = Path(invoice.pdf_path)
        else:
            # For reminder emails, no PDF needed
            subject = f"Payment Reminder: Invoice {invoice.invoice_number}"
            currency_symbol = self._get_currency_symbol(invoice.currency)
            
            html_content = f"""
            <html>
            <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <h2 style="color: #E74C3C;">Payment Reminder</h2>
                    
                    <p>Dear {invoice.client.name},</p>
                    
                    <p>This is a reminder about invoice <strong>{invoice.invoice_number}</strong>.</p>
                    
                    <p><strong>Amount Due:</strong> {currency_symbol}{invoice.total_amount:,.2f}</p>
                    
                    <p>Please remit payment as soon as possible.</p>
                    
                    <p>Best regards,<br>
                    <strong>{current_app.config.get('COMPANY_NAME', 'Invoice Payment System')}</strong></p>
                </div>
            </body>
            </html>
            """
            
            pdf_path = None
        
        # Attempt to send with retry logic
        return self._send_with_retry(
            delivery=delivery,
            subject=subject,
            html_content=html_content,
            recipient_email=delivery.recipient_email,
            pdf_path=pdf_path
        )
    
    def _send_with_retry(
        self,
        delivery: EmailDelivery,
        subject: str,
        html_content: str,
        recipient_email: str,
        pdf_path: Optional[Path] = None
    ) -> bool:
        """Send email with exponential backoff retry logic.
        
        Attempts to send email up to max_retries times with exponential backoff.
        Updates EmailDelivery record with delivery status and timestamps.
        
        Args:
            delivery: EmailDelivery record to update
            subject: Email subject line
            html_content: HTML email body
            recipient_email: Email address of the recipient
            pdf_path: Optional path to PDF attachment
            
        Returns:
            True if email was sent successfully, False otherwise
        """
        for attempt in range(self.max_retries):
            try:
                # Attempt to send the email
                success = self._send_email(
                    subject=subject,
                    html_content=html_content,
                    recipient_email=recipient_email,
                    pdf_path=pdf_path
                )
                
                if success:
                    # Update delivery record with success
                    delivery.is_successful = True
                    delivery.sent_at = datetime.utcnow()
                    delivery.retry_count = attempt
                    delivery.error_message = None
                    
                    try:
                        db.session.commit()
                        logger.info(
                            f"Email sent successfully to {recipient_email} "
                            f"for invoice {delivery.invoice_id} (attempt {attempt + 1})"
                        )
                    except Exception as e:
                        logger.error(f"Failed to update EmailDelivery record: {str(e)}")
                        db.session.rollback()
                    
                    return True
                
            except Exception as e:
                error_message = str(e)
                logger.warning(
                    f"Email send attempt {attempt + 1} failed for {recipient_email}: {error_message}"
                )
                
                # Update delivery record with failure
                delivery.retry_count = attempt + 1
                delivery.error_message = error_message[:1000]  # Truncate to fit column
                
                try:
                    db.session.commit()
                except Exception as db_error:
                    logger.error(f"Failed to update EmailDelivery record: {str(db_error)}")
                    db.session.rollback()
                
                # If this wasn't the last attempt, wait before retrying
                if attempt < self.max_retries - 1:
                    # Exponential backoff: 1s, 2s, 4s
                    delay = self.base_delay * (2 ** attempt)
                    logger.info(f"Waiting {delay} seconds before retry...")
                    time.sleep(delay)
        
        # All retries failed
        logger.error(
            f"Failed to send email to {recipient_email} after {self.max_retries} attempts"
        )
        return False
    
    def _send_email(
        self,
        subject: str,
        html_content: str,
        recipient_email: str,
        pdf_path: Optional[Path] = None
    ) -> bool:
        """Send email using SendGrid API.
        
        Args:
            subject: Email subject line
            html_content: HTML email body
            recipient_email: Email address of the recipient
            pdf_path: Optional path to PDF attachment
            
        Returns:
            True if email was sent successfully
            
        Raises:
            ValueError: If SendGrid configuration is missing
            Exception: If SendGrid API call fails
        """
        # Get SendGrid configuration
        api_key = current_app.config.get('SENDGRID_API_KEY')
        from_email = current_app.config.get('SENDGRID_FROM_EMAIL')
        from_name = current_app.config.get('SENDGRID_FROM_NAME', 'Invoice Payment System')
        
        if not api_key:
            raise ValueError("SENDGRID_API_KEY is not configured")
        
        if not from_email:
            raise ValueError("SENDGRID_FROM_EMAIL is not configured")
        
        # Create email message
        message = Mail(
            from_email=(from_email, from_name),
            to_emails=recipient_email,
            subject=subject,
            html_content=html_content
        )
        
        # Add PDF attachment if provided
        if pdf_path and pdf_path.exists():
            with open(pdf_path, 'rb') as f:
                pdf_data = f.read()
            
            # Encode PDF as base64
            encoded_pdf = base64.b64encode(pdf_data).decode()
            
            # Create attachment
            attachment = Attachment(
                FileContent(encoded_pdf),
                FileName(pdf_path.name),
                FileType('application/pdf'),
                Disposition('attachment')
            )
            
            message.attachment = attachment
        
        # Send email via SendGrid
        try:
            sg = SendGridAPIClient(api_key)
            response = sg.send(message)
            
            # Check response status
            if response.status_code in [200, 201, 202]:
                return True
            else:
                raise Exception(
                    f"SendGrid API returned status {response.status_code}: {response.body}"
                )
                
        except Exception as e:
            logger.error(f"SendGrid API error: {str(e)}")
            raise
    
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
