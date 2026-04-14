"""
主窗口
整合画布和控制面板
"""
import os
from typing import Optional, List
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QFileDialog, QMessageBox, QProgressDialog, QDialog, QLabel
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QPixmap, QImage

from gui.canvas_widget import PDFCanvas
from gui.control_panel import ControlPanel
from core.pdf_processor import PDFProcessor
from core.csv_handler import CSVData, CSVHandler
from models.bounding_box import BoundingBox


class GenerateWorker(QThread):
    """后台生成线程"""
    progress = pyqtSignal(int)
    finished = pyqtSignal(bool, str)
    
    def __init__(self, pdf_processor, boxes, csv_data, output_path, mode):
        super().__init__()
        self.pdf_processor = pdf_processor
        self.boxes = boxes
        self.csv_data = csv_data
        self.output_path = output_path
        self.mode = mode
    
    def run(self):
        try:
            success = self.pdf_processor.batch_generate(
                self.boxes, self.csv_data, self.output_path, self.mode
            )
            self.finished.emit(success, self.output_path)
        except Exception as e:
            self.finished.emit(False, str(e))


class PreviewDialog(QDialog):
    """预览对话框"""
    
    def __init__(self, pixmap: QPixmap, parent=None):
        super().__init__(parent)
        self.setWindowTitle("预览")
        self.setMinimumSize(600, 800)
        
        layout = QVBoxLayout(self)
        
        label = QLabel()
        label.setPixmap(pixmap)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("background-color: #f0f0f0;")
        
        layout.addWidget(label)


class MainWindow(QMainWindow):
    """主窗口"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("标签条码批量生成器 v1.0")
        self.setMinimumSize(1200, 800)
        
        self.pdf_processor = PDFProcessor()
        self.boxes: List[BoundingBox] = []
        
        self.setup_ui()
        self.connect_signals()
    
    def setup_ui(self):
        """设置UI"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)
        
        # 分割器
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # 左侧：PDF画布
        self.canvas = PDFCanvas()
        splitter.addWidget(self.canvas)
        
        # 右侧：控制面板
        self.control_panel = ControlPanel()
        splitter.addWidget(self.control_panel)
        
        # 设置分割比例
        splitter.setSizes([800, 400])
        
        main_layout.addWidget(splitter)
    
    def connect_signals(self):
        """连接信号"""
        # 画布信号
        self.canvas.box_created.connect(self.on_box_created)
        self.canvas.box_selected.connect(self.on_box_selected)

        # 控制面板信号
        self.control_panel.pdf_load_requested.connect(self.load_pdf)
        self.control_panel.csv_load_requested.connect(self.load_csv)
        self.control_panel.generate_requested.connect(self.generate_pdf)
        self.control_panel.preview_requested.connect(self.preview)
        self.control_panel.box_deleted.connect(self.on_box_deleted)
        self.control_panel.boxes_updated.connect(self.on_boxes_updated)  # 选区更新时重绘画布
        self.control_panel.reset_requested.connect(self.reset_application)  # 恢复默认
    
    def load_pdf(self):
        """加载PDF模板"""
        filepath, _ = QFileDialog.getOpenFileName(
            self, "选择PDF模板", "", "PDF文件 (*.pdf)"
        )
        if not filepath:
            return
        
        try:
            if self.pdf_processor.load(filepath):
                # 获取页面尺寸
                width, height = self.pdf_processor.get_page_size(0)
                self.canvas.set_page_size(width, height)
                
                # 渲染预览
                self.update_canvas()
                
                self.control_panel.set_status(f"已加载PDF: {os.path.basename(filepath)}")
                QMessageBox.information(self, "成功", "PDF模板加载成功!")
            else:
                QMessageBox.critical(self, "错误", "加载PDF失败!")
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载PDF失败:\n{str(e)}")
    
    def load_csv(self):
        """加载CSV数据"""
        filepath, _ = QFileDialog.getOpenFileName(
            self, "选择CSV数据文件", "", "CSV文件 (*.csv)"
        )
        if not filepath:
            return
        
        if self.control_panel.load_csv_file(filepath):
            self.control_panel.set_status(f"已加载CSV: {os.path.basename(filepath)}")
    
    def on_box_created(self, box: BoundingBox):
        """选区创建回调"""
        box.page_number = 0  # 当前只支持单页
        self.control_panel.add_box(box)
        self.boxes = self.control_panel.boxes
        self.update_canvas()
    
    def on_box_selected(self, index: int):
        """选区选中回调"""
        pass
    
    def on_box_deleted(self, index: int):
        """选区删除回调"""
        self.boxes = self.control_panel.boxes
        self.canvas.set_boxes(self.boxes)
        self.update_canvas()

    def on_boxes_updated(self):
        """选区更新回调（对齐同步后或位置调节后）"""
        self.boxes = self.control_panel.boxes
        self.canvas.set_boxes(self.boxes)
        self.update_canvas()

    def reset_application(self):
        """恢复默认 - 重置整个程序"""
        reply = QMessageBox.question(
            self, "确认", "确定要恢复默认吗？这将清除所有选区和配置！",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        # 关闭PDF
        self.pdf_processor.close()

        # 清空选区
        self.boxes.clear()
        self.control_panel.set_boxes(self.boxes)
        self.canvas.set_boxes(self.boxes)

        # 重置画布
        self.canvas.set_page_size(0, 0)
        self.canvas.set_pixmap(QPixmap())

        # 重置CSV
        self.control_panel.csv_handler = CSVHandler()
        self.control_panel.update_csv_info()

        # 重置状态
        self.control_panel.set_status("已恢复默认")
        QMessageBox.information(self, "完成", "程序已恢复默认状态")

    def update_canvas(self):
        """更新画布显示"""
        if not self.pdf_processor.is_loaded:
            return
        
        # 渲染页面
        image = self.pdf_processor.render_page(
            page_number=0,
            dpi=150,
            boxes=self.boxes
        )
        
        # 转换为QPixmap
        image_rgb = image.convert('RGB')
        data = image_rgb.tobytes()
        qimage = QImage(data, image.width, image.height, image.width * 3, QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(qimage)
        
        self.canvas.set_pixmap(pixmap)
    
    def preview(self):
        """预览当前设置"""
        if not self.pdf_processor.is_loaded:
            QMessageBox.warning(self, "警告", "请先加载PDF模板!")
            return
        
        csv_data = self.control_panel.get_csv_data()
        if not csv_data:
            QMessageBox.warning(self, "警告", "请先加载CSV数据文件!")
            return
        
        valid_boxes = self.control_panel.get_valid_boxes()
        if not valid_boxes:
            QMessageBox.warning(self, "警告", "请至少配置一个有效的选区(需绑定CSV列)!")
            return
        
        try:
            # 生成第一页的预览（不显示选区框）
            page_doc = self.pdf_processor.generate_label(
                valid_boxes, csv_data, 0, 0, show_debug_boxes=False
            )
            
            # 渲染为图像
            page = page_doc[0]
            pix = page.get_pixmap(dpi=150)
            
            # 转换为PIL然后到QPixmap
            from PIL import Image
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            data = img.tobytes()
            qimage = QImage(data, img.width, img.height, img.width * 3, QImage.Format.Format_RGB888)
            pixmap = QPixmap.fromImage(qimage)
            
            page_doc.close()
            
            # 显示预览对话框
            dialog = PreviewDialog(pixmap, self)
            dialog.exec()
            
        except Exception as e:
            QMessageBox.critical(self, "错误", f"预览生成失败:\n{str(e)}")
    
    def generate_pdf(self):
        """批量生成PDF"""
        if not self.pdf_processor.is_loaded:
            QMessageBox.warning(self, "警告", "请先加载PDF模板!")
            return
        
        csv_data = self.control_panel.get_csv_data()
        if not csv_data:
            QMessageBox.warning(self, "警告", "请先加载CSV数据文件!")
            return
        
        valid_boxes = self.control_panel.get_valid_boxes()
        if not valid_boxes:
            QMessageBox.warning(self, "警告", "请至少配置一个有效的选区(需绑定CSV列)!")
            return
        
        # 选择输出文件
        output_path, _ = QFileDialog.getSaveFileName(
            self, "保存PDF", "output_labels.pdf", "PDF文件 (*.pdf)"
        )
        if not output_path:
            return
        
        # 进度对话框
        progress = QProgressDialog("正在生成PDF...", "取消", 0, csv_data.row_count, self)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        progress.show()
        
        try:
            # 批量生成
            success = self.pdf_processor.batch_generate(
                valid_boxes, csv_data, output_path, "single"
            )
            
            progress.close()
            
            if success:
                QMessageBox.information(
                    self, "成功", 
                    f"PDF生成成功!\n共生成 {csv_data.row_count} 页\n保存位置: {output_path}"
                )
                self.control_panel.set_status(f"已生成PDF: {os.path.basename(output_path)}")
            else:
                QMessageBox.critical(self, "错误", "PDF生成失败!")
                
        except Exception as e:
            progress.close()
            QMessageBox.critical(self, "错误", f"生成失败:\n{str(e)}")
