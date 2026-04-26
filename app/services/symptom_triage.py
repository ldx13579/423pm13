from datetime import datetime
import json
from app import db
from app.models import SymptomReport, TriageRecommendation, User

class SymptomTriageService:
    URGENCY_LEVELS = {
        'critical': '危急',
        'urgent': '紧急',
        'moderate': '中等',
        'mild': '轻度',
        'monitor': '观察'
    }
    
    CRITICAL_SYMPTOMS = {
        'severe_breath_difficulty': '严重呼吸困难',
        'chest_pain': '胸痛',
        'confusion': '意识模糊',
        'unconscious': '失去意识',
        'severe_dehydration': '严重脱水',
        'blue_lips': '口唇发绀'
    }
    
    URGENT_SYMPTOMS = {
        'high_fever': '持续高热(>39°C)',
        'moderate_breath_difficulty': '中度呼吸困难',
        'persistent_vomiting': '持续呕吐',
        'bloody_symptoms': '咳血/血便',
        'severe_fatigue': '严重乏力'
    }
    
    MODERATE_SYMPTOMS = {
        'fever': '发热(37.3-39°C)',
        'cough': '咳嗽',
        'sore_throat': '咽痛',
        'fatigue': '乏力',
        'muscle_ache': '肌肉酸痛',
        'headache': '头痛'
    }
    
    MILD_SYMPTOMS = {
        'mild_cough': '轻微咳嗽',
        'runny_nose': '流涕',
        'stuffy_nose': '鼻塞',
        'mild_sore_throat': '轻微咽痛'
    }
    
    @staticmethod
    def report_symptoms(user_id, symptoms_data):
        """
        上报症状并自动分诊
        """
        user = User.query.get(user_id)
        if not user:
            return None, '用户不存在'
        
        symptoms_list = symptoms_data.get('symptoms', [])
        has_fever = symptoms_data.get('has_fever', False)
        has_cough = symptoms_data.get('has_cough', False)
        has_breath_difficulty = symptoms_data.get('has_breath_difficulty', False)
        has_fatigue = symptoms_data.get('has_fatigue', False)
        has_loss_taste_smell = symptoms_data.get('has_loss_taste_smell', False)
        
        report = SymptomReport(
            user_id=user_id,
            symptoms=json.dumps(symptoms_list, ensure_ascii=False),
            symptoms_list=json.dumps(symptoms_list, ensure_ascii=False),
            duration_hours=symptoms_data.get('duration_hours'),
            severity=symptoms_data.get('severity', 'moderate'),
            has_fever=has_fever,
            has_cough=has_cough,
            has_breath_difficulty=has_breath_difficulty,
            has_fatigue=has_fatigue,
            has_loss_taste_smell=has_loss_taste_smell,
            other_symptoms=symptoms_data.get('other_symptoms')
        )
        db.session.add(report)
        db.session.commit()
        
        recommendation = SymptomTriageService._perform_triage(report, symptoms_list)
        
        return report, recommendation
    
    @staticmethod
    def _perform_triage(symptom_report, symptoms_list):
        """
        执行智能分诊
        """
        urgency_level, reason = SymptomTriageService._determine_urgency(
            symptom_report, symptoms_list
        )
        
        recommendation = SymptomTriageService._generate_recommendation(
            urgency_level, symptom_report, symptoms_list
        )
        
        precautions = SymptomTriageService._generate_precautions(
            urgency_level, symptom_report
        )
        
        suggested_actions = SymptomTriageService._generate_actions(
            urgency_level, symptom_report
        )
        
        triage = TriageRecommendation(
            symptom_report_id=symptom_report.id,
            urgency_level=urgency_level,
            recommendation=recommendation,
            precautions=precautions,
            suggested_actions=suggested_actions,
            follow_up_required=urgency_level in ['critical', 'urgent', 'moderate']
        )
        db.session.add(triage)
        db.session.commit()
        
        return triage
    
    @staticmethod
    def _determine_urgency(symptom_report, symptoms_list):
        """
        确定紧急程度
        """
        if symptom_report.has_breath_difficulty:
            return 'urgent', '存在呼吸困难症状'
        
        if symptom_report.has_fever and symptom_report.has_cough and symptom_report.has_fatigue:
            return 'moderate', '发热伴随咳嗽和乏力'
        
        if symptom_report.has_loss_taste_smell:
            return 'moderate', '有味觉嗅觉丧失症状'
        
        if symptom_report.has_fever:
            return 'mild', '存在发热症状'
        
        if symptom_report.has_cough:
            return 'mild', '存在咳嗽症状'
        
        critical_symptoms = [s for s in symptoms_list if s in SymptomTriageService.CRITICAL_SYMPTOMS]
        if critical_symptoms:
            return 'critical', f'存在危急症状: {", ".join(critical_symptoms)}'
        
        urgent_symptoms = [s for s in symptoms_list if s in SymptomTriageService.URGENT_SYMPTOMS]
        if urgent_symptoms:
            return 'urgent', f'存在紧急症状: {", ".join(urgent_symptoms)}'
        
        moderate_symptoms = [s for s in symptoms_list if s in SymptomTriageService.MODERATE_SYMPTOMS]
        if moderate_symptoms:
            return 'moderate', f'存在中等程度症状: {", ".join(moderate_symptoms)}'
        
        return 'monitor', '症状轻微，建议居家观察'
    
    @staticmethod
    def _generate_recommendation(urgency_level, symptom_report, symptoms_list):
        """
        生成分诊建议
        """
        recommendations = {
            'critical': (
                '【危急情况】请立即拨打急救电话(120)前往医院急诊。'
                '您的症状可能需要紧急医疗干预，不要延误。'
                '在等待急救期间，保持安静休息，如有条件可吸氧。'
            ),
            'urgent': (
                '【紧急情况】请尽快前往医院发热门诊就诊。'
                '建议乘坐私家车或专车，避免乘坐公共交通工具。'
                '全程佩戴口罩，注意与他人保持距离。'
                '准备好近期的活动轨迹信息。'
            ),
            'moderate': (
                '【中等程度】建议前往医院发热门诊进行检查。'
                '可先进行新冠抗原或核酸检测。'
                '注意监测体温变化，如症状加重请及时就医。'
                '居家期间注意隔离，避免传染家人。'
            ),
            'mild': (
                '【轻度症状】建议居家隔离观察。'
                '可服用对症药物缓解症状，多喝水，注意休息。'
                '每天监测体温，如出现呼吸困难、持续高热等情况请及时就医。'
            ),
            'monitor': (
                '【观察状态】症状轻微，建议居家观察。'
                '注意休息，保持良好的生活习惯。'
                '如症状加重或出现新的症状，请及时就诊。'
            )
        }
        
        return recommendations.get(urgency_level, recommendations['monitor'])
    
    @staticmethod
    def _generate_precautions(urgency_level, symptom_report):
        """
        生成注意事项
        """
        precautions = []
        
        precautions.append('1. 佩戴口罩：在公共场所和与人接触时务必佩戴口罩。')
        
        if symptom_report.has_fever:
            precautions.append('2. 监测体温：每日测量体温并记录，如超过38.5°C可服用退烧药。')
        
        precautions.append('3. 勤洗手：使用肥皂和流动水洗手，或使用含酒精的免洗洗手液。')
        precautions.append('4. 保持距离：与他人保持至少1米的安全距离。')
        precautions.append('5. 消毒通风：定期对居住环境进行消毒，保持室内通风。')
        
        if urgency_level in ['critical', 'urgent', 'moderate']:
            precautions.append('6. 自我隔离：尽量单独居住，使用单独的餐具和生活用品。')
            precautions.append('7. 密切观察：注意观察症状变化，如出现呼吸困难、胸痛等情况立即就医。')
        
        return '\n'.join(precautions)
    
    @staticmethod
    def _generate_actions(urgency_level, symptom_report):
        """
        生成建议行动
        """
        actions = []
        
        if urgency_level == 'critical':
            actions.append('立即拨打120急救电话')
            actions.append('保持安静，避免剧烈活动')
            actions.append('如条件允许，给予吸氧')
            actions.append('准备好身份证、医保卡等证件')
        elif urgency_level == 'urgent':
            actions.append('尽快前往发热门诊就诊')
            actions.append('避免乘坐公共交通工具')
            actions.append('全程佩戴N95或医用外科口罩')
            actions.append('携带身份证、医保卡')
            actions.append('记录近期活动轨迹')
        elif urgency_level == 'moderate':
            actions.append('建议前往医院发热门诊检查')
            actions.append('可先进行新冠抗原检测')
            actions.append('如症状加重及时就医')
            actions.append('居家隔离，避免外出')
        elif urgency_level == 'mild':
            actions.append('居家隔离观察')
            actions.append('对症用药缓解症状')
            actions.append('多喝水，保证充足休息')
            actions.append('每日监测体温和症状变化')
            actions.append('如症状加重请及时就医')
        else:
            actions.append('居家观察')
            actions.append('保持良好作息')
            actions.append('注意营养均衡')
            actions.append('如症状变化及时就医')
        
        return json.dumps(actions, ensure_ascii=False)
    
    @staticmethod
    def get_user_reports(user_id, limit=10):
        """
        获取用户的症状报告历史
        """
        reports = SymptomReport.query.filter_by(
            user_id=user_id
        ).order_by(
            SymptomReport.report_time.desc()
        ).limit(limit).all()
        
        result = []
        for report in reports:
            item = {
                'id': report.id,
                'symptoms': json.loads(report.symptoms) if report.symptoms else [],
                'has_fever': report.has_fever,
                'has_cough': report.has_cough,
                'has_breath_difficulty': report.has_breath_difficulty,
                'report_time': report.report_time.isoformat(),
                'triage': None
            }
            
            if report.triage_recommendation:
                item['triage'] = {
                    'urgency_level': report.triage_recommendation.urgency_level,
                    'urgency_level_name': SymptomTriageService.URGENCY_LEVELS.get(
                        report.triage_recommendation.urgency_level, 
                        report.triage_recommendation.urgency_level
                    ),
                    'recommendation': report.triage_recommendation.recommendation,
                    'precautions': report.triage_recommendation.precautions,
                    'suggested_actions': json.loads(report.triage_recommendation.suggested_actions) if report.triage_recommendation.suggested_actions else []
                }
            
            result.append(item)
        
        return result
    
    @staticmethod
    def get_report_detail(report_id):
        """
        获取症状报告详情
        """
        report = SymptomReport.query.get(report_id)
        if not report:
            return None
        
        result = {
            'id': report.id,
            'user_id': report.user_id,
            'symptoms': json.loads(report.symptoms) if report.symptoms else [],
            'symptoms_list': json.loads(report.symptoms_list) if report.symptoms_list else [],
            'duration_hours': report.duration_hours,
            'severity': report.severity,
            'has_fever': report.has_fever,
            'has_cough': report.has_cough,
            'has_breath_difficulty': report.has_breath_difficulty,
            'has_fatigue': report.has_fatigue,
            'has_loss_taste_smell': report.has_loss_taste_smell,
            'other_symptoms': report.other_symptoms,
            'report_time': report.report_time.isoformat(),
            'triage': None
        }
        
        if report.triage_recommendation:
            result['triage'] = {
                'urgency_level': report.triage_recommendation.urgency_level,
                'urgency_level_name': SymptomTriageService.URGENCY_LEVELS.get(
                    report.triage_recommendation.urgency_level
                ),
                'recommendation': report.triage_recommendation.recommendation,
                'precautions': report.triage_recommendation.precautions,
                'suggested_actions': json.loads(report.triage_recommendation.suggested_actions) if report.triage_recommendation.suggested_actions else [],
                'follow_up_required': report.triage_recommendation.follow_up_required
            }
        
        return result
