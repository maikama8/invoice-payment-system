"""APScheduler configuration for automated recurring invoice generation."""
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from flask import Flask

from app.services.recurring_invoice_scheduler import RecurringInvoiceScheduler


# Configure logging
logger = logging.getLogger(__name__)

# Global scheduler instance
scheduler = None


def init_scheduler(app: Flask):
    """Initialize and start the APScheduler for recurring invoices.
    
    Sets up a daily job to execute due recurring invoice schedules.
    The job runs every day at 9:00 AM.
    
    Args:
        app: Flask application instance
    """
    global scheduler
    
    # Check if scheduler is enabled in config
    if not app.config.get('SCHEDULER_ENABLED', True):
        logger.info("Scheduler is disabled in configuration")
        return
    
    # Create scheduler instance
    scheduler = BackgroundScheduler(
        daemon=True,
        timezone='UTC'
    )
    
    # Add job to execute due schedules daily at 9:00 AM UTC
    scheduler.add_job(
        func=execute_recurring_invoices,
        trigger=CronTrigger(hour=9, minute=0),
        id='recurring_invoices_job',
        name='Execute due recurring invoice schedules',
        replace_existing=True,
        max_instances=1  # Prevent concurrent executions
    )
    
    # Add job to send payment reminders daily at 10:00 AM UTC
    scheduler.add_job(
        func=execute_payment_reminders,
        trigger=CronTrigger(hour=10, minute=0),
        id='payment_reminders_job',
        name='Send payment reminders for overdue invoices',
        replace_existing=True,
        max_instances=1  # Prevent concurrent executions
    )
    
    # Start the scheduler
    try:
        scheduler.start()
        logger.info("APScheduler started successfully")
        logger.info("Recurring invoices job scheduled to run daily at 9:00 AM UTC")
        logger.info("Payment reminders job scheduled to run daily at 10:00 AM UTC")
    except Exception as e:
        logger.error(f"Failed to start APScheduler: {str(e)}")
        raise
    
    # Register shutdown handler
    import atexit
    atexit.register(lambda: shutdown_scheduler())


def execute_recurring_invoices():
    """Execute due recurring invoice schedules.
    
    This function is called by APScheduler on schedule.
    It creates an application context and executes all due schedules.
    """
    from flask import current_app
    
    try:
        # Get the Flask app instance
        app = current_app._get_current_object()
        
        with app.app_context():
            logger.info("Starting recurring invoice execution job")
            
            # Create scheduler service instance
            recurring_scheduler = RecurringInvoiceScheduler()
            
            # Execute due schedules
            invoices = recurring_scheduler.execute_due_schedules()
            
            logger.info(
                f"Recurring invoice execution completed. "
                f"Generated {len(invoices)} invoices"
            )
            
    except Exception as e:
        logger.error(f"Error executing recurring invoices: {str(e)}", exc_info=True)


def execute_payment_reminders():
    """Execute payment reminder job for overdue invoices.
    
    This function is called by APScheduler on schedule.
    It finds overdue invoices, calculates days overdue, and sends
    reminders at 3, 7, and 14 day intervals while avoiding duplicates.
    """
    from flask import current_app
    from app.services.payment_tracker import PaymentTracker
    from app.services.notification_service import NotificationService
    from app.models.email_delivery import EmailDelivery, EmailType
    from datetime import date, timedelta
    
    try:
        # Get the Flask app instance
        app = current_app._get_current_object()
        
        with app.app_context():
            logger.info("Starting payment reminder job")
            
            # Create service instances
            payment_tracker = PaymentTracker()
            notification_service = NotificationService()
            
            # Get all overdue invoices
            overdue_invoices = payment_tracker.get_overdue_invoices()
            
            if not overdue_invoices:
                logger.info("No overdue invoices found")
                return
            
            logger.info(f"Found {len(overdue_invoices)} overdue invoices")
            
            # Reminder intervals in days
            reminder_intervals = [3, 7, 14]
            
            reminders_sent = 0
            
            for invoice in overdue_invoices:
                try:
                    # Calculate days overdue
                    days_overdue = (date.today() - invoice.due_date).days
                    
                    # Check if we should send a reminder at this interval
                    should_send_reminder = False
                    
                    for interval in reminder_intervals:
                        if days_overdue >= interval:
                            # Check if we already sent a reminder for this interval
                            # Look for successful reminder emails sent in the last 24 hours
                            # that match this interval
                            last_reminder = EmailDelivery.query.filter_by(
                                invoice_id=invoice.id,
                                email_type=EmailType.REMINDER,
                                is_successful=True
                            ).order_by(EmailDelivery.sent_at.desc()).first()
                            
                            if last_reminder:
                                # Calculate days since last reminder
                                days_since_last = (date.today() - last_reminder.sent_at.date()).days
                                
                                # Determine which interval this reminder should be for
                                # Send reminder if we've crossed a new interval threshold
                                if days_overdue == interval and days_since_last == 0:
                                    # Already sent today for this exact interval
                                    continue
                                elif days_overdue >= interval and days_since_last >= 1:
                                    # Check if we need to send for this interval
                                    # Only send if we haven't sent for this specific interval yet
                                    days_overdue_at_last_reminder = (
                                        last_reminder.sent_at.date() - invoice.due_date
                                    ).days
                                    
                                    # Send if we've crossed a new interval threshold
                                    if days_overdue >= interval and days_overdue_at_last_reminder < interval:
                                        should_send_reminder = True
                                        break
                            else:
                                # No previous reminder, send if we've reached an interval
                                if days_overdue >= interval:
                                    should_send_reminder = True
                                    break
                    
                    if should_send_reminder:
                        # Send reminder email
                        logger.info(
                            f"Sending payment reminder for invoice {invoice.invoice_number} "
                            f"({days_overdue} days overdue) to {invoice.client.email}"
                        )
                        
                        success = notification_service.send_payment_reminder(
                            invoice=invoice,
                            recipient_email=invoice.client.email,
                            days_overdue=days_overdue
                        )
                        
                        if success:
                            reminders_sent += 1
                            logger.info(
                                f"Successfully sent reminder for invoice {invoice.invoice_number}"
                            )
                        else:
                            logger.warning(
                                f"Failed to send reminder for invoice {invoice.invoice_number}"
                            )
                    
                except Exception as e:
                    logger.error(
                        f"Error processing reminder for invoice {invoice.id}: {str(e)}",
                        exc_info=True
                    )
                    continue
            
            logger.info(
                f"Payment reminder job completed. Sent {reminders_sent} reminders"
            )
            
    except Exception as e:
        logger.error(f"Error executing payment reminders: {str(e)}", exc_info=True)


def shutdown_scheduler():
    """Shutdown the APScheduler gracefully."""
    global scheduler
    
    if scheduler and scheduler.running:
        try:
            scheduler.shutdown(wait=False)
            logger.info("APScheduler shut down successfully")
        except Exception as e:
            logger.error(f"Error shutting down APScheduler: {str(e)}")


def get_scheduler():
    """Get the global scheduler instance.
    
    Returns:
        APScheduler instance or None if not initialized
    """
    return scheduler
