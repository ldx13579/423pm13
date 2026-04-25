from datetime import datetime, timedelta
from app import db
from app.models import (
    HealthCode, User, VaccinationRecord, 
    TemperatureReport, ExposureRecord, Case
)

class HealthCodeService:
    FACTORS = {
        'nucleic_acid': '核酸检测结果',
        'contact_history': '接触史',
        'vaccination': '疫苗接种状态'
    }
    
    CODE_COLORS = {
        'green': '绿码',
        'yellow': '黄码',
        'red': '红码'
    }
    
    @staticmethod
    def get_health_code(user_id):
        health_code = HealthCode.query.filter_by(user_id=user_id).first()
        if not health_code:
            health_code = HealthCodeService.update_health_code(user_id)
        return health_code
    
    @staticmethod
    def update_health_code(user_id):
        user = User.query.get(user_id)
        if not user:
            return None
        
        factors = HealthCodeService._evaluate_all_factors(user_id)
        
        code_color, reason = HealthCodeService._determine_code_color(factors)
        
        health_code = HealthCode.query.filter_by(user_id=user_id).first()
        
        if health_code:
            health_code.code_color = code_color
            health_code.reason = reason
            health_code.valid_until = datetime.utcnow() + timedelta(hours=24)
        else:
            health_code = HealthCode(
                user_id=user_id,
                code_color=code_color,
                reason=reason,
                valid_until=datetime.utcnow() + timedelta(hours=24)
            )
            db.session.add(health_code)
        
        db.session.commit()
        return health_code
    
    @staticmethod
    def _evaluate_all_factors(user_id):
        return {
            'nucleic_acid': HealthCodeService._evaluate_nucleic_acid(user_id),
            'contact_history': HealthCodeService._evaluate_contact_history(user_id),
            'vaccination': HealthCodeService._evaluate_vaccination(user_id)
        }
    
    @staticmethod
    def _evaluate_nucleic_acid(user_id):
        from datetime import timedelta
        
        recent_reports = TemperatureReport.query.filter_by(
            user_id=user_id
        ).filter(
            TemperatureReport.report_time >= datetime.utcnow() - timedelta(days=14)
        ).order_by(TemperatureReport.report_time.desc()).all()
        
        has_abnormal_temperature = any(report.is_abnormal for report in recent_reports)
        
        if has_abnormal_temperature:
            return 'positive'
        
        return 'negative'
    
    @staticmethod
    def _evaluate_contact_history(user_id):
        from datetime import timedelta
        
        recent_exposures = ExposureRecord.query.filter_by(
            user_id=user_id
        ).filter(
            ExposureRecord.visit_time >= datetime.utcnow() - timedelta(days=14)
        ).all()
        
        if recent_exposures:
            return 'risk_contact'
        
        return 'no_risk'
    
    @staticmethod
    def _evaluate_vaccination(user_id):
        from app.models import Vaccine
        
        records = VaccinationRecord.query.filter_by(
            user_id=user_id
        ).all()
        
        if not records:
            return 'unvaccinated'
        
        vaccine_doses = {}
        for record in records:
            vaccine_id = record.vaccine_id
            if vaccine_id not in vaccine_doses:
                vaccine_doses[vaccine_id] = 0
            vaccine_doses[vaccine_id] = max(vaccine_doses[vaccine_id], record.dose_number)
        
        for vaccine_id, doses in vaccine_doses.items():
            vaccine = Vaccine.query.get(vaccine_id)
            if vaccine and doses >= vaccine.doses_required:
                return 'fully_vaccinated'
        
        return 'partially_vaccinated'
    
    @staticmethod
    def _determine_code_color(factors):
        red_conditions = [
            factors['nucleic_acid'] == 'positive',
            factors['contact_history'] == 'risk_contact'
        ]
        
        if any(red_conditions):
            reason_parts = []
            if factors['nucleic_acid'] == 'positive':
                reason_parts.append('核酸检测异常/体温异常')
            if factors['contact_history'] == 'risk_contact':
                reason_parts.append('有风险区域接触史')
            return 'red', '、'.join(reason_parts)
        
        yellow_conditions = [
            factors['vaccination'] == 'unvaccinated',
        ]
        
        if any(yellow_conditions):
            return 'yellow', '未完成疫苗接种'
        
        return 'green', '状态正常'
    
    @staticmethod
    def verify_health_code(user_id):
        health_code = HealthCodeService.get_health_code(user_id)
        
        if not health_code:
            return {
                'valid': False,
                'message': '健康码不存在'
            }
        
        if health_code.valid_until and datetime.utcnow() > health_code.valid_until:
            health_code = HealthCodeService.update_health_code(user_id)
        
        return {
            'valid': True,
            'code_color': health_code.code_color,
            'code_color_name': HealthCodeService.CODE_COLORS.get(health_code.code_color, health_code.code_color),
            'reason': health_code.reason,
            'last_updated': health_code.last_updated.isoformat(),
            'valid_until': health_code.valid_until.isoformat() if health_code.valid_until else None
        }
    
    @staticmethod
    def get_statistics():
        from sqlalchemy import func
        
        result = db.session.query(
            HealthCode.code_color,
            func.count(HealthCode.id).label('count')
        ).group_by(HealthCode.code_color).all()
        
        stats = {'green': 0, 'yellow': 0, 'red': 0}
        for row in result:
            stats[row.code_color] = row.count
        
        total = sum(stats.values())
        return {
            'statistics': stats,
            'total': total,
            'update_time': datetime.utcnow().isoformat()
        }
