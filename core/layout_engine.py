"""
布局计算引擎
负责计算条码和文本在选区内的最佳位置和尺寸
"""
from typing import Tuple, Optional
from dataclasses import dataclass
from models.bounding_box import BoundingBox, BoxConfig, LayoutType, AlignType


@dataclass
class LayoutResult:
    """布局计算结果"""
    # 条码位置和尺寸
    barcode_x: float
    barcode_y: float
    barcode_width: float
    barcode_height: float
    
    # 文本位置和尺寸
    text_x: float
    text_y: float
    text_width: float
    text_height: float
    font_size: float
    
    # 缩放比例
    scale: float


class LayoutEngine:
    """布局计算引擎"""
    
    # 常量
    PT_TO_MM = 0.352778  # 1 pt = 0.352778 mm
    MM_TO_PT = 2.83465   # 1 mm = 2.83465 pt
    
    # 条码默认比例(条码高度/条码宽度)
    DEFAULT_BARCODE_RATIO = 0.3
    
    # 文本默认高度比例(文本高度/条码高度)
    DEFAULT_TEXT_RATIO = 0.25
    
    @classmethod
    def calculate_layout(
        cls,
        box: BoundingBox,
        barcode_width_px: int,
        barcode_height_px: int,
        text_content: str,
        dpi: int = 300
    ) -> LayoutResult:
        """
        计算条码和文本的布局
        
        Args:
            box: 选区
            barcode_width_px: 条码原始宽度(px)
            barcode_height_px: 条码原始高度(px)
            text_content: 文本内容
            dpi: 图像DPI
        
        Returns:
            LayoutResult布局结果
        """
        config = box.config
        
        # 计算可用空间(减去内边距)
        padding_pt = config.padding * cls.MM_TO_PT
        available_width = box.width - 2 * padding_pt
        available_height = box.height - 2 * padding_pt
        
        # 计算条码和文本的原始尺寸(pt)
        barcode_orig_width_pt = barcode_width_px * 72 / dpi
        barcode_orig_height_pt = barcode_height_px * 72 / dpi
        
        # 条码宽高比
        barcode_ratio = barcode_orig_height_pt / barcode_orig_width_pt
        
        # 估算文本高度(基于字体大小)
        # 默认字体大小与选区高度相关
        default_font_size = available_height * 0.15
        font_size = config.font_size or default_font_size
        text_height_pt = font_size * 1.2  # 行高系数
        
        # 根据布局计算缩放
        spacing_pt = config.spacing * cls.MM_TO_PT
        
        if config.layout == LayoutType.BARCODE_TOP:
            # 条码在上，文本在下
            # 总高度 = 条码高度 + 间距 + 文本高度
            # 我们需要找到最佳缩放比例
            
            # 方案1: 按宽度缩放
            scale_w = available_width / barcode_orig_width_pt
            barcode_h_w = barcode_orig_height_pt * scale_w
            total_h_w = barcode_h_w + spacing_pt + text_height_pt
            
            # 方案2: 按高度缩放
            # 条码高度 + 文本高度 = 可用高度 - 间距
            target_barcode_height = available_height - spacing_pt - text_height_pt
            scale_h = target_barcode_height / barcode_orig_height_pt
            barcode_w_h = barcode_orig_width_pt * scale_h
            
            # 选择不超出边界的缩放比例
            if total_h_w <= available_height and barcode_w_h <= available_width:
                # 两个方案都可行，选择较大的缩放比例
                scale = max(scale_w, scale_h)
            elif total_h_w <= available_height:
                scale = scale_w
            elif barcode_w_h <= available_width:
                scale = scale_h
            else:
                # 两个方案都超出边界，选择较小的缩放比例
                scale = min(scale_w, scale_h)
            
            # 计算最终尺寸
            final_barcode_width = barcode_orig_width_pt * scale
            final_barcode_height = barcode_orig_height_pt * scale
            
            # 计算位置
            content_total_height = final_barcode_height + spacing_pt + text_height_pt
            start_y = box.y0 + padding_pt + (available_height - content_total_height) / 2
            
            barcode_y = start_y + text_height_pt + spacing_pt
            text_y = start_y
            
        else:
            # 文本在上，条码在下
            # 方案1: 按宽度缩放
            scale_w = available_width / barcode_orig_width_pt
            barcode_h_w = barcode_orig_height_pt * scale_w
            total_h_w = text_height_pt + spacing_pt + barcode_h_w
            
            # 方案2: 按高度缩放
            target_barcode_height = available_height - spacing_pt - text_height_pt
            scale_h = target_barcode_height / barcode_orig_height_pt
            barcode_w_h = barcode_orig_width_pt * scale_h
            
            if total_h_w <= available_height and barcode_w_h <= available_width:
                scale = max(scale_w, scale_h)
            elif total_h_w <= available_height:
                scale = scale_w
            elif barcode_w_h <= available_width:
                scale = scale_h
            else:
                scale = min(scale_w, scale_h)
            
            final_barcode_width = barcode_orig_width_pt * scale
            final_barcode_height = barcode_orig_height_pt * scale
            
            content_total_height = final_barcode_height + spacing_pt + text_height_pt
            start_y = box.y0 + padding_pt + (available_height - content_total_height) / 2
            
            text_y = start_y
            barcode_y = start_y + text_height_pt + spacing_pt
        
        # 计算X轴位置(对齐)
        if config.align == AlignType.LEFT:
            barcode_x = box.x0 + padding_pt
            text_x = box.x0 + padding_pt
        elif config.align == AlignType.RIGHT:
            barcode_x = box.x1 - padding_pt - final_barcode_width
            # 文本宽度需要估算，这里简化处理
            text_x = box.x1 - padding_pt - final_barcode_width  # 与条码右对齐
        else:  # CENTER
            barcode_x = box.center_x - final_barcode_width / 2
            text_x = box.center_x - final_barcode_width / 2  # 与条码居中对齐
        
        # 调整字体大小以适应缩放
        adjusted_font_size = font_size * scale if scale < 1 else font_size
        
        return LayoutResult(
            barcode_x=barcode_x,
            barcode_y=barcode_y,
            barcode_width=final_barcode_width,
            barcode_height=final_barcode_height,
            text_x=text_x,
            text_y=text_y + text_height_pt * 0.2,  # 微调基线位置
            text_width=final_barcode_width,
            text_height=text_height_pt,
            font_size=adjusted_font_size,
            scale=scale
        )
    
    @classmethod
    def estimate_text_width(cls, text: str, font_size: float) -> float:
        """
        估算文本宽度
        简化估算: 平均每个字符宽度约为字体大小的0.6倍
        """
        return len(text) * font_size * 0.6
    
    @classmethod
    def pt_to_mm(cls, pt: float) -> float:
        """点转毫米"""
        return pt * cls.PT_TO_MM
    
    @classmethod
    def mm_to_pt(cls, mm: float) -> float:
        """毫米转点"""
        return mm * cls.MM_TO_PT
