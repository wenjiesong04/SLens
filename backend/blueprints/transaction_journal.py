from flask import Blueprint, request, jsonify
from exts import db
from datetime import datetime
from sqlalchemy import desc
import json

transaction_journal_bp = Blueprint('transaction_journal', __name__, url_prefix='/slens/transaction_journal')

@transaction_journal_bp.route('/<int:user_id>', methods=['GET'])
def get_transaction_records(user_id):
    """获取用户的操作记录"""
    try:
        # 延迟导入避免循环导入
        from models import TransactionJournalModel
        
        # 暂时移除登录检查，直接返回数据
        # 在实际应用中，这里应该验证用户身份
        
        # 获取查询参数
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        action_filter = request.args.get('action', None)
        entity_type_filter = request.args.get('entity_type', None)
        
        # 构建查询
        query = TransactionJournalModel.query.filter_by(user_id=user_id)
        
        if action_filter:
            query = query.filter_by(action=action_filter)
        
        if entity_type_filter:
            query = query.filter_by(entity_type=entity_type_filter)
        
        # 按时间倒序排列
        query = query.order_by(desc(TransactionJournalModel.timestamp))
        
        # 分页
        pagination = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        records = []
        for record in pagination.items:
            records.append({
                'id': record.id,
                'action': record.action,
                'entity_type': record.entity_type,
                'entity_id': record.entity_id,
                'entity_name': record.entity_name,
                'details': record.details,
                'timestamp': record.timestamp.isoformat(),
                'file_size': record.file_size,
                'file_type': record.file_type,
                'ip_address': record.ip_address,
                'user_agent': record.user_agent
            })
        
        return jsonify({
            'code': 200,
            'message': 'Success',
            'data': records,
            'pagination': {
                'page': pagination.page,
                'per_page': pagination.per_page,
                'total': pagination.total,
                'pages': pagination.pages,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev
            }
        })
        
    except Exception as e:
        return jsonify({'code': 500, 'message': f'Error: {str(e)}'}), 500

@transaction_journal_bp.route('/<int:record_id>', methods=['DELETE'])
def delete_transaction_record(record_id):
    """删除单条操作记录"""
    try:
        # 延迟导入避免循环导入
        from models import TransactionJournalModel
        record = TransactionJournalModel.query.get_or_404(record_id)
        
        # 暂时移除用户权限检查
        # if current_user.id != record.user_id:
        #     return jsonify({'code': 403, 'message': 'Access denied'}), 403
        
        db.session.delete(record)
        db.session.commit()
        
        return jsonify({'code': 200, 'message': 'Record deleted successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'Error: {str(e)}'}), 500

@transaction_journal_bp.route('/clear/<int:user_id>', methods=['DELETE'])
def clear_all_transaction_records(user_id):
    """清空用户的所有操作记录"""
    try:
        # 延迟导入避免循环导入
        from models import TransactionJournalModel
        
        # 暂时移除用户权限检查
        # if current_user.id != user_id:
        #     return jsonify({'code': 403, 'message': 'Access denied'}), 403
        
        # 删除用户的所有记录
        TransactionJournalModel.query.filter_by(user_id=user_id).delete()
        db.session.commit()
        
        return jsonify({'code': 200, 'message': 'All records cleared successfully'})
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'Error: {str(e)}'}), 500

@transaction_journal_bp.route('/log', methods=['POST'])
def log_transaction():
    """记录操作日志"""
    try:
        # 延迟导入避免循环导入
        from models import TransactionJournalModel
        
        data = request.get_json()
        
        # 验证必需字段
        required_fields = ['action', 'entity_type']
        for field in required_fields:
            if field not in data:
                return jsonify({'code': 400, 'message': f'Missing required field: {field}'}), 400
        
        # 创建新记录
        record = TransactionJournalModel(
            user_id=data.get('user_id', 1),  # 暂时使用默认用户ID
            action=data['action'],
            entity_type=data['entity_type'],
            entity_id=data.get('entity_id'),
            entity_name=data.get('entity_name'),
            details=data.get('details'),
            file_size=data.get('file_size'),
            file_type=data.get('file_type'),
            ip_address=data.get('ip_address'),
            user_agent=data.get('user_agent')
        )
        
        db.session.add(record)
        db.session.commit()
        
        return jsonify({
            'code': 201,
            'message': 'Transaction logged successfully',
            'data': {
                'id': record.id,
                'timestamp': record.timestamp.isoformat()
            }
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'code': 500, 'message': f'Error: {str(e)}'}), 500

# 工具函数：记录操作日志
def log_user_action(user_id, action, entity_type, entity_id=None, entity_name=None, 
                   details=None, file_size=None, file_type=None, 
                   ip_address=None, user_agent=None):
    """记录用户操作的辅助函数"""
    try:
        # 延迟导入避免循环导入
        from models import TransactionJournalModel
        
        record = TransactionJournalModel(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            entity_name=entity_name,
            details=details,
            file_size=file_size,
            file_type=file_type,
            ip_address=ip_address,
            user_agent=user_agent
        )
        
        db.session.add(record)
        db.session.commit()
        return True
    except Exception as e:
        db.session.rollback()
        print(f"Error logging transaction: {str(e)}")
        return False
