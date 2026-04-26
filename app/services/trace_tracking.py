from datetime import datetime, timedelta
import json
from app import db
from app.models import UserLocationTrace, TraceMatchRecord, User, Alert

class TraceTrackingService:
    RISK_LEVELS = {
        'high': '高风险',
        'medium': '中风险',
        'low': '低风险'
    }
    
    TIME_THRESHOLD_MINUTES = 15
    DISTANCE_THRESHOLD_METERS = 800
    
    @staticmethod
    def add_user_trace(user_id, trace_data):
        """
        添加上报的活动轨迹
        """
        user = User.query.get(user_id)
        if not user:
            return None, '用户不存在'
        
        start_time = trace_data.get('start_time')
        if isinstance(start_time, str):
            start_time = datetime.fromisoformat(start_time)
        
        end_time = trace_data.get('end_time')
        if isinstance(end_time, str):
            end_time = datetime.fromisoformat(end_time)
        
        if not start_time or not end_time:
            return None, '缺少时间信息'
        
        if end_time <= start_time:
            return None, '结束时间必须晚于开始时间'
        
        stay_duration = int((end_time - start_time).total_seconds() / 60)
        
        trace = UserLocationTrace(
            user_id=user_id,
            location_name=trace_data.get('location_name'),
            address=trace_data.get('address'),
            latitude=trace_data['latitude'],
            longitude=trace_data['longitude'],
            start_time=start_time,
            end_time=end_time,
            stay_duration_minutes=stay_duration,
            is_confirmed_case=trace_data.get('is_confirmed_case', False)
        )
        db.session.add(trace)
        db.session.commit()
        
        return trace, None
    
    @staticmethod
    def trace_back_and_match(confirmed_trace_id, search_days=14):
        """
        轨迹回溯匹配 - 根据确诊患者轨迹查找时空交集人员
        """
        confirmed_trace = UserLocationTrace.query.get(confirmed_trace_id)
        if not confirmed_trace:
            return None, '轨迹不存在'
        
        if not confirmed_trace.is_confirmed_case:
            confirmed_trace.is_confirmed_case = True
            db.session.commit()
        
        search_start = confirmed_trace.start_time - timedelta(days=search_days)
        search_end = confirmed_trace.end_time + timedelta(hours=2)
        
        potential_traces = UserLocationTrace.query.filter(
            UserLocationTrace.user_id != confirmed_trace.user_id,
            UserLocationTrace.end_time >= search_start,
            UserLocationTrace.start_time <= search_end
        ).all()
        
        matches = []
        for trace in potential_traces:
            existing = TraceMatchRecord.query.filter_by(
                source_trace_id=confirmed_trace.id,
                matched_user_id=trace.user_id,
                matched_trace_id=trace.id
            ).first()
            
            if existing:
                matches.append(existing)
                continue
            
            match_result = TraceTrackingService._check_spacetime_overlap(
                confirmed_trace, trace
            )
            if match_result:
                match_record = TraceTrackingService._create_match_record(
                    confirmed_trace, trace, match_result
                )
                if match_record:
                    matches.append(match_record)
                    
                    if match_record.risk_level in ['high', 'medium'] and not match_record.notification_sent:
                        TraceTrackingService._send_contact_notification(
                            trace.user_id, confirmed_trace, match_record
                        )
        
        return matches, None
    
    @staticmethod
    def _check_spacetime_overlap(trace1, trace2):
        """
        检查两个轨迹是否存在时空交集
        返回: 匹配结果字典，无交集返回None
        """
        overlap_start = max(trace1.start_time, trace2.start_time)
        overlap_end = min(trace1.end_time, trace2.end_time)
        
        if overlap_end <= overlap_start:
            return None
        
        overlap_duration = int((overlap_end - overlap_start).total_seconds() / 60)
        
        distance = TraceTrackingService._calculate_distance(
            trace1.latitude, trace1.longitude,
            trace2.latitude, trace2.longitude
        )
        
        risk_level = TraceTrackingService._determine_risk_level(
            overlap_duration, distance
        )
        
        return {
            'overlap_start': overlap_start,
            'overlap_end': overlap_end,
            'overlap_duration': overlap_duration,
            'distance': distance,
            'risk_level': risk_level
        }
    
    @staticmethod
    def _calculate_distance(lat1, lon1, lat2, lon2):
        """
        使用Haversine公式计算两点之间的距离（米）
        """
        import math
        
        R = 6371000
        
        lat1_rad = math.radians(lat1)
        lon1_rad = math.radians(lon1)
        lat2_rad = math.radians(lat2)
        lon2_rad = math.radians(lon2)
        
        dlat = lat2_rad - lat1_rad
        dlon = lon2_rad - lon1_rad
        
        a = math.sin(dlat/2) * math.sin(dlat/2) + \
            math.cos(lat1_rad) * math.cos(lat2_rad) * \
            math.sin(dlon/2) * math.sin(dlon/2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        
        distance = R * c
        return distance
    
    @staticmethod
    def _determine_risk_level(overlap_duration, distance):
        """
        根据时间重叠和距离确定风险等级
        
        高风险：距离<500米 且 时间重叠>30分钟
        中风险：距离<800米 且 时间重叠>15分钟
        低风险：其他存在交集的情况
        """
        if distance < 500 and overlap_duration > 30:
            return 'high'
        elif distance < 800 and overlap_duration > 15:
            return 'medium'
        elif distance < 1000 and overlap_duration > 5:
            return 'low'
        
        return 'low'
    
    @staticmethod
    def _create_match_record(confirmed_trace, matched_trace, match_result):
        """
        创建轨迹匹配记录
        """
        existing = TraceMatchRecord.query.filter_by(
            source_trace_id=confirmed_trace.id,
            matched_user_id=matched_trace.user_id,
            matched_trace_id=matched_trace.id
        ).first()
        
        if existing:
            return existing
        
        match_record = TraceMatchRecord(
            source_trace_id=confirmed_trace.id,
            matched_user_id=matched_trace.user_id,
            matched_trace_id=matched_trace.id,
            overlap_start_time=match_result['overlap_start'],
            overlap_end_time=match_result['overlap_end'],
            overlap_duration_minutes=match_result['overlap_duration'],
            distance_meters=match_result['distance'],
            risk_level=match_result['risk_level']
        )
        db.session.add(match_record)
        db.session.commit()
        
        return match_record
    
    @staticmethod
    def _send_contact_notification(user_id, confirmed_trace, match_record):
        """
        发送密接者通知
        """
        user = User.query.get(user_id)
        if not user:
            return False
        
        risk_name = TraceTrackingService.RISK_LEVELS.get(
            match_record.risk_level, match_record.risk_level
        )
        
        message = f"""【防疫预警】尊敬的{user.name}，根据疫情防控大数据分析，您与确诊病例存在时空交集风险。

风险等级：{risk_name}
交集时间：{match_record.overlap_start_time.strftime('%Y-%m-%d %H:%M')} - {match_record.overlap_end_time.strftime('%Y-%m-%d %H:%M')}
交集地点：{confirmed_trace.location_name or confirmed_trace.address}
重叠时长：约{match_record.overlap_duration_minutes}分钟

请您立即：
1. 进行自我隔离，避免与他人接触
2. 尽快进行新冠核酸检测
3. 主动向社区或疾控中心报备
4. 密切关注自身健康状况，如有发热、咳嗽等症状及时就医

感谢您的配合！"""
        
        alert = Alert(
            alert_type=f'trace_match_{match_record.risk_level}',
            target_id=user_id,
            message=message
        )
        db.session.add(alert)
        db.session.commit()
        
        match_record.notification_sent = True
        match_record.notification_time = datetime.utcnow()
        db.session.commit()
        
        return True
    
    @staticmethod
    def get_user_traces(user_id, days=30):
        """
        获取用户的活动轨迹
        """
        start_date = datetime.utcnow() - timedelta(days=days)
        
        traces = UserLocationTrace.query.filter_by(
            user_id=user_id
        ).filter(
            UserLocationTrace.start_time >= start_date
        ).order_by(
            UserLocationTrace.start_time.desc()
        ).all()
        
        result = []
        for trace in traces:
            result.append({
                'id': trace.id,
                'location_name': trace.location_name,
                'address': trace.address,
                'latitude': trace.latitude,
                'longitude': trace.longitude,
                'start_time': trace.start_time.isoformat(),
                'end_time': trace.end_time.isoformat(),
                'stay_duration_minutes': trace.stay_duration_minutes,
                'is_confirmed_case': trace.is_confirmed_case
            })
        
        return result
    
    @staticmethod
    def get_user_matches(user_id, risk_level=None):
        """
        获取用户的轨迹匹配记录（作为密接者）
        """
        query = TraceMatchRecord.query.filter_by(
            matched_user_id=user_id
        )
        
        if risk_level:
            query = query.filter_by(risk_level=risk_level)
        
        matches = query.order_by(
            TraceMatchRecord.created_at.desc()
        ).all()
        
        result = []
        for match in matches:
            result.append({
                'id': match.id,
                'risk_level': match.risk_level,
                'risk_level_name': TraceTrackingService.RISK_LEVELS.get(match.risk_level),
                'overlap_start_time': match.overlap_start_time.isoformat(),
                'overlap_end_time': match.overlap_end_time.isoformat(),
                'overlap_duration_minutes': match.overlap_duration_minutes,
                'distance_meters': round(match.distance_meters, 2) if match.distance_meters else None,
                'notification_sent': match.notification_sent,
                'notification_time': match.notification_time.isoformat() if match.notification_time else None,
                'location_name': match.source_trace.location_name if match.source_trace else None
            })
        
        return result
    
    @staticmethod
    def batch_trace_confirmed_cases(user_ids, days=14):
        """
        批量回溯确诊用户的轨迹
        """
        all_matches = []
        
        for user_id in user_ids:
            user_traces = UserLocationTrace.query.filter_by(
                user_id=user_id
            ).filter(
                UserLocationTrace.start_time >= datetime.utcnow() - timedelta(days=days)
            ).all()
            
            for trace in user_traces:
                matches, _ = TraceTrackingService.trace_back_and_match(trace.id, days)
                if matches:
                    all_matches.extend(matches)
        
        return all_matches
    
    @staticmethod
    def get_trace_statistics(days=7):
        """
        获取轨迹统计信息
        """
        from sqlalchemy import func
        
        start_date = datetime.utcnow() - timedelta(days=days)
        
        total_traces = UserLocationTrace.query.filter(
            UserLocationTrace.created_at >= start_date
        ).count()
        
        confirmed_traces = UserLocationTrace.query.filter(
            UserLocationTrace.is_confirmed_case == True,
            UserLocationTrace.created_at >= start_date
        ).count()
        
        match_stats = db.session.query(
            TraceMatchRecord.risk_level,
            func.count(TraceMatchRecord.id).label('count')
        ).filter(
            TraceMatchRecord.created_at >= start_date
        ).group_by(TraceMatchRecord.risk_level).all()
        
        stats = {'high': 0, 'medium': 0, 'low': 0}
        for row in match_stats:
            stats[row.risk_level] = row.count
        
        return {
            'total_traces': total_traces,
            'confirmed_traces': confirmed_traces,
            'match_statistics': stats,
            'period_days': days,
            'update_time': datetime.utcnow().isoformat()
        }
