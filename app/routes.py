from datetime import datetime
from flask import Blueprint, request, jsonify, render_template
from app import db
from app.models import User, Region, Hospital, Vaccine
from app.services.epidemic_map import EpidemicMapService
from app.services.risk_alert import RiskAlertService
from app.services.vaccine_service import VaccineService
from app.services.health_code import HealthCodeService
from app.services.material_service import MaterialService

main = Blueprint('main', __name__)

@main.route('/')
def index():
    return jsonify({
        'message': '疾病防控系统 API',
        'version': '1.0.0',
        'endpoints': {
            'epidemic': '/api/epidemic',
            'alert': '/api/alert',
            'vaccine': '/api/vaccine',
            'healthcode': '/api/healthcode',
            'material': '/api/material'
        }
    })

@main.route('/api/epidemic/summary')
def epidemic_summary():
    days = request.args.get('days', 7, type=int)
    summary = EpidemicMapService.get_national_summary(days=days)
    return jsonify(summary)

@main.route('/api/epidemic/regions')
def epidemic_regions():
    region_id = request.args.get('region_id', type=int)
    days = request.args.get('days', 7, type=int)
    statistics = EpidemicMapService.get_regional_statistics(region_id=region_id, days=days)
    return jsonify(statistics)

@main.route('/api/epidemic/trend')
def epidemic_trend():
    days = request.args.get('days', 14, type=int)
    trend = EpidemicMapService.get_daily_trend(days=days)
    return jsonify(trend)

@main.route('/api/epidemic/case', methods=['POST'])
def add_case():
    data = request.get_json()
    required_fields = ['region_id', 'case_type']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段'}), 400
    
    case = EpidemicMapService.add_case(
        region_id=data['region_id'],
        case_type=data['case_type'],
        status=data.get('status', 'active'),
        age=data.get('age'),
        gender=data.get('gender')
    )
    return jsonify({
        'message': '病例添加成功',
        'case_id': case.id
    }), 201

@main.route('/api/alert/temperature', methods=['POST'])
def report_temperature():
    data = request.get_json()
    required_fields = ['user_id', 'temperature']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段'}), 400
    
    report = RiskAlertService.report_temperature(
        user_id=data['user_id'],
        temperature=data['temperature'],
        location=data.get('location'),
        symptoms=data.get('symptoms')
    )
    
    return jsonify({
        'message': '体温上报成功',
        'report_id': report.id,
        'is_abnormal': report.is_abnormal,
        'alert_sent': report.alert_sent
    }), 201

@main.route('/api/alert/risk-areas')
def get_risk_areas():
    areas = RiskAlertService.get_active_risk_areas()
    result = []
    for area in areas:
        result.append({
            'id': area.id,
            'name': area.name,
            'risk_level': area.risk_level,
            'start_date': area.start_date.isoformat() if area.start_date else None,
            'is_active': area.is_active
        })
    return jsonify(result)

@main.route('/api/alert/risk-areas', methods=['POST'])
def add_risk_area():
    data = request.get_json()
    required_fields = ['region_id', 'name', 'risk_level']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段'}), 400
    
    start_date = None
    if data.get('start_date'):
        start_date = datetime.fromisoformat(data['start_date'])
    
    area = RiskAlertService.add_risk_area(
        region_id=data['region_id'],
        name=data['name'],
        risk_level=data['risk_level'],
        start_date=start_date
    )
    return jsonify({
        'message': '风险区域添加成功',
        'area_id': area.id
    }), 201

@main.route('/api/alert/exposure', methods=['POST'])
def report_exposure():
    data = request.get_json()
    required_fields = ['user_id', 'risk_area_id', 'visit_time']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段'}), 400
    
    visit_time = datetime.fromisoformat(data['visit_time'])
    exposure = RiskAlertService.report_risk_area_visit(
        user_id=data['user_id'],
        risk_area_id=data['risk_area_id'],
        visit_time=visit_time,
        duration_minutes=data.get('duration_minutes')
    )
    
    if not exposure:
        return jsonify({'error': '风险区域无效或已解除'}), 400
    
    return jsonify({
        'message': '暴露记录添加成功',
        'exposure_id': exposure.id,
        'alert_sent': exposure.alert_sent
    }), 201

@main.route('/api/vaccine/vaccines')
def get_vaccines():
    vaccines = VaccineService.get_available_vaccines()
    result = []
    for v in vaccines:
        result.append({
            'id': v.id,
            'name': v.name,
            'manufacturer': v.manufacturer,
            'type': v.type,
            'doses_required': v.doses_required,
            'interval_days': v.interval_days
        })
    return jsonify(result)

@main.route('/api/vaccine/sites')
def get_vaccine_sites():
    sites = VaccineService.get_vaccination_sites()
    result = []
    for s in sites:
        result.append({
            'id': s.id,
            'name': s.name,
            'address': s.address,
            'phone': s.phone
        })
    return jsonify(result)

@main.route('/api/vaccine/appointment', methods=['POST'])
def create_appointment():
    data = request.get_json()
    required_fields = ['user_id', 'vaccine_id', 'hospital_id', 'appointment_date']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段'}), 400
    
    appointment_date = datetime.fromisoformat(data['appointment_date'])
    appointment, message = VaccineService.create_appointment(
        user_id=data['user_id'],
        vaccine_id=data['vaccine_id'],
        hospital_id=data['hospital_id'],
        appointment_date=appointment_date,
        time_slot=data.get('time_slot')
    )
    
    if not appointment:
        return jsonify({'error': message}), 400
    
    return jsonify({
        'message': message,
        'appointment_id': appointment.id,
        'dose_number': appointment.dose_number,
        'status': appointment.status
    }), 201

@main.route('/api/vaccine/appointment/<int:appointment_id>', methods=['DELETE'])
def cancel_appointment(appointment_id):
    success, message = VaccineService.cancel_appointment(appointment_id)
    if not success:
        return jsonify({'error': message}), 400
    return jsonify({'message': message})

@main.route('/api/vaccine/record', methods=['POST'])
def record_vaccination():
    data = request.get_json()
    required_fields = ['appointment_id']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段'}), 400
    
    record, message = VaccineService.record_vaccination(
        appointment_id=data['appointment_id'],
        batch_number=data.get('batch_number')
    )
    
    if not record:
        return jsonify({'error': message}), 400
    
    return jsonify({
        'message': message,
        'record_id': record.id,
        'qr_code_available': bool(record.certificate_qr_code)
    }), 201

@main.route('/api/vaccine/user/<int:user_id>/records')
def get_user_vaccine_records(user_id):
    records = VaccineService.get_user_vaccination_records(user_id)
    result = []
    for r in records:
        result.append({
            'id': r.id,
            'vaccine_name': r.vaccine.name if r.vaccine else None,
            'hospital_name': r.hospital.name if r.hospital else None,
            'dose_number': r.dose_number,
            'vaccination_date': r.vaccination_date.isoformat(),
            'batch_number': r.batch_number,
            'has_qr_code': bool(r.certificate_qr_code)
        })
    return jsonify(result)

@main.route('/api/healthcode/<int:user_id>')
def get_health_code(user_id):
    result = HealthCodeService.verify_health_code(user_id)
    return jsonify(result)

@main.route('/api/healthcode/<int:user_id>/refresh', methods=['POST'])
def refresh_health_code(user_id):
    health_code = HealthCodeService.update_health_code(user_id)
    if not health_code:
        return jsonify({'error': '用户不存在'}), 404
    
    return jsonify({
        'code_color': health_code.code_color,
        'reason': health_code.reason,
        'last_updated': health_code.last_updated.isoformat(),
        'valid_until': health_code.valid_until.isoformat() if health_code.valid_until else None
    })

@main.route('/api/healthcode/statistics')
def healthcode_statistics():
    stats = HealthCodeService.get_statistics()
    return jsonify(stats)

@main.route('/api/healthcode/admin/batch-update', methods=['POST'])
def admin_batch_update_healthcodes():
    stats = HealthCodeService.batch_update_all_users()
    return jsonify({
        'message': '批量更新完成',
        'statistics': stats
    })

@main.route('/api/healthcode/admin/refresh-expired', methods=['POST'])
def admin_refresh_expired():
    batch_size = request.args.get('batch_size', 100, type=int)
    refreshed_count = HealthCodeService.refresh_expired_codes(batch_size=batch_size)
    return jsonify({
        'message': f'已刷新 {refreshed_count} 个过期健康码',
        'refreshed_count': refreshed_count
    })

@main.route('/api/nucleic-acid-test', methods=['POST'])
def add_nucleic_acid_test():
    data = request.get_json()
    required_fields = ['user_id', 'result']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段(user_id, result)'}), 400
    
    test_date = None
    if data.get('test_date'):
        try:
            test_date = datetime.fromisoformat(data['test_date'])
        except ValueError:
            return jsonify({'error': 'test_date 格式错误，应使用 ISO 格式'}), 400
    
    test = HealthCodeService.add_nucleic_acid_test(
        user_id=data['user_id'],
        result=data['result'],
        test_date=test_date,
        test_organization=data.get('test_organization'),
        sample_type=data.get('sample_type'),
        certificate_number=data.get('certificate_number')
    )
    
    return jsonify({
        'message': '核酸检测记录添加成功，健康码已自动更新',
        'test_id': test.id,
        'result': test.result,
        'test_date': test.test_date.isoformat()
    }), 201

@main.route('/api/nucleic-acid-test/user/<int:user_id>')
def get_user_nucleic_acid_tests(user_id):
    from app.models import NucleicAcidTest
    tests = NucleicAcidTest.query.filter_by(
        user_id=user_id
    ).order_by(NucleicAcidTest.test_date.desc()).all()
    
    result = []
    for test in tests:
        result.append({
            'id': test.id,
            'result': test.result,
            'test_date': test.test_date.isoformat(),
            'test_organization': test.test_organization,
            'sample_type': test.sample_type,
            'certificate_number': test.certificate_number
        })
    return jsonify(result)

@main.route('/api/user/<int:user_id>/vaccine-contraindication', methods=['GET'])
def get_vaccine_contraindication(user_id):
    from app.models import User
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': '用户不存在'}), 404
    
    return jsonify({
        'user_id': user.id,
        'user_name': user.name,
        'vaccine_contraindication': user.vaccine_contraindication,
        'contraindication_reason': user.contraindication_reason
    })

@main.route('/api/user/<int:user_id>/vaccine-contraindication', methods=['POST'])
def update_vaccine_contraindication(user_id):
    data = request.get_json()
    if 'has_contraindication' not in data:
        return jsonify({'error': '缺少必要字段: has_contraindication'}), 400
    
    user = HealthCodeService.update_vaccine_contraindication(
        user_id=user_id,
        has_contraindication=data['has_contraindication'],
        reason=data.get('reason')
    )
    
    if not user:
        return jsonify({'error': '用户不存在'}), 404
    
    return jsonify({
        'message': '疫苗禁忌症状态已更新，健康码已自动刷新',
        'user_id': user.id,
        'vaccine_contraindication': user.vaccine_contraindication,
        'contraindication_reason': user.contraindication_reason
    })

@main.route('/api/material/dashboard')
def material_dashboard():
    overview = MaterialService.get_dashboard_overview()
    return jsonify(overview)

@main.route('/api/material/statistics')
def material_statistics():
    stats = MaterialService.get_material_statistics()
    return jsonify(stats)

@main.route('/api/material/alerts')
def material_alerts():
    alerts = MaterialService.get_low_stock_alerts()
    return jsonify(alerts)

@main.route('/api/material/restock-requests')
def restock_requests():
    status = request.args.get('status')
    requests = MaterialService.get_restock_requests(status=status)
    result = []
    for r in requests:
        result.append({
            'id': r.id,
            'material_name': r.material.name if r.material else None,
            'material_type': r.material.material_type if r.material else None,
            'hospital_name': r.material.hospital.name if r.material and r.material.hospital else None,
            'quantity_needed': r.quantity_needed,
            'reason': r.reason,
            'status': r.status,
            'request_date': r.request_date.isoformat()
        })
    return jsonify(result)

@main.route('/api/material/restock-request/<int:request_id>/process', methods=['POST'])
def process_restock_request(request_id):
    data = request.get_json()
    status = data.get('status', 'completed')
    request_obj, message = MaterialService.process_restock_request(request_id, status=status)
    
    if not request_obj:
        return jsonify({'error': message}), 400
    
    return jsonify({'message': message})

@main.route('/api/material/hospital/<int:hospital_id>')
def hospital_materials(hospital_id):
    materials = MaterialService.get_hospital_materials(hospital_id)
    result = []
    for m in materials:
        result.append({
            'id': m.id,
            'name': m.name,
            'material_type': m.material_type,
            'quantity': m.quantity,
            'unit': m.unit,
            'threshold': m.threshold,
            'is_low_stock': m.quantity < m.threshold,
            'last_restocked': m.last_restocked.isoformat() if m.last_restocked else None
        })
    return jsonify(result)

@main.route('/api/material/update', methods=['POST'])
def update_material_stock():
    data = request.get_json()
    required_fields = ['material_id', 'quantity_change']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段'}), 400
    
    material, message = MaterialService.update_stock(
        material_id=data['material_id'],
        quantity_change=data['quantity_change'],
        reason=data.get('reason')
    )
    
    if not material:
        return jsonify({'error': message}), 400
    
    return jsonify({
        'message': message,
        'new_quantity': material.quantity,
        'is_low_stock': material.quantity < material.threshold
    })

from app.services.symptom_triage import SymptomTriageService
from app.services.trace_tracking import TraceTrackingService
from app.services.shipment_tracking import ShipmentTrackingService
from app.services.knowledge_base import KnowledgeBaseService

@main.route('/api/symptom/report', methods=['POST'])
def report_symptoms():
    data = request.get_json()
    required_fields = ['user_id', 'symptoms']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段(user_id, symptoms)'}), 400
    
    report, recommendation = SymptomTriageService.report_symptoms(
        user_id=data['user_id'],
        symptoms_data=data
    )
    
    if not report:
        return jsonify({'error': recommendation}), 400
    
    result = {
        'message': '症状上报成功',
        'report_id': report.id,
        'symptoms': data.get('symptoms', []),
        'triage': None
    }
    
    if recommendation:
        result['triage'] = {
            'urgency_level': recommendation.urgency_level,
            'urgency_level_name': SymptomTriageService.URGENCY_LEVELS.get(recommendation.urgency_level),
            'recommendation': recommendation.recommendation,
            'precautions': recommendation.precautions,
            'follow_up_required': recommendation.follow_up_required
        }
    
    return jsonify(result), 201

@main.route('/api/symptom/user/<int:user_id>')
def get_user_symptom_reports(user_id):
    limit = request.args.get('limit', 10, type=int)
    reports = SymptomTriageService.get_user_reports(user_id, limit=limit)
    return jsonify(reports)

@main.route('/api/symptom/report/<int:report_id>')
def get_symptom_report_detail(report_id):
    detail = SymptomTriageService.get_report_detail(report_id)
    if not detail:
        return jsonify({'error': '报告不存在'}), 404
    return jsonify(detail)

@main.route('/api/trace/report', methods=['POST'])
def report_location_trace():
    data = request.get_json()
    required_fields = ['user_id', 'latitude', 'longitude', 'start_time', 'end_time']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段'}), 400
    
    trace, error = TraceTrackingService.add_user_trace(
        user_id=data['user_id'],
        trace_data=data
    )
    
    if not trace:
        return jsonify({'error': error}), 400
    
    return jsonify({
        'message': '轨迹上报成功',
        'trace_id': trace.id,
        'location_name': trace.location_name,
        'stay_duration_minutes': trace.stay_duration_minutes
    }), 201

@main.route('/api/trace/user/<int:user_id>')
def get_user_traces(user_id):
    days = request.args.get('days', 30, type=int)
    traces = TraceTrackingService.get_user_traces(user_id, days=days)
    return jsonify(traces)

@main.route('/api/trace/backtrack/<int:trace_id>', methods=['POST'])
def trace_backtrack(trace_id):
    search_days = request.args.get('days', 14, type=int)
    
    matches, error = TraceTrackingService.trace_back_and_match(trace_id, search_days)
    
    if matches is None:
        return jsonify({'error': error}), 400
    
    result = []
    for match in matches:
        result.append({
            'id': match.id,
            'matched_user_id': match.matched_user_id,
            'risk_level': match.risk_level,
            'risk_level_name': TraceTrackingService.RISK_LEVELS.get(match.risk_level),
            'overlap_start_time': match.overlap_start_time.isoformat(),
            'overlap_end_time': match.overlap_end_time.isoformat(),
            'overlap_duration_minutes': match.overlap_duration_minutes,
            'distance_meters': round(match.distance_meters, 2) if match.distance_meters else None,
            'notification_sent': match.notification_sent
        })
    
    return jsonify({
        'message': f'轨迹回溯完成，发现 {len(matches)} 个时空交集',
        'matches': result
    })

@main.route('/api/trace/matches/user/<int:user_id>')
def get_user_trace_matches(user_id):
    risk_level = request.args.get('risk_level')
    matches = TraceTrackingService.get_user_matches(user_id, risk_level=risk_level)
    return jsonify(matches)

@main.route('/api/trace/statistics')
def get_trace_statistics():
    days = request.args.get('days', 7, type=int)
    stats = TraceTrackingService.get_trace_statistics(days=days)
    return jsonify(stats)

@main.route('/api/shipment/create', methods=['POST'])
def create_shipment():
    data = request.get_json()
    required_fields = ['restock_request_id']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段(restock_request_id)'}), 400
    
    shipment, error = ShipmentTrackingService.create_shipment(
        restock_request_id=data['restock_request_id'],
        shipment_data=data
    )
    
    if not shipment:
        return jsonify({'error': error}), 400
    
    return jsonify({
        'message': '运输单创建成功',
        'shipment_id': shipment.id,
        'shipment_number': shipment.shipment_number,
        'material_name': shipment.material_name,
        'quantity': shipment.quantity,
        'status': shipment.status
    }), 201

@main.route('/api/shipment/<int:shipment_id>')
def get_shipment_detail(shipment_id):
    detail = ShipmentTrackingService.get_shipment_detail(shipment_id)
    if not detail:
        return jsonify({'error': '运输单不存在'}), 404
    return jsonify(detail)

@main.route('/api/shipment/<int:shipment_id>/status', methods=['POST'])
def update_shipment_status(shipment_id):
    data = request.get_json()
    if 'status' not in data:
        return jsonify({'error': '缺少必要字段: status'}), 400
    
    shipment, error = ShipmentTrackingService.update_shipment_status(
        shipment_id=shipment_id,
        status=data['status'],
        location=data.get('location'),
        description=data.get('description')
    )
    
    if not shipment:
        return jsonify({'error': error}), 400
    
    return jsonify({
        'message': '状态更新成功',
        'status': shipment.status,
        'status_name': ShipmentTrackingService.SHIPMENT_STATUSES.get(shipment.status)
    })

@main.route('/api/shipment/status/<string:status>')
def get_shipments_by_status(status):
    if status not in ShipmentTrackingService.SHIPMENT_STATUSES:
        return jsonify({'error': '无效的状态值'}), 400
    
    shipments = ShipmentTrackingService.get_shipments_by_status(status)
    return jsonify(shipments)

@main.route('/api/shipment/hospital/<int:hospital_id>')
def get_hospital_shipments(hospital_id):
    status = request.args.get('status')
    shipments, error = ShipmentTrackingService.get_shipments_by_hospital(hospital_id, status=status)
    
    if shipments is None:
        return jsonify({'error': error}), 400
    
    return jsonify(shipments)

@main.route('/api/shipment/dashboard')
def get_shipment_dashboard():
    overview = ShipmentTrackingService.get_dashboard_overview()
    return jsonify(overview)

@main.route('/api/shipment/<int:shipment_id>/simulate', methods=['POST'])
def simulate_shipment_progress(shipment_id):
    events, error = ShipmentTrackingService.simulate_shipment_progress(shipment_id)
    
    if events is None:
        return jsonify({'error': error}), 400
    
    return jsonify({
        'message': '模拟运输进度完成',
        'events': events
    })

@main.route('/api/knowledge/search')
def search_knowledge():
    query = request.args.get('q', '').strip()
    category = request.args.get('category')
    limit = request.args.get('limit', 10, type=int)
    
    if not query:
        return jsonify({'error': '缺少搜索关键词'}), 400
    
    results = KnowledgeBaseService.search_knowledge(query, category=category, limit=limit)
    return jsonify({
        'query': query,
        'total': len(results),
        'results': results
    })

@main.route('/api/knowledge/qa', methods=['POST'])
def intelligent_qa():
    data = request.get_json()
    if not data or 'question' not in data:
        return jsonify({'error': '缺少问题内容'}), 400
    
    result = KnowledgeBaseService.intelligent_qa(data['question'], context=data.get('context'))
    return jsonify(result)

@main.route('/api/knowledge/category/<string:category>')
def get_knowledge_by_category(category):
    if category not in KnowledgeBaseService.CATEGORIES:
        return jsonify({'error': '无效的分类'}), 400
    
    limit = request.args.get('limit', 20, type=int)
    knowledge_list = KnowledgeBaseService.get_knowledge_by_category(category, limit=limit)
    
    return jsonify({
        'category': category,
        'category_name': KnowledgeBaseService.CATEGORIES.get(category),
        'total': len(knowledge_list),
        'knowledge': knowledge_list
    })

@main.route('/api/knowledge/<int:knowledge_id>')
def get_knowledge_detail(knowledge_id):
    detail = KnowledgeBaseService.get_knowledge_by_id(knowledge_id)
    if not detail:
        return jsonify({'error': '知识条目不存在'}), 404
    return jsonify(detail)

@main.route('/api/knowledge/statistics')
def get_knowledge_statistics():
    stats = KnowledgeBaseService.get_statistics()
    return jsonify(stats)

@main.route('/api/knowledge', methods=['POST'])
def add_knowledge():
    data = request.get_json()
    required_fields = ['category', 'title', 'question', 'answer']
    if not all(field in data for field in required_fields):
        return jsonify({'error': '缺少必要字段'}), 400
    
    if data['category'] not in KnowledgeBaseService.CATEGORIES:
        return jsonify({'error': '无效的分类'}), 400
    
    knowledge, error = KnowledgeBaseService.add_knowledge(data)
    if not knowledge:
        return jsonify({'error': error}), 400
    
    return jsonify({
        'message': '知识添加成功',
        'knowledge_id': knowledge.id,
        'title': knowledge.title
    }), 201

@main.route('/api/knowledge/init', methods=['POST'])
def init_default_knowledge():
    count = KnowledgeBaseService.init_default_knowledge()
    return jsonify({
        'message': f'初始化完成，添加了 {count} 条知识',
        'added_count': count
    })
