"""
应用程序配置模型
"""
from dataclasses import dataclass, field, asdict
from typing import List, Optional
import json
import os


@dataclass
class AppConfig:
    """应用程序配置"""
    # 输出配置
    output_mode: str = "single"         # "single": 多页PDF, "multiple": 多个单页PDF
    output_directory: str = ""
    output_filename: str = "output.pdf"
    
    # 预览配置
    preview_dpi: int = 150              # 预览分辨率
    
    # 默认选区配置
    default_prefix: str = "S/N:"
    default_layout: str = "barcode_top"
    default_align: str = "center"
    default_padding: float = 0.0        # 默认内边距改为0
    default_spacing: float = 0.75       # 默认间距改为0.75
    default_font_size: float = 0.0      # 0表示自动计算，否则使用固定字号
    default_font_file: str = ""         # 自定义字体文件路径
    
    # 最近文件
    recent_pdf: str = ""
    recent_csv: str = ""
    
    def save(self, filepath: str):
        """保存配置到文件"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(asdict(self), f, indent=2, ensure_ascii=False)
    
    @classmethod
    def load(cls, filepath: str) -> 'AppConfig':
        """从文件加载配置"""
        if not os.path.exists(filepath):
            return cls()
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return cls(**data)
