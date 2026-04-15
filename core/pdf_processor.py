"""
PDF 处理器
负责PDF的加载、渲染、条码插入和导出
"""
import io
import os
from typing import List, Optional, Tuple
from PIL import Image
import fitz  # PyMuPDF

from models.bounding_box import BoundingBox, LayoutType, AlignType
from core.barcode_generator import BarcodeGenerator
from core.csv_handler import CSVData


class PDFProcessor:
    """PDF处理器"""
    
    def __init__(self):
        self._doc: Optional[fitz.Document] = None
        self._filepath: str = ""
    
    @property
    def is_loaded(self) -> bool:
        """是否已加载PDF"""
        return self._doc is not None
    
    @property
    def page_count(self) -> int:
        """PDF页数"""
        return len(self._doc) if self._doc else 0
    
    def load(self, filepath: str) -> bool:
        """
        加载PDF文件
        
        Args:
            filepath: PDF文件路径
        
        Returns:
            是否成功加载
        """
        try:
            self._doc = fitz.open(filepath)
            self._filepath = filepath
            return True
        except Exception as e:
            print(f"加载PDF失败: {e}")
            return False
    
    def close(self):
        """关闭PDF"""
        if self._doc:
            self._doc.close()
            self._doc = None
    
    def get_page_size(self, page_number: int = 0) -> Tuple[float, float]:
        """
        获取页面尺寸
        
        Returns:
            (width, height) in points
        """
        if not self._doc or page_number >= len(self._doc):
            return (0, 0)
        page = self._doc[page_number]
        rect = page.rect
        return (rect.width, rect.height)
    
    def render_page(
        self,
        page_number: int = 0,
        dpi: int = 150,
        boxes: List[BoundingBox] = None
    ) -> Image.Image:
        """
        渲染PDF页面为图像
        
        Args:
            page_number: 页码
            dpi: 分辨率
            boxes: 需要高亮显示的选区列表
        
        Returns:
            PIL Image对象
        """
        if not self._doc or page_number >= len(self._doc):
            return Image.new('RGB', (800, 600), 'white')
        
        page = self._doc[page_number]
        
        # 计算矩阵
        mat = fitz.Matrix(dpi/72, dpi/72)
        
        # 渲染为pixmap
        pix = page.get_pixmap(matrix=mat)
        
        # 转换为PIL Image
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        
        # 绘制选区高亮
        if boxes:
            from PIL import ImageDraw
            draw = ImageDraw.Draw(img)
            scale = dpi / 72
            
            for box in boxes:
                if box.page_number == page_number:
                    x0 = int(box.x0 * scale)
                    y0 = int((page.rect.height - box.y1) * scale)  # PDF坐标系原点在左下角
                    x1 = int(box.x1 * scale)
                    y1 = int((page.rect.height - box.y0) * scale)
                    
                    # 绘制红色边框
                    draw.rectangle([x0, y0, x1, y1], outline='red', width=2)
                    
                    # 绘制选区名称
                    if box.name:
                        draw.text((x0, y0 - 15), box.name, fill='red')
        
        return img
    
    def generate_label(
        self,
        boxes: List[BoundingBox],
        csv_data: CSVData,
        row_index: int,
        page_number: int = 0,
        show_debug_boxes: bool = True
    ) -> fitz.Document:
        """
        生成单个标签页面
        
        Args:
            boxes: 选区列表
            csv_data: CSV数据
            row_index: 数据行索引
            page_number: 模板页码
            show_debug_boxes: 是否显示选区边界框（Debug模式）
        
        Returns:
            生成的页面文档
        """
        if not self._doc:
            raise ValueError("PDF未加载")
        
        # 复制模板页面
        new_doc = fitz.open()
        new_doc.insert_pdf(self._doc, from_page=page_number, to_page=page_number)
        page = new_doc[0]
        
        # 获取页面尺寸
        page_width = page.rect.width
        page_height = page.rect.height
        
        # 处理每个选区
        for box in boxes:
            if box.page_number != page_number:
                continue
            
            config = box.config
            
            # 获取数据
            data = csv_data.get_cell(row_index, config.csv_column)
            if not data:
                continue
            
            # 构建完整文本
            text_content = config.text_format.format(
                prefix=config.prefix,
                data=data,
                suffix=config.suffix
            )
            
            # ====== Debug: 绘制选区边界框 ======
            if show_debug_boxes:
                box_rect = fitz.Rect(box.x0, box.y0, box.x1, box.y1)
                shape = page.new_shape()
                shape.draw_rect(box_rect)
                shape.finish(color=(1, 0, 0), width=1)  # 红色1px线
                shape.commit()
            
            # ====== 计算可用空间 ======
            padding_pt = config.padding * 2.83465  # mm转pt
            available_width = box.width - 2 * padding_pt
            available_height = box.height - 2 * padding_pt
            
            # 内部起始坐标（考虑内边距）
            inner_x0 = box.x0 + padding_pt
            inner_y0 = box.y0 + padding_pt
            
            # 初始化变量，避免未定义错误
            barcode_buffer = None
            barcode_width_pdf = 0
            barcode_height_pdf = 0
            
            # ====== 计算文本字号 ======
            if config.use_auto_font_size:
                # 自动计算：目标文本占据可用高度的30%
                target_text_height = available_height * 0.3
                font_size = target_text_height / 1.2
                # 根据文本长度微调，确保不超出宽度
                text_width_estimate = len(text_content) * font_size * 0.6
                if text_width_estimate > available_width:
                    font_size = available_width / (len(text_content) * 0.6) if len(text_content) > 0 else 10
                font_size = max(font_size, 6)  # 最小字号6pt
            else:
                # 使用固定字号
                font_size = config.font_size if config.font_size else 10
                font_size = max(font_size, 4)  # 最小字号4pt
            
            text_height_actual = font_size * 1.2
            
            # ====== 计算条码高度 ======
            spacing_pt = config.spacing * 2.83465  # mm转pt
            barcode_height = available_height - text_height_actual - spacing_pt
            
            # 确保条码高度合理（最小10pt，最大可用高度的70%）
            barcode_height = max(10, min(barcode_height, available_height * 0.7))
            
            # ====== 生成条码（独立拉伸）======
            if config.show_barcode and barcode_height >= 10 and available_width > 10:
                try:
                    # 生成条码图像
                    barcode_img = BarcodeGenerator.generate(
                        data=data,
                        barcode_type=config.barcode_type,
                        dpi=300
                    )
                    
                    # 计算条码在PDF中的尺寸
                    barcode_width_pdf = available_width
                    barcode_height_pdf = barcode_height
                    
                    # 转换为像素尺寸（用于resize）
                    barcode_width_px = int(barcode_width_pdf * 300 / 72)
                    barcode_height_px = int(barcode_height_pdf * 300 / 72)
                    
                    # 确保尺寸有效
                    if barcode_width_px > 0 and barcode_height_px > 0:
                        # 独立拉伸条码（不保持宽高比）
                        barcode_img_stretched = barcode_img.resize(
                            (barcode_width_px, barcode_height_px),
                            Image.Resampling.LANCZOS
                        )
                        
                        # 保存到内存
                        barcode_buffer = io.BytesIO()
                        barcode_img_stretched.save(barcode_buffer, format='PNG')
                        barcode_buffer.seek(0)
                    
                except Exception as e:
                    print(f"生成条码失败: {e}")
                    barcode_buffer = None
            
            # ====== Y轴空间分配 ======
            if config.layout == LayoutType.BARCODE_TOP:
                # 条码在上，文本在下
                if barcode_buffer and barcode_height_pdf > 0:
                    barcode_y = inner_y0
                    text_y = inner_y0 + barcode_height_pdf + spacing_pt
                else:
                    # 没有条码时，文本居中
                    barcode_y = inner_y0
                    text_y = inner_y0 + (available_height - text_height_actual) / 2
            else:
                # 文本在上，条码在下
                text_y = inner_y0
                if barcode_buffer and barcode_height_pdf > 0:
                    barcode_y = inner_y0 + text_height_actual + spacing_pt
                else:
                    barcode_y = inner_y0 + text_height_actual
            
            # ====== 插入条码 ======
            if barcode_buffer and config.show_barcode and barcode_height_pdf > 0:
                # PDF坐标系转换（Y轴翻转）
                barcode_rect = fitz.Rect(
                    inner_x0,
                    page_height - barcode_y - barcode_height_pdf,
                    inner_x0 + barcode_width_pdf,
                    page_height - barcode_y
                )
                page.insert_image(barcode_rect, stream=barcode_buffer.read())
            
            # ====== X轴坐标对齐 ======
            text_width_actual = len(text_content) * font_size * 0.6
            
            if config.align == AlignType.CENTER:
                text_x = box.center_x - text_width_actual / 2
            elif config.align == AlignType.RIGHT:
                text_x = box.x1 - padding_pt - text_width_actual
            else:  # LEFT
                text_x = inner_x0
            
            # ====== 插入文本 ======
            if config.show_text:
                text_y_pdf = page_height - text_y - font_size * 0.3  # 微调基线
                text_point = fitz.Point(text_x, text_y_pdf)

                # 使用自定义字体或默认字体
                if config.font_file and os.path.exists(config.font_file):
                    try:
                        # 使用自定义字体文件
                        font_buffer = open(config.font_file, "rb").read()
                        font_ext = os.path.splitext(config.font_file)[1].lower()
                        font_name = "customfont"

                        # 嵌入字体
                        page.insert_font(fontname=font_name, fontbuffer=font_buffer)

                        page.insert_text(
                            text_point,
                            text_content,
                            fontsize=font_size,
                            fontname=font_name,
                            color=(0, 0, 0)
                        )
                    except Exception as e:
                        print(f"使用自定义字体失败: {e}，回退到默认字体")
                        page.insert_text(
                            text_point,
                            text_content,
                            fontsize=font_size,
                            fontname="helv",
                            color=(0, 0, 0)
                        )
                else:
                    page.insert_text(
                        text_point,
                        text_content,
                        fontsize=font_size,
                        fontname="helv",
                        color=(0, 0, 0)
                    )
        
        return new_doc
    
    def batch_generate(
        self,
        boxes: List[BoundingBox],
        csv_data: CSVData,
        output_path: str,
        mode: str = "single"
    ) -> bool:
        """
        批量生成标签
        
        Args:
            boxes: 选区列表
            csv_data: CSV数据
            output_path: 输出路径
            mode: "single"(单文件多页) 或 "multiple"(多文件)
        
        Returns:
            是否成功
        """
        if not self._doc:
            raise ValueError("PDF未加载")
        
        try:
            if mode == "single":
                # 单文件多页模式
                output_doc = fitz.open()
                
                for i in range(csv_data.row_count):
                    # 为每行数据生成一页（Debug模式关闭，最终输出不显示框）
                    page_doc = self.generate_label(boxes, csv_data, i, 0, show_debug_boxes=False)
                    output_doc.insert_pdf(page_doc)
                    page_doc.close()
                
                output_doc.save(output_path)
                output_doc.close()
                
            else:
                # 多文件模式
                base_name, ext = os.path.splitext(output_path)
                
                for i in range(csv_data.row_count):
                    page_doc = self.generate_label(boxes, csv_data, i, 0, show_debug_boxes=False)
                    file_path = f"{base_name}_{i+1:04d}{ext}"
                    page_doc.save(file_path)
                    page_doc.close()
            
            return True
            
        except Exception as e:
            print(f"批量生成失败: {e}")
            return False
    
    def save_template_with_boxes(
        self,
        boxes: List[BoundingBox],
        output_path: str
    ):
        """
        保存带选区标记的模板(用于调试)
        """
        if not self._doc:
            return
        
        doc = fitz.open(self._filepath)
        
        for box in boxes:
            page = doc[box.page_number]
            
            # 绘制选区边框
            rect = fitz.Rect(box.x0, box.y0, box.x1, box.y1)
            shape = page.new_shape()
            shape.draw_rect(rect)
            shape.finish(color=(1, 0, 0), width=1)  # 红色
            shape.commit()
            
            # 添加选区名称
            page.insert_text(
                fitz.Point(box.x0, box.y1 + 12),
                box.name,
                fontsize=8,
                color=(1, 0, 0)
            )
        
        doc.save(output_path)
        doc.close()
