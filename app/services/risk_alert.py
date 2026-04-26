from datetime import datetime
from flask import current_app
from app import db
from app.models import TemperatureReport, RiskArea, ExposureRecord, Alert, User

class RiskAlertService:
    @staticmethod
    def report_temperature(user_id, temperature, location=None, symptoms=None):
        is_abnormal = temperature >= current_app.config['TEMPERATURE_THRESHOLD']
        
        report = TemperatureReport(
            user_id=user_id,
            temperature=temperature,
            location=location,
            symptoms=symptoms,
            is_abnormal=is_abnormal
        )
        db.session.add(report)
        db.session.commit()
        
        if is_abnormal:
            user = User.query.get(user_id)
            if user and user.phone:
                RiskAlertService._send_isolation_alert(user, '体温异常', temperature)
                report.alert_sent = True
                db.session.commit()
        
        return report
    
    @staticmethod
    def report_risk_area_visit(user_id, risk_area_id, visit_time, duration_minutes=None):
        risk_area = RiskArea.query.get(risk_area_id)
        if not risk_area or not risk_area.is_active:
            return None
        
        exposure = ExposureRecord(
            user_id=user_id,
            risk_area_id=risk_area_id,
            visit_time=visit_time,
            duration_minutes=duration_minutes
        )
        db.session.add(exposure)
        db.session.commit()
        
        user = User.query.get(user_id)
        if user and user.phone:
            RiskAlertService._send_exposure_alert(user, risk_area)
            exposure.alert_sent = True
            db.session.commit()
        
        return exposure
    
    @staticmethod
    def get_active_risk_areas():
        return RiskArea.query.filter_by(is_active=True).all()
    
    @staticmethod
    def add_risk_area(region_id, name, risk_level, start_date=None):
        risk_area = RiskArea(
            region_id=region_id,
            name=name,
            risk_level=risk_level,
            start_date=start_date or datetime.utcnow()
        )
        db.session.add(risk_area)
        db.session.commit()
        return risk_area
    
    @staticmethod
    def deactivate_risk_area(risk_area_id):
        risk_area = RiskArea.query.get(risk_area_id)
        if risk_area:
            risk_area.is_active = False
            risk_area.end_date = datetime.utcnow()
            db.session.commit()
        return risk_area
    
    @staticmethod
    def _send_isolation_alert(user, reason, temperature):
        message = f"【防疫预警】尊敬的{user.name}，您的体温检测结果为{temperature}°C，超出正常范围。请您立即进行自我隔离，并建议尽快进行核酸检测。如有疑问，请联系当地疾控中心。"
        
        alert = Alert(
            alert_type='temperature_abnormal',
            target_id=user.id,
            message=message
        )
        db.session.add(alert)
        
        if current_app.config['SMS_SERVICE_API_KEY'] != 'demo-sms-key':
            success = RiskAlertService._send_sms(user.phone, message)
            if success:
                alert.is_sent = True
                alert.sent_time = datetime.utcnow()
        
        db.session.commit()
        return alert
    
    @staticmethod
    def _send_exposure_alert(user, risk_area):
        message = f"【防疫预警】尊敬的{user.name}，根据系统记录，您近期曾到访风险区域：{risk_area.name}（风险等级：{risk_area.risk_level}）。请您立即进行自我隔离，并建议尽快进行核酸检测。如有疑问，请联系当地疾控中心。"
        
        alert = Alert(
            alert_type='risk_exposure',
            target_id=user.id,
            message=message
        )
        db.session.add(alert)
        
        if current_app.config['SMS_SERVICE_API_KEY'] != 'demo-sms-key':
            success = RiskAlertService._send_sms(user.phone, message)
            if success:
                alert.is_sent = True
                alert.sent_time = datetime.utcnow()
        
        db.session.commit()
        return alert
    
    @staticmethod
    def _send_sms(phone, message):
        try:
            import requests
            response = requests.post(
                current_app.config['SMS_SERVICE_URL'],
                json={
                    'api_key': current_app.config['SMS_SERVICE_API_KEY'],
                    'phone': phone,
                    'message': message
                },
                timeout=10
            )
            return response.status_code == 200
        except Exception:
            return False
    
    @staticmethod
    def get_user_alerts(user_id, days=7):
        from datetime import timedelta
        start_date = datetime.utcnow() - timedelta(days=days)
        
        return Alert.query.filter(
            Alert.target_id == user_id,
            Alert.created_at >= start_date
        ).order_by(Alert.created_at.desc()).all()
