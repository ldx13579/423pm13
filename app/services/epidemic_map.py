from datetime import datetime, timedelta
from sqlalchemy import func, and_
from app import db
from app.models import Region, Case

class EpidemicMapService:
    @staticmethod
    def get_regional_statistics(region_id=None, days=7):
        start_date = datetime.utcnow() - timedelta(days=days)
        
        query = db.session.query(
            Region.id,
            Region.name,
            Region.province,
            Region.city,
            Region.latitude,
            Region.longitude,
            func.count(Case.id).filter(Case.case_type == 'confirmed').label('confirmed_count'),
            func.count(Case.id).filter(Case.case_type == 'suspected').label('suspected_count'),
            func.count(Case.id).filter(Case.case_type == 'close_contact').label('close_contact_count'),
            func.count(Case.id).filter(and_(Case.case_type == 'confirmed', Case.status == 'active')).label('active_count'),
            func.count(Case.id).filter(and_(Case.case_type == 'confirmed', Case.status == 'recovered')).label('recovered_count'),
            func.count(Case.id).filter(and_(Case.case_type == 'confirmed', Case.status == 'deceased')).label('deceased_count')
        ).outerjoin(Case, and_(
            Case.region_id == Region.id,
            Case.reported_date >= start_date
        ))
        
        if region_id:
            query = query.filter(Region.id == region_id)
        
        query = query.group_by(Region.id).order_by(func.count(Case.id).filter(Case.case_type == 'confirmed').desc())
        
        results = query.all()
        
        statistics = []
        for row in results:
            stats = {
                'region_id': row.id,
                'name': row.name,
                'province': row.province,
                'city': row.city,
                'latitude': row.latitude,
                'longitude': row.longitude,
                'confirmed': row.confirmed_count or 0,
                'suspected': row.suspected_count or 0,
                'close_contact': row.close_contact_count or 0,
                'active': row.active_count or 0,
                'recovered': row.recovered_count or 0,
                'deceased': row.deceased_count or 0,
                'risk_level': EpidemicMapService._calculate_risk_level(row.confirmed_count or 0)
            }
            statistics.append(stats)
        
        return statistics
    
    @staticmethod
    def get_national_summary(days=7):
        start_date = datetime.utcnow() - timedelta(days=days)
        
        result = db.session.query(
            func.count(Case.id).filter(Case.case_type == 'confirmed').label('total_confirmed'),
            func.count(Case.id).filter(Case.case_type == 'suspected').label('total_suspected'),
            func.count(Case.id).filter(Case.case_type == 'close_contact').label('total_close_contact'),
            func.count(Case.id).filter(and_(Case.case_type == 'confirmed', Case.status == 'active')).label('active_cases'),
            func.count(Case.id).filter(and_(Case.case_type == 'confirmed', Case.status == 'recovered')).label('recovered'),
            func.count(Case.id).filter(and_(Case.case_type == 'confirmed', Case.status == 'deceased')).label('deceased')
        ).filter(Case.reported_date >= start_date).first()
        
        return {
            'total_confirmed': result.total_confirmed or 0,
            'total_suspected': result.total_suspected or 0,
            'total_close_contact': result.total_close_contact or 0,
            'active_cases': result.active_cases or 0,
            'recovered': result.recovered or 0,
            'deceased': result.deceased or 0,
            'update_time': datetime.utcnow().isoformat()
        }
    
    @staticmethod
    def get_daily_trend(days=14):
        start_date = datetime.utcnow() - timedelta(days=days)
        
        results = db.session.query(
            func.date(Case.reported_date).label('report_date'),
            func.count(Case.id).filter(Case.case_type == 'confirmed').label('confirmed'),
            func.count(Case.id).filter(Case.case_type == 'suspected').label('suspected'),
            func.count(Case.id).filter(Case.case_type == 'close_contact').label('close_contact')
        ).filter(Case.reported_date >= start_date).group_by(
            func.date(Case.reported_date)
        ).order_by(func.date(Case.reported_date)).all()
        
        trend = []
        for row in results:
            trend.append({
                'date': row.report_date.isoformat(),
                'confirmed': row.confirmed or 0,
                'suspected': row.suspected or 0,
                'close_contact': row.close_contact or 0
            })
        
        return trend
    
    @staticmethod
    def _calculate_risk_level(confirmed_count):
        if confirmed_count == 0:
            return 'low'
        elif confirmed_count < 10:
            return 'medium'
        elif confirmed_count < 50:
            return 'high'
        else:
            return 'critical'
    
    @staticmethod
    def add_case(region_id, case_type, status='active', age=None, gender=None):
        case = Case(
            region_id=region_id,
            case_type=case_type,
            status=status,
            age=age,
            gender=gender
        )
        db.session.add(case)
        db.session.commit()
        return case
