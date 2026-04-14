"""
条码生成器
使用 python-barcode 库生成条码图像
"""
import io
from typing import Optional
from PIL import Image
import barcode
from barcode.writer import ImageWriter
from models.bounding_box import BarcodeType


class BarcodeGenerator:
    """条码生成器"""
    
    # 条码类型映射
    BARCODE_CLASSES = {
        BarcodeType.CODE128: barcode.codex.Code128,
        BarcodeType.CODE39: barcode.codex.Code39,
        BarcodeType.EAN13: barcode.ean.EuropeanArticleNumber13,
        BarcodeType.EAN8: barcode.ean.EuropeanArticleNumber8,
        BarcodeType.UPCA: barcode.upc.UniversalProductCodeA,
    }
    
    @classmethod
    def generate(
        cls,
        data: str,
        barcode_type: BarcodeType = BarcodeType.CODE128,
        width: Optional[int] = None,
        height: Optional[int] = None,
        dpi: int = 300
    ) -> Image.Image:
        """
        生成条码图像（无文字，纯条码线条）
        
        Args:
            data: 条码数据
            barcode_type: 条码类型
            width: 目标宽度(px)
            height: 目标高度(px)
            dpi: 图像DPI
        
        Returns:
            PIL Image对象
        """
        if barcode_type == BarcodeType.QR:
            return cls._generate_qr(data, width, height)
        
        # 获取条码类
        barcode_class = cls.BARCODE_CLASSES.get(barcode_type)
        if not barcode_class:
            raise ValueError(f"不支持的条码类型: {barcode_type}")
        
        # 必须显式实例化 ImageWriter
        writer = ImageWriter()
        
        # 创建条码实例
        code = barcode_class(data, writer=writer)
        
        # 必须在 render 时传入 options 字典来关闭文字和静区
        options = {
            'write_text': False,        # 关键：关闭自带文字
            'module_height': 15.0,      # 模块高度(mm)
            'quiet_zone': 0.0,          # 关键：消除静区，让条码黑线紧贴边缘
        }
        
        # 生成干净的、纯线条的条码图片
        barcode_image = code.render(options)
        
        # 调整尺寸（如果需要）
        if width and height:
            barcode_image = barcode_image.resize((width, height), Image.Resampling.LANCZOS)
        elif width:
            ratio = width / barcode_image.width
            new_height = int(barcode_image.height * ratio)
            barcode_image = barcode_image.resize((width, new_height), Image.Resampling.LANCZOS)
        elif height:
            ratio = height / barcode_image.height
            new_width = int(barcode_image.width * ratio)
            barcode_image = barcode_image.resize((new_width, height), Image.Resampling.LANCZOS)
        
        return barcode_image.convert('RGB')
    
    @classmethod
    def _generate_qr(
        cls,
        data: str,
        width: Optional[int] = None,
        height: Optional[int] = None
    ) -> Image.Image:
        """生成QR码 (需要qrcode库)"""
        try:
            import qrcode
        except ImportError:
            raise ImportError("生成QR码需要安装qrcode库: pip install qrcode[pil]")
        
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=10,
            border=2,
        )
        qr.add_data(data)
        qr.make(fit=True)
        
        image = qr.make_image(fill_color="black", back_color="white")
        
        # 调整尺寸
        target_size = width or height or 200
        image = image.resize((target_size, target_size), Image.Resampling.LANCZOS)
        
        return image.convert('RGB')
    
    @classmethod
    def get_barcode_size(
        cls,
        data: str,
        barcode_type: BarcodeType = BarcodeType.CODE128,
        dpi: int = 300
    ) -> tuple:
        """
        获取条码的原始尺寸
        
        Returns:
            (width_px, height_px)
        """
        image = cls.generate(data, barcode_type, dpi=dpi)
        return image.size
