# backend/services/fallback_service.py
"""
降级服务 - 当主要API失败时提供备用方案
"""

import os
import json
import random
from typing import Dict, List, Optional

class FallbackImageService:
    """降级图像生成服务"""
    
    def __init__(self):
        self.placeholder_images = [
            "https://via.placeholder.com/1280x720/4A90E2/FFFFFF?text=Storyboard+Image+1",
            "https://via.placeholder.com/1280x720/E74C3C/FFFFFF?text=Storyboard+Image+2", 
            "https://via.placeholder.com/1280x720/2ECC71/FFFFFF?text=Storyboard+Image+3",
            "https://via.placeholder.com/1280x720/F39C12/FFFFFF?text=Storyboard+Image+4"
        ]
    
    def generate_storyboard_images(self, shots: List[Dict], gen_settings: Optional[Dict] = None) -> Dict:
        """
        生成降级故事板图像（使用占位符）
        
        Args:
            shots: shot数据列表
            gen_settings: 生成设置
        
        Returns:
            dict: 批量生成结果
        """
        results = []
        
        for i, shot in enumerate(shots):
            shot_no = shot.get("shot_no", i + 1)
            prompt = self._build_prompt(shot)
            size = self._get_image_size(gen_settings)
            
            # 使用占位符图像
            placeholder_url = self.placeholder_images[i % len(self.placeholder_images)]
            
            results.append({
                "shot_no": shot_no,
                "prompt": prompt,
                "size": size,
                "url": placeholder_url,
                "is_placeholder": True,
                "note": "Image generation service temporarily unavailable"
            })
        
        return {
            "ok": len(results),
            "failed": 0,
            "results": results,
            "errors": [],
            "fallback_mode": True
        }
    
    def _build_prompt(self, shot: Dict) -> str:
        """构建图像生成提示词"""
        desc = shot.get("description", "")
        chars = ", ".join(shot.get("characters", [])) or "characters"
        actions = ", ".join(shot.get("actions", [])) or "actions"
        bg = shot.get("background", "background")
        
        return f"{desc}, featuring {chars}, {actions}, in {bg}, professional storyboard style"
    
    def _get_image_size(self, gen_settings: Optional[Dict]) -> str:
        """获取图像尺寸"""
        if not gen_settings:
            return "1280x720"
        
        orientation = gen_settings.get("image_orientation", "landscape")
        
        if orientation == "landscape":
            return "1280x720"
        elif orientation == "portrait":
            return "720x1280"
        else:
            return "1024x1024"

# 全局实例
fallback_service = FallbackImageService()

