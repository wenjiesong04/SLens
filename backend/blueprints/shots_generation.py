# backend/blueprints/shots_generation.py
from flask import Blueprint, request, jsonify
from exts import db
from .transaction_journal import log_user_action
# 导入服务模块
from services.shots_generation_service import (
    generate_shots_from_qwen, 
    generate_image_from_wanx, 
    generate_image_from_base64,
    generate_image_from_url,
    batch_generate_storyboard_images,
    resolve_image_size,
    phrase_for_shot_type,
    build_image_prompt
)

bp = Blueprint("shots", __name__)

def get_current_user_id():
    """从请求头获取用户ID"""
    return int(request.headers.get("X-User-Id", "1"))

def check_user_balance_and_permissions(user_id: int, cost: int = 100):
    """
    检查用户点数和权限
    
    Args:
        user_id: 用户ID
        cost: 消耗的点数
    
    Returns:
        tuple: (is_allowed, user, error_message)
    """
    # 延迟导入避免循环导入
    from models import UserModel
    user = UserModel.query.get(user_id)
    if not user:
        return False, None, "User not found"
    
    # 超级用户权限检查
    if user.permissions == 1:
        return True, user, None
    
    # 普通用户点数检查
    if user.balance_count < cost:
        return False, user, f"Insufficient balance. Required: {cost}, Available: {user.balance_count}"
    
    return True, user, None

def deduct_user_balance(user_id: int, cost: int = 100):
    """
    扣除用户点数
    
    Args:
        user_id: 用户ID
        cost: 扣除的点数
    
    Returns:
        bool: 是否成功扣除
    """
    try:
        # 延迟导入避免循环导入
        from models import UserModel
        user = UserModel.query.get(user_id)
        if user and user.permissions != 1:  # 超级用户不扣除点数
            user.balance_count = max(0, user.balance_count - cost)
            db.session.commit()
        return True
    except Exception as e:
        db.session.rollback()
        print(f"Error deducting balance: {str(e)}")
        return False

@bp.route("/api/generate_shots", methods=["POST"])
def generate_shots():
    data = request.get_json(silent=True) or {}
    user_prompt = (data.get("prompt") or "").strip()
    if not user_prompt:
        return jsonify({"code": 400, "message": "Missing prompt", "data": None}), 400

    result = generate_shots_from_qwen(user_prompt)
    # 统一返回结构：code/message/data
    status = 200 if result.get("code", 500) in (200, 206) else 500
    return jsonify(result), status


@bp.route("/api/generate_storyboard_images", methods=["POST"])
def generate_storyboard_images():
    """
    生成故事板图像 - 完整的文生图流程
    1. 使用文本模型生成结构化JSON
    2. 使用图像模型生成对应的图像
    """
    import traceback
    import logging
    import json
    
    # 设置日志
    logger = logging.getLogger(__name__)
    
    try:
        # 获取用户ID
        user_id = get_current_user_id()
        print(f"🔍 DEBUG: Processing request for user {user_id}")
        
        # 解析请求数据
        data = request.get_json(silent=True) or {}
        user_prompt = (data.get("prompt") or "").strip()
        generation_settings = data.get("generation_settings", {})
        requested_images = generation_settings.get("images", 1)  # 获取用户请求的图像数量
        
        # 调试信息
        print(f"🔍 DEBUG: Received request - prompt: {user_prompt[:50]}..., requested_images: {requested_images}")
        print(f"🔍 DEBUG: Generation settings: {generation_settings}")
        
        if not user_prompt:
            print("❌ ERROR: Missing prompt")
            return jsonify({"code": 400, "message": "Missing prompt", "data": None}), 400
        
        # 检查用户权限和点数
        print(f"🔍 DEBUG: Checking user balance and permissions for user {user_id}")
        is_allowed, user, error_msg = check_user_balance_and_permissions(user_id, 100)
        if not is_allowed:
            print(f"❌ ERROR: User permission denied - {error_msg}")
            return jsonify({"code": 403, "message": error_msg, "data": None}), 403
        
        # 检查API密钥
        from services.shots_generation_service import API_KEY
        if not API_KEY:
            print("❌ ERROR: DASHSCOPE_API_KEY is not set")
            return jsonify({"code": 500, "message": "API key not configured", "data": None}), 500
        
        # 第一步：使用文本模型生成结构化JSON
        print(f"🔍 DEBUG: Calling Qwen API for text generation...")
        shots_result = generate_shots_from_qwen(user_prompt, requested_images)
        print(f"🔍 DEBUG: Qwen result: {shots_result}")
        
        if shots_result.get("code") != 200:
            print(f"❌ ERROR: Qwen API failed - {shots_result}")
            return jsonify(shots_result), 500
        
        shots_data = shots_result.get("data", [])
        print(f"🔍 DEBUG: Shots data length: {len(shots_data) if shots_data else 0}")
        if not shots_data or not isinstance(shots_data, list):
            print(f"❌ ERROR: Invalid shots data - {shots_data}")
            return jsonify({"code": 500, "message": "Invalid shots data", "data": None}), 500
        
        # 限制shot数量为用户请求的数量
        shots_data = shots_data[:requested_images]
        print(f"🔍 DEBUG: Final shots_data length: {len(shots_data)}")
        
        # 第二步：为每个shot生成图像
        print(f"🔍 DEBUG: Starting batch image generation...")
        batch_result = batch_generate_storyboard_images(shots_data, generation_settings)
        print(f"🔍 DEBUG: Batch result: {batch_result}")
        
        generated_images = []
        for result in batch_result["results"]:
            print(f"🔍 DEBUG: Processing result: {result}")
            # 检查是否有错误
            if "error" in result:
                print(f"⚠️ WARNING: Shot {result.get('shot_no')} failed: {result.get('error')}")
                # 为失败的shot创建占位符
                generated_images.append({
                    "shot_no": result.get("shot_no"),
                    "image_url": None,
                    "shot_data": next((shot for shot in shots_data if shot.get("shot_no") == result.get("shot_no")), {}),
                    "prompt": result.get("prompt"),
                    "size": result.get("size"),
                    "error": result.get("error")
                })
            else:
                generated_images.append({
                    "shot_no": result.get("shot_no"),
                    "image_url": result.get("url"),
                    "shot_data": next((shot for shot in shots_data if shot.get("shot_no") == result.get("shot_no")), {}),
                    "prompt": result.get("prompt"),
                    "size": result.get("size")
                })
        
        print(f"🔍 DEBUG: Generated images structure: {generated_images}")
        
        # 记录失败的情况
        if batch_result["errors"]:
            print(f"⚠️ WARNING: Failed to generate {len(batch_result['errors'])} images:")
            for error in batch_result["errors"]:
                print(f"  Shot {error.get('shot_no')}: {error.get('error')}")
        
        # 扣除用户点数
        if generated_images:
            print(f"🔍 DEBUG: Deducting balance for user {user_id}")
            deduct_success = deduct_user_balance(user_id, 100)
            if not deduct_success:
                print(f"⚠️ WARNING: Failed to deduct balance for user {user_id}")
            
            # 记录交易日志
            try:
                log_user_action(
                    user_id=user_id,
                    action="generate_storyboard",
                    entity_type="storyboard",
                    entity_name=f"Storyboard with {len(generated_images)} images",
                    details=f"Generated {len(generated_images)} storyboard images from prompt: {user_prompt[:100]}..."
                )
                print(f"🔍 DEBUG: Transaction logged successfully")
            except Exception as log_error:
                print(f"⚠️ WARNING: Failed to log transaction: {log_error}")
        
        # 构建消息
        success_msg = f"Successfully generated {batch_result['ok']} storyboard images!"
        if batch_result['failed'] > 0:
            success_msg += f" Failed: {batch_result['failed']}"
        
        # 检查是否使用了降级服务
        if batch_result.get('fallback_mode', False):
            print("⚠️ WARNING: Using fallback service with placeholder images")
            success_msg = f"Image generation service temporarily unavailable. Showing storyboard structure with placeholder images."
        
        print(f"✅ SUCCESS: {success_msg}")
        
        # 构建返回数据
        response_data = {
            "generated_images": generated_images,
            "total_images": len(generated_images),
            "successful": batch_result["ok"],
            "failed": batch_result["failed"],
            "errors": batch_result["errors"],
            "shots_data": shots_data
        }
        
        print(f"🔍 DEBUG: Final response data structure:")
        print(f"🔍 DEBUG: {json.dumps(response_data, indent=2, ensure_ascii=False)}")
        
        return jsonify({
            "code": 200,
            "message": success_msg,
            "data": response_data
        }), 200
        
    except Exception as e:
        print(f"❌ CRITICAL ERROR in generate_storyboard_images:")
        print(f"Error type: {type(e).__name__}")
        print(f"Error message: {str(e)}")
        print(f"Traceback:")
        traceback.print_exc()
        
        # 记录到日志
        logger.exception("Critical error in generate_storyboard_images")
        
        return jsonify({"code": 500, "message": f"Internal server error: {str(e)}", "data": None}), 500


@bp.route("/api/test_api_key", methods=["GET"])
def test_api_key():
    """测试API密钥和模型访问权限"""
    import traceback
    
    try:
        from services.shots_generation_service import API_KEY, DASHSCOPE_IMAGE_URL
        import requests
        
        print(f"🔍 DEBUG: Testing API key...")
        print(f"🔍 DEBUG: API_KEY exists: {bool(API_KEY)}")
        print(f"🔍 DEBUG: API_KEY length: {len(API_KEY) if API_KEY else 0}")
        
        if not API_KEY:
            print("❌ ERROR: API_KEY not found")
            return jsonify({"code": 500, "message": "API_KEY not found", "data": None})
        
        # 测试简单的API调用
        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": "wan2.2-t2i-plus",
            "input": {
                "prompt": "test",
                "size": "512*512",
                "n": 1
            }
        }
        
        print(f"🔍 DEBUG: Making test API call to {DASHSCOPE_IMAGE_URL}")
        resp = requests.post(DASHSCOPE_IMAGE_URL, headers=headers, json=data, timeout=30)  # 30秒超时
        
        print(f"🔍 DEBUG: API response status: {resp.status_code}")
        print(f"🔍 DEBUG: API response headers: {dict(resp.headers)}")
        
        return jsonify({
            "code": 200,
            "message": f"API test completed. Status: {resp.status_code}",
            "data": {
                "status_code": resp.status_code,
                "response": resp.text[:500] if resp.text else "No response body",
                "api_key_configured": bool(API_KEY),
                "api_key_length": len(API_KEY) if API_KEY else 0
            }
        })
        
    except Exception as e:
        print(f"❌ ERROR: API test failed")
        print(f"Error type: {type(e).__name__}")
        print(f"Error message: {str(e)}")
        print(f"Traceback:")
        traceback.print_exc()
        
        return jsonify({
            "code": 500,
            "message": f"API test failed: {str(e)}",
            "data": {
                "error_type": type(e).__name__,
                "error_message": str(e),
                "api_key_configured": bool(API_KEY) if 'API_KEY' in locals() else False
            }
        })

@bp.route("/api/generate_single_image", methods=["POST"])
def generate_single_image():
    """
    生成单张图像
    """
    try:
        # 获取用户ID
        user_id = get_current_user_id()
        
        # 解析请求数据
        data = request.get_json(silent=True) or {}
        prompt = (data.get("prompt") or "").strip()
        style = data.get("style", "Storyboard sketch, grayscale")
        shot_type = data.get("shot_type", "MS")
        camera_angle = data.get("camera_angle", "Eye-level")
        image_orientation = data.get("image_orientation", "landscape")  # 添加图像方向参数
        
        if not prompt:
            return jsonify({"code": 400, "message": "Missing prompt", "data": None}), 400
        
        # 检查用户权限和点数
        is_allowed, user, error_msg = check_user_balance_and_permissions(user_id, 100)
        if not is_allowed:
            return jsonify({"code": 403, "message": error_msg, "data": None}), 403
        
        # 生成图像
        image_result = generate_image_from_wanx(
            prompt=prompt,
            style=style,
            shot_type=shot_type,
            camera_angle=camera_angle,
            image_orientation=image_orientation,
            gen_settings=data  # 传入生成设置
        )
        
        if image_result.get("code") == 200:
            # 扣除用户点数
            deduct_success = deduct_user_balance(user_id, 100)
            if not deduct_success:
                print(f"Failed to deduct balance for user {user_id}")
            
            # 记录交易日志
            log_user_action(
                user_id=user_id,
                action="generate_image",
                entity_type="image",
                entity_name="Single image generation",
                details=f"Generated single image from prompt: {prompt[:100]}..."
            )
            
            return jsonify({
                "code": 200,
                "message": "Image generated successfully",
                "data": image_result.get("data")
            }), 200
        else:
            return jsonify(image_result), 500
            
    except Exception as e:
        return jsonify({"code": 500, "message": f"Internal server error: {str(e)}", "data": None}), 500