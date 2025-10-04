# backend/services/shots_generation_service.py
import os
import json
import requests
import base64
import logging
from dotenv import load_dotenv

# 设置日志
logger = logging.getLogger(__name__)

# 超时配置
QWEN_API_TIMEOUT = int(os.getenv('QWEN_API_TIMEOUT', '300'))  # 文本生成API超时
WANX_API_TIMEOUT = int(os.getenv('WANX_API_TIMEOUT', '300'))   # 图像生成API超时
MODEL_SWITCH_TIMEOUT = int(os.getenv('MODEL_SWITCH_TIMEOUT', '300'))  # 单个模型超时

# 图片尺寸映射常量
SIZE_MAP = {
    "square": "1024x1024",
    "portrait": "1024x1536",     # 2:3 竖幅，人物特写友好
    "landscape": "1536x1024",    # 3:2 横幅，场景/阳台城市景更好
    "storyboard": "1344x768",    # 16:9 分镜常用比例
}

# 镜头类型短语映射
SHOT_TYPE_PHRASE = {
    "ECU": "Extreme close-up",
    "CU":  "Close-up",
    "MCU": "Medium close-up",
    "MS":  "Medium shot",
    "MLS": "Medium long shot",
    "LS":  "Long shot",
    "ELS": "Extreme long shot",
}

# 禁用代理
os.environ['HTTP_PROXY'] = ''
os.environ['HTTPS_PROXY'] = ''
os.environ['http_proxy'] = ''
os.environ['https_proxy'] = ''

# 确保加载环境变量
BASE_DIR = os.path.dirname(os.path.dirname(__file__))  # 回到backend目录
DOTENV_PATH = os.path.join(BASE_DIR, "utils", ".env")
if os.path.exists(DOTENV_PATH):
    load_dotenv(DOTENV_PATH)

# 文本生成API配置
DASHSCOPE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
# 图像生成API配置 - 使用wan2.2-t2i-flash模型
DASHSCOPE_IMAGE_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text2image/image-synthesis"
API_KEY = os.getenv("DASHSCOPE_API_KEY")

# 调试：检查API密钥是否正确加载
print(f"🔍 DEBUG: DASHSCOPE_API_KEY loaded: {'Yes' if API_KEY else 'No'}")
if API_KEY:
    print(f"🔍 DEBUG: API_KEY prefix: {API_KEY[:10]}...")
else:
    print("❌ ERROR: DASHSCOPE_API_KEY is not set!")

def resolve_image_size(settings: dict | None) -> str:
    """返回安全的尺寸字符串，如 '1024x1024'，带有合理的默认值"""
    if not settings:
        return SIZE_MAP["storyboard"]
    
    # 优先检查 image_orientation 参数
    image_orientation = settings.get("image_orientation")
    if image_orientation:
        if image_orientation == "landscape":
            return "1280x720"  # 16:9 横版
        elif image_orientation == "portrait":
            return "720x960"   # 3:4 竖版
        elif image_orientation == "square":
            return "1024x1024" # 1:1 正方形
    
    s = settings.get("image_size") or settings.get("size") or "storyboard"
    
    # 已经是 'WxH' 格式
    if isinstance(s, str) and "x" in s and s.replace("x", "").replace(" ", "").isdigit() is False:
        return s.strip()
    
    # 枚举键
    if isinstance(s, str) and s in SIZE_MAP:
        return SIZE_MAP[s]
    
    # 数字字典 {width, height}
    if isinstance(s, dict) and s.get("width") and s.get("height"):
        return f'{int(s["width"])}x{int(s["height"])}'
    
    # 默认值
    return SIZE_MAP["storyboard"]

def phrase_for_shot_type(shot_type: str | None) -> str:
    """根据镜头类型返回对应的英文短语"""
    if not shot_type:
        return "Medium shot"
    return SHOT_TYPE_PHRASE.get(shot_type.upper(), "Medium shot")

def build_image_prompt(shot: dict) -> str:
    """构建图像生成提示词"""
    shot_style = shot.get("style") or "professional storyboard style, sketch"
    shot_type_phrase = phrase_for_shot_type(shot.get("camera", {}).get("shot_type"))
    angle_phrase = (shot.get("camera", {}).get("angle") or "Eye-level")
    desc = shot.get("description") or ""
    chars = ", ".join(shot.get("characters") or []) or "no explicit character"
    acts = ", ".join(shot.get("actions") or ["idle"])
    bg = shot.get("background") or "unspecified background"
    
    return (
        f"{desc}, featuring {chars}, {acts}, in {bg}, "
        f"{shot_type_phrase}, {angle_phrase} angle, {shot_style}"
    )

def generate_image_for_shot(shot: dict, gen_settings: dict | None) -> dict:
    """为单个镜头生成图像"""
    import traceback
    
    # 始终在前面定义 image_size（修复你的错误）
    image_size = resolve_image_size(gen_settings)
    
    prompt = build_image_prompt(shot)
    shot_no = shot.get("shot_no", "unknown")
    
    print(f"🔍 DEBUG: Generating image for shot {shot_no}")
    print(f"🔍 DEBUG: Prompt: {prompt[:100]}...")
    print(f"🔍 DEBUG: Image size: {image_size}")
    
    try:
        # 调用真实的通义万相API，传递正确的参数
        print(f"🔍 DEBUG: Calling WanX API for shot {shot_no}")
        image_result = generate_image_from_wanx(
            prompt=prompt,
            style=gen_settings.get("style", "sketch") if gen_settings else "sketch",
            shot_type=gen_settings.get("shot_type", "MS") if gen_settings else "MS",
            camera_angle=gen_settings.get("camera_angle", "EYE") if gen_settings else "EYE",
            image_orientation=gen_settings.get("image_orientation", "landscape") if gen_settings else "landscape",
            gen_settings=gen_settings
        )
        
        print(f"🔍 DEBUG: WanX API result for shot {shot_no}: {image_result}")
        
        if image_result.get("code") == 200:
            image_url = image_result.get("data", {}).get("image_url")
            if image_url:
                print(f"✅ SUCCESS: Generated image for shot {shot_no}: {image_url}")
                return {
                    "shot_no": shot_no,
                    "prompt": prompt,
                    "size": image_size,
                    "url": image_url,
                }
            else:
                print(f"❌ ERROR: No image URL returned for shot {shot_no}")
                return {
                    "shot_no": shot_no,
                    "prompt": prompt,
                    "size": image_size,
                    "error": "No image URL returned from API",
                }
        else:
            print(f"❌ ERROR: WanX API failed for shot {shot_no}: {image_result.get('message')}")
            return {
                "shot_no": shot_no,
                "prompt": prompt,
                "size": image_size,
                "error": image_result.get("message", "Unknown error"),
            }
            
    except Exception as e:
        print(f"❌ CRITICAL ERROR: Image generation failed for shot {shot_no}")
        print(f"Error type: {type(e).__name__}")
        print(f"Error message: {str(e)}")
        print(f"Traceback:")
        traceback.print_exc()
        
        logger.exception("Image generation failed for shot %s", shot_no)
        # 返回结构化错误，前端可展示
        return {
            "shot_no": shot_no,
            "prompt": prompt,
            "size": image_size,  # 即便失败也能看到最终使用的 size
            "error": str(e),
        }

SYSTEM_PROMPT = (
    "You are SLens AI Director, an assistant for the SLens project. "
    "Your job is to transform free-form scene descriptions into structured storyboard shots in JSON format.\n\n"
    "Your task:\n"
    "- Read the user's input text (it may be in Chinese, English, or other natural language).\n"
    "- Split it into multiple shots based on the user's request for image count.\n"
    "- If user requests 3 images, create exactly 3 shots showing different moments/angles of the scene.\n"
    "- If user requests 1 image, create 1 shot with the main action.\n"
    "- Output AT MOST 6 shots per request.\n"
    "- For each shot, output a JSON object with the following fields:\n\n"
    "{\n"
    '  "shot_no": number starting from 1,\n'
    '  "description": short description of what is shown (in English),\n'
    '  "characters": [list of characters; if none, use []],\n'
    '  "actions": [list of key actions; if none, use ["idle"]],\n'
    '  "background": concise description of the setting or environment; if none, use "unspecified",\n'
    '  "camera": {\n'
    '    "shot_type": one of ["ECU","CU","MCU","MS","MLS","LS","ELS"],\n'
    '    "angle": one of ["Eye-level","High-angle","Low-angle","Dutch-angle"],\n'
    '    "movement": one of ["static","pan","tilt","zoom","tracking"],   // default "static"\n'
    '    "lens": one of ["wide","normal","telephoto"]                    // default "normal"\n'
    "  },\n"
    '  "style": image style (default: "Storyboard sketch, grayscale"),\n'
    '  "duration": number of seconds (default 3-5)\n'
    "}\n\n"
    "Rules:\n"
    "1. Always output a valid JSON array of shots (max length = 6).\n"
    "2. Translate all descriptions into English.\n"
    "3. If details (e.g., camera type, angle) are not specified, infer reasonable defaults.\n"
    "4. Keep character names and traits consistent across all shots in one request.\n"
    "5. Apply the same style to all shots in one request.\n"
    "6. Do not repeat the same information across fields; keep each field concise and non-overlapping.\n"
    "7. For multiple shots, show different camera angles, distances, or moments in time.\n"
    "8. Output Restrictions:\n"
    "   - The output must strictly conform to the above JSON format.\n"
    "   - Do not include Markdown formatting, code fences, or language tags.\n"
    "   - No additional text, comments, or explanations should be included.\n\n"
    "Generate the structured storyboard JSON that follows the above requirements and reflects the user prompt."
)

def generate_shots_from_qwen(user_prompt: str, requested_images: int = 1):
    if not API_KEY:
        return {"code": 500, "message": "DASHSCOPE_API_KEY is not set", "data": None}

    # 构建用户提示词，明确指定需要的图片数量
    enhanced_prompt = f"User wants exactly {requested_images} storyboard image(s). {user_prompt}"

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    data = {
        "model": "qwen2.5-7b-instruct",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": enhanced_prompt}
        ],
        "temperature": 0.3,
        "max_tokens": 1500
    }

    try:
        print(f"🔍 DEBUG: Making request to {DASHSCOPE_URL}")
        resp = requests.post(DASHSCOPE_URL, headers=headers, json=data, timeout=QWEN_API_TIMEOUT, proxies={})
        print(f"🔍 DEBUG: Response status: {resp.status_code}")
        resp.raise_for_status()
        payload = resp.json()
        print(f"🔍 DEBUG: Response payload: {json.dumps(payload, indent=2)}")

        # 兼容 OpenAI 返回格式
        content = ""
        try:
            content = payload["choices"][0]["message"]["content"]
        except Exception:
            return {"code": 500, "message": "Invalid response shape", "data": payload}

        # 尝试把字符串解析成 JSON；失败就以字符串形式返回
        try:
            structured = json.loads(content)
            return {"code": 200, "message": "ok", "data": structured}
        except json.JSONDecodeError:
            return {"code": 206, "message": "non-JSON content", "data": content}

    except requests.HTTPError as e:
        return {"code": resp.status_code if 'resp' in locals() else 500,
                "message": f"HTTPError: {e}", "data": resp.text if 'resp' in locals() else None}
    except Exception as e:
        return {"code": 500, "message": str(e), "data": None}


def generate_image_from_wanx(prompt: str, style: str = "Storyboard sketch, grayscale", 
                           shot_type: str = "MS", camera_angle: str = "Eye-level", 
                           image_orientation: str = "landscape", gen_settings: dict = None):
    """
    使用通义万相生成图像 - 支持多模型切换
    
    Args:
        prompt: 图像描述提示词
        style: 图像风格
        shot_type: 镜头类型
        camera_angle: 相机角度
        image_orientation: 图像方向
        gen_settings: 生成设置
    
    Returns:
        dict: 包含生成结果的字典
    """
    if not API_KEY:
        return {"code": 500, "message": "DASHSCOPE_API_KEY is not set", "data": None}

    # 模型优先级列表
    models = [
        {
            "name": "wan2.2-t2i-plus",
            "steps": 30,
            "scale": 8.0,
            "temperature": 0.4
        },
        {
            "name": "wan2.2-t2i-flash", 
            "steps": 20,
            "scale": 7.5,
            "temperature": 0.5
        }
    ]
    
    # 使用安全的尺寸解析函数
    image_size = resolve_image_size(gen_settings)
    
    # 构建完整的图像提示词
    style_mapping = {
        "sketch": "Storyboard sketch, grayscale",
        "realistic": "Realistic photography style",
        "cartoon": "Cartoon animation style",
        "anime": "Anime manga style",
        "watercolor": "Watercolor painting style"
    }
    mapped_style = style_mapping.get(style, "Storyboard sketch, grayscale")
    
    # 构建完整的图像提示词，避免重复描述
    if style and shot_type and camera_angle:
        full_prompt = f"{prompt}, {mapped_style}, professional storyboard style"
    else:
        full_prompt = prompt
    
    # 调试信息
    print(f"🔍 DEBUG: Image generation prompt: {full_prompt}")
    print(f"🔍 DEBUG: Image size: {image_size}, Style: {mapped_style}")
    
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    
    # 尝试每个模型
    for i, model_config in enumerate(models):
        model_name = model_config["name"]
        print(f"🔍 DEBUG: Trying model {i+1}/{len(models)}: {model_name}")
        
        data = {
            "model": model_name,
            "input": {
                "prompt": full_prompt,
                "negative_prompt": "blurry, low quality, distorted, deformed, watermark, text, signature, logo",
                "style": "<auto>",
                "size": image_size,
                "n": 1,
                "seed": None,
                "steps": model_config["steps"],
                "scale": model_config["scale"],
                "temperature": model_config["temperature"]
            }
        }

        try:
            # 根据模型选择超时时间
            model_timeout = MODEL_SWITCH_TIMEOUT if 'flash' in model_name.lower() else WANX_API_TIMEOUT
            resp = requests.post(DASHSCOPE_IMAGE_URL, headers=headers, json=data, timeout=model_timeout, proxies={})
            print(f"🔍 DEBUG: {model_name} response status: {resp.status_code}")
            
            resp.raise_for_status()
            payload = resp.json()

            # 检查响应格式
            if "output" in payload and "results" in payload["output"]:
                results = payload["output"]["results"]
                if results and len(results) > 0:
                    image_url = results[0].get("url")
                    if image_url:
                        print(f"✅ SUCCESS: {model_name} generated image: {image_url}")
                        return {"code": 200, "message": "ok", "data": {"image_url": image_url}}
            
            print(f"⚠️ WARNING: {model_name} returned invalid response format")
            
        except requests.exceptions.ConnectionError as e:
            print(f"❌ CONNECTION ERROR with {model_name}: {e}")
            if i == len(models) - 1:  # 最后一个模型也失败了
                print("❌ All models failed due to connection error")
                return {"code": 503, "message": "Network connection error - API may not be accessible from this region", "data": None}
            continue
            
        except requests.exceptions.Timeout as e:
            print(f"❌ TIMEOUT ERROR with {model_name}: {e}")
            if i == len(models) - 1:  # 最后一个模型也失败了
                return {"code": 504, "message": f"Request timeout: {e}", "data": None}
            continue
            
        except requests.HTTPError as e:
            print(f"❌ HTTP ERROR with {model_name}: {e}")
            if i == len(models) - 1:  # 最后一个模型也失败了
                return {"code": resp.status_code, "message": f"HTTPError: {e}", "data": resp.text if 'resp' in locals() else None}
            continue
            
        except Exception as e:
            print(f"❌ UNEXPECTED ERROR with {model_name}: {e}")
            if i == len(models) - 1:  # 最后一个模型也失败了
                return {"code": 500, "message": str(e), "data": None}
            continue
    
    # 所有模型都失败了
    print("❌ CRITICAL: All models failed")
    return {"code": 500, "message": "All image generation models failed", "data": None}


def batch_generate_storyboard_images(shots: list[dict], gen_settings: dict | None) -> dict:
    """批量生成故事板图像，返回成功和失败的统计信息"""
    results, failures = [], []
    
    # 尝试生成图像
    for shot in shots:
        try:
            r = generate_image_for_shot(shot, gen_settings)
            if "error" in r:
                failures.append(r)
            else:
                results.append(r)
        except Exception as e:
            print(f"❌ ERROR: Shot {shot.get('shot_no')} generation failed: {e}")
            failures.append({
                "shot_no": shot.get("shot_no"),
                "prompt": "Failed to generate",
                "size": "unknown",
                "error": str(e)
            })
    
    # 如果所有图像都失败了，使用降级服务
    if len(results) == 0 and len(failures) > 0:
        print("⚠️ WARNING: All image generation failed, using fallback service")
        from .fallback_service import fallback_service
        return fallback_service.generate_storyboard_images(shots, gen_settings)
    
    return {
        "ok": len(results),
        "failed": len(failures),
        "results": results,
        "errors": failures,
    }

def download_image_to_base64(image_url: str):
    """
    下载图像并转换为base64编码
    
    Args:
        image_url: 图像URL
    
    Returns:
        str: base64编码的图像数据，或None如果失败
    """
    try:
        response = requests.get(image_url, timeout=600, proxies={})  # 10分钟超时
        response.raise_for_status()
        
        # 获取图像内容
        image_content = response.content
        
        # 转换为base64
        base64_data = base64.b64encode(image_content).decode('utf-8')
        
        # 获取图像格式
        content_type = response.headers.get('content-type', 'image/jpeg')
        if 'png' in content_type:
            prefix = 'data:image/png;base64,'
        elif 'gif' in content_type:
            prefix = 'data:image/gif;base64,'
        else:
            prefix = 'data:image/jpeg;base64,'
        
        return prefix + base64_data
        
    except Exception as e:
        print(f"Error downloading image to base64: {str(e)}")
        return None


def generate_image_from_base64(base64_image: str, prompt: str, strength: float = 0.7):
    """
    使用图生图功能，基于已有图像生成新图像
    
    Args:
        base64_image: 基础图像的base64编码
        prompt: 变化描述
        strength: 变化强度 (0.0-1.0)
    
    Returns:
        dict: 包含生成结果的字典
    """
    if not API_KEY:
        return {"code": 500, "message": "DASHSCOPE_API_KEY is not set", "data": None}

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    
    data = {
        "model": "wan2.2-t2i-flash",
        "input": {
            "prompt": prompt,
            "negative_prompt": "blurry, low quality, distorted, deformed, watermark, text",
            "image": base64_image,
            "strength": strength,
            "style": "<auto>",
            "size": "1024*1024",
            "n": 1,
            "seed": None,
            "steps": 20,
            "scale": 7.5
        },
        "parameters": {
            "style": "<auto>",
            "size": "1024*1024",
            "n": 1,
            "seed": None,
            "steps": 20,
            "scale": 7.5
        }
    }

    try:
        resp = requests.post(DASHSCOPE_IMAGE_URL, headers=headers, json=data, timeout=300, proxies={})  # 300秒超时
        resp.raise_for_status()
        payload = resp.json()

        # 检查响应格式
        if "output" in payload and "results" in payload["output"]:
            results = payload["output"]["results"]
            if results and len(results) > 0:
                image_url = results[0].get("url")
                if image_url:
                    return {"code": 200, "message": "ok", "data": {"image_url": image_url}}
        
        return {"code": 500, "message": "Invalid response format", "data": payload}

    except requests.HTTPError as e:
        return {"code": resp.status_code if 'resp' in locals() else 500,
                "message": f"HTTPError: {e}", "data": resp.text if 'resp' in locals() else None}
    except Exception as e:
        return {"code": 500, "message": str(e), "data": None}


def generate_image_from_url(image_url: str, prompt: str, strength: float = 0.7):
    """
    使用图生图功能，基于图像URL生成新图像
    
    Args:
        image_url: 基础图像的URL
        prompt: 变化描述
        strength: 变化强度 (0.0-1.0)
    
    Returns:
        dict: 包含生成结果的字典
    """
    # 先下载图像并转换为base64
    base64_image = download_image_to_base64(image_url)
    if not base64_image:
        return {"code": 500, "message": "Failed to download base image", "data": None}
    
    # 使用base64图像进行图生图
    return generate_image_from_base64(base64_image, prompt, strength)