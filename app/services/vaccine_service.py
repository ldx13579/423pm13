from datetime import datetime, timedelta
from flask import current_app
import qrcode
import io
import base64
from app import db
from app.models import (
    Vaccine, VaccineAppointment, VaccinationRecord, 
    Hospital, User, HealthCode
)

class VaccineService:
    @staticmethod
    def get_available_vaccines():
        return Vaccine.query.all()
    
    @staticmethod
    def get_vaccination_sites():
        return Hospital.query.filter_by(is_vaccination_site=True).all()
    
    @staticmethod
    def check_age_eligibility(user_id, vaccine_id):
        user = User.query.get(user_id)
        vaccine = Vaccine.query.get(vaccine_id)
        
        if not user or not vaccine:
            return False, "用户或疫苗不存在"
        
        user_age = user.age
        if not user_age:
            return False, "用户年龄信息不完整"
        
        age_groups = current_app.config['VACCINE_AGE_GROUPS']
        
        for group_name, group_info in age_groups.items():
            if group_info['min'] <= user_age <= group_info['max']:
                return True, f"符合{group_name}年龄段接种条件"
        
        return False, "年龄不符合接种条件"
    
    @staticmethod
    def create_appointment(user_id, vaccine_id, hospital_id, appointment_date, time_slot=None):
        eligible, message = VaccineService.check_age_eligibility(user_id, vaccine_id)
        if not eligible:
            return None, message
        
        existing = VaccineAppointment.query.filter_by(
            user_id=user_id,
            status='scheduled'
        ).first()
        if existing:
            return None, "您已有未完成的预约"
        
        user = User.query.get(user_id)
        completed_doses = VaccinationRecord.query.filter_by(
            user_id=user_id,
            vaccine_id=vaccine_id
        ).count()
        
        vaccine = Vaccine.query.get(vaccine_id)
        dose_number = completed_doses + 1
        
        if dose_number > vaccine.doses_required:
            return None, "您已完成该疫苗的全部接种剂次"
        
        if dose_number > 1:
            last_record = VaccinationRecord.query.filter_by(
                user_id=user_id,
                vaccine_id=vaccine_id
            ).order_by(VaccinationRecord.vaccination_date.desc()).first()
            
            if last_record:
                min_interval = timedelta(days=vaccine.interval_days)
                if datetime.utcnow() - last_record.vaccination_date < min_interval:
                    next_date = last_record.vaccination_date + min_interval
                    return None, f"需间隔{vaccine.interval_days}天，最早可预约日期：{next_date.strftime('%Y-%m-%d')}"
        
        appointment = VaccineAppointment(
            user_id=user_id,
            vaccine_id=vaccine_id,
            hospital_id=hospital_id,
            appointment_date=appointment_date,
            time_slot=time_slot,
            dose_number=dose_number
        )
        db.session.add(appointment)
        db.session.commit()
        
        return appointment, "预约成功"
    
    @staticmethod
    def cancel_appointment(appointment_id):
        appointment = VaccineAppointment.query.get(appointment_id)
        if not appointment:
            return False, "预约不存在"
        
        if appointment.status != 'scheduled':
            return False, "该预约不可取消"
        
        appointment.status = 'cancelled'
        db.session.commit()
        return True, "预约已取消"
    
    @staticmethod
    def record_vaccination(appointment_id, batch_number=None):
        appointment = VaccineAppointment.query.get(appointment_id)
        if not appointment:
            return None, "预约不存在"
        
        if appointment.status != 'scheduled':
            return None, "该预约已处理"
        
        record = VaccinationRecord(
            user_id=appointment.user_id,
            vaccine_id=appointment.vaccine_id,
            hospital_id=appointment.hospital_id,
            dose_number=appointment.dose_number,
            batch_number=batch_number
        )
        
        qr_data = f"VACCINE_CERT_{record.user_id}_{record.vaccine_id}_{record.dose_number}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        qr_code = VaccineService._generate_qr_code(qr_data)
        record.certificate_qr_code = qr_code
        
        db.session.add(record)
        appointment.status = 'completed'
        db.session.commit()
        
        VaccineService._update_health_code_after_vaccination(appointment.user_id)
        
        return record, "接种记录已创建"
    
    @staticmethod
    def _generate_qr_code(data):
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(data)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        
        return base64.b64encode(buffer.getvalue()).decode('utf-8')
    
    @staticmethod
    def _update_health_code_after_vaccination(user_id):
        from app.services.health_code import HealthCodeService
        HealthCodeService.update_health_code(user_id)
    
    @staticmethod
    def get_user_vaccination_records(user_id):
        return VaccinationRecord.query.filter_by(
            user_id=user_id
        ).order_by(VaccinationRecord.vaccination_date.desc()).all()
    
    @staticmethod
    def get_user_appointments(user_id, status=None):
        query = VaccineAppointment.query.filter_by(user_id=user_id)
        if status:
            query = query.filter_by(status=status)
        return query.order_by(VaccinationRecord.created_at.desc()).all()
    
    @staticmethod
    def add_vaccine(name, manufacturer, vaccine_type, doses_required=2, interval_days=21):
        vaccine = Vaccine(
            name=name,
            manufacturer=manufacturer,
            type=vaccine_type,
            doses_required=doses_required,
            interval_days=interval_days
        )
        db.session.add(vaccine)
        db.session.commit()
        return vaccine
