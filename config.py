"""Application configuration."""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
basedir = Path(__file__).parent
load_dotenv(basedir / '.env')


class Config:
    """Base configuration."""
    
    # Flask
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    
    # Database
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        f'sqlite:///{basedir / "invoice_system.db"}'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # SendGrid
    SENDGRID_API_KEY = os.environ.get('SENDGRID_API_KEY')
    SENDGRID_FROM_EMAIL = os.environ.get('SENDGRID_FROM_EMAIL')
    SENDGRID_FROM_NAME = os.environ.get('SENDGRID_FROM_NAME', 'Invoice Payment System')
    
    # Currency API
    CURRENCY_API_URL = os.environ.get('CURRENCY_API_URL', 
                                      'https://api.exchangerate-api.com/v4/latest/USD')
    CURRENCY_API_KEY = os.environ.get('CURRENCY_API_KEY')
    
    # Company Information
    COMPANY_NAME = os.environ.get('COMPANY_NAME', 'Your Company Name')
    COMPANY_ADDRESS = os.environ.get('COMPANY_ADDRESS', 'Your Company Address')
    COMPANY_PHONE = os.environ.get('COMPANY_PHONE', 'Your Company Phone')
    COMPANY_EMAIL = os.environ.get('COMPANY_EMAIL', 'info@yourdomain.com')
    COMPANY_TAX_ID = os.environ.get('COMPANY_TAX_ID', 'Your Tax ID')
    
    # File Storage
    PDF_STORAGE_PATH = basedir / os.environ.get('PDF_STORAGE_PATH', 'storage/invoices')
    UPLOAD_FOLDER = basedir / os.environ.get('UPLOAD_FOLDER', 'storage/uploads')
    
    # Scheduler
    SCHEDULER_ENABLED = os.environ.get('SCHEDULER_ENABLED', 'true').lower() == 'true'
    REMINDER_INTERVALS = [int(x) for x in os.environ.get('REMINDER_INTERVALS', '3,7,14').split(',')]
    
    # Pagination
    ITEMS_PER_PAGE = int(os.environ.get('ITEMS_PER_PAGE', 25))


class DevelopmentConfig(Config):
    """Development configuration."""
    DEBUG = True


class TestingConfig(Config):
    """Testing configuration."""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SCHEDULER_ENABLED = False


class ProductionConfig(Config):
    """Production configuration."""
    DEBUG = False


config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
