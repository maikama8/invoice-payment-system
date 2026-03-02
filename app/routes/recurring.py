"""Recurring invoice schedule management routes for CRUD operations."""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from app.auth import login_required
from app.services.recurring_invoice_scheduler import RecurringInvoiceScheduler
from app.models.recurring_schedule import RecurringSchedule, RecurringFrequency
from app.models.client import Client
from app import db
from datetime import datetime, date
from decimal import Decimal

recurring_bp = Blueprint('recurring', __name__, url_prefix='/recurring')
scheduler = RecurringInvoiceScheduler()


@recurring_bp.route('/')
@login_required
def list_schedules():
    """Display list of recurring invoice schedules.
    
    Shows all recurring schedules with client information, frequency,
    next execution date, and status (active/paused).
    """
    schedules = RecurringSchedule.query.join(Client).order_by(
        RecurringSchedule.is_active.desc(),
        RecurringSchedule.next_execution_date.asc()
    ).all()
    
    return render_template(
        'recurring/list.html',
        schedules=schedules
    )


@recurring_bp.route('/new', methods=['GET', 'POST'])
@login_required
def create_schedule():
    """Display recurring schedule creation form and handle submission.
    
    GET: Display empty form with client selection
    POST: Process form data and create new recurring schedule
    """
    if request.method == 'POST':
        # Extract form data
        client_id = request.form.get('client_id', type=int)
        frequency = request.form.get('frequency', '').strip()
        start_date_str = request.form.get('start_date', '').strip()
        end_date_str = request.form.get('end_date', '').strip()
        max_occurrences_str = request.form.get('max_occurrences', '').strip()
        notes = request.form.get('notes', '').strip()
        
        # Extract line items
        line_items = []
        item_count = 0
        while True:
            description = request.form.get(f'item_description_{item_count}', '').strip()
            if not description:
                break
            
            quantity_str = request.form.get(f'item_quantity_{item_count}', '').strip()
            unit_price_str = request.form.get(f'item_unit_price_{item_count}', '').strip()
            
            if quantity_str and unit_price_str:
                try:
                    line_items.append({
                        'description': description,
                        'quantity': Decimal(quantity_str),
                        'unit_price': Decimal(unit_price_str)
                    })
                except (ValueError, TypeError):
                    flash(f'Invalid numeric value in line item {item_count + 1}', 'error')
                    return redirect(url_for('recurring.create_schedule'))
            
            item_count += 1
        
        # Validate required fields
        errors = []
        if not client_id:
            errors.append('Client is required.')
        if not frequency:
            errors.append('Frequency is required.')
        if not start_date_str:
            errors.append('Start date is required.')
        if not line_items:
            errors.append('At least one line item is required.')
        
        if errors:
            for error in errors:
                flash(error, 'error')
            clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
            return render_template('recurring/form.html',
                                 schedule=None,
                                 clients=clients,
                                 frequencies=RecurringFrequency,
                                 form_data=request.form)
        
        # Parse dates
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            end_date = None
            if end_date_str:
                end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Invalid date format. Use YYYY-MM-DD.', 'error')
            clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
            return render_template('recurring/form.html',
                                 schedule=None,
                                 clients=clients,
                                 frequencies=RecurringFrequency,
                                 form_data=request.form)
        
        # Parse max occurrences
        max_occurrences = None
        if max_occurrences_str:
            try:
                max_occurrences = int(max_occurrences_str)
            except ValueError:
                flash('Max occurrences must be a valid number.', 'error')
                clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
                return render_template('recurring/form.html',
                                     schedule=None,
                                     clients=clients,
                                     frequencies=RecurringFrequency,
                                     form_data=request.form)
        
        # Create recurring schedule
        try:
            schedule = scheduler.create_schedule(
                client_id=client_id,
                line_items=line_items,
                frequency=frequency,
                start_date=start_date,
                end_date=end_date,
                max_occurrences=max_occurrences,
                notes=notes
            )
            
            flash(f'Recurring schedule created successfully! Next invoice: {schedule.next_execution_date}', 'success')
            return redirect(url_for('recurring.list_schedules'))
            
        except ValueError as e:
            flash(str(e), 'error')
            clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
            return render_template('recurring/form.html',
                                 schedule=None,
                                 clients=clients,
                                 frequencies=RecurringFrequency,
                                 form_data=request.form)
    
    # GET request - display empty form
    clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
    return render_template('recurring/form.html',
                         schedule=None,
                         clients=clients,
                         frequencies=RecurringFrequency,
                         form_data=None)


@recurring_bp.route('/<int:schedule_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_schedule(schedule_id):
    """Display recurring schedule edit form and handle submission.
    
    Args:
        schedule_id: ID of the schedule to edit
    
    GET: Display form with current schedule data
    POST: Process form data and update schedule
    """
    schedule = RecurringSchedule.query.get_or_404(schedule_id)
    
    if request.method == 'POST':
        # Extract form data
        end_date_str = request.form.get('end_date', '').strip()
        max_occurrences_str = request.form.get('max_occurrences', '').strip()
        notes = request.form.get('notes', '').strip()
        
        # Parse end date
        end_date = None
        if end_date_str:
            try:
                end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
            except ValueError:
                flash('Invalid date format. Use YYYY-MM-DD.', 'error')
                clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
                return render_template('recurring/form.html',
                                     schedule=schedule,
                                     clients=clients,
                                     frequencies=RecurringFrequency,
                                     form_data=request.form)
        
        # Parse max occurrences
        max_occurrences = None
        if max_occurrences_str:
            try:
                max_occurrences = int(max_occurrences_str)
            except ValueError:
                flash('Max occurrences must be a valid number.', 'error')
                clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
                return render_template('recurring/form.html',
                                     schedule=schedule,
                                     clients=clients,
                                     frequencies=RecurringFrequency,
                                     form_data=request.form)
        
        # Update schedule
        try:
            if end_date and end_date < schedule.start_date:
                raise ValueError("End date cannot be before start date")
            
            if max_occurrences is not None and max_occurrences <= 0:
                raise ValueError("Max occurrences must be positive")
            
            schedule.end_date = end_date
            schedule.max_occurrences = max_occurrences
            schedule.notes = notes
            
            db.session.commit()
            
            flash(f'Recurring schedule updated successfully!', 'success')
            return redirect(url_for('recurring.list_schedules'))
            
        except ValueError as e:
            db.session.rollback()
            flash(str(e), 'error')
            clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
            return render_template('recurring/form.html',
                                 schedule=schedule,
                                 clients=clients,
                                 frequencies=RecurringFrequency,
                                 form_data=request.form)
    
    # GET request - display form with current data
    clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
    return render_template('recurring/form.html',
                         schedule=schedule,
                         clients=clients,
                         frequencies=RecurringFrequency,
                         form_data=None)


@recurring_bp.route('/<int:schedule_id>/pause', methods=['POST'])
@login_required
def pause_schedule(schedule_id):
    """Pause a recurring schedule.
    
    Args:
        schedule_id: ID of the schedule to pause
    
    POST: Pause the schedule and redirect to list
    """
    try:
        scheduler.pause_schedule(schedule_id)
        flash('Recurring schedule paused successfully.', 'success')
    except ValueError as e:
        flash(str(e), 'error')
    except Exception as e:
        flash(f'Failed to pause schedule: {str(e)}', 'error')
    
    return redirect(url_for('recurring.list_schedules'))


@recurring_bp.route('/<int:schedule_id>/resume', methods=['POST'])
@login_required
def resume_schedule(schedule_id):
    """Resume a paused recurring schedule.
    
    Args:
        schedule_id: ID of the schedule to resume
    
    POST: Resume the schedule and redirect to list
    """
    try:
        scheduler.resume_schedule(schedule_id)
        flash('Recurring schedule resumed successfully.', 'success')
    except ValueError as e:
        flash(str(e), 'error')
    except Exception as e:
        flash(f'Failed to resume schedule: {str(e)}', 'error')
    
    return redirect(url_for('recurring.list_schedules'))


@recurring_bp.route('/<int:schedule_id>/delete', methods=['POST'])
@login_required
def delete_schedule(schedule_id):
    """Delete a recurring schedule.
    
    Args:
        schedule_id: ID of the schedule to delete
    
    POST: Delete the schedule and redirect to list
    """
    schedule = RecurringSchedule.query.get_or_404(schedule_id)
    
    try:
        db.session.delete(schedule)
        db.session.commit()
        
        flash('Recurring schedule deleted successfully.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Failed to delete schedule: {str(e)}', 'error')
    
    return redirect(url_for('recurring.list_schedules'))
