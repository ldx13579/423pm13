from datetime import datetime, timedelta
from sqlalchemy import func
from app import db
from app.models import (
    HealthCode, User, VaccinationRecord, 
    TemperatureReport, ExposureRecord, RiskArea,
    NucleicAcidTest, Vaccine
)

class HealthCodeService:
    FACTORS = {
        'nucleic_acid': '核酸检测结果',
        'contact_history': '接触史',
        'vaccination': '疫苗接种状态',
        'temperature': '体温监测'
    }
    
    CODE_COLORS = {
        'green': '绿码',
        'yellow': '黄码',
        'red': '红码'
    }
    
    RISK_LEVEL_WEIGHTS = {
        'high': 3,
        'medium': 2,
        'low': 1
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
        
        factors = HealthCodeService._evaluate_all_factors(user_id, user)
        
        code_color, reason = HealthCodeService._determine_code_color(factors, user)
        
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
    def _evaluate_all_factors(user_id, user=None):
        if not user:
            user = User.query.get(user_id)
        
        return {
            'nucleic_acid': HealthCodeService._evaluate_nucleic_acid(user_id),
            'contact_history': HealthCodeService._evaluate_contact_history(user_id),
            'vaccination': HealthCodeService._evaluate_vaccination(user_id, user),
            'temperature': HealthCodeService._evaluate_temperature(user_id)
        }
    
    @staticmethod
    def _evaluate_nucleic_acid(user_id):
        """
        评估核酸检测结果
        返回:
        - 'positive': 核酸阳性（近7天内）
        - 'negative_recent': 核酸阴性（近48小时内）
        - 'negative_expired': 核酸阴性但已过期（超过48小时）
        - 'no_test': 无核酸检测记录
        """
        from datetime import timedelta
        
        recent_tests = NucleicAcidTest.query.filter_by(
            user_id=user_id
        ).filter(
            NucleicAcidTest.test_date >= datetime.utcnow() - timedelta(days=14)
        ).order_by(NucleicAcidTest.test_date.desc()).all()
        
        if not recent_tests:
            return 'no_test'
        
        latest_test = recent_tests[0]
        days_since_test = (datetime.utcnow() - latest_test.test_date).days
        hours_since_test = (datetime.utcnow() - latest_test.test_date).total_seconds() / 3600
        
        if latest_test.result.lower() in ['positive', '阳性']:
            if days_since_test <= 7:
                return 'positive'
        
        if latest_test.result.lower() in ['negative', '阴性']:
            if hours_since_test <= 48:
                return 'negative_recent'
            else:
                return 'negative_expired'
        
        return 'no_test'
    
    @staticmethod
    def _evaluate_contact_history(user_id):
        """
        评估接触史，区分风险等级
        返回:
        - 'high_risk': 高风险区域接触
        - 'medium_risk': 中风险区域接触
        - 'low_risk': 低风险区域接触
        - 'no_risk': 无风险接触
        """
        from datetime import timedelta
        
        recent_exposures = db.session.query(
            ExposureRecord, RiskArea
        ).join(RiskArea).filter(
            ExposureRecord.user_id == user_id,
            ExposureRecord.visit_time >= datetime.utcnow() - timedelta(days=14)
        ).all()
        
        if not recent_exposures:
            return 'no_risk'
        
        max_risk_level = 0
        for exposure, risk_area in recent_exposures:
            risk_weight = HealthCodeService.RISK_LEVEL_WEIGHTS.get(
                risk_area.risk_level.lower(), 0
            )
            if risk_weight > max_risk_level:
                max_risk_level = risk_weight
        
        if max_risk_level >= 3:
            return 'high_risk'
        elif max_risk_level >= 2:
            return 'medium_risk'
        elif max_risk_level >= 1:
            return 'low_risk'
        
        return 'no_risk'
    
    @staticmethod
    def _evaluate_vaccination(user_id, user=None):
        """
        评估疫苗接种状态
        返回:
        - 'fully_vaccinated': 已完成全程接种
        - 'partially_vaccinated': 部分接种
        - 'unvaccinated_with_exemption': 未接种但有禁忌症
        - 'unvaccinated': 未接种
        """
        if not user:
            user = User.query.get(user_id)
        
        records = VaccinationRecord.query.filter_by(
            user_id=user_id
        ).all()
        
        if not records:
            if user and user.vaccine_contraindication:
                return 'unvaccinated_with_exemption'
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
    def _evaluate_temperature(user_id):
        """
        评估体温监测情况
        返回:
        - 'abnormal_recent': 近期体温异常（近24小时内）
        - 'abnormal_history': 有体温异常史（近14天内）
        - 'normal': 体温正常
        - 'no_report': 无体温上报记录
        """
        from datetime import timedelta
        
        recent_reports = TemperatureReport.query.filter_by(
            user_id=user_id
        ).filter(
            TemperatureReport.report_time >= datetime.utcnow() - timedelta(days=14)
        ).order_by(TemperatureReport.report_time.desc()).all()
        
        if not recent_reports:
            return 'no_report'
        
        for report in recent_reports:
            if report.is_abnormal:
                hours_since_report = (datetime.utcnow() - report.report_time).total_seconds() / 3600
                if hours_since_report <= 24:
                    return 'abnormal_recent'
                return 'abnormal_history'
        
        return 'normal'
    
    @staticmethod
    def _determine_code_color(factors, user=None):
        """
        根据多因素判定健康码颜色
        
        红码条件（任意满足）:
        1. 核酸检测阳性（近7天内）
        2. 高风险区域接触史（近14天内）
        
        黄码条件（任意满足，且不满足红码）:
        1. 中风险区域接触史
        2. 近期体温异常（24小时内）
        3. 未接种疫苗且无禁忌症
        4. 核酸阴性但已过期
        
        绿码条件:
        - 不满足红码和黄码条件
        """
        reason_parts = []
        
        red_conditions = [
            factors['nucleic_acid'] == 'positive',
            factors['contact_history'] == 'high_risk'
        ]
        
        if any(red_conditions):
            if factors['nucleic_acid'] == 'positive':
                reason_parts.append('核酸检测阳性')
            if factors['contact_history'] == 'high_risk':
                reason_parts.append('高风险区域接触史')
            return 'red', '、'.join(reason_parts)
        
        yellow_conditions = []
        
        if factors['contact_history'] == 'medium_risk':
            yellow_conditions.append(True)
            reason_parts.append('中风险区域接触史')
        else:
            yellow_conditions.append(False)
        
        if factors['temperature'] == 'abnormal_recent':
            yellow_conditions.append(True)
            reason_parts.append('近期体温异常')
        else:
            yellow_conditions.append(False)
        
        if factors['vaccination'] == 'unvaccinated':
            yellow_conditions.append(True)
            reason_parts.append('未完成疫苗接种')
        else:
            yellow_conditions.append(False)
        
        if factors['nucleic_acid'] == 'negative_expired':
            yellow_conditions.append(True)
            reason_parts.append('核酸检测结果已过期')
        elif factors['nucleic_acid'] == 'no_test':
            yellow_conditions.append(True)
            reason_parts.append('无有效核酸检测记录')
        else:
            yellow_conditions.append(False)
        
        if any(yellow_conditions):
            if not reason_parts:
                reason_parts.append('需进一步核实健康状态')
            return 'yellow', '、'.join(reason_parts)
        
        green_reasons = []
        if factors['nucleic_acid'] == 'negative_recent':
            green_reasons.append('核酸阴性')
        if factors['vaccination'] in ['fully_vaccinated', 'unvaccinated_with_exemption']:
            if factors['vaccination'] == 'fully_vaccinated':
                green_reasons.append('已全程接种')
            else:
                green_reasons.append('疫苗禁忌症豁免')
        if factors['contact_history'] == 'no_risk':
            green_reasons.append('无风险接触')
        
        if green_reasons:
            return 'green', '、'.join(green_reasons)
        
        return 'green', '状态正常'
    
    @staticmethod
    def verify_health_code(user_id, auto_refresh=True):
        """
        核验健康码状态
        :param auto_refresh: 过期时是否自动刷新
        """
        health_code = HealthCodeService.get_health_code(user_id)
        
        if not health_code:
            return {
                'valid': False,
                'message': '健康码不存在'
            }
        
        if auto_refresh and health_code.valid_until and datetime.utcnow() > health_code.valid_until:
            health_code = HealthCodeService.update_health_code(user_id)
        
        user = User.query.get(user_id)
        
        return {
            'valid': True,
            'user_id': user_id,
            'user_name': user.name if user else None,
            'code_color': health_code.code_color,
            'code_color_name': HealthCodeService.CODE_COLORS.get(health_code.code_color, health_code.code_color),
            'reason': health_code.reason,
            'last_updated': health_code.last_updated.isoformat() if health_code.last_updated else None,
            'valid_until': health_code.valid_until.isoformat() if health_code.valid_until else None,
            'is_expired': health_code.valid_until and datetime.utcnow() > health_code.valid_until
        }
    
    @staticmethod
    def refresh_expired_codes(batch_size=100):
        """
        批量刷新过期的健康码
        :param batch_size: 每批处理数量
        :return: 刷新的数量
        """
        expired_codes = HealthCode.query.filter(
            HealthCode.valid_until < datetime.utcnow()
        ).limit(batch_size).all()
        
        refreshed_count = 0
        for health_code in expired_codes:
            try:
                HealthCodeService.update_health_code(health_code.user_id)
                refreshed_count += 1
            except Exception:
                continue
        
        return refreshed_count
    
    @staticmethod
    def batch_update_all_users():
        """
        全量更新所有用户的健康码
        :return: 更新统计
        """
        users = User.query.all()
        
        stats = {
            'total': len(users),
            'updated': 0,
            'green': 0,
            'yellow': 0,
            'red': 0
        }
        
        for user in users:
            try:
                health_code = HealthCodeService.update_health_code(user.id)
                stats['updated'] += 1
                if health_code.code_color == 'green':
                    stats['green'] += 1
                elif health_code.code_color == 'yellow':
                    stats['yellow'] += 1
                elif health_code.code_color == 'red':
                    stats['red'] += 1
            except Exception:
                continue
        
        stats['update_time'] = datetime.utcnow().isoformat()
        return stats
    
    @staticmethod
    def get_statistics():
        result = db.session.query(
            HealthCode.code_color,
            func.count(HealthCode.id).label('count')
        ).group_by(HealthCode.code_color).all()
        
        stats = {'green': 0, 'yellow': 0, 'red': 0}
        for row in result:
            stats[row.code_color] = row.count
        
        total = sum(stats.values())
        
        expired_count = HealthCode.query.filter(
            HealthCode.valid_until < datetime.utcnow()
        ).count()
        
        return {
            'statistics': stats,
            'total': total,
            'expired_count': expired_count,
            'update_time': datetime.utcnow().isoformat()
        }
    
    @staticmethod
    def add_nucleic_acid_test(user_id, result, test_date=None, test_organization=None, 
                                sample_type=None, certificate_number=None):
        """
        添加核酸检测记录
        """
        test = NucleicAcidTest(
            user_id=user_id,
            test_date=test_date or datetime.utcnow(),
            result=result,
            test_organization=test_organization,
            sample_type=sample_type,
            certificate_number=certificate_number
        )
        db.session.add(test)
        db.session.commit()
        
        HealthCodeService.update_health_code(user_id)
        
        return test
    
    @staticmethod
    def update_vaccine_contraindication(user_id, has_contraindication, reason=None):
        """
        更新用户疫苗禁忌症状态
        """
        user = User.query.get(user_id)
        if not user:
            return None
        
        user.vaccine_contraindication = has_contraindication
        if reason:
            user.contraindication_reason = reason
        db.session.commit()
        
        HealthCodeService.update_health_code(user_id)
        
        return user
