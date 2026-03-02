"""Recurring invoice scheduler service for automated invoice generation."""
from typing import List, Dict, Any, Optional
from decimal import Decimal
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta
import logging

from app import db
from app.models.recurring_schedule import RecurringSchedule, RecurringLineItem, RecurringFrequency
from app.models.invoice import Invoice
from app.services.invoice_generator import InvoiceGenerator
from app.services.notification_service import NotificationService


# Configure logging
logger = logging.getLogger(__name__)


class RecurringInvoiceScheduler:
    """Manages recurring invoice schedules and automated invoice generation.
    
    Provides methods for creating recurring schedules, executing due schedules,
    calculating next execution dates, and managing schedule lifecycle (pause/resume).
    Integrates with InvoiceGenerator for invoice creation and NotificationService
    for email delivery.
    """
    
    def __init__(self):
        """Initialize the recurring invoice scheduler."""
        self.invoice_generator = InvoiceGenerator()
        self.notification_service = NotificationService()
    
    def create_schedule(
        self,
        client_id: int,
        line_items: List[Dict[str, Any]],
        frequency: str,
        start_date: date,
        end_date: Optional[date] = None,
        max_occurrences: Optional[int] = None,
        notes: str = ""
    ) -> RecurringSchedule:
        """Create a new recurring invoice schedule.
        
        Args:
            client_id: ID of the client for recurring invoices
            line_items: List of line item dicts with 'description', 'quantity', 'unit_price'
            frequency: Frequency of recurrence (daily, weekly, monthly, quarterly, yearly)
            start_date: Date when recurring schedule starts
            end_date: Optional date when recurring schedule ends
            max_occurrences: Optional maximum number of invoices to generate
            notes: Optional notes for the schedule
            
        Returns:
            Created RecurringSchedule instance
            
        Raises:
            ValueError: If validation fails
        """
        # Validate frequency
        try:
            frequency_enum = RecurringFrequency(frequency.lower())
        except ValueError:
            valid_frequencies = [f.value for f in RecurringFrequency]
            raise ValueError(
                f"Invalid frequency '{frequency}'. Must be one of: {', '.join(valid_frequencies)}"
            )
        
        # Validate line items
        if not line_items or len(line_items) == 0:
            raise ValueError("Recurring schedule must have at least one line item")
        
        # Validate dates
        if end_date and end_date < start_date:
            raise ValueError("End date cannot be before start date")
        
        # Validate max_occurrences
        if max_occurrences is not None and max_occurrences <= 0:
            raise ValueError("Max occurrences must be positive")
        
        # Validate client exists
        from app.models.client import Client
        client = Client.query.filter_by(id=client_id, is_deleted=False).first()
        if not client:
            raise ValueError(f"Client with ID {client_id} not found")
        
        # Calculate next execution date
        next_execution = start_date
        
        # Create recurring schedule
        schedule = RecurringSchedule(
            client_id=client_id,
            frequency=frequency_enum,
            start_date=start_date,
            end_date=end_date,
            max_occurrences=max_occurrences,
            current_occurrences=0,
            next_execution_date=next_execution,
            is_active=True,
            notes=notes.strip() if notes else ""
        )
        
        try:
            db.session.add(schedule)
            db.session.flush()  # Get schedule ID
            
            # Create recurring line items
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
                
                # Create recurring line item
                recurring_item = RecurringLineItem(
                    schedule_id=schedule.id,
                    description=item['description'].strip(),
                    quantity=quantity,
                    unit_price=unit_price,
                    sort_order=idx
                )
                db.session.add(recurring_item)
            
            db.session.commit()
            logger.info(
                f"Created recurring schedule {schedule.id} for client {client_id} "
                f"with frequency {frequency}"
            )
            return schedule
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Failed to create recurring schedule: {str(e)}")
            raise
    
    def execute_due_schedules(self) -> List[Invoice]:
        """Generate invoices for all due recurring schedules.
        
        Queries all active schedules with next_execution_date <= today,
        generates invoices from templates, sends via NotificationService,
        and updates schedule execution dates.
        
        Returns:
            List of generated Invoice instances
        """
        today = date.today()
        generated_invoices = []
        
        # Query all active schedules that are due
        due_schedules = RecurringSchedule.query.filter(
            RecurringSchedule.is_active == True,
            RecurringSchedule.next_execution_date <= today
        ).all()
        
        logger.info(f"Found {len(due_schedules)} due recurring schedules")
        
        for schedule in due_schedules:
            try:
                # Check if schedule has reached its limits
                if self._should_stop_schedule(schedule):
                    logger.info(
                        f"Schedule {schedule.id} has reached its limit. Deactivating."
                    )
                    schedule.is_active = False
                    db.session.commit()
                    continue
                
                # Generate invoice from schedule
                invoice = self._generate_invoice_from_schedule(schedule)
                generated_invoices.append(invoice)
                
                # Send invoice via notification service
                if invoice.pdf_path and invoice.client.email:
                    try:
                        from pathlib import Path
                        self.notification_service.send_invoice(
                            invoice=invoice,
                            pdf_path=Path(invoice.pdf_path),
                            recipient_email=invoice.client.email
                        )
                        logger.info(
                            f"Sent recurring invoice {invoice.invoice_number} "
                            f"to {invoice.client.email}"
                        )
                    except Exception as e:
                        logger.error(
                            f"Failed to send recurring invoice {invoice.invoice_number}: {str(e)}"
                        )
                
                # Update schedule
                schedule.current_occurrences += 1
                schedule.next_execution_date = self._calculate_next_execution_date(
                    schedule.next_execution_date,
                    schedule.frequency
                )
                
                # Check if schedule should be deactivated after this execution
                if self._should_stop_schedule(schedule):
                    schedule.is_active = False
                    logger.info(f"Schedule {schedule.id} completed. Deactivating.")
                
                db.session.commit()
                logger.info(
                    f"Generated invoice {invoice.invoice_number} from schedule {schedule.id}"
                )
                
            except Exception as e:
                db.session.rollback()
                logger.error(
                    f"Failed to execute schedule {schedule.id}: {str(e)}"
                )
                continue
        
        return generated_invoices
    
    def get_next_execution_date(self, schedule_id: int) -> date:
        """Calculate next execution date for a schedule.
        
        Args:
            schedule_id: ID of the recurring schedule
            
        Returns:
            Next execution date
            
        Raises:
            ValueError: If schedule not found
        """
        schedule = RecurringSchedule.query.get(schedule_id)
        
        if not schedule:
            raise ValueError(f"RecurringSchedule with ID {schedule_id} not found")
        
        return schedule.next_execution_date
    
    def pause_schedule(self, schedule_id: int) -> bool:
        """Pause a recurring schedule.
        
        Args:
            schedule_id: ID of the recurring schedule to pause
            
        Returns:
            True if schedule was paused successfully
            
        Raises:
            ValueError: If schedule not found
        """
        schedule = RecurringSchedule.query.get(schedule_id)
        
        if not schedule:
            raise ValueError(f"RecurringSchedule with ID {schedule_id} not found")
        
        if not schedule.is_active:
            logger.warning(f"Schedule {schedule_id} is already paused")
            return False
        
        schedule.is_active = False
        
        try:
            db.session.commit()
            logger.info(f"Paused recurring schedule {schedule_id}")
            return True
        except Exception as e:
            db.session.rollback()
            logger.error(f"Failed to pause schedule {schedule_id}: {str(e)}")
            raise
    
    def resume_schedule(self, schedule_id: int) -> bool:
        """Resume a paused recurring schedule.
        
        Args:
            schedule_id: ID of the recurring schedule to resume
            
        Returns:
            True if schedule was resumed successfully
            
        Raises:
            ValueError: If schedule not found or has reached its limits
        """
        schedule = RecurringSchedule.query.get(schedule_id)
        
        if not schedule:
            raise ValueError(f"RecurringSchedule with ID {schedule_id} not found")
        
        if schedule.is_active:
            logger.warning(f"Schedule {schedule_id} is already active")
            return False
        
        # Check if schedule has reached its limits
        if self._should_stop_schedule(schedule):
            raise ValueError(
                f"Cannot resume schedule {schedule_id}: it has reached its end date "
                f"or max occurrences limit"
            )
        
        schedule.is_active = True
        
        try:
            db.session.commit()
            logger.info(f"Resumed recurring schedule {schedule_id}")
            return True
        except Exception as e:
            db.session.rollback()
            logger.error(f"Failed to resume schedule {schedule_id}: {str(e)}")
            raise
    
    def _generate_invoice_from_schedule(self, schedule: RecurringSchedule) -> Invoice:
        """Generate an invoice from a recurring schedule template.
        
        Args:
            schedule: RecurringSchedule instance to generate invoice from
            
        Returns:
            Generated Invoice instance
        """
        # Prepare line items from recurring line items
        line_items = []
        for item in schedule.line_items:
            line_items.append({
                'description': item.description,
                'quantity': item.quantity,
                'unit_price': item.unit_price
            })
        
        # Calculate due date (30 days from invoice date by default)
        invoice_date = date.today()
        due_date = invoice_date + timedelta(days=30)
        
        # Create invoice
        invoice = self.invoice_generator.create_invoice(
            client_id=schedule.client_id,
            line_items=line_items,
            due_date=due_date,
            invoice_date=invoice_date,
            notes=f"Recurring invoice from schedule {schedule.id}"
        )
        
        # Generate PDF
        from pathlib import Path
        pdf_path = self.invoice_generator.generate_pdf(invoice)
        
        return invoice
    
    def _calculate_next_execution_date(
        self,
        current_date: date,
        frequency: RecurringFrequency
    ) -> date:
        """Calculate the next execution date based on frequency.
        
        Args:
            current_date: Current execution date
            frequency: Recurrence frequency
            
        Returns:
            Next execution date
        """
        if frequency == RecurringFrequency.DAILY:
            return current_date + timedelta(days=1)
        
        elif frequency == RecurringFrequency.WEEKLY:
            return current_date + timedelta(weeks=1)
        
        elif frequency == RecurringFrequency.MONTHLY:
            return current_date + relativedelta(months=1)
        
        elif frequency == RecurringFrequency.QUARTERLY:
            return current_date + relativedelta(months=3)
        
        elif frequency == RecurringFrequency.YEARLY:
            return current_date + relativedelta(years=1)
        
        else:
            raise ValueError(f"Unsupported frequency: {frequency}")
    
    def _should_stop_schedule(self, schedule: RecurringSchedule) -> bool:
        """Check if a schedule should be stopped based on limits.
        
        Args:
            schedule: RecurringSchedule instance to check
            
        Returns:
            True if schedule should be stopped, False otherwise
        """
        # Check end date
        if schedule.end_date and date.today() > schedule.end_date:
            return True
        
        # Check max occurrences
        if schedule.max_occurrences and schedule.current_occurrences >= schedule.max_occurrences:
            return True
        
        return False
