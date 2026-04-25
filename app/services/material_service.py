from datetime import datetime
from flask import current_app
from sqlalchemy import func
from app import db
from app.models import Material, Hospital, RestockRequest

class MaterialService:
    MATERIAL_TYPES = {
        'mask': '口罩',
        'protective_suit': '防护服',
        'glove': '手套',
        'goggle': '护目镜'
    }
    
    @staticmethod
    def get_all_materials(hospital_id=None):
        query = Material.query
        
        if hospital_id:
            query = query.filter_by(hospital_id=hospital_id)
        
        return query.all()
    
    @staticmethod
    def get_material_statistics():
        from app.models import Region
        
        results = db.session.query(
            Material.material_type,
            func.sum(Material.quantity).label('total_quantity'),
            func.count(Material.id).filter(Material.quantity < Material.threshold).label('low_stock_count')
        ).group_by(Material.material_type).all()
        
        statistics = []
        for row in results:
            stats = {
                'material_type': row.material_type,
                'material_name': MaterialService.MATERIAL_TYPES.get(row.material_type, row.material_type),
                'total_quantity': row.total_quantity or 0,
                'low_stock_count': row.low_stock_count or 0,
                'average_threshold': MaterialService._get_average_threshold(row.material_type)
            }
            statistics.append(stats)
        
        return statistics
    
    @staticmethod
    def _get_average_threshold(material_type):
        config_thresholds = current_app.config.get('MATERIAL_THRESHOLDS', {})
        return config_thresholds.get(material_type, 1000)
    
    @staticmethod
    def update_stock(material_id, quantity_change, reason=None):
        material = Material.query.get(material_id)
        if not material:
            return None, "物资不存在"
        
        material.quantity += quantity_change
        if quantity_change > 0:
            material.last_restocked = datetime.utcnow()
        
        db.session.commit()
        
        if material.quantity < material.threshold:
            MaterialService._create_restock_request_if_needed(material)
        
        return material, "库存更新成功"
    
    @staticmethod
    def add_material(hospital_id, material_type, name, quantity=0, unit='个', threshold=None):
        if threshold is None:
            config_thresholds = current_app.config.get('MATERIAL_THRESHOLDS', {})
            threshold = config_thresholds.get(material_type, 1000)
        
        existing = Material.query.filter_by(
            hospital_id=hospital_id,
            material_type=material_type
        ).first()
        
        if existing:
            return existing, "该类型物资已存在"
        
        material = Material(
            hospital_id=hospital_id,
            material_type=material_type,
            name=name,
            quantity=quantity,
            unit=unit,
            threshold=threshold
        )
        db.session.add(material)
        db.session.commit()
        
        if quantity < threshold:
            MaterialService._create_restock_request_if_needed(material)
        
        return material, "物资添加成功"
    
    @staticmethod
    def _create_restock_request_if_needed(material):
        existing = RestockRequest.query.filter_by(
            material_id=material.id,
            status='pending'
        ).first()
        
        if existing:
            return existing
        
        quantity_needed = material.threshold - material.quantity
        if quantity_needed <= 0:
            return None
        
        request = RestockRequest(
            material_id=material.id,
            quantity_needed=quantity_needed,
            reason=f"库存低于阈值（当前：{material.quantity}，阈值：{material.threshold}）"
        )
        db.session.add(request)
        db.session.commit()
        
        return request
    
    @staticmethod
    def get_restock_requests(status=None):
        query = RestockRequest.query
        
        if status:
            query = query.filter_by(status=status)
        
        return query.order_by(RestockRequest.request_date.desc()).all()
    
    @staticmethod
    def process_restock_request(request_id, status='completed'):
        request = RestockRequest.query.get(request_id)
        if not request:
            return None, "补货申请不存在"
        
        if request.status != 'pending':
            return None, "该申请已处理"
        
        request.status = status
        if status == 'completed':
            request.completed_date = datetime.utcnow()
        
        db.session.commit()
        return request, "申请处理完成"
    
    @staticmethod
    def get_low_stock_alerts():
        results = db.session.query(
            Material, Hospital
        ).join(Hospital).filter(
            Material.quantity < Material.threshold
        ).all()
        
        alerts = []
        for material, hospital in results:
            alerts.append({
                'material_id': material.id,
                'material_name': material.name,
                'material_type': material.material_type,
                'hospital_id': hospital.id,
                'hospital_name': hospital.name,
                'current_quantity': material.quantity,
                'threshold': material.threshold,
                'deficit': material.threshold - material.quantity,
                'unit': material.unit
            })
        
        return alerts
    
    @staticmethod
    def get_dashboard_overview():
        from sqlalchemy import func
        
        material_stats = db.session.query(
            Material.material_type,
            func.sum(Material.quantity).label('total'),
            func.count(Material.id).filter(Material.quantity < Material.threshold).label('low_stock')
        ).group_by(Material.material_type).all()
        
        pending_requests = RestockRequest.query.filter_by(status='pending').count()
        
        overview = {
            'materials': [],
            'pending_requests': pending_requests,
            'update_time': datetime.utcnow().isoformat()
        }
        
        for row in material_stats:
            overview['materials'].append({
                'type': row.material_type,
                'name': MaterialService.MATERIAL_TYPES.get(row.material_type, row.material_type),
                'total': row.total or 0,
                'low_stock': row.low_stock or 0
            })
        
        return overview
    
    @staticmethod
    def get_hospital_materials(hospital_id):
        return Material.query.filter_by(hospital_id=hospital_id).all()
