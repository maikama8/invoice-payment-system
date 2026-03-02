# Invoice Payment System

A comprehensive Flask-based web application for creating, sending, and tracking invoices and payments.

## Features

- Invoice creation and management with PDF generation
- Client management
- Payment tracking with multiple status support
- Recurring invoice scheduling
- Currency conversion (NGN, USD, EUR, GBP)
- Email notifications via SendGrid
- Payment reminders for overdue invoices
- Business dashboard with statistics
- CSV data export
- Responsive web interface

## Technology Stack

- **Web Framework**: Flask 3.x
- **Database**: SQLAlchemy with SQLite (development) / PostgreSQL (production)
- **PDF Generation**: ReportLab 4.x
- **Email Service**: SendGrid API
- **Task Scheduling**: APScheduler
- **Testing**: pytest with pytest-flask

## Project Structure

```
invoice-payment-system/
├── app/
│   ├── __init__.py          # Flask application factory
│   ├── models/              # SQLAlchemy models
│   ├── services/            # Business logic and external services
│   ├── routes/              # Flask blueprints and views
│   ├── templates/           # Jinja2 templates
│   └── static/              # CSS, JavaScript, images
├── tests/                   # Test suite
├── storage/                 # File storage (PDFs, uploads)
├── config.py                # Application configuration
├── init_db.py              # Database initialization script
├── requirements.txt         # Python dependencies
└── .env.example            # Environment variables template

```

## Setup Instructions

### 1. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and update with your configuration:

```bash
cp .env.example .env
```

Edit `.env` and set:
- `SECRET_KEY`: A secure random key for Flask sessions
- `SENDGRID_API_KEY`: Your SendGrid API key
- `SENDGRID_FROM_EMAIL`: Your sender email address
- `COMPANY_NAME`, `COMPANY_ADDRESS`, etc.: Your company information
- Other configuration as needed

### 4. Initialize Database

```bash
# Option 1: Using init_db.py (creates tables directly)
python init_db.py

# Option 2: Using migrations (recommended for production)
flask db upgrade
```

See [MIGRATIONS.md](MIGRATIONS.md) for detailed migration workflow.
```

To drop existing tables and recreate:
```bash
python init_db.py --drop
```

### 5. Run the Application

```bash
flask run
```

The application will be available at `http://localhost:5000`

## Running Tests

Run all tests:
```bash
pytest
```

Run with coverage:
```bash
pytest --cov=app --cov-report=html
```

Run specific test file:
```bash
pytest tests/test_models.py
```

## Database Migrations

Quick reference:
```bash
# Create migration after model changes
flask db migrate -m "Description of changes"

# Apply migrations
flask db upgrade

# Rollback migration
flask db downgrade
```

## Development

### Code Formatting

Format code with Black:
```bash
black app/ tests/
```

### Linting

Check code with flake8:
```bash
flake8 app/ tests/
```

## API Configuration

### SendGrid Setup

1. Create a SendGrid account at https://sendgrid.com
2. Generate an API key in Settings > API Keys
3. Add the API key to your `.env` file
4. Verify your sender email address in SendGrid

### Currency API

The system uses exchangerate-api.com for currency conversion. The free tier provides:
- 1,500 requests per month
- Updates once per day
- No API key required for basic usage

For higher limits, sign up at https://www.exchangerate-api.com and add your API key to `.env`

## License

MIT License
