from datetime import datetime
import json
import re
from app import db
from app.models import KnowledgeBase

class KnowledgeBaseService:
    CATEGORIES = {
        'isolation_policy': '隔离政策',
        'testing_guide': '核酸检测',
        'vaccination_guide': '疫苗接种',
        'symptom_guide': '症状识别',
        'prevention_guide': '防护指南',
        'hospital_info': '医疗机构',
        'other': '其他'
    }
    
    @staticmethod
    def add_knowledge(knowledge_data):
        """
        添加知识库条目
        """
        required_fields = ['category', 'title', 'question', 'answer']
        if not all(field in knowledge_data for field in required_fields):
            return None, '缺少必要字段'
        
        knowledge = KnowledgeBase(
            category=knowledge_data['category'],
            title=knowledge_data['title'],
            question=knowledge_data['question'],
            answer=knowledge_data['answer'],
            keywords=knowledge_data.get('keywords'),
            priority=knowledge_data.get('priority', 0)
        )
        db.session.add(knowledge)
        db.session.commit()
        
        return knowledge, None
    
    @staticmethod
    def update_knowledge(knowledge_id, knowledge_data):
        """
        更新知识库条目
        """
        knowledge = KnowledgeBase.query.get(knowledge_id)
        if not knowledge:
            return None, '知识条目不存在'
        
        if 'category' in knowledge_data:
            knowledge.category = knowledge_data['category']
        if 'title' in knowledge_data:
            knowledge.title = knowledge_data['title']
        if 'question' in knowledge_data:
            knowledge.question = knowledge_data['question']
        if 'answer' in knowledge_data:
            knowledge.answer = knowledge_data['answer']
        if 'keywords' in knowledge_data:
            knowledge.keywords = knowledge_data['keywords']
        if 'priority' in knowledge_data:
            knowledge.priority = knowledge_data['priority']
        if 'is_active' in knowledge_data:
            knowledge.is_active = knowledge_data['is_active']
        
        db.session.commit()
        return knowledge, None
    
    @staticmethod
    def delete_knowledge(knowledge_id):
        """
        删除知识库条目
        """
        knowledge = KnowledgeBase.query.get(knowledge_id)
        if not knowledge:
            return False, '知识条目不存在'
        
        db.session.delete(knowledge)
        db.session.commit()
        return True, '删除成功'
    
    @staticmethod
    def search_knowledge(query, category=None, limit=10):
        """
        搜索知识库
        """
        query = query.strip()
        if not query:
            return []
        
        query_lower = query.lower()
        query_words = KnowledgeBaseService._split_words(query)
        
        query_builder = KnowledgeBase.query.filter_by(is_active=True)
        
        if category:
            query_builder = query_builder.filter_by(category=category)
        
        all_knowledge = query_builder.all()
        
        scored_results = []
        for knowledge in all_knowledge:
            score = KnowledgeBaseService._calculate_relevance_score(
                knowledge, query, query_lower, query_words
            )
            if score > 0:
                scored_results.append((knowledge, score))
        
        scored_results.sort(key=lambda x: (-x[1], -x[0].priority))
        
        results = []
        for knowledge, score in scored_results[:limit]:
            results.append({
                'id': knowledge.id,
                'category': knowledge.category,
                'category_name': KnowledgeBaseService.CATEGORIES.get(knowledge.category, knowledge.category),
                'title': knowledge.title,
                'question': knowledge.question,
                'answer': knowledge.answer,
                'keywords': knowledge.keywords,
                'priority': knowledge.priority,
                'relevance_score': score,
                'view_count': knowledge.view_count
            })
        
        return results
    
    @staticmethod
    def _split_words(text):
        """
        简单的分词处理
        """
        words = []
        
        chinese_pattern = re.findall(r'[\u4e00-\u9fa5]{2,}', text)
        words.extend(chinese_pattern)
        
        english_pattern = re.findall(r'[a-zA-Z]{2,}', text)
        words.extend([w.lower() for w in english_pattern])
        
        single_chinese = re.findall(r'[\u4e00-\u9fa5]', text)
        words.extend(single_chinese)
        
        return list(set(words))
    
    @staticmethod
    def _calculate_relevance_score(knowledge, query, query_lower, query_words):
        """
        计算相关度分数
        """
        score = 0
        
        if query_lower in knowledge.title.lower():
            score += 50
        
        if query_lower in knowledge.question.lower():
            score += 40
        
        if query_lower in knowledge.answer.lower():
            score += 20
        
        if knowledge.keywords:
            keywords = [k.strip().lower() for k in knowledge.keywords.split(',')]
            for word in query_words:
                if word in keywords:
                    score += 15
        
        for word in query_words:
            word_count = 0
            if word in knowledge.title:
                word_count += 1
            if word in knowledge.question:
                word_count += 1
            if word in knowledge.answer:
                word_count += 1
            score += word_count * 3
        
        return score
    
    @staticmethod
    def get_knowledge_by_id(knowledge_id, increment_view=True):
        """
        获取知识详情
        """
        knowledge = KnowledgeBase.query.get(knowledge_id)
        if not knowledge:
            return None
        
        if increment_view:
            knowledge.view_count += 1
            db.session.commit()
        
        return {
            'id': knowledge.id,
            'category': knowledge.category,
            'category_name': KnowledgeBaseService.CATEGORIES.get(knowledge.category, knowledge.category),
            'title': knowledge.title,
            'question': knowledge.question,
            'answer': knowledge.answer,
            'keywords': knowledge.keywords,
            'priority': knowledge.priority,
            'is_active': knowledge.is_active,
            'view_count': knowledge.view_count,
            'created_at': knowledge.created_at.isoformat(),
            'updated_at': knowledge.updated_at.isoformat()
        }
    
    @staticmethod
    def get_knowledge_by_category(category, limit=20):
        """
        按分类获取知识
        """
        knowledge_list = KnowledgeBase.query.filter_by(
            category=category,
            is_active=True
        ).order_by(
            KnowledgeBase.priority.desc(),
            KnowledgeBase.view_count.desc()
        ).limit(limit).all()
        
        results = []
        for knowledge in knowledge_list:
            results.append({
                'id': knowledge.id,
                'category': knowledge.category,
                'category_name': KnowledgeBaseService.CATEGORIES.get(knowledge.category, knowledge.category),
                'title': knowledge.title,
                'question': knowledge.question,
                'answer': knowledge.answer,
                'keywords': knowledge.keywords,
                'priority': knowledge.priority,
                'view_count': knowledge.view_count
            })
        
        return results
    
    @staticmethod
    def intelligent_qa(user_question, context=None):
        """
        智能问答接口
        """
        answers = KnowledgeBaseService.search_knowledge(user_question, limit=5)
        
        if not answers:
            return {
                'matched': False,
                'message': '抱歉，我暂时无法回答您的问题。请尝试使用其他关键词，或联系客服获取帮助。',
                'suggestions': [
                    '请尝试使用更简洁的关键词',
                    '查看隔离政策相关知识',
                    '查看核酸检测相关知识',
                    '查看疫苗接种相关知识'
                ]
            }
        
        best_answer = answers[0]
        
        related_questions = []
        for ans in answers[1:4]:
            related_questions.append({
                'id': ans['id'],
                'title': ans['title'],
                'question': ans['question']
            })
        
        return {
            'matched': True,
            'best_match': {
                'id': best_answer['id'],
                'category': best_answer['category'],
                'category_name': best_answer['category_name'],
                'title': best_answer['title'],
                'question': best_answer['question'],
                'answer': best_answer['answer'],
                'relevance_score': best_answer['relevance_score']
            },
            'related_questions': related_questions,
            'total_matches': len(answers)
        }
    
    @staticmethod
    def get_statistics():
        """
        获取知识库统计
        """
        from sqlalchemy import func
        
        category_stats = db.session.query(
            KnowledgeBase.category,
            func.count(KnowledgeBase.id).label('count'),
            func.sum(KnowledgeBase.view_count).label('total_views')
        ).filter_by(is_active=True).group_by(KnowledgeBase.category).all()
        
        total = KnowledgeBase.query.filter_by(is_active=True).count()
        total_views = db.session.query(func.sum(KnowledgeBase.view_count)).scalar() or 0
        
        stats = {}
        for row in category_stats:
            stats[row.category] = {
                'count': row.count,
                'total_views': row.total_views or 0,
                'category_name': KnowledgeBaseService.CATEGORIES.get(row.category, row.category)
            }
        
        for cat in KnowledgeBaseService.CATEGORIES:
            if cat not in stats:
                stats[cat] = {
                    'count': 0,
                    'total_views': 0,
                    'category_name': KnowledgeBaseService.CATEGORIES[cat]
                }
        
        return {
            'category_statistics': stats,
            'total_knowledge': total,
            'total_views': total_views,
            'categories': KnowledgeBaseService.CATEGORIES,
            'update_time': datetime.utcnow().isoformat()
        }
    
    @staticmethod
    def init_default_knowledge():
        """
        初始化默认知识库数据
        """
        default_knowledge = [
            {
                'category': 'isolation_policy',
                'title': '确诊病例隔离政策',
                'question': '确诊新冠后需要隔离多久？',
                'answer': '根据最新防疫政策，确诊新冠患者需要进行居家隔离或集中隔离。一般来说：\n\n1. 轻型病例：居家隔离7天，第6、7天连续2次核酸检测Ct值≥35解除隔离\n2. 普通型及以上：需住院治疗，出院标准为体温恢复正常3天以上、呼吸道症状明显好转、肺部影像学显示急性渗出性病变明显改善、连续两次核酸检测阴性\n3. 解除隔离后仍需进行3天的健康监测\n\n具体隔离时间请以当地疾控中心要求为准。',
                'keywords': '隔离,确诊,居家隔离,集中隔离,隔离时间',
                'priority': 10
            },
            {
                'category': 'isolation_policy',
                'title': '密接者隔离要求',
                'question': '密切接触者需要隔离多久？',
                'answer': '密切接触者的隔离管理要求：\n\n1. 集中隔离医学观察：5天\n2. 居家健康监测：3天\n3. 核酸检测安排：第1、2、3、5天各开展一次核酸检测\n4. 管理期限自末次暴露后算起\n\n在集中隔离期间如出现发热、干咳等症状，应立即转定点医院排查。',
                'keywords': '密接,密切接触者,隔离要求,集中隔离,居家监测',
                'priority': 9
            },
            {
                'category': 'testing_guide',
                'title': '核酸检测注意事项',
                'question': '做核酸检测前需要注意什么？',
                'answer': '核酸检测前的注意事项：\n\n1. 采样前2小时尽量避免进食\n2. 采样前30分钟不应吸烟、喝酒、咀嚼口香糖等\n3. 检测者需要正确佩戴口罩，检测前取下口罩，检测后立即戴好\n4. 等候时保持1米以上安全距离\n5. 临检时减少吞咽动作，不做清嗓子动作\n6. 采集口咽拭子时头后仰，张口发出"啊"音\n7. 采样后立即离开采集地点，避免在采集地点周围吐痰、呕吐\n\n如有既往鼻部手术史、血液病、咽喉疾病或服用抗凝药等，请提前告知采样人员。',
                'keywords': '核酸检测,注意事项,采样前,采样后,口罩',
                'priority': 10
            },
            {
                'category': 'testing_guide',
                'title': '核酸检测结果解读',
                'question': '核酸检测阳性和阴性是什么意思？',
                'answer': '核酸检测结果解读：\n\n【阳性结果】\n表示检测到新冠病毒核酸，提示存在病毒感染。\n- 需立即向社区或疾控中心报备\n- 配合隔离或治疗安排\n- 做好个人防护，避免传染他人\n\n【阴性结果】\n表示未检测到新冠病毒核酸。\n- 单次阴性不能完全排除感染可能\n- 如有流行病学史或临床症状，需多次检测\n- 潜伏期内可能检测不出病毒\n\n【Ct值解读】\n- Ct值<35：通常认为阳性\n- Ct值≥35：一般认为阴性或病毒载量低\n\n具体请以检测机构报告和医生诊断为准。',
                'keywords': '核酸结果,阳性,阴性,Ct值,解读',
                'priority': 8
            },
            {
                'category': 'vaccination_guide',
                'title': '疫苗接种禁忌症',
                'question': '哪些人不能接种新冠疫苗？',
                'answer': '新冠疫苗接种禁忌症：\n\n【绝对禁忌症】\n1. 对疫苗的活性成分、任何一种非活性成分、生产工艺中使用的物质过敏者\n2. 以前接种同类疫苗时出现过敏者\n3. 既往发生过疫苗严重过敏反应者（如急性过敏反应、血管神经性水肿、呼吸困难等）\n4. 患有未控制的癫痫和其他严重神经系统疾病者\n5. 正在发热者，或患急性疾病，或慢性疾病的急性发作期，或未控制的严重慢性病患者\n6. 妊娠期妇女\n\n【相对禁忌症】\n1. 过敏体质者需谨慎\n2. 慢性疾病稳定期可接种\n3. 月经期可接种\n\n接种前请如实告知医生健康状况，由医生评估是否适合接种。',
                'keywords': '禁忌症,不能接种,过敏,慢性病,怀孕',
                'priority': 10
            },
            {
                'category': 'vaccination_guide',
                'title': '疫苗接种后注意事项',
                'question': '打了新冠疫苗后需要注意什么？',
                'answer': '新冠疫苗接种后注意事项：\n\n【接种后现场留观】\n1. 需在接种现场留观30分钟\n2. 如出现不适立即告知医护人员\n3. 止血棉签丢入医疗垃圾桶或黄色医疗废物垃圾袋中\n\n【日常护理】\n1. 接种部位保持干燥，24小时内不要洗澡\n2. 多休息，多饮水\n3. 清淡饮食，避免辛辣刺激食物\n4. 避免剧烈运动\n\n【可能的不良反应】\n- 常见：接种部位疼痛、红肿、硬结，发热、乏力、头痛等\n- 一般1-3天自行缓解\n- 如持续发热或严重不适，请及时就医\n\n【后续接种】\n- 按时完成后续剂次接种\n- 如出现严重过敏反应，后续剂次禁止接种',
                'keywords': '接种后,注意事项,留观,不良反应,后续接种',
                'priority': 9
            },
            {
                'category': 'symptom_guide',
                'title': '新冠常见症状识别',
                'question': '感染新冠有哪些症状？',
                'answer': '新冠病毒感染的常见症状：\n\n【轻型病例常见症状】\n1. 发热：体温37.3°C以上，可持续1-7天\n2. 咳嗽：干咳为主，可伴有少量咳痰\n3. 乏力：全身无力，精神不振\n4. 咽痛咽干：咽部不适，咽干、咽痛\n5. 肌肉酸痛：全身肌肉酸痛、关节痛\n6. 嗅觉味觉减退或丧失\n7. 鼻塞流涕、头痛、腹泻等\n\n【重症预警症状】\n出现以下情况请立即就医：\n1. 持续高热超过3天\n2. 呼吸急促（静息状态下呼吸频率≥30次/分）\n3. 胸闷胸痛、呼吸困难\n4. 意识模糊、精神萎靡\n5. 皮肤或口唇紫绀\n6. 血氧饱和度降低\n\n老年人、有基础疾病者、孕产妇需特别关注。',
                'keywords': '症状,发热,咳嗽,乏力,咽痛,重症',
                'priority': 10
            },
            {
                'category': 'symptom_guide',
                'title': '新冠与感冒的区别',
                'question': '怎么区分新冠和普通感冒？',
                'answer': '新冠病毒感染与普通感冒的区别：\n\n【病因不同】\n- 新冠：新型冠状病毒感染\n- 感冒：多种病毒（鼻病毒、腺病毒等）或细菌感染\n\n【症状区别】\n| 症状 | 新冠 | 普通感冒 |\n|------|------|----------|\n| 发热 | 常见，多为中高热 | 少见或低热 |\n| 咳嗽 | 干咳为主 | 有痰或干咳 |\n| 乏力 | 明显 | 轻微 |\n| 嗅觉味觉 | 可能丧失 | 一般正常 |\n| 呼吸困难 | 重症可能出现 | 一般无 |\n\n【病程特点】\n- 新冠：潜伏期1-14天，多为3-7天\n- 感冒：潜伏期1-3天，病程较短\n\n【诊断方法】\n- 新冠：核酸检测或抗原检测阳性\n- 感冒：一般根据临床症状判断\n\n如有疑虑，建议进行新冠抗原或核酸检测。',
                'keywords': '感冒,区别,普通感冒,流感,症状对比',
                'priority': 8
            },
            {
                'category': 'prevention_guide',
                'title': '日常防护指南',
                'question': '日常生活中如何预防新冠？',
                'answer': '日常预防新冠的要点：\n\n【个人防护】\n1. 科学佩戴口罩：公共场所、密闭空间、乘坐公共交通时佩戴\n2. 勤洗手：七步洗手法，至少20秒\n3. 常通风：每日开窗通风2-3次，每次30分钟\n4. 少聚集：保持1米以上社交距离\n5. 注意咳嗽礼仪：用纸巾或手肘遮挡\n\n【环境消毒】\n1. 高频接触部位（门把手、开关、手机等）定期消毒\n2. 餐具可煮沸消毒15分钟\n3. 衣物被褥勤洗晒\n\n【健康监测】\n1. 自我健康监测，出现发热、咳嗽等症状及时就医\n2. 符合条件者及时接种疫苗\n3. 老年人、慢性病患者减少外出\n\n【出行防护】\n1. 出行前了解目的地疫情情况\n2. 旅途中做好个人防护\n3. 返程后做好健康监测\n\n坚持做好个人防护，既是保护自己，也是保护他人。',
                'keywords': '防护,预防,口罩,洗手,通风,消毒',
                'priority': 10
            },
            {
                'category': 'prevention_guide',
                'title': '口罩正确佩戴方法',
                'question': '如何正确佩戴口罩？',
                'answer': '口罩正确佩戴方法：\n\n【选择合适口罩】\n- 一般场所：医用外科口罩或一次性医用口罩\n- 高风险场所：N95/KN95级别的防护口罩\n\n【佩戴步骤】\n1. 洗手：佩戴前用肥皂或免洗消毒液洗手\n2. 检查：检查口罩有效期及外包装是否完好\n3. 分辨：分清口罩正反面（深色朝外，浅色朝内；有金属条的是上方）\n4. 佩戴：\n   - 将口罩罩住鼻、口、下巴\n   - 将双手指尖沿鼻梁金属条，由中间至两边，慢慢向内按压，直至紧贴鼻梁\n   - 适当调整口罩，使口罩与面部完全贴合\n\n【注意事项】\n1. 佩戴期间避免触摸口罩\n2. 口罩潮湿、污染或破损时立即更换\n3. 一次性口罩不建议重复使用\n4. 摘下口罩时：不要触碰口罩外侧，抓住耳绳取下，丢入垃圾桶，然后洗手\n\n正确佩戴口罩是预防呼吸道传染病的重要措施。',
                'keywords': '口罩,佩戴方法,N95,医用外科口罩,正确佩戴',
                'priority': 9
            }
        ]
        
        added_count = 0
        for data in default_knowledge:
            existing = KnowledgeBase.query.filter_by(
                category=data['category'],
                title=data['title']
            ).first()
            
            if not existing:
                knowledge = KnowledgeBase(
                    category=data['category'],
                    title=data['title'],
                    question=data['question'],
                    answer=data['answer'],
                    keywords=data['keywords'],
                    priority=data['priority']
                )
                db.session.add(knowledge)
                added_count += 1
        
        db.session.commit()
        return added_count
