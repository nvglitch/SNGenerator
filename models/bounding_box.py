"""
选区(Bounding Box)数据模型
定义用户在PDF上绘制的矩形区域及其配置
"""
from dataclasses import dataclass, field
from typing import Optional, Literal
from enum import Enum


class BarcodeType(Enum):
    """条码类型"""
    CODE128 = "code128"
    CODE39 = "code39"
    EAN13 = "ean13"
    EAN8 = "ean8"
    UPCA = "upca"
    QR = "qr"


class LayoutType(Enum):
    """布局类型：条码和文本的相对位置"""
    BARCODE_TOP = "barcode_top"      # 条码在上，文本在下
    BARCODE_BOTTOM = "barcode_bottom"  # 文本在上，条码在下


class AlignType(Enum):
    """对齐方式"""
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


@dataclass
class BoxConfig:
    """单个选区的配置"""
    # 基础配置
    prefix: str = ""                    # 前缀文本
    suffix: str = ""                    # 后缀文本
    csv_column: int = 0                 # 绑定的CSV列索引
    
    # 条码配置
    barcode_type: BarcodeType = BarcodeType.CODE128
    show_barcode: bool = True           # 是否显示条码
    
    # 布局配置
    layout: LayoutType = LayoutType.BARCODE_TOP
    align: AlignType = AlignType.CENTER
    
    # 间距配置
    padding: float = 0.0                # 内边距(mm)，默认0
    spacing: float = 0.75               # 条码与文本间距(mm)，默认0.75
    
    # 字体配置
    font_size: Optional[float] = None   # 字体大小(pt)，None表示自动
    font_family: str = "Arial"
    use_auto_font_size: bool = True     # 是否使用自动字号
    font_file: str = ""                 # 自定义字体文件路径(.ttf/.otf)
    
    # 显示配置
    show_text: bool = True              # 是否显示文本
    text_format: str = "{prefix}{data}{suffix}"  # 文本格式模板


@dataclass
class BoundingBox:
    """选区(Bounding Box)模型"""
    # 坐标(以PDF页面左下角为原点，单位：点pt，1pt = 1/72 inch)
    x0: float = 0.0
    y0: float = 0.0
    x1: float = 0.0
    y1: float = 0.0
    
    # 配置
    config: BoxConfig = field(default_factory=BoxConfig)
    
    # 元数据
    name: str = ""                      # 选区名称(如 "Box 1")
    page_number: int = 0                # 所在页码
    
    @property
    def width(self) -> float:
        """选区宽度"""
        return abs(self.x1 - self.x0)
    
    @property
    def height(self) -> float:
        """选区高度"""
        return abs(self.y1 - self.y0)
    
    @property
    def center_x(self) -> float:
        """中心点X坐标"""
        return (self.x0 + self.x1) / 2
    
    @property
    def center_y(self) -> float:
        """中心点Y坐标"""
        return (self.y0 + self.y1) / 2
    
    def is_valid(self) -> bool:
        """检查选区是否有效"""
        return self.width > 5 and self.height > 5  # 最小5pt
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            'x0': self.x0,
            'y0': self.y0,
            'x1': self.x1,
            'y1': self.y1,
            'name': self.name,
            'page_number': self.page_number,
            'config': {
                'prefix': self.config.prefix,
                'suffix': self.config.suffix,
                'csv_column': self.config.csv_column,
                'barcode_type': self.config.barcode_type.value,
                'show_barcode': self.config.show_barcode,
                'layout': self.config.layout.value,
                'align': self.config.align.value,
                'padding': self.config.padding,
                'spacing': self.config.spacing,
                'font_size': self.config.font_size,
                'font_family': self.config.font_family,
                'show_text': self.config.show_text,
                'text_format': self.config.text_format,
            }
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'BoundingBox':
        """从字典创建"""
        config_data = data.get('config', {})
        config = BoxConfig(
            prefix=config_data.get('prefix', ''),
            suffix=config_data.get('suffix', ''),
            csv_column=config_data.get('csv_column', 0),
            barcode_type=BarcodeType(config_data.get('barcode_type', 'code128')),
            show_barcode=config_data.get('show_barcode', True),
            layout=LayoutType(config_data.get('layout', 'barcode_top')),
            align=AlignType(config_data.get('align', 'center')),
            padding=config_data.get('padding', 2.0),
            spacing=config_data.get('spacing', 1.0),
            font_size=config_data.get('font_size'),
            font_family=config_data.get('font_family', 'Arial'),
            show_text=config_data.get('show_text', True),
            text_format=config_data.get('text_format', '{prefix}{data}{suffix}'),
        )
        return cls(
            x0=data.get('x0', 0.0),
            y0=data.get('y0', 0.0),
            x1=data.get('x1', 0.0),
            y1=data.get('y1', 0.0),
            config=config,
            name=data.get('name', ''),
            page_number=data.get('page_number', 0),
        )
