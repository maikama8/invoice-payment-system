"""Tests for RecurringInvoiceScheduler service."""
import pytest
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch, MagicMock

from app import db
from app.models.client import Client
from app.models.recurring_schedule import RecurringSchedule, RecurringLineItem, RecurringFrequency
from app.models.invoice import Invoice, PaymentStatus
from app.services.recurring_invoice_scheduler import RecurringInvoiceScheduler


@pytest.fixture
def scheduler(app):
    """Create RecurringInvoiceScheduler instance."""
    with app.app_context():
        return RecurringInvoiceScheduler()


@pytest.fixture
def sample_client(app, db_session):
    """Create a sample client for testing."""
    client = Client(
        name="Test Client",
        email="test@example.com",
        phone="1234567890",
        address="123 Test St"
    )
    db_session.add(client)
    db_session.commit()
    # Refresh to ensure it's attached to the session
    db_session.refresh(client)
    return client


@pytest.fixture
def sample_line_items():
    """Create sample line items for testing."""
    return [
        {
            'description': 'Monthly Service Fee',
            'quantity': 1,
            'unit_price': 1000.00
        },
        {
            'description': 'Support Hours',
            'quantity': 5,
            'unit_price': 50.00
        }
    ]


class TestCreateSchedule:
    """Tests for create_schedule method."""
    
    def test_create_monthly_schedule(self, scheduler, sample_client, sample_line_items, app):
        """Test creating a monthly recurring schedule."""
        with app.app_context():
            start_date = date.today()
            
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=start_date
            )
            
            assert schedule.id is not None
            assert schedule.client_id == sample_client.id
            assert schedule.frequency == RecurringFrequency.MONTHLY
            assert schedule.start_date == start_date
            assert schedule.next_execution_date == start_date
            assert schedule.is_active is True
            assert schedule.current_occurrences == 0
            assert len(schedule.line_items) == 2
    
    def test_create_schedule_with_end_date(self, scheduler, sample_client, sample_line_items, app):
        """Test creating a schedule with an end date."""
        with app.app_context():
            start_date = date.today()
            end_date = start_date + timedelta(days=365)
            
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=start_date,
                end_date=end_date
            )
            
            assert schedule.end_date == end_date
    
    def test_create_schedule_with_max_occurrences(self, scheduler, sample_client, sample_line_items, app):
        """Test creating a schedule with max occurrences."""
        with app.app_context():
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='weekly',
                start_date=date.today(),
                max_occurrences=10
            )
            
            assert schedule.max_occurrences == 10
    
    def test_create_schedule_with_notes(self, scheduler, sample_client, sample_line_items, app):
        """Test creating a schedule with notes."""
        with app.app_context():
            notes = "Monthly retainer for consulting services"
            
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today(),
                notes=notes
            )
            
            assert schedule.notes == notes
    
    def test_create_schedule_invalid_frequency(self, scheduler, sample_client, sample_line_items, app):
        """Test creating a schedule with invalid frequency."""
        with app.app_context():
            with pytest.raises(ValueError, match="Invalid frequency"):
                scheduler.create_schedule(
                    client_id=sample_client.id,
                    line_items=sample_line_items,
                    frequency='invalid',
                    start_date=date.today()
                )
    
    def test_create_schedule_empty_line_items(self, scheduler, sample_client, app):
        """Test creating a schedule with empty line items."""
        with app.app_context():
            with pytest.raises(ValueError, match="at least one line item"):
                scheduler.create_schedule(
                    client_id=sample_client.id,
                    line_items=[],
                    frequency='monthly',
                    start_date=date.today()
                )
    
    def test_create_schedule_end_date_before_start(self, scheduler, sample_client, sample_line_items, app):
        """Test creating a schedule with end date before start date."""
        with app.app_context():
            start_date = date.today()
            end_date = start_date - timedelta(days=1)
            
            with pytest.raises(ValueError, match="End date cannot be before start date"):
                scheduler.create_schedule(
                    client_id=sample_client.id,
                    line_items=sample_line_items,
                    frequency='monthly',
                    start_date=start_date,
                    end_date=end_date
                )
    
    def test_create_schedule_invalid_max_occurrences(self, scheduler, sample_client, sample_line_items, app):
        """Test creating a schedule with invalid max occurrences."""
        with app.app_context():
            with pytest.raises(ValueError, match="Max occurrences must be positive"):
                scheduler.create_schedule(
                    client_id=sample_client.id,
                    line_items=sample_line_items,
                    frequency='monthly',
                    start_date=date.today(),
                    max_occurrences=0
                )
    
    def test_create_schedule_nonexistent_client(self, scheduler, sample_line_items, app):
        """Test creating a schedule for nonexistent client."""
        with app.app_context():
            with pytest.raises(ValueError, match="Client with ID 99999 not found"):
                scheduler.create_schedule(
                    client_id=99999,
                    line_items=sample_line_items,
                    frequency='monthly',
                    start_date=date.today()
                )
    
    def test_create_schedule_all_frequencies(self, scheduler, sample_client, sample_line_items, app):
        """Test creating schedules with all supported frequencies."""
        with app.app_context():
            frequencies = ['daily', 'weekly', 'monthly', 'quarterly', 'yearly']
            
            for freq in frequencies:
                schedule = scheduler.create_schedule(
                    client_id=sample_client.id,
                    line_items=sample_line_items,
                    frequency=freq,
                    start_date=date.today()
                )
                
                assert schedule.frequency.value == freq


class TestExecuteDueSchedules:
    """Tests for execute_due_schedules method."""
    
    @patch('app.services.recurring_invoice_scheduler.NotificationService')
    def test_execute_due_schedule(self, mock_notification, scheduler, sample_client, sample_line_items, app):
        """Test executing a due recurring schedule."""
        with app.app_context():
            # Create a schedule that's due today
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today()
            )
            
            # Mock notification service
            mock_notification_instance = Mock()
            mock_notification_instance.send_invoice.return_value = True
            scheduler.notification_service = mock_notification_instance
            
            # Execute due schedules
            invoices = scheduler.execute_due_schedules()
            
            assert len(invoices) == 1
            assert invoices[0].client_id == sample_client.id
            assert invoices[0].status == PaymentStatus.UNPAID
            
            # Verify schedule was updated
            updated_schedule = RecurringSchedule.query.get(schedule.id)
            assert updated_schedule.current_occurrences == 1
            assert updated_schedule.next_execution_date > date.today()
    
    @patch('app.services.recurring_invoice_scheduler.NotificationService')
    def test_execute_multiple_due_schedules(self, mock_notification, scheduler, sample_client, sample_line_items, app):
        """Test executing multiple due schedules."""
        with app.app_context():
            # Create multiple schedules
            schedule1 = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today()
            )
            
            schedule2 = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='weekly',
                start_date=date.today()
            )
            
            # Mock notification service
            mock_notification_instance = Mock()
            mock_notification_instance.send_invoice.return_value = True
            scheduler.notification_service = mock_notification_instance
            
            # Execute due schedules
            invoices = scheduler.execute_due_schedules()
            
            assert len(invoices) == 2
    
    @patch('app.services.recurring_invoice_scheduler.NotificationService')
    def test_execute_schedule_reaches_max_occurrences(self, mock_notification, scheduler, sample_client, sample_line_items, app):
        """Test that schedule is deactivated when max occurrences is reached."""
        with app.app_context():
            # Create a schedule with max_occurrences = 1
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today(),
                max_occurrences=1
            )
            
            # Mock notification service
            mock_notification_instance = Mock()
            mock_notification_instance.send_invoice.return_value = True
            scheduler.notification_service = mock_notification_instance
            
            # Execute due schedules
            invoices = scheduler.execute_due_schedules()
            
            assert len(invoices) == 1
            
            # Verify schedule was deactivated
            updated_schedule = RecurringSchedule.query.get(schedule.id)
            assert updated_schedule.is_active is False
            assert updated_schedule.current_occurrences == 1
    
    @patch('app.services.recurring_invoice_scheduler.NotificationService')
    def test_execute_schedule_past_end_date(self, mock_notification, scheduler, sample_client, sample_line_items, app):
        """Test that schedule is deactivated when past end date."""
        with app.app_context():
            # Create a schedule with end_date in the past
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today() - timedelta(days=60),
                end_date=date.today() - timedelta(days=1)
            )
            
            # Set next_execution_date to today to make it due
            schedule.next_execution_date = date.today()
            db.session.commit()
            
            # Execute due schedules
            invoices = scheduler.execute_due_schedules()
            
            # Schedule should be deactivated without generating invoice
            assert len(invoices) == 0
            
            updated_schedule = RecurringSchedule.query.get(schedule.id)
            assert updated_schedule.is_active is False
    
    def test_execute_no_due_schedules(self, scheduler, sample_client, sample_line_items, app):
        """Test executing when no schedules are due."""
        with app.app_context():
            # Create a schedule that's not due yet
            future_date = date.today() + timedelta(days=30)
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=future_date
            )
            
            # Execute due schedules
            invoices = scheduler.execute_due_schedules()
            
            assert len(invoices) == 0


class TestGetNextExecutionDate:
    """Tests for get_next_execution_date method."""
    
    def test_get_next_execution_date(self, scheduler, sample_client, sample_line_items, app):
        """Test getting next execution date for a schedule."""
        with app.app_context():
            start_date = date.today()
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=start_date
            )
            
            next_date = scheduler.get_next_execution_date(schedule.id)
            
            assert next_date == start_date
    
    def test_get_next_execution_date_nonexistent(self, scheduler, app):
        """Test getting next execution date for nonexistent schedule."""
        with app.app_context():
            with pytest.raises(ValueError, match="RecurringSchedule with ID 99999 not found"):
                scheduler.get_next_execution_date(99999)


class TestPauseSchedule:
    """Tests for pause_schedule method."""
    
    def test_pause_active_schedule(self, scheduler, sample_client, sample_line_items, app):
        """Test pausing an active schedule."""
        with app.app_context():
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today()
            )
            
            result = scheduler.pause_schedule(schedule.id)
            
            assert result is True
            
            updated_schedule = RecurringSchedule.query.get(schedule.id)
            assert updated_schedule.is_active is False
    
    def test_pause_already_paused_schedule(self, scheduler, sample_client, sample_line_items, app):
        """Test pausing an already paused schedule."""
        with app.app_context():
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today()
            )
            
            # Pause once
            scheduler.pause_schedule(schedule.id)
            
            # Try to pause again
            result = scheduler.pause_schedule(schedule.id)
            
            assert result is False
    
    def test_pause_nonexistent_schedule(self, scheduler, app):
        """Test pausing a nonexistent schedule."""
        with app.app_context():
            with pytest.raises(ValueError, match="RecurringSchedule with ID 99999 not found"):
                scheduler.pause_schedule(99999)


class TestResumeSchedule:
    """Tests for resume_schedule method."""
    
    def test_resume_paused_schedule(self, scheduler, sample_client, sample_line_items, app):
        """Test resuming a paused schedule."""
        with app.app_context():
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today()
            )
            
            # Pause the schedule
            scheduler.pause_schedule(schedule.id)
            
            # Resume the schedule
            result = scheduler.resume_schedule(schedule.id)
            
            assert result is True
            
            updated_schedule = RecurringSchedule.query.get(schedule.id)
            assert updated_schedule.is_active is True
    
    def test_resume_active_schedule(self, scheduler, sample_client, sample_line_items, app):
        """Test resuming an already active schedule."""
        with app.app_context():
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today()
            )
            
            result = scheduler.resume_schedule(schedule.id)
            
            assert result is False
    
    def test_resume_schedule_past_end_date(self, scheduler, sample_client, sample_line_items, app):
        """Test resuming a schedule that's past its end date."""
        with app.app_context():
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today() - timedelta(days=60),
                end_date=date.today() - timedelta(days=1)
            )
            
            # Pause the schedule
            scheduler.pause_schedule(schedule.id)
            
            # Try to resume
            with pytest.raises(ValueError, match="Cannot resume schedule"):
                scheduler.resume_schedule(schedule.id)
    
    def test_resume_schedule_max_occurrences_reached(self, scheduler, sample_client, sample_line_items, app):
        """Test resuming a schedule that reached max occurrences."""
        with app.app_context():
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today(),
                max_occurrences=1
            )
            
            # Manually set current_occurrences to max
            schedule.current_occurrences = 1
            db.session.commit()
            
            # Pause the schedule
            scheduler.pause_schedule(schedule.id)
            
            # Try to resume
            with pytest.raises(ValueError, match="Cannot resume schedule"):
                scheduler.resume_schedule(schedule.id)
    
    def test_resume_nonexistent_schedule(self, scheduler, app):
        """Test resuming a nonexistent schedule."""
        with app.app_context():
            with pytest.raises(ValueError, match="RecurringSchedule with ID 99999 not found"):
                scheduler.resume_schedule(99999)


class TestCalculateNextExecutionDate:
    """Tests for _calculate_next_execution_date method."""
    
    def test_calculate_daily_next_date(self, scheduler, app):
        """Test calculating next execution date for daily frequency."""
        with app.app_context():
            current_date = date(2024, 1, 15)
            next_date = scheduler._calculate_next_execution_date(
                current_date,
                RecurringFrequency.DAILY
            )
            
            assert next_date == date(2024, 1, 16)
    
    def test_calculate_weekly_next_date(self, scheduler, app):
        """Test calculating next execution date for weekly frequency."""
        with app.app_context():
            current_date = date(2024, 1, 15)
            next_date = scheduler._calculate_next_execution_date(
                current_date,
                RecurringFrequency.WEEKLY
            )
            
            assert next_date == date(2024, 1, 22)
    
    def test_calculate_monthly_next_date(self, scheduler, app):
        """Test calculating next execution date for monthly frequency."""
        with app.app_context():
            current_date = date(2024, 1, 15)
            next_date = scheduler._calculate_next_execution_date(
                current_date,
                RecurringFrequency.MONTHLY
            )
            
            assert next_date == date(2024, 2, 15)
    
    def test_calculate_quarterly_next_date(self, scheduler, app):
        """Test calculating next execution date for quarterly frequency."""
        with app.app_context():
            current_date = date(2024, 1, 15)
            next_date = scheduler._calculate_next_execution_date(
                current_date,
                RecurringFrequency.QUARTERLY
            )
            
            assert next_date == date(2024, 4, 15)
    
    def test_calculate_yearly_next_date(self, scheduler, app):
        """Test calculating next execution date for yearly frequency."""
        with app.app_context():
            current_date = date(2024, 1, 15)
            next_date = scheduler._calculate_next_execution_date(
                current_date,
                RecurringFrequency.YEARLY
            )
            
            assert next_date == date(2025, 1, 15)
    
    def test_calculate_monthly_end_of_month(self, scheduler, app):
        """Test calculating next execution date for monthly frequency at end of month."""
        with app.app_context():
            # January 31st should go to February 28th (or 29th in leap year)
            current_date = date(2024, 1, 31)
            next_date = scheduler._calculate_next_execution_date(
                current_date,
                RecurringFrequency.MONTHLY
            )
            
            # 2024 is a leap year, so February has 29 days
            assert next_date == date(2024, 2, 29)


class TestShouldStopSchedule:
    """Tests for _should_stop_schedule method."""
    
    def test_should_stop_past_end_date(self, scheduler, sample_client, sample_line_items, app):
        """Test that schedule should stop when past end date."""
        with app.app_context():
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today() - timedelta(days=60),
                end_date=date.today() - timedelta(days=1)
            )
            
            should_stop = scheduler._should_stop_schedule(schedule)
            
            assert should_stop is True
    
    def test_should_stop_max_occurrences_reached(self, scheduler, sample_client, sample_line_items, app):
        """Test that schedule should stop when max occurrences reached."""
        with app.app_context():
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today(),
                max_occurrences=5
            )
            
            # Set current_occurrences to max
            schedule.current_occurrences = 5
            db.session.commit()
            
            should_stop = scheduler._should_stop_schedule(schedule)
            
            assert should_stop is True
    
    def test_should_not_stop_active_schedule(self, scheduler, sample_client, sample_line_items, app):
        """Test that active schedule should not stop."""
        with app.app_context():
            schedule = scheduler.create_schedule(
                client_id=sample_client.id,
                line_items=sample_line_items,
                frequency='monthly',
                start_date=date.today(),
                end_date=date.today() + timedelta(days=365),
                max_occurrences=12
            )
            
            should_stop = scheduler._should_stop_schedule(schedule)
            
            assert should_stop is False
