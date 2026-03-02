"""Client management routes for CRUD operations."""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from app.auth import login_required
from app.services.client_manager import ClientManager

clients_bp = Blueprint('clients', __name__, url_prefix='/clients')
client_manager = ClientManager()


@clients_bp.route('/')
@login_required
def list_clients():
    """Display list of clients with search functionality.
    
    GET parameters:
        q: Search query for filtering clients by name or email
    """
    search_query = request.args.get('q', '').strip()
    
    if search_query:
        clients = client_manager.search_clients(search_query)
    else:
        # Get all non-deleted clients
        from app.models.client import Client
        clients = Client.query.filter_by(is_deleted=False).order_by(Client.name).all()
    
    return render_template('clients/list.html', clients=clients, search_query=search_query)


@clients_bp.route('/new', methods=['GET', 'POST'])
@login_required
def create_client():
    """Display client creation form and handle submission.
    
    GET: Display empty form
    POST: Process form data and create new client
    """
    if request.method == 'POST':
        # Extract form data
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()
        tax_id = request.form.get('tax_id', '').strip()
        
        # Validate required fields
        errors = []
        if not name:
            errors.append('Client name is required.')
        if not email:
            errors.append('Email address is required.')
        
        if errors:
            for error in errors:
                flash(error, 'error')
            return render_template('clients/form.html', 
                                 client=None,
                                 form_data=request.form)
        
        # Create client
        try:
            client = client_manager.create_client(
                name=name,
                email=email,
                phone=phone,
                address=address,
                tax_id=tax_id
            )
            flash(f'Client "{client.name}" created successfully!', 'success')
            return redirect(url_for('clients.list_clients'))
        except ValueError as e:
            flash(str(e), 'error')
            return render_template('clients/form.html',
                                 client=None,
                                 form_data=request.form)
    
    # GET request - display empty form
    return render_template('clients/form.html', client=None, form_data=None)


@clients_bp.route('/<int:client_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_client(client_id):
    """Display client edit form and handle submission.
    
    Args:
        client_id: ID of the client to edit
    
    GET: Display form with current client data
    POST: Process form data and update client
    """
    # Get client
    client = client_manager.get_client(client_id)
    if not client:
        flash('Client not found.', 'error')
        return redirect(url_for('clients.list_clients'))
    
    if request.method == 'POST':
        # Extract form data
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()
        tax_id = request.form.get('tax_id', '').strip()
        
        # Validate required fields
        errors = []
        if not name:
            errors.append('Client name is required.')
        if not email:
            errors.append('Email address is required.')
        
        if errors:
            for error in errors:
                flash(error, 'error')
            return render_template('clients/form.html',
                                 client=client,
                                 form_data=request.form)
        
        # Update client
        try:
            updated_client = client_manager.update_client(
                client_id=client_id,
                name=name,
                email=email,
                phone=phone,
                address=address,
                tax_id=tax_id
            )
            flash(f'Client "{updated_client.name}" updated successfully!', 'success')
            return redirect(url_for('clients.list_clients'))
        except ValueError as e:
            flash(str(e), 'error')
            return render_template('clients/form.html',
                                 client=client,
                                 form_data=request.form)
    
    # GET request - display form with current data
    return render_template('clients/form.html', client=client, form_data=None)


@clients_bp.route('/<int:client_id>/delete', methods=['POST'])
@login_required
def delete_client(client_id):
    """Soft delete a client.
    
    Args:
        client_id: ID of the client to delete
    
    POST: Delete the client and redirect to list
    """
    client = client_manager.get_client(client_id)
    if not client:
        flash('Client not found.', 'error')
        return redirect(url_for('clients.list_clients'))
    
    client_name = client.name
    
    if client_manager.delete_client(client_id):
        flash(f'Client "{client_name}" deleted successfully.', 'success')
    else:
        flash('Failed to delete client.', 'error')
    
    return redirect(url_for('clients.list_clients'))
