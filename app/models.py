from datetime import datetime, date
from app import db

class Region(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    province = db.Column(db.String(100))
    city = db.Column(db.String(100))
    district = db.Column(db.String(100))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    cases = db.relationship('Case', backref='region', lazy='dynamic')
    risk_areas = db.relationship('RiskArea', backref='region', lazy='dynamic')
    hospitals = db.relationship('Hospital', backref='region', lazy='dynamic')

class Case(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    region_id = db.Column(db.Integer, db.ForeignKey('region.id'))
    case_type = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default='active')
    reported_date = db.Column(db.DateTime, default=datetime.utcnow)
    age = db.Column(db.Integer)
    gender = db.Column(db.String(10))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    id_card = db.Column(db.String(18), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    birth_date = db.Column(db.Date)
    address = db.Column(db.String(200))
    vaccine_contraindication = db.Column(db.Boolean, default=False)
    contraindication_reason = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    temperature_reports = db.relationship('TemperatureReport', backref='user', lazy='dynamic')
    nucleic_acid_tests = db.relationship('NucleicAcidTest', backref='user', lazy='dynamic')
    vaccine_appointments = db.relationship('VaccineAppointment', backref='user', lazy='dynamic')
    vaccination_records = db.relationship('VaccinationRecord', backref='user', lazy='dynamic')
    health_code = db.relationship('HealthCode', backref='user', uselist=False)
    exposure_records = db.relationship('ExposureRecord', backref='user', lazy='dynamic')

    @property
    def age(self):
        if self.birth_date:
            today = date.today()
            return today.year - self.birth_date.year - ((today.month, today.day) < (self.birth_date.month, self.birth_date.day))
        return None

class TemperatureReport(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    temperature = db.Column(db.Float, nullable=False)
    report_time = db.Column(db.DateTime, default=datetime.utcnow)
    location = db.Column(db.String(200))
    symptoms = db.Column(db.Text)
    is_abnormal = db.Column(db.Boolean, default=False)
    alert_sent = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class NucleicAcidTest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    test_date = db.Column(db.DateTime, default=datetime.utcnow)
    result = db.Column(db.String(20), nullable=False)
    test_organization = db.Column(db.String(200))
    sample_type = db.Column(db.String(50))
    certificate_number = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class RiskArea(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    region_id = db.Column(db.Integer, db.ForeignKey('region.id'))
    name = db.Column(db.String(200), nullable=False)
    risk_level = db.Column(db.String(20), nullable=False)
    start_date = db.Column(db.DateTime, default=datetime.utcnow)
    end_date = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    exposure_records = db.relationship('ExposureRecord', backref='risk_area', lazy='dynamic')

class ExposureRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    risk_area_id = db.Column(db.Integer, db.ForeignKey('risk_area.id'))
    visit_time = db.Column(db.DateTime, nullable=False)
    duration_minutes = db.Column(db.Integer)
    alert_sent = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Vaccine(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    manufacturer = db.Column(db.String(100))
    type = db.Column(db.String(50))
    doses_required = db.Column(db.Integer, default=2)
    interval_days = db.Column(db.Integer, default=21)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    appointments = db.relationship('VaccineAppointment', backref='vaccine', lazy='dynamic')
    records = db.relationship('VaccinationRecord', backref='vaccine', lazy='dynamic')

class VaccineAppointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    vaccine_id = db.Column(db.Integer, db.ForeignKey('vaccine.id'))
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospital.id'))
    appointment_date = db.Column(db.DateTime, nullable=False)
    time_slot = db.Column(db.String(50))
    dose_number = db.Column(db.Integer, default=1)
    status = db.Column(db.String(20), default='scheduled')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class VaccinationRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    vaccine_id = db.Column(db.Integer, db.ForeignKey('vaccine.id'))
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospital.id'))
    dose_number = db.Column(db.Integer, default=1)
    vaccination_date = db.Column(db.DateTime, default=datetime.utcnow)
    batch_number = db.Column(db.String(100))
    certificate_qr_code = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class HealthCode(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    code_color = db.Column(db.String(10), nullable=False)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    reason = db.Column(db.String(200))
    valid_until = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Hospital(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    region_id = db.Column(db.Integer, db.ForeignKey('region.id'))
    address = db.Column(db.String(200))
    phone = db.Column(db.String(20))
    is_vaccination_site = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    materials = db.relationship('Material', backref='hospital', lazy='dynamic')
    appointments = db.relationship('VaccineAppointment', backref='hospital', lazy='dynamic')
    records = db.relationship('VaccinationRecord', backref='hospital', lazy='dynamic')

class Material(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospital.id'))
    material_type = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    quantity = db.Column(db.Integer, default=0)
    unit = db.Column(db.String(20), default='个')
    threshold = db.Column(db.Integer, default=1000)
    last_restocked = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    restock_requests = db.relationship('RestockRequest', backref='material', lazy='dynamic')

class RestockRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    material_id = db.Column(db.Integer, db.ForeignKey('material.id'))
    quantity_needed = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(200))
    status = db.Column(db.String(20), default='pending')
    request_date = db.Column(db.DateTime, default=datetime.utcnow)
    completed_date = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Alert(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    alert_type = db.Column(db.String(50), nullable=False)
    target_id = db.Column(db.Integer)
    message = db.Column(db.Text, nullable=False)
    is_sent = db.Column(db.Boolean, default=False)
    sent_time = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class SymptomReport(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    symptoms = db.Column(db.Text, nullable=False)
    symptoms_list = db.Column(db.Text)
    duration_hours = db.Column(db.Integer)
    severity = db.Column(db.String(20))
    has_fever = db.Column(db.Boolean, default=False)
    has_cough = db.Column(db.Boolean, default=False)
    has_breath_difficulty = db.Column(db.Boolean, default=False)
    has_fatigue = db.Column(db.Boolean, default=False)
    has_loss_taste_smell = db.Column(db.Boolean, default=False)
    other_symptoms = db.Column(db.Text)
    report_time = db.Column(db.DateTime, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    triage_recommendation = db.relationship('TriageRecommendation', backref='symptom_report', uselist=False)

class TriageRecommendation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    symptom_report_id = db.Column(db.Integer, db.ForeignKey('symptom_report.id'))
    urgency_level = db.Column(db.String(20), nullable=False)
    recommendation = db.Column(db.Text, nullable=False)
    precautions = db.Column(db.Text)
    suggested_actions = db.Column(db.Text)
    follow_up_required = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class UserLocationTrace(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    location_name = db.Column(db.String(200))
    address = db.Column(db.String(200))
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    stay_duration_minutes = db.Column(db.Integer)
    is_confirmed_case = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    trace_matches = db.relationship('TraceMatchRecord', backref='source_trace', 
                                      foreign_keys='TraceMatchRecord.source_trace_id', lazy='dynamic')

class TraceMatchRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    source_trace_id = db.Column(db.Integer, db.ForeignKey('user_location_trace.id'))
    matched_user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    matched_trace_id = db.Column(db.Integer, db.ForeignKey('user_location_trace.id'))
    overlap_start_time = db.Column(db.DateTime, nullable=False)
    overlap_end_time = db.Column(db.DateTime, nullable=False)
    overlap_duration_minutes = db.Column(db.Integer)
    distance_meters = db.Column(db.Float)
    risk_level = db.Column(db.String(20), nullable=False)
    notification_sent = db.Column(db.Boolean, default=False)
    notification_time = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class MaterialShipment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    restock_request_id = db.Column(db.Integer, db.ForeignKey('restock_request.id'))
    shipment_number = db.Column(db.String(100), unique=True)
    carrier = db.Column(db.String(100))
    origin = db.Column(db.String(200))
    destination = db.Column(db.String(200))
    material_type = db.Column(db.String(50))
    material_name = db.Column(db.String(100))
    quantity = db.Column(db.Integer, nullable=False)
    unit = db.Column(db.String(20), default='个')
    status = db.Column(db.String(20), default='pending')
    shipped_at = db.Column(db.DateTime)
    estimated_arrival = db.Column(db.DateTime)
    actual_arrival = db.Column(db.DateTime)
    current_location = db.Column(db.String(200))
    last_update = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    tracking_info = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    tracking_events = db.relationship('ShipmentTrackingEvent', backref='shipment', lazy='dynamic')

class ShipmentTrackingEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    shipment_id = db.Column(db.Integer, db.ForeignKey('material_shipment.id'))
    event_time = db.Column(db.DateTime, default=datetime.utcnow)
    event_type = db.Column(db.String(50), nullable=False)
    location = db.Column(db.String(200))
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class KnowledgeBase(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    question = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, nullable=False)
    keywords = db.Column(db.Text)
    priority = db.Column(db.Integer, default=0)
    is_active = db.Column(db.Boolean, default=True)
    view_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
