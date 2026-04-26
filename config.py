import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'disease-prevention-system-secret-key-2024'
    
    basedir = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'app.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    SMS_SERVICE_API_KEY = os.environ.get('SMS_SERVICE_API_KEY') or 'demo-sms-key'
    SMS_SERVICE_URL = os.environ.get('SMS_SERVICE_URL') or 'https://api.sms-service.com/send'
    
    TEMPERATURE_THRESHOLD = 37.3
    
    MATERIAL_THRESHOLDS = {
        'mask': 1000,
        'protective_suit': 500,
        'glove': 2000,
        'goggle': 300
    }
    
    VACCINE_AGE_GROUPS = {
        'children': {'min': 3, 'max': 17},
        'adults': {'min': 18, 'max': 59},
        'elderly': {'min': 60, 'max': 120}
    }
