"""
PDF 画布控件
支持PDF预览、鼠标拖拽绘制选区
"""
from typing import List, Optional, Callable
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSpinBox, QFrame
from PyQt6.QtCore import Qt, QRect, QPoint, QRectF, pyqtSignal
from PyQt6.QtGui import QPainter, QPixmap, QImage, QPen, QColor, QBrush, QMouseEvent, QPaintEvent, QWheelEvent
from PIL import Image

from models.bounding_box import BoundingBox
from core.pdf_processor import PDFProcessor


class PDFCanvas(QWidget):
    """PDF画布控件"""
    
    # 信号
    box_created = pyqtSignal(BoundingBox)      # 选区创建完成
    box_selected = pyqtSignal(BoundingBox)     # 选区被选中
    box_deleted = pyqtSignal(BoundingBox)      # 选区被删除
    mouse_position_changed = pyqtSignal(float, float)  # 鼠标位置变化(x, y in PDF coords)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.pdf_processor: Optional[PDFProcessor] = None
        self.current_page: int = 0
        self.dpi: int = 150
        
        # 选区列表
        self.boxes: List[BoundingBox] = []
        self.selected_box: Optional[BoundingBox] = None
        
        # 绘制状态
        self.is_drawing: bool = False
        self.draw_start_pos: QPoint = QPoint()
        self.draw_current_pos: QPoint = QPoint()
        
        # 显示图像
        self.pixmap: Optional[QPixmap] = None
        self.pdf_page_height: float = 0  # PDF页面高度(用于坐标转换)
        
        # 缩放
        self.scale: float = 1.0
        self.min_scale: float = 0.1
        self.max_scale: float = 5.0
        
        # 拖拽状态
        self.is_panning: bool = False
        self.pan_start_pos: QPoint = QPoint()
        self.pan_offset: QPoint = QPoint()
        
        self.init_ui()
        self.setMouseTracking(True)
    
    def init_ui(self):
        """初始化UI"""
        self.setMinimumSize(400, 300)
        self.setStyleSheet("background-color: #f0f0f0;")
    
    def set_pdf_processor(self, processor: PDFProcessor):
        """设置PDF处理器"""
        self.pdf_processor = processor
        self.refresh()
    
    def set_page(self, page_number: int):
        """切换页面"""
        if self.pdf_processor and 0 <= page_number < self.pdf_processor.page_count:
            self.current_page = page_number
            self.refresh()
    
    def set_dpi(self, dpi: int):
        """设置DPI"""
        self.dpi = dpi
        self.refresh()
    
    def refresh(self):
        """刷新显示"""
        if not self.pdf_processor or not self.pdf_processor.is_loaded:
            self.pixmap = None
            self.update()
            return
        
        # 渲染页面
        img = self.pdf_processor.render_page(
            self.current_page,
            self.dpi,
            self.boxes
        )
        
        # 转换为QPixmap
        if img:
            # PIL Image 转 QImage
            img_rgb = img.convert('RGB')
            data = img_rgb.tobytes('raw', 'RGB')
            qimage = QImage(data, img.width, img.height, img.width * 3, QImage.Format.Format_RGB888)
            self.pixmap = QPixmap.fromImage(qimage)
            
            # 记录PDF页面高度
            _, self.pdf_page_height = self.pdf_processor.get_page_size(self.current_page)
        
        self.update()
    
    def screen_to_pdf(self, pos: QPoint) -> tuple:
        """屏幕坐标转PDF坐标"""
        if not self.pixmap:
            return (0, 0)
        
        # 计算图像在控件中的位置(居中)
        img_x = (self.width() - int(self.pixmap.width() * self.scale)) // 2 + self.pan_offset.x()
        img_y = (self.height() - int(self.pixmap.height() * self.scale)) // 2 + self.pan_offset.y()
        
        # 转换为图像坐标
        rel_x = (pos.x() - img_x) / self.scale
        rel_y = (pos.y() - img_y) / self.scale
        
        # 转换为PDF坐标(点)
        pdf_x = rel_x * 72 / self.dpi
        pdf_y = self.pdf_page_height - (rel_y * 72 / self.dpi)  # Y轴翻转
        
        return (pdf_x, pdf_y)
    
    def pdf_to_screen(self, pdf_x: float, pdf_y: float) -> QPoint:
        """PDF坐标转屏幕坐标"""
        if not self.pixmap:
            return QPoint(0, 0)
        
        # 计算图像在控件中的位置
        img_x = (self.width() - int(self.pixmap.width() * self.scale)) // 2 + self.pan_offset.x()
        img_y = (self.height() - int(self.pixmap.height() * self.scale)) // 2 + self.pan_offset.y()
        
        # PDF坐标转图像坐标
        img_rel_x = pdf_x * self.dpi / 72
        img_rel_y = (self.pdf_page_height - pdf_y) * self.dpi / 72
        
        # 转屏幕坐标
        screen_x = int(img_x + img_rel_x * self.scale)
        screen_y = int(img_y + img_rel_y * self.scale)
        
        return QPoint(screen_x, screen_y)
    
    def mousePressEvent(self, event: QMouseEvent):
        """鼠标按下"""
        if not self.pixmap:
            return
        
        if event.button() == Qt.MouseButton.LeftButton:
            # 检查是否点击了现有选区
            pdf_x, pdf_y = self.screen_to_pdf(event.pos())
            clicked_box = self.get_box_at(pdf_x, pdf_y)
            
            if clicked_box:
                self.selected_box = clicked_box
                self.box_selected.emit(clicked_box)
                self.update()
            else:
                # 开始绘制新选区
                self.is_drawing = True
                self.draw_start_pos = event.pos()
                self.draw_current_pos = event.pos()
                self.selected_box = None
        
        elif event.button() == Qt.MouseButton.RightButton:
            # 右键拖拽平移
            self.is_panning = True
            self.pan_start_pos = event.pos()
    
    def mouseMoveEvent(self, event: QMouseEvent):
        """鼠标移动"""
        if not self.pixmap:
            return
        
        # 发送鼠标位置信号
        pdf_x, pdf_y = self.screen_to_pdf(event.pos())
        self.mouse_position_changed.emit(pdf_x, pdf_y)
        
        if self.is_drawing:
            self.draw_current_pos = event.pos()
            self.update()
        elif self.is_panning:
            delta = event.pos() - self.pan_start_pos
            self.pan_offset += delta
            self.pan_start_pos = event.pos()
            self.update()
    
    def mouseReleaseEvent(self, event: QMouseEvent):
        """鼠标释放"""
        if event.button() == Qt.MouseButton.LeftButton and self.is_drawing:
            self.is_drawing = False
            
            # 计算选区
            start_pdf = self.screen_to_pdf(self.draw_start_pos)
            end_pdf = self.screen_to_pdf(event.pos())
            
            x0 = min(start_pdf[0], end_pdf[0])
            y0 = min(start_pdf[1], end_pdf[1])
            x1 = max(start_pdf[0], end_pdf[0])
            y1 = max(start_pdf[1], end_pdf[1])
            
            # 创建选区(最小10x10点)
            if abs(x1 - x0) > 10 and abs(y1 - y0) > 10:
                box = BoundingBox(
                    x0=x0, y0=y0, x1=x1, y1=y1,
                    name=f"Box {len(self.boxes) + 1}",
                    page_number=self.current_page
                )
                self.boxes.append(box)
                self.selected_box = box
                self.box_created.emit(box)
            
            self.update()
        
        elif event.button() == Qt.MouseButton.RightButton:
            self.is_panning = False
    
    def wheelEvent(self, event: QWheelEvent):
        """鼠标滚轮缩放"""
        delta = event.angleDelta().y()
        zoom_factor = 1.1 if delta > 0 else 0.9
        
        new_scale = self.scale * zoom_factor
        if self.min_scale <= new_scale <= self.max_scale:
            self.scale = new_scale
            self.update()
    
    def paintEvent(self, event: QPaintEvent):
        """绘制事件"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # 绘制背景
        painter.fillRect(self.rect(), QColor(240, 240, 240))
        
        if not self.pixmap:
            # 显示提示文本
            painter.setPen(QColor(128, 128, 128))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "请加载PDF模板")
            return
        
        # 计算图像显示区域(居中)
        scaled_width = int(self.pixmap.width() * self.scale)
        scaled_height = int(self.pixmap.height() * self.scale)
        x = (self.width() - scaled_width) // 2 + self.pan_offset.x()
        y = (self.height() - scaled_height) // 2 + self.pan_offset.y()
        
        # 绘制PDF图像
        target_rect = QRect(x, y, scaled_width, scaled_height)
        painter.drawPixmap(target_rect, self.pixmap)
        
        # 绘制绘制中的选区
        if self.is_drawing:
            pen = QPen(QColor(255, 0, 0), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(QBrush(QColor(255, 0, 0, 30)))
            
            rect = QRect(self.draw_start_pos, self.draw_current_pos).normalized()
            painter.drawRect(rect)
        
        # 绘制选区高亮
        for box in self.boxes:
            if box.page_number == self.current_page:
                self._draw_box(painter, box, box == self.selected_box)
    
    def _draw_box(self, painter: QPainter, box: BoundingBox, is_selected: bool):
        """绘制选区"""
        # 计算屏幕坐标
        top_left = self.pdf_to_screen(box.x0, box.y1)
        bottom_right = self.pdf_to_screen(box.x1, box.y0)
        
        rect = QRect(top_left, bottom_right).normalized()
        
        # 绘制边框
        if is_selected:
            pen = QPen(QColor(0, 120, 255), 2)
            brush = QBrush(QColor(0, 120, 255, 30))
        else:
            pen = QPen(QColor(255, 0, 0), 2)
            brush = QBrush(QColor(255, 0, 0, 20))
        
        painter.setPen(pen)
        painter.setBrush(brush)
        painter.drawRect(rect)
        
        # 绘制选区名称
        painter.setPen(QColor(255, 0, 0) if not is_selected else QColor(0, 120, 255))
        painter.drawText(rect.left(), rect.top() - 5, box.name)
    
    def get_box_at(self, pdf_x: float, pdf_y: float) -> Optional[BoundingBox]:
        """获取指定位置的选区"""
        for box in reversed(self.boxes):  # 从后往前找(后绘制的在上层)
            if box.page_number == self.current_page:
                if box.x0 <= pdf_x <= box.x1 and box.y0 <= pdf_y <= box.y1:
                    return box
        return None
    
    def delete_selected_box(self):
        """删除选中的选区"""
        if self.selected_box and self.selected_box in self.boxes:
            self.boxes.remove(self.selected_box)
            self.box_deleted.emit(self.selected_box)
            self.selected_box = None
            self.update()
    
    def clear_boxes(self):
        """清除所有选区"""
        self.boxes.clear()
        self.selected_box = None
        self.update()
    
    def update_box(self, box: BoundingBox):
        """更新选区配置"""
        if box in self.boxes:
            self.update()
    
    def zoom_in(self):
        """放大"""
        if self.scale < self.max_scale:
            self.scale *= 1.2
            self.update()
    
    def zoom_out(self):
        """缩小"""
        if self.scale > self.min_scale:
            self.scale /= 1.2
            self.update()
    
    def reset_zoom(self):
        """重置缩放"""
        self.scale = 1.0
        self.pan_offset = QPoint()
        self.update()
    
    def set_page_size(self, width: float, height: float):
        """设置页面尺寸"""
        self.pdf_page_height = height
    
    def set_pixmap(self, pixmap: QPixmap):
        """设置显示的图像"""
        self.pixmap = pixmap
        self.update()
    
    def set_boxes(self, boxes: List[BoundingBox]):
        """设置选区列表"""
        self.boxes = boxes
        self.update()
