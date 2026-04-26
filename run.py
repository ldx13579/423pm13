from app import create_app, db
from app.models import (
    User, Region, Case, TemperatureReport, RiskArea,
    ExposureRecord, Vaccine, VaccineAppointment, VaccinationRecord,
    HealthCode, Hospital, Material, RestockRequest, Alert
)

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {
        'db': db,
        'User': User,
        'Region': Region,
        'Case': Case,
        'TemperatureReport': TemperatureReport,
        'RiskArea': RiskArea,
        'ExposureRecord': ExposureRecord,
        'Vaccine': Vaccine,
        'VaccineAppointment': VaccineAppointment,
        'VaccinationRecord': VaccinationRecord,
        'HealthCode': HealthCode,
        'Hospital': Hospital,
        'Material': Material,
        'RestockRequest': RestockRequest,
        'Alert': Alert
    }

@app.cli.command()
def init_db():
    db.create_all()
    print('数据库初始化完成！')

@app.cli.command()
def seed_data():
    from datetime import date, datetime, timedelta
    import random
    
    print('正在添加示例数据...')
    
    regions = [
        {'name': '北京市', 'province': '北京市', 'city': '北京市', 'latitude': 39.9042, 'longitude': 116.4074},
        {'name': '上海市', 'province': '上海市', 'city': '上海市', 'latitude': 31.2304, 'longitude': 121.4737},
        {'name': '广州市', 'province': '广东省', 'city': '广州市', 'latitude': 23.1291, 'longitude': 113.2644},
        {'name': '深圳市', 'province': '广东省', 'city': '深圳市', 'latitude': 22.5431, 'longitude': 114.0579},
        {'name': '杭州市', 'province': '浙江省', 'city': '杭州市', 'latitude': 30.2741, 'longitude': 120.1551},
    ]
    
    for region_data in regions:
        region = Region.query.filter_by(name=region_data['name']).first()
        if not region:
            region = Region(**region_data)
            db.session.add(region)
    
    db.session.commit()
    
    hospitals = [
        {'name': '北京协和医院', 'region_name': '北京市', 'address': '北京市东城区帅府园1号', 'phone': '010-69156114', 'is_vaccination_site': True},
        {'name': '上海市第一人民医院', 'region_name': '上海市', 'address': '上海市虹口区武进路85号', 'phone': '021-63240090', 'is_vaccination_site': True},
        {'name': '广州市第一人民医院', 'region_name': '广州市', 'address': '广州市越秀区盘福路1号', 'phone': '020-81048888', 'is_vaccination_site': True},
    ]
    
    for hospital_data in hospitals:
        region_name = hospital_data.pop('region_name')
        region = Region.query.filter_by(name=region_name).first()
        if region:
            hospital_data['region_id'] = region.id
            hospital = Hospital.query.filter_by(name=hospital_data['name']).first()
            if not hospital:
                hospital = Hospital(**hospital_data)
                db.session.add(hospital)
    
    db.session.commit()
    
    vaccines = [
        {'name': '新冠灭活疫苗', 'manufacturer': '国药中生', 'type': '灭活疫苗', 'doses_required': 2, 'interval_days': 21},
        {'name': '新冠灭活疫苗', 'manufacturer': '科兴中维', 'type': '灭活疫苗', 'doses_required': 2, 'interval_days': 21},
        {'name': '重组新冠疫苗', 'manufacturer': '智飞生物', 'type': '重组蛋白', 'doses_required': 3, 'interval_days': 28},
    ]
    
    for vaccine_data in vaccines:
        vaccine = Vaccine.query.filter_by(name=vaccine_data['name'], manufacturer=vaccine_data['manufacturer']).first()
        if not vaccine:
            vaccine = Vaccine(**vaccine_data)
            db.session.add(vaccine)
    
    db.session.commit()
    
    users = [
        {'name': '张三', 'id_card': '110101199001011234', 'phone': '13800138001', 'birth_date': date(1990, 1, 1), 'address': '北京市朝阳区'},
        {'name': '李四', 'id_card': '110101200501011235', 'phone': '13800138002', 'birth_date': date(2005, 1, 1), 'address': '北京市海淀区'},
        {'name': '王五', 'id_card': '110101195501011236', 'phone': '13800138003', 'birth_date': date(1955, 1, 1), 'address': '北京市西城区'},
    ]
    
    for user_data in users:
        user = User.query.filter_by(id_card=user_data['id_card']).first()
        if not user:
            user = User(**user_data)
            db.session.add(user)
    
    db.session.commit()
    
    regions = Region.query.all()
    case_types = ['confirmed', 'suspected', 'close_contact']
    statuses = ['active', 'recovered', 'deceased']
    
    for _ in range(30):
        region = random.choice(regions)
        case = Case(
            region_id=region.id,
            case_type=random.choice(case_types),
            status=random.choice(statuses),
            reported_date=datetime.utcnow() - timedelta(days=random.randint(0, 30)),
            age=random.randint(1, 90),
            gender=random.choice(['male', 'female'])
        )
        db.session.add(case)
    
    db.session.commit()
    
    hospitals = Hospital.query.all()
    material_types = ['mask', 'protective_suit', 'glove', 'goggle']
    material_names = {
        'mask': '医用外科口罩',
        'protective_suit': '一次性防护服',
        'glove': '医用手套',
        'goggle': '护目镜'
    }
    
    for hospital in hospitals:
        for material_type in material_types:
            material = Material(
                hospital_id=hospital.id,
                material_type=material_type,
                name=material_names[material_type],
                quantity=random.randint(100, 2000),
                threshold=1000 if material_type == 'mask' else 500
            )
            db.session.add(material)
    
    db.session.commit()
    
    print('示例数据添加完成！')

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
