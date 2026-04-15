"""
控制面板 V2.1
自定义手风琴布局 + 多选框对齐同步
"""
import os
from typing import Optional, List
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QGroupBox, QRadioButton, QButtonGroup,
    QCheckBox, QFileDialog, QScrollArea, QFrame, QMessageBox,
    QDoubleSpinBox, QProgressDialog, QStackedWidget
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from models.bounding_box import BoundingBox, BarcodeType, LayoutType, AlignType
from core.csv_handler import CSVHandler, CSVData


class AccordionItem(QWidget):
    """手风琴单项（自定义实现，支持全部折叠）"""
    
    toggled = pyqtSignal(int, bool)  # index, is_expanded
    
    def __init__(self, title: str, index: int, parent=None):
        super().__init__(parent)
        self.index = index
        self.title = title
        self.is_expanded = False
        self.setup_ui()
    
    def setup_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setSpacing(0)
        self.main_layout.setContentsMargins(0, 2, 0, 2)
        
        # 标题按钮
        self.header_btn = QPushButton(f"▶  {self.title}")
        self.header_btn.setCheckable(True)
        self.header_btn.setMinimumHeight(36)
        self.header_btn.setStyleSheet("""
            QPushButton {
                background-color: #f5f5f5;
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 8px 12px;
                text-align: left;
                font-weight: bold;
                color: #333;
            }
            QPushButton:hover {
                background-color: #e8e8e8;
            }
            QPushButton:checked {
                background-color: #2196F3;
                color: white;
                border-color: #1976D2;
            }
        """)
        self.header_btn.clicked.connect(self.on_header_clicked)
        self.main_layout.addWidget(self.header_btn)
        
        # 内容容器
        self.content_container = QWidget()
        self.content_container.setVisible(False)
        self.content_layout = QVBoxLayout(self.content_container)
        self.content_layout.setContentsMargins(8, 8, 8, 8)
        self.content_layout.setSpacing(8)
        
        self.main_layout.addWidget(self.content_container)
    
    def on_header_clicked(self):
        """标题点击事件"""
        self.is_expanded = not self.is_expanded
        self.update_state()
        self.toggled.emit(self.index, self.is_expanded)
    
    def set_expanded(self, expanded: bool):
        """设置展开状态"""
        self.is_expanded = expanded
        self.update_state()
    
    def update_state(self):
        """更新UI状态"""
        self.header_btn.setChecked(self.is_expanded)
        self.content_container.setVisible(self.is_expanded)
        
        # 更新箭头方向
        if self.is_expanded:
            self.header_btn.setText(f"▼  {self.title}")
        else:
            self.header_btn.setText(f"▶  {self.title}")
    
    def set_content(self, widget: QWidget):
        """设置内容控件"""
        # 清除旧内容
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
        
        self.content_layout.addWidget(widget)


class BoxConfigWidget(QWidget):
    """单个选区配置控件"""
    
    config_changed = pyqtSignal()
    delete_requested = pyqtSignal()
    
    def __init__(self, box: BoundingBox, csv_columns: List[str], parent=None):
        super().__init__(parent)
        self.box = box
        self.csv_columns = csv_columns
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # 尺寸信息
        title = QLabel(f"<b>尺寸:</b> {self.box.width:.1f} x {self.box.height:.1f} pt")
        title.setStyleSheet("color: #666; font-size: 11px;")
        layout.addWidget(title)

        # 位置调节
        position_group = QGroupBox("位置调节 (pt)")
        position_layout = QVBoxLayout(position_group)

        # X坐标（左右位置）
        x_layout = QHBoxLayout()
        x_layout.addWidget(QLabel("X (左):"))
        self.x_spin = QDoubleSpinBox()
        self.x_spin.setRange(0, 2000)
        self.x_spin.setDecimals(1)
        self.x_spin.setSingleStep(1)
        self.x_spin.setValue(self.box.x0)
        self.x_spin.valueChanged.connect(self.on_position_changed)
        x_layout.addWidget(self.x_spin)
        position_layout.addLayout(x_layout)

        # Y坐标（上下位置）
        y_layout = QHBoxLayout()
        y_layout.addWidget(QLabel("Y (下):"))
        self.y_spin = QDoubleSpinBox()
        self.y_spin.setRange(0, 2000)
        self.y_spin.setDecimals(1)
        self.y_spin.setSingleStep(1)
        self.y_spin.setValue(self.box.y0)
        self.y_spin.valueChanged.connect(self.on_position_changed)
        y_layout.addWidget(self.y_spin)
        position_layout.addLayout(y_layout)

        # 宽度调节
        w_layout = QHBoxLayout()
        w_layout.addWidget(QLabel("宽度:"))
        self.w_spin = QDoubleSpinBox()
        self.w_spin.setRange(10, 1000)
        self.w_spin.setDecimals(1)
        self.w_spin.setSingleStep(1)
        self.w_spin.setValue(self.box.width)
        self.w_spin.valueChanged.connect(self.on_position_changed)
        w_layout.addWidget(self.w_spin)
        position_layout.addLayout(w_layout)

        # 高度调节
        h_layout = QHBoxLayout()
        h_layout.addWidget(QLabel("高度:"))
        self.h_spin = QDoubleSpinBox()
        self.h_spin.setRange(10, 1000)
        self.h_spin.setDecimals(1)
        self.h_spin.setSingleStep(1)
        self.h_spin.setValue(self.box.height)
        self.h_spin.valueChanged.connect(self.on_position_changed)
        h_layout.addWidget(self.h_spin)
        position_layout.addLayout(h_layout)

        layout.addWidget(position_group)
        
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

        # 字体文件选择
        font_file_group = QGroupBox("自定义字体")
        font_file_layout = QVBoxLayout(font_file_group)

        font_file_hlayout = QHBoxLayout()
        self.font_file_label = QLabel("使用系统字体")
        self.font_file_label.setStyleSheet("color: #666; font-size: 11px;")
        self.font_file_label.setWordWrap(True)
        font_file_hlayout.addWidget(self.font_file_label, stretch=1)

        self.btn_select_font = QPushButton("选择字体...")
        self.btn_select_font.setMaximumWidth(100)
        self.btn_select_font.clicked.connect(self.on_select_font)
        font_file_hlayout.addWidget(self.btn_select_font)

        font_file_layout.addLayout(font_file_hlayout)

        self.btn_clear_font = QPushButton("清除自定义字体")
        self.btn_clear_font.setStyleSheet("color: #666;")
        self.btn_clear_font.clicked.connect(self.on_clear_font)
        self.btn_clear_font.setVisible(bool(self.box.config.font_file))
        font_file_layout.addWidget(self.btn_clear_font)

        layout.addWidget(font_file_group)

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

    def on_select_font(self):
        """选择字体文件"""
        # 默认打开系统字体目录
        font_dir = r"C:\Windows\Fonts"
        if not os.path.exists(font_dir):
            font_dir = ""

        filepath, _ = QFileDialog.getOpenFileName(
            self, "选择字体文件", font_dir,
            "字体文件 (*.ttf *.otf *.TTF *.OTF)"
        )
        if filepath:
            self.box.config.font_file = filepath
            # 显示文件名（截断）
            font_name = os.path.basename(filepath)
            if len(font_name) > 30:
                font_name = font_name[:15] + "..." + font_name[-12:]
            self.font_file_label.setText(f"字体: {font_name}")
            self.font_file_label.setStyleSheet("color: #2196F3; font-size: 11px;")
            self.btn_clear_font.setVisible(True)
            self.config_changed.emit()

    def on_clear_font(self):
        """清除自定义字体"""
        self.box.config.font_file = ""
        self.font_file_label.setText("使用系统字体")
        self.font_file_label.setStyleSheet("color: #666; font-size: 11px;")
        self.btn_clear_font.setVisible(False)
        self.config_changed.emit()

    def on_position_changed(self):
        """位置或尺寸变更"""
        # 获取新值
        new_x = self.x_spin.value()
        new_y = self.y_spin.value()
        new_w = self.w_spin.value()
        new_h = self.h_spin.value()

        # 更新Box坐标
        self.box.x0 = new_x
        self.box.y0 = new_y
        self.box.x1 = new_x + new_w
        self.box.y1 = new_y + new_h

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
    """控制面板主类 V2.1 - 自定义手风琴布局"""

    pdf_load_requested = pyqtSignal()
    csv_load_requested = pyqtSignal()
    generate_requested = pyqtSignal()
    preview_requested = pyqtSignal()
    box_deleted = pyqtSignal(int)
    boxes_updated = pyqtSignal()  # 选区更新信号（用于重绘画布）
    reset_requested = pyqtSignal()  # 恢复默认信号
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.csv_handler = CSVHandler()
        self.boxes: List[BoundingBox] = []
        self.current_box_index = -1
        self.accordion_items: List[AccordionItem] = []
        self.setup_ui()
    
    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setSpacing(5)
        
        # 手风琴容器（使用QScrollArea支持滚动）
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        
        self.accordion_container = QWidget()
        self.accordion_layout = QVBoxLayout(self.accordion_container)
        self.accordion_layout.setSpacing(2)
        self.accordion_layout.setContentsMargins(0, 0, 0, 0)
        self.accordion_layout.addStretch()
        
        scroll.setWidget(self.accordion_container)
        main_layout.addWidget(scroll, 1)
        
        # 初始化面板
        self._init_panels()
        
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
        
        exec_layout.addSpacing(10)
        
        self.btn_reset = QPushButton("恢复默认")
        self.btn_reset.setMinimumHeight(35)
        self.btn_reset.setStyleSheet("background-color: #757575; color: white;")
        self.btn_reset.clicked.connect(self.reset_requested.emit)
        exec_layout.addWidget(self.btn_reset)
        
        main_layout.addWidget(exec_group)
        
        # 状态栏
        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet("color: #666; font-size: 11px;")
        main_layout.addWidget(self.status_label)
    
    def _init_panels(self):
        """初始化面板"""
        # 文件面板
        self.file_panel = self._create_file_panel()
        file_item = AccordionItem("文件与全局设置", 0)
        file_item.set_content(self.file_panel)
        file_item.toggled.connect(self.on_accordion_toggled)
        self.accordion_items.append(file_item)
        self.accordion_layout.insertWidget(0, file_item)
        
        # 对齐面板
        self.alignment_panel = AlignmentPanel()
        self.alignment_panel.align_left_requested.connect(self.on_align_left)
        self.alignment_panel.sync_width_requested.connect(self.on_sync_width)
        self.alignment_panel.sync_height_requested.connect(self.on_sync_height)
        align_item = AccordionItem("多选框对齐同步", 1)
        align_item.set_content(self.alignment_panel)
        align_item.toggled.connect(self.on_accordion_toggled)
        self.accordion_items.append(align_item)
        self.accordion_layout.insertWidget(1, align_item)
    
    def _create_file_panel(self) -> QWidget:
        """创建文件面板"""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(5, 5, 5, 5)
        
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
    
    def on_accordion_toggled(self, index: int, is_expanded: bool):
        """手风琴项切换事件"""
        if is_expanded:
            # 展开当前项，折叠其他项（可选：如果要支持多开，删除这行）
            for i, item in enumerate(self.accordion_items):
                if i != index:
                    item.set_expanded(False)
    
    # ====== 对齐同步功能 ======
    
    def on_align_left(self):
        """向 Box 1 左对齐"""
        if len(self.boxes) < 2:
            QMessageBox.information(self, "提示", "至少需要 2 个选区才能对齐")
            return
        
        anchor_box = self.boxes[0]
        anchor_x0 = anchor_box.x0
        
        for box in self.boxes[1:]:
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
        
        anchor_width = self.boxes[0].width
        for box in self.boxes[1:]:
            box.x1 = box.x0 + anchor_width
        
        self.boxes_updated.emit()
        self.status_label.setText(f"已将 {len(self.boxes)-1} 个选区宽度同步为 {anchor_width:.1f}pt")
    
    def on_sync_height(self):
        """同步 Box 1 高度"""
        if len(self.boxes) < 2:
            QMessageBox.information(self, "提示", "至少需要 2 个选区才能同步")
            return
        
        anchor_height = self.boxes[0].height
        for box in self.boxes[1:]:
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
        # 移除旧的选区面板（从索引2开始）
        while len(self.accordion_items) > 2:
            item = self.accordion_items.pop()
            item.deleteLater()
        
        # 添加新的选区面板
        csv_columns = self.csv_handler.data.headers if self.csv_handler.data else []
        
        for i, box in enumerate(self.boxes):
            config_widget = BoxConfigWidget(box, csv_columns)
            config_widget.config_changed.connect(self.on_box_config_changed)
            config_widget.delete_requested.connect(lambda idx=i: self.on_delete_box(idx))
            
            item = AccordionItem(f"{box.name} 配置", i + 2)
            item.set_content(config_widget)
            item.toggled.connect(self.on_accordion_toggled)
            
            self.accordion_items.append(item)
            self.accordion_layout.insertWidget(self.accordion_layout.count() - 1, item)
    
    def on_box_config_changed(self):
        """选区配置变更（包括位置调节）"""
        # 通知主窗口重绘画布（用于位置调节后的实时更新）
        self.boxes_updated.emit()
    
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
        # 展开新添加的选区面板
        if len(self.accordion_items) > 2:
            self.accordion_items[-1].set_expanded(True)
    
    def get_csv_data(self) -> Optional[CSVData]:
        """获取CSV数据"""
        return self.csv_handler.data
    
    def set_status(self, message: str):
        """设置状态信息"""
        self.status_label.setText(message)
    
    def get_valid_boxes(self) -> List[BoundingBox]:
        """获取有效的选区(已绑定CSV列)"""
        return [box for box in self.boxes if box.config.csv_column >= 0]
