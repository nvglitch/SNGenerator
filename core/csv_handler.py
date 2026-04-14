"""
CSV 数据处理模块
"""
import csv
import os
from typing import List, Dict, Optional, Iterator
from dataclasses import dataclass


@dataclass
class CSVData:
    """CSV数据容器"""
    headers: List[str]
    rows: List[List[str]]
    filepath: str
    
    @property
    def row_count(self) -> int:
        """数据行数(不含表头)"""
        return len(self.rows)
    
    @property
    def column_count(self) -> int:
        """列数"""
        return len(self.headers)
    
    def get_column_data(self, column_index: int) -> List[str]:
        """获取指定列的数据"""
        if 0 <= column_index < self.column_count:
            return [row[column_index] for row in self.rows]
        return []
    
    def get_row_data(self, row_index: int) -> Dict[str, str]:
        """获取指定行的数据(字典格式)"""
        if 0 <= row_index < len(self.rows):
            return dict(zip(self.headers, self.rows[row_index]))
        return {}
    
    def get_cell(self, row_index: int, column_index: int) -> str:
        """获取指定单元格的数据"""
        if 0 <= row_index < len(self.rows) and 0 <= column_index < self.column_count:
            return self.rows[row_index][column_index]
        return ""


class CSVHandler:
    """CSV处理器"""
    
    # 支持的编码列表
    ENCODINGS = ['utf-8-sig', 'utf-8', 'gbk', 'gb2312', 'gb18030', 'big5', 'latin-1']
    
    def __init__(self):
        self._data: Optional[CSVData] = None
    
    @property
    def data(self) -> Optional[CSVData]:
        """获取当前加载的CSV数据"""
        return self._data
    
    def load(self, filepath: str) -> CSVData:
        """
        加载CSV文件
        
        Args:
            filepath: CSV文件路径
        
        Returns:
            CSVData对象
        
        Raises:
            FileNotFoundError: 文件不存在
            ValueError: 文件格式错误
        """
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"文件不存在: {filepath}")
        
        # 尝试不同编码
        for encoding in self.ENCODINGS:
            try:
                with open(filepath, 'r', encoding=encoding, newline='') as f:
                    # 检测分隔符
                    sample = f.read(4096)
                    f.seek(0)
                    
                    sniffer = csv.Sniffer()
                    try:
                        dialect = sniffer.sniff(sample)
                        delimiter = dialect.delimiter
                    except:
                        delimiter = ','  # 默认逗号
                    
                    reader = csv.reader(f, delimiter=delimiter)
                    rows = list(reader)
                    
                    if not rows:
                        raise ValueError("CSV文件为空")
                    
                    # 第一行作为表头
                    headers = rows[0]
                    data_rows = rows[1:]
                    
                    # 清理数据(去除空白)
                    headers = [h.strip() for h in headers]
                    data_rows = [[cell.strip() for cell in row] for row in data_rows]
                    
                    self._data = CSVData(
                        headers=headers,
                        rows=data_rows,
                        filepath=filepath
                    )
                    return self._data
                    
            except UnicodeDecodeError:
                continue
            except Exception as e:
                raise ValueError(f"读取CSV失败: {str(e)}")
        
        raise ValueError(f"无法识别文件编码: {filepath}")
    
    def get_preview_data(self, max_rows: int = 5) -> List[Dict[str, str]]:
        """获取预览数据(前N行)"""
        if not self._data:
            return []
        
        preview = []
        for i in range(min(max_rows, len(self._data.rows))):
            preview.append(self._data.get_row_data(i))
        return preview
    
    def validate_column_index(self, index: int) -> bool:
        """验证列索引是否有效"""
        if not self._data:
            return False
        return 0 <= index < self._data.column_count
    
    def iter_rows(self) -> Iterator[List[str]]:
        """迭代所有数据行"""
        if self._data:
            for row in self._data.rows:
                yield row
