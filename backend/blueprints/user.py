# 用于授权
from flask import Blueprint, render_template, jsonify, redirect, url_for, session, flash, current_app
from exts import mail, db
from flask_mail import Message
from flask import request
import string, random
from models import EmailCaptchaModel, UserModel
from .forms import RegisterForm, LoginForm
from werkzeug.security import generate_password_hash, check_password_hash
from sqlite3 import IntegrityError
from datetime import datetime
bp = Blueprint('user', __name__, url_prefix='/slens/user')

@bp.route('/login', methods=['POST'])
def login():
    if request.method == "POST":
        # 支持JSON和表单数据
        if request.is_json:
            data = request.get_json()
            form = LoginForm(data=data)
        else:
            form = LoginForm(request.form)
        
        if form.validate():
            email = form.email.data
            password = form.password.data
            user = UserModel.query.filter_by(email=email).first()
            if not user:
                return jsonify({"code": 400, "message": "Email not registered!", "data": None})
            # 验证密码
            if check_password_hash(user.password, password):
                session["user_id"] = user.id
                return jsonify({
                    "code": 200, 
                    "message": "Login successful!", 
                    "data": {
                        "id": user.id,
                        "user_id": user.id,
                        "username": user.username,
                        "email": user.email,
                        "balance_count": user.balance_count,
                        "permissions": user.permissions
                    }
                })
            else:
                return jsonify({"code": 400, "message": "Incorrect email or password!", "data": None})
        else:
            # 返回验证错误
            errors = {}
            for field, field_errors in form.errors.items():
                errors[field] = field_errors[0] if field_errors else "Validation error"
            return jsonify({"code": 400, "message": "Form validation failed!", "data": errors})



@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("")
    
    try:
        print(f"[Register] Request method: {request.method}")
        print(f"[Register] Request content type: {request.content_type}")
        print(f"[Register] Request is_json: {request.is_json}")
        
        # 支持JSON和表单数据
        if request.is_json:
            data = request.get_json()
            print(f"[Register] JSON data: {data}")
            form = RegisterForm(data=data)
        else:
            form_data = request.form
            print(f"[Register] Form data: {form_data}")
            form = RegisterForm(form_data)
        
        print(f"[Register] Form validation: {form.validate()}")
        if not form.validate():
            print(f"[Register] Form errors: {form.errors}")
    except Exception as e:
        print(f"[Register] Error in form processing: {str(e)}")
        return jsonify({"code": 500, "message": f"Form processing error: {str(e)}", "data": None})
    
    if form.validate():
        # 验证验证码
        captcha = form.captcha.data
        email = form.email.data
        
        # 查询数据库中的验证码
        email_captcha = EmailCaptchaModel.query.filter_by(email=email).first()
        
        if not email_captcha:
            return jsonify({"code": 400, "message": "Please get verification code first!", "data": None})
        
        if email_captcha.captcha != captcha:
            return jsonify({"code": 400, "message": "Verification code is incorrect!", "data": None})
        
        # 验证码过期检查
        if email_captcha.is_expired:
            return jsonify({"code": 400, "message": "Verification code has expired!", "data": None})
        
        try:
            user = UserModel(
                email=form.email.data,
                username=form.username.data,
                password=generate_password_hash(form.password.data)
            )
            db.session.add(user)
            
            # 删除已使用的验证码
            db.session.delete(email_captcha)
            db.session.commit()
            
            return jsonify({"code": 200, "message": "Registration successful!", "data": None})
        except IntegrityError as e:
            db.session.rollback()
            print(f"IntegrityError during registration: {str(e)}")
            return jsonify({"code": 400, "message": "Email or username already registered.", "data": None})
        except Exception as e:
            db.session.rollback()
            print(f"Unexpected error during registration: {str(e)}")
            return jsonify({"code": 500, "message": f"Registration failed: {str(e)}", "data": None})
    
    # 返回验证错误
    errors = {}
    for field, field_errors in form.errors.items():
        errors[field] = field_errors[0] if field_errors else "Validation error"
    
    return jsonify({"code": 400, "message": "Form validation failed!", "data": errors})


@bp.route("/captcha/email", methods=['GET', 'POST'])
def get_email_captcha():
    email = request.args.get('email')
    name = request.args.get('name')
    if name is None:
        name = "user"
    
    if not email:
        return jsonify({"code": 400, "message": "Email is required!", "data": None})
    
    try:
        source = (string.digits + string.ascii_letters) * 6
        captcha = "".join(random.sample(source, 6))

        # 删除旧的验证码
        EmailCaptchaModel.query.filter_by(email=email).delete()

        # 获取邮件配置
        sender = current_app.config.get('MAIL_DEFAULT_SENDER')
        mail_server = current_app.config.get('MAIL_SERVER')
        mail_username = current_app.config.get('MAIL_USERNAME')
        mail_password = current_app.config.get('MAIL_PASSWORD')
        
        print(f"邮件配置检查:")
        print(f"  MAIL_SERVER: {mail_server}")
        print(f"  MAIL_USERNAME: {mail_username}")
        print(f"  MAIL_PASSWORD: {'***' if mail_password else 'None'}")
        print(f"  MAIL_DEFAULT_SENDER: {sender}")
        
        if not sender:
            return jsonify({"code": 500, "message": "Mail sender not configured. Please check MAIL_DEFAULT_SENDER in .env file.", "data": None})
        
        if not mail_username or not mail_password:
            return jsonify({"code": 500, "message": "Mail credentials not configured. Please check MAIL_USERNAME and MAIL_PASSWORD in .env file.", "data": None})
        
        message = Message(subject="SLens register Captcha: ", recipients=[email],
                          sender=sender,
                          body=f"Hello, {name}!\n\n"
                               f"Welcome to SLens!\n\n"
                               f"Thanks for registering for an account, you can enter this code to it: \n\n\n"
                               f"{captcha}\n\n\n"
                               f"If you weren't trying to register in, then you don't need to take any action.\n\n")
        
        # 发送邮件
        mail.send(message)
        
        # 保存验证码到数据库
        email_captcha = EmailCaptchaModel(email=email, captcha=captcha)
        db.session.add(email_captcha)
        db.session.commit()
        
        return jsonify({"code": 200, "message": "Verification code sent successfully!", "data": None})
        
    except Exception as e:
        db.session.rollback()
        print(f"邮件发送错误: {str(e)}")
        return jsonify({"code": 500, "message": f"Failed to send verification code: {str(e)}", "data": None})

@bp.route('/balance', methods=['GET'])
def get_balance():
    """Return user's balance_count and permissions by query param user_id.
    Expected front-end request: GET /slens/user/balance?user_id=123
    Response shape: { code: 200, data: { balance_count: int, permissions: int } }
    """
    user_id = request.args.get('user_id', type=int)
    if not user_id:
        return jsonify({"code": 400, "message": "user_id required", "data": None}), 400

    user = UserModel.query.get(user_id)
    if not user:
        return jsonify({"code": 404, "message": "user not found", "data": None}), 404

    # 若模型字段可能为 None，提供安全的默认值
    balance = user.balance_count if getattr(user, 'balance_count', None) is not None else 0
    permissions = user.permissions if getattr(user, 'permissions', None) is not None else 0

    return jsonify({
        "code": 200,
        "message": "ok",
        "data": {
            "balance_count": balance,
            "permissions": permissions
        }
    }), 200

# 用户点数每日重置逻辑 (待实现)
def reset_daily_points(user):
    """在不存在 last_reset_time 字段或为 None 时保持兼容，避免 500。"""
    try:
        last_reset = getattr(user, 'last_reset_time', None)
        # 如果没有该字段，直接跳过；如果为 None，按需重置
        if not last_reset or last_reset.date() != datetime.now().date():
            # 若 balance_count 为空，初始化为 500；否则按需求重置
            if getattr(user, 'balance_count', None) is None:
                user.balance_count = 500
            else:
                user.balance_count = user.balance_count
            if hasattr(user, 'last_reset_time'):
                user.last_reset_time = datetime.now()
            db.session.commit()
    except Exception:
        # 容错：任何异常都不影响接口主流程
        pass
