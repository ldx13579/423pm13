from datetime import datetime, timedelta
import json
import uuid
from app import db
from app.models import MaterialShipment, ShipmentTrackingEvent, RestockRequest, Material, Hospital

class ShipmentTrackingService:
    SHIPMENT_STATUSES = {
        'pending': '待发货',
        'shipped': '已发货',
        'in_transit': '运输中',
        'out_for_delivery': '派送中',
        'delivered': '已签收',
        'delayed': '延误',
        'cancelled': '已取消'
    }
    
    EVENT_TYPES = {
        'created': '订单创建',
        'shipped': '货物发出',
        'departed': '离开始发地',
        'arrived': '到达中转站',
        'out_for_delivery': '开始派送',
        'delivered': '已签收',
        'delayed': '运输延误',
        'exception': '异常事件'
    }
    
    @staticmethod
    def create_shipment(restock_request_id, shipment_data):
        """
        创建物资运输单
        """
        request = RestockRequest.query.get(restock_request_id)
        if not request:
            return None, '补货申请不存在'
        
        material = request.material
        if not material:
            return None, '物资信息不存在'
        
        shipment_number = ShipmentTrackingService._generate_shipment_number()
        
        shipment = MaterialShipment(
            restock_request_id=restock_request_id,
            shipment_number=shipment_number,
            carrier=shipment_data.get('carrier', '防疫物资专用运输'),
            origin=shipment_data.get('origin', '防疫物资储备中心'),
            destination=material.hospital.name if material.hospital else shipment_data.get('destination'),
            material_type=material.material_type,
            material_name=material.name,
            quantity=shipment_data.get('quantity', request.quantity_needed),
            unit=material.unit,
            status='pending',
            estimated_arrival=shipment_data.get('estimated_arrival')
        )
        db.session.add(shipment)
        db.session.commit()
        
        event = ShipmentTrackingEvent(
            shipment_id=shipment.id,
            event_type='created',
            location=shipment.origin,
            description=f'运输单已创建，单号：{shipment_number}'
        )
        db.session.add(event)
        db.session.commit()
        
        return shipment, None
    
    @staticmethod
    def _generate_shipment_number():
        """
        生成唯一运单号
        格式: FY + 日期(8位) + UUID短码(8位)
        确保数据库中唯一
        """
        prefix = 'FY' + datetime.now().strftime('%Y%m%d')
        
        max_attempts = 10
        for _ in range(max_attempts):
            short_uuid = uuid.uuid4().hex[:8].upper()
            shipment_number = prefix + short_uuid
            
            existing = MaterialShipment.query.filter_by(
                shipment_number=shipment_number
            ).first()
            
            if not existing:
                return shipment_number
        
        timestamp = datetime.now().strftime('%H%M%S')
        return prefix + timestamp + uuid.uuid4().hex[:4].upper()
    
    @staticmethod
    def update_shipment_status(shipment_id, status, location=None, description=None):
        """
        更新运输状态
        """
        shipment = MaterialShipment.query.get(shipment_id)
        if not shipment:
            return None, '运输单不存在'
        
        if status not in ShipmentTrackingService.SHIPMENT_STATUSES:
            return None, '无效的状态值'
        
        shipment.status = status
        
        if status == 'shipped':
            shipment.shipped_at = datetime.utcnow()
            event_type = 'shipped'
            event_description = description or '货物已发出'
        elif status == 'delivered':
            shipment.actual_arrival = datetime.utcnow()
            event_type = 'delivered'
            event_description = description or '货物已签收'
            
            if shipment.restock_request_id:
                request = RestockRequest.query.get(shipment.restock_request_id)
                if request and request.material:
                    from app.services.material_service import MaterialService
                    MaterialService.update_stock(
                        request.material.id,
                        shipment.quantity,
                        f'物资入库，运单号：{shipment.shipment_number}'
                    )
                    request.status = 'completed'
                    request.completed_date = datetime.utcnow()
                    db.session.commit()
        else:
            event_type = status if status in ShipmentTrackingService.EVENT_TYPES else 'exception'
            event_description = description or f'状态更新为：{ShipmentTrackingService.SHIPMENT_STATUSES.get(status)}'
        
        shipment.current_location = location or shipment.current_location
        db.session.commit()
        
        event = ShipmentTrackingEvent(
            shipment_id=shipment.id,
            event_type=event_type,
            location=location or shipment.current_location,
            description=event_description
        )
        db.session.add(event)
        db.session.commit()
        
        return shipment, None
    
    @staticmethod
    def add_tracking_event(shipment_id, event_type, location, description):
        """
        添加物流追踪事件
        """
        shipment = MaterialShipment.query.get(shipment_id)
        if not shipment:
            return None, '运输单不存在'
        
        event = ShipmentTrackingEvent(
            shipment_id=shipment_id,
            event_type=event_type,
            location=location,
            description=description
        )
        db.session.add(event)
        
        shipment.current_location = location
        db.session.commit()
        
        return event, None
    
    @staticmethod
    def get_shipment_detail(shipment_id):
        """
        获取运输单详情
        """
        shipment = MaterialShipment.query.get(shipment_id)
        if not shipment:
            return None
        
        events = ShipmentTrackingEvent.query.filter_by(
            shipment_id=shipment_id
        ).order_by(ShipmentTrackingEvent.event_time.asc()).all()
        
        result = {
            'id': shipment.id,
            'shipment_number': shipment.shipment_number,
            'restock_request_id': shipment.restock_request_id,
            'carrier': shipment.carrier,
            'origin': shipment.origin,
            'destination': shipment.destination,
            'material_type': shipment.material_type,
            'material_name': shipment.material_name,
            'quantity': shipment.quantity,
            'unit': shipment.unit,
            'status': shipment.status,
            'status_name': ShipmentTrackingService.SHIPMENT_STATUSES.get(shipment.status),
            'current_location': shipment.current_location,
            'shipped_at': shipment.shipped_at.isoformat() if shipment.shipped_at else None,
            'estimated_arrival': shipment.estimated_arrival.isoformat() if shipment.estimated_arrival else None,
            'actual_arrival': shipment.actual_arrival.isoformat() if shipment.actual_arrival else None,
            'last_update': shipment.last_update.isoformat() if shipment.last_update else None,
            'tracking_events': []
        }
        
        for event in events:
            result['tracking_events'].append({
                'id': event.id,
                'event_type': event.event_type,
                'event_type_name': ShipmentTrackingService.EVENT_TYPES.get(event.event_type, event.event_type),
                'event_time': event.event_time.isoformat(),
                'location': event.location,
                'description': event.description
            })
        
        return result
    
    @staticmethod
    def get_shipments_by_hospital(hospital_id, status=None):
        """
        获取医院的物资运输单
        """
        hospital = Hospital.query.get(hospital_id)
        if not hospital:
            return None, '医院不存在'
        
        query = db.session.query(MaterialShipment).join(
            RestockRequest, MaterialShipment.restock_request_id == RestockRequest.id
        ).join(
            Material, RestockRequest.material_id == Material.id
        ).filter(Material.hospital_id == hospital_id)
        
        if status:
            query = query.filter(MaterialShipment.status == status)
        
        shipments = query.order_by(MaterialShipment.created_at.desc()).all()
        
        result = []
        for shipment in shipments:
            result.append({
                'id': shipment.id,
                'shipment_number': shipment.shipment_number,
                'material_name': shipment.material_name,
                'material_type': shipment.material_type,
                'quantity': shipment.quantity,
                'unit': shipment.unit,
                'status': shipment.status,
                'status_name': ShipmentTrackingService.SHIPMENT_STATUSES.get(shipment.status),
                'current_location': shipment.current_location,
                'shipped_at': shipment.shipped_at.isoformat() if shipment.shipped_at else None,
                'estimated_arrival': shipment.estimated_arrival.isoformat() if shipment.estimated_arrival else None,
                'created_at': shipment.created_at.isoformat()
            })
        
        return result, None
    
    @staticmethod
    def get_shipments_by_status(status):
        """
        按状态获取运输单
        """
        shipments = MaterialShipment.query.filter_by(
            status=status
        ).order_by(MaterialShipment.created_at.desc()).all()
        
        result = []
        for shipment in shipments:
            result.append({
                'id': shipment.id,
                'shipment_number': shipment.shipment_number,
                'destination': shipment.destination,
                'material_name': shipment.material_name,
                'quantity': shipment.quantity,
                'current_location': shipment.current_location,
                'estimated_arrival': shipment.estimated_arrival.isoformat() if shipment.estimated_arrival else None
            })
        
        return result
    
    @staticmethod
    def get_dashboard_overview():
        """
        获取物流看板概览
        """
        from sqlalchemy import func
        
        status_stats = db.session.query(
            MaterialShipment.status,
            func.count(MaterialShipment.id).label('count')
        ).group_by(MaterialShipment.status).all()
        
        stats = {}
        for status in ShipmentTrackingService.SHIPMENT_STATUSES:
            stats[status] = 0
        
        for row in status_stats:
            stats[row.status] = row.count
        
        today = datetime.utcnow().date()
        today_start = datetime.combine(today, datetime.min.time())
        today_end = datetime.combine(today, datetime.max.time())
        
        today_shipments = MaterialShipment.query.filter(
            MaterialShipment.created_at >= today_start,
            MaterialShipment.created_at <= today_end
        ).count()
        
        today_delivered = MaterialShipment.query.filter(
            MaterialShipment.actual_arrival >= today_start,
            MaterialShipment.actual_arrival <= today_end
        ).count()
        
        delayed_shipments = MaterialShipment.query.filter(
            MaterialShipment.status == 'in_transit',
            MaterialShipment.estimated_arrival < datetime.utcnow()
        ).all()
        
        delayed_count = len(delayed_shipments)
        
        return {
            'status_statistics': stats,
            'today_shipments': today_shipments,
            'today_delivered': today_delivered,
            'delayed_count': delayed_count,
            'update_time': datetime.utcnow().isoformat()
        }
    
    @staticmethod
    def simulate_shipment_progress(shipment_id):
        """
        模拟运输进度更新（用于测试）
        """
        shipment = MaterialShipment.query.get(shipment_id)
        if not shipment:
            return None, '运输单不存在'
        
        progress_events = [
            {'status': 'shipped', 'event_type': 'shipped', 'location': shipment.origin, 'description': '货物已从仓库发出'},
            {'status': 'in_transit', 'event_type': 'departed', 'location': '物流中心A', 'description': '已离开始发地物流中心'},
            {'status': 'in_transit', 'event_type': 'arrived', 'location': '中转站B', 'description': '到达区域中转站'},
            {'status': 'out_for_delivery', 'event_type': 'out_for_delivery', 'location': '配送点', 'description': '快递员正在派送中'},
            {'status': 'delivered', 'event_type': 'delivered', 'location': shipment.destination, 'description': '货物已成功签收'}
        ]
        
        events_added = []
        for progress in progress_events:
            shipment.status = progress['status']
            shipment.current_location = progress['location']
            
            if progress['status'] == 'shipped':
                shipment.shipped_at = datetime.utcnow()
            elif progress['status'] == 'delivered':
                shipment.actual_arrival = datetime.utcnow()
                
                if shipment.restock_request_id:
                    request = RestockRequest.query.get(shipment.restock_request_id)
                    if request and request.material:
                        from app.services.material_service import MaterialService
                        MaterialService.update_stock(
                            request.material.id,
                            shipment.quantity,
                            f'物资入库，运单号：{shipment.shipment_number}'
                        )
                        request.status = 'completed'
                        request.completed_date = datetime.utcnow()
            
            event = ShipmentTrackingEvent(
                shipment_id=shipment_id,
                event_type=progress['event_type'],
                location=progress['location'],
                description=progress['description']
            )
            db.session.add(event)
            events_added.append(progress)
        
        db.session.commit()
        
        return events_added, None
