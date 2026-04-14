"""
控制面板 V2.0
手风琴布局 + 多选框对齐同步
"""
from typing import Optional, List
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QGroupBox, QRadioButton, QButtonGroup,
    QCheckBox, QFileDialog, QScrollArea, QFrame, QMessageBox,
    QDoubleSpinBox, QProgressDialog, QToolBox
)
from PyQt6.QtCore import Qt, pyqtSignal

from models.bounding_box import BoundingBox, BarcodeType, LayoutType, AlignType
from core.csv_handler import CSVHandler, CSVData


class BoxConfigWidget(QWidget):
    """单个选区配置控件 (用于手风琴面板内)"""
    
    config_changed = pyqtSignal()
    delete_requested = pyqtSignal()
    
    def __init__(self, box: BoundingBox, csv_columns: List[str], parent=None):
        super().__init__(parent)
        self.box = box
        self.csv_columns = csv_columns
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        
        # 尺寸信息
        title = QLabel(f"<b>{self.box.name}</b> ({self.box.width:.1f} x {self.box.height:.1f} pt)")
        layout.addWidget(title)
        
        # CSV列绑定
        csv_layout = QHBoxLayout()
        csv_layout.addWidget(QLabel("绑定CSV列:"))
        self.csv_combo = QComboBox()
        self.csv_combo.addItem("-- 请选择 --", -1)
        for i, col in enumerate(self.csv_columns):
            self.csv_combo.addItem(f"列 {i+1}: {col}", i)
        current_idx = self.box.config.csv_column + 1 if self.box.config.csv_column >= 0 else 0
        self.csv_combo.setCurrentIndex(current_idx)
        self.csv_combo.currentIndexChanged.connect(self.on_config_changed)
        csv_layout.addWidget(self.csv_combo)
        layout.addLayout(csv_layout)
        
        # 前缀
        prefix_layout = QHBoxLayout()
        prefix_layout.addWidget(QLabel("前缀:"))
        self.prefix_edit = QLineEdit(self.box.config.prefix)
        self.prefix_edit.textChanged.connect(self.on_config_changed)
        prefix_layout.addWidget(self.prefix_edit)
        layout.addLayout(prefix_layout)
        
        # 后缀
        suffix_layout = QHBoxLayout()
        suffix_layout.addWidget(QLabel("后缀:"))
        self.suffix_edit = QLineEdit(self.box.config.suffix)
        self.suffix_edit.textChanged.connect(self.on_config_changed)
        suffix_layout.addWidget(self.suffix_edit)
        layout.addLayout(suffix_layout)
        
        # 条码类型
        barcode_layout = QHBoxLayout()
        barcode_layout.addWidget(QLabel("条码类型:"))
        self.barcode_combo = QComboBox()
        for bt in BarcodeType:
            self.barcode_combo.addItem(bt.name, bt)
        idx = list(BarcodeType).index(self.box.config.barcode_type)
        self.barcode_combo.setCurrentIndex(idx)
        self.barcode_combo.currentIndexChanged.connect(self.on_config_changed)
        barcode_layout.addWidget(self.barcode_combo)
        layout.addLayout(barcode_layout)
        
        # 布局方向
        layout_group = QGroupBox("布局方向")
        layout_vbox = QVBoxLayout(layout_group)
        self.layout_btn_group = QButtonGroup(self)
        
        self.radio_barcode_top = QRadioButton("条码在上，文本在下")
        self.radio_text_top = QRadioButton("文本在上，条码在下")
        self.layout_btn_group.addButton(self.radio_barcode_top)
        self.layout_btn_group.addButton(self.radio_text_top)
        
        if self.box.config.layout == LayoutType.BARCODE_TOP:
            self.radio_barcode_top.setChecked(True)
        else:
            self.radio_text_top.setChecked(True)
        
        self.radio_barcode_top.toggled.connect(self.on_config_changed)
        self.radio_text_top.toggled.connect(self.on_config_changed)
        
        layout_vbox.addWidget(self.radio_barcode_top)
        layout_vbox.addWidget(self.radio_text_top)
        layout.addWidget(layout_group)
        
        # 对齐方式
        align_layout = QHBoxLayout()
        align_layout.addWidget(QLabel("对齐:"))
        self.align_combo = QComboBox()
        self.align_combo.addItem("左对齐", AlignType.LEFT)
        self.align_combo.addItem("居中对齐", AlignType.CENTER)
        self.align_combo.addItem("右对齐", AlignType.RIGHT)
        self.align_combo.setCurrentIndex(list(AlignType).index(self.box.config.align))
        self.align_combo.currentIndexChanged.connect(self.on_config_changed)
        align_layout.addWidget(self.align_combo)
        layout.addLayout(align_layout)
        
        # 间距设置
        spacing_group = QGroupBox("间距设置 (mm)")
        spacing_layout = QVBoxLayout(spacing_group)
        
        padding_layout = QHBoxLayout()
        padding_layout.addWidget(QLabel("内边距:"))
        self.padding_spin = QDoubleSpinBox()
        self.padding_spin.setRange(0, 10)
        self.padding_spin.setDecimals(1)
        self.padding_spin.setSingleStep(0.5)
        self.padding_spin.setValue(self.box.config.padding)
        self.padding_spin.valueChanged.connect(self.on_config_changed)
        padding_layout.addWidget(self.padding_spin)
        spacing_layout.addLayout(padding_layout)
        
        space_layout = QHBoxLayout()
        space_layout.addWidget(QLabel("条码文本间距:"))
        self.spacing_spin = QDoubleSpinBox()
        self.spacing_spin.setRange(0, 10)
        self.spacing_spin.setDecimals(1)
        self.spacing_spin.setSingleStep(0.5)
        self.spacing_spin.setValue(self.box.config.spacing)
        self.spacing_spin.valueChanged.connect(self.on_config_changed)
        space_layout.addWidget(self.spacing_spin)
        spacing_layout.addLayout(space_layout)
        
        layout.addWidget(spacing_group)
        
        # 字号设置
        font_group = QGroupBox("字号设置")
        font_layout = QVBoxLayout(font_group)
        
        self.check_auto_font = QCheckBox("自动计算字号")
        self.check_auto_font.setChecked(self.box.config.use_auto_font_size)
        self.check_auto_font.stateChanged.connect(self.on_auto_font_changed)
        font_layout.addWidget(self.check_auto_font)
        
        font_size_layout = QHBoxLayout()
        font_size_layout.addWidget(QLabel("固定字号:"))
        self.font_size_spin = QDoubleSpinBox()
        self.font_size_spin.setRange(4, 72)
        self.font_size_spin.setDecimals(1)
        self.font_size_spin.setSingleStep(0.5)
        self.font_size_spin.setValue(self.box.config.font_size or 10)
        self.font_size_spin.valueChanged.connect(self.on_config_changed)
        self.font_size_spin.setEnabled(not self.box.config.use_auto_font_size)
        font_size_layout.addWidget(self.font_size_spin)
        font_layout.addLayout(font_size_layout)
        
        layout.addWidget(font_group)
        
        # 显示选项
        self.check_show_barcode = QCheckBox("显示条码")
        self.check_show_barcode.setChecked(self.box.config.show_barcode)
        self.check_show_barcode.stateChanged.connect(self.on_config_changed)
        layout.addWidget(self.check_show_barcode)
        
        self.check_show_text = QCheckBox("显示文本")
        self.check_show_text.setChecked(self.box.config.show_text)
        self.check_show_text.stateChanged.connect(self.on_config_changed)
        layout.addWidget(self.check_show_text)
        
        # 删除按钮
        self.delete_btn = QPushButton("删除此选区")
        self.delete_btn.setStyleSheet("background-color: #ff6b6b; color: white;")
        self.delete_btn.clicked.connect(self.delete_requested.emit)
        layout.addWidget(self.delete_btn)
        
        layout.addStretch()
    
    def on_auto_font_changed(self):
        """自动字号选项变更"""
        self.box.config.use_auto_font_size = self.check_auto_font.isChecked()
        self.font_size_spin.setEnabled(not self.check_auto_font.isChecked())
        self.config_changed.emit()
    
    def on_config_changed(self):
        """配置变更时更新模型"""
        self.box.config.csv_column = self.csv_combo.currentData()
        self.box.config.prefix = self.prefix_edit.text()
        self.box.config.suffix = self.suffix_edit.text()
        self.box.config.barcode_type = self.barcode_combo.currentData()
        self.box.config.layout = LayoutType.BARCODE_TOP if self.radio_barcode_top.isChecked() else LayoutType.BARCODE_BOTTOM
        self.box.config.align = self.align_combo.currentData()
        self.box.config.padding = self.padding_spin.value()
        self.box.config.spacing = self.spacing_spin.value()
        self.box.config.font_size = self.font_size_spin.value()
        self.box.config.show_barcode = self.check_show_barcode.isChecked()
        self.box.config.show_text = self.check_show_text.isChecked()
        self.config_changed.emit()


class AlignmentPanel(QWidget):
    """对齐同步面板"""
    
    align_left_requested = pyqtSignal()
    sync_width_requested = pyqtSignal()
    sync_height_requested = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        
        info = QLabel("<b>说明:</b> 以 <b>Box 1</b> 为参照物，同步其他选区的位置和尺寸")
        info.setWordWrap(True)
        layout.addWidget(info)
        
        # 对齐按钮
        self.btn_align_left = QPushButton("向 Box 1 左对齐")
        self.btn_align_left.setToolTip("将所有选区的左边缘与 Box 1 对齐")
        self.btn_align_left.setMinimumHeight(35)
        self.btn_align_left.clicked.connect(self.align_left_requested.emit)
        layout.addWidget(self.btn_align_left)
        
        self.btn_sync_width = QPushButton("同步 Box 1 宽度")
        self.btn_sync_width.setToolTip("将所有选区的宽度调整为与 Box 1 相同")
        self.btn_sync_width.setMinimumHeight(35)
        self.btn_sync_width.clicked.connect(self.sync_width_requested.emit)
        layout.addWidget(self.btn_sync_width)
        
        self.btn_sync_height = QPushButton("同步 Box 1 高度")
        self.btn_sync_height.setToolTip("将所有选区的高度调整为与 Box 1 相同")
        self.btn_sync_height.setMinimumHeight(35)
        self.btn_sync_height.clicked.connect(self.sync_height_requested.emit)
        layout.addWidget(self.btn_sync_height)
        
        layout.addStretch()


class ControlPanel(QWidget):
    """控制面板主类 V2.0 - 手风琴布局"""
    
    pdf_load_requested = pyqtSignal()
    csv_load_requested = pyqtSignal()
    generate_requested = pyqtSignal()
    preview_requested = pyqtSignal()
    box_deleted = pyqtSignal(int)
    boxes_updated = pyqtSignal()  # 选区更新信号（用于重绘画布）
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.csv_handler = CSVHandler()
        self.boxes: List[BoundingBox] = []
        self.current_box_index = -1
        self.box_widgets: List[BoxConfigWidget] = []
        self.setup_ui()
    
    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(10)
        
        # 手风琴容器
        self.toolbox = QToolBox()
        
        # ====== 面板 1: 文件与全局设置 ======
        self.file_panel = self._create_file_panel()
        self.toolbox.addItem(self.file_panel, "文件与全局设置")
        
        # ====== 面板 2: 多选框对齐同步 ======
        self.alignment_panel = AlignmentPanel()
        self.alignment_panel.align_left_requested.connect(self.on_align_left)
        self.alignment_panel.sync_width_requested.connect(self.on_sync_width)
        self.alignment_panel.sync_height_requested.connect(self.on_sync_height)
        self.toolbox.addItem(self.alignment_panel, "多选框对齐同步")
        
        # ====== 动态面板: Box 配置 ======
        # 这些面板会在有选区时动态添加
        self.box_panels: List[QWidget] = []
        
        main_layout.addWidget(self.toolbox, 1)
        
        # 执行区
        exec_group = QGroupBox("执行")
        exec_layout = QVBoxLayout(exec_group)
        
        self.btn_preview = QPushButton("预览当前设置")
        self.btn_preview.setMinimumHeight(40)
        self.btn_preview.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.btn_preview.clicked.connect(self.preview_requested.emit)
        exec_layout.addWidget(self.btn_preview)
        
        self.btn_generate = QPushButton("一键批量生成 PDF")
        self.btn_generate.setMinimumHeight(45)
        self.btn_generate.setStyleSheet("background-color: #2196F3; color: white; font-weight: bold;")
        self.btn_generate.clicked.connect(self.generate_requested.emit)
        exec_layout.addWidget(self.btn_generate)
        
        main_layout.addWidget(exec_group)
        
        # 状态栏
        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet("color: #666; font-size: 11px;")
        main_layout.addWidget(self.status_label)
    
    def _create_file_panel(self) -> QWidget:
        """创建文件面板"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        
        self.btn_load_pdf = QPushButton("加载 PDF 模板")
        self.btn_load_pdf.setMinimumHeight(35)
        self.btn_load_pdf.clicked.connect(self.pdf_load_requested.emit)
        layout.addWidget(self.btn_load_pdf)
        
        self.btn_load_csv = QPushButton("加载 CSV 数据")
        self.btn_load_csv.setMinimumHeight(35)
        self.btn_load_csv.clicked.connect(self.csv_load_requested.emit)
        layout.addWidget(self.btn_load_csv)
        
        self.lbl_csv_info = QLabel("未加载CSV文件")
        self.lbl_csv_info.setWordWrap(True)
        layout.addWidget(self.lbl_csv_info)
        
        layout.addStretch()
        return panel
    
    def _create_box_panel(self, box: BoundingBox, index: int) -> QWidget:
        """创建单个选区的配置面板"""
        csv_columns = self.csv_handler.data.headers if self.csv_handler.data else []
        
        panel = QWidget()
        layout = QVBoxLayout(panel)
        
        config_widget = BoxConfigWidget(box, csv_columns)
        config_widget.config_changed.connect(self.on_box_config_changed)
        config_widget.delete_requested.connect(lambda idx=index: self.on_delete_box(idx))
        
        self.box_widgets.append(config_widget)
        layout.addWidget(config_widget)
        
        return panel
    
    # ====== 对齐同步功能 ======
    
    def on_align_left(self):
        """向 Box 1 左对齐"""
        if len(self.boxes) < 2:
            QMessageBox.information(self, "提示", "至少需要 2 个选区才能对齐")
            return
        
        anchor_box = self.boxes[0]
        anchor_x0 = anchor_box.x0
        
        for box in self.boxes[1:]:
            # 平移 x0 到锚点位置，保持宽度不变
            width = box.width
            box.x0 = anchor_x0
            box.x1 = anchor_x0 + width
        
        self.boxes_updated.emit()
        self.status_label.setText(f"已将 {len(self.boxes)-1} 个选区左对齐到 Box 1")
    
    def on_sync_width(self):
        """同步 Box 1 宽度"""
        if len(self.boxes) < 2:
            QMessageBox.information(self, "提示", "至少需要 2 个选区才能同步")
            return
        
        anchor_box = self.boxes[0]
        anchor_width = anchor_box.width
        
        for box in self.boxes[1:]:
            # 调整 x1 使宽度与锚点相同
            box.x1 = box.x0 + anchor_width
        
        self.boxes_updated.emit()
        self.status_label.setText(f"已将 {len(self.boxes)-1} 个选区宽度同步为 {anchor_width:.1f}pt")
    
    def on_sync_height(self):
        """同步 Box 1 高度"""
        if len(self.boxes) < 2:
            QMessageBox.information(self, "提示", "至少需要 2 个选区才能同步")
            return
        
        anchor_box = self.boxes[0]
        anchor_height = anchor_box.height
        
        for box in self.boxes[1:]:
            # 调整 y1 使高度与锚点相同
            box.y1 = box.y0 + anchor_height
        
        self.boxes_updated.emit()
        self.status_label.setText(f"已将 {len(self.boxes)-1} 个选区高度同步为 {anchor_height:.1f}pt")
    
    # ====== 文件操作 ======
    
    def load_csv_file(self, filepath: str) -> bool:
        """加载CSV文件"""
        try:
            self.csv_handler.load(filepath)
            self.update_csv_info()
            self.update_box_panels()
            return True
        except Exception as e:
            QMessageBox.critical(self, "错误", f"加载CSV失败:\n{str(e)}")
            return False
    
    def update_csv_info(self):
        """更新CSV信息显示"""
        if self.csv_handler.data:
            info = f"已加载: {self.csv_handler.data.row_count} 行, {self.csv_handler.data.column_count} 列\n"
            info += f"列: {', '.join(self.csv_handler.data.headers[:5])}"
            if self.csv_handler.data.column_count > 5:
                info += "..."
            self.lbl_csv_info.setText(info)
        else:
            self.lbl_csv_info.setText("未加载CSV文件")
    
    def update_box_panels(self):
        """更新选区面板"""
        # 清除旧的选区面板
        for widget in self.box_widgets:
            widget.deleteLater()
        self.box_widgets.clear()
        
        # 移除旧的选区面板 (从索引 2 开始，保留文件面板和对齐面板)
        while self.toolbox.count() > 2:
            self.toolbox.removeItem(2)
        
        # 添加新的选区面板
        for i, box in enumerate(self.boxes):
            panel = self._create_box_panel(box, i)
            self.toolbox.addItem(panel, f"{box.name} 配置")
    
    def on_box_config_changed(self):
        """选区配置变更"""
        pass
    
    def on_delete_box(self, index: int):
        """删除选区"""
        if 0 <= index < len(self.boxes):
            self.boxes.pop(index)
            self.update_box_panels()
            self.box_deleted.emit(index)
    
    def set_boxes(self, boxes: List[BoundingBox]):
        """设置选区列表"""
        self.boxes = boxes
        self.update_box_panels()
    
    def add_box(self, box: BoundingBox):
        """添加选区"""
        box.name = f"Box {len(self.boxes) + 1}"
        self.boxes.append(box)
        self.update_box_panels()
        # 自动展开新添加的选区面板
        self.toolbox.setCurrentIndex(self.toolbox.count() - 1)
    
    def get_csv_data(self) -> Optional[CSVData]:
        """获取CSV数据"""
        return self.csv_handler.data
    
    def set_status(self, message: str):
        """设置状态信息"""
        self.status_label.setText(message)
    
    def get_valid_boxes(self) -> List[BoundingBox]:
        """获取有效的选区(已绑定CSV列)"""
        return [box for box in self.boxes if box.config.csv_column >= 0]
