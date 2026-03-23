import os
import csv
from datetime import datetime
from typing import Dict, Any, List
from openpyxl import load_workbook
from pydantic import BaseModel

class VerificationResult(BaseModel):
    filename: str
    file_size_bytes: int
    row_count: int
    column_count: int
    headers: List[str]
    download_time: str
    is_valid: bool

class FileVerifier:
    """
    验证已下载文件的完整性。
    """
    def verify(self, filepath: str) -> VerificationResult:
        filename = os.path.basename(filepath)
        file_size = os.path.getsize(filepath)
        ext = os.path.splitext(filepath)[1].lower()
        
        row_count = 0
        column_count = 0
        headers = []
        
        try:
            if ext == '.csv':
                row_count, column_count, headers = self._analyze_csv(filepath)
            elif ext == '.xlsx':
                row_count, column_count, headers = self._analyze_xlsx(filepath)
        except Exception as e:
            print(f"Error verifying file {filename}: {str(e)}")
            
        is_valid = row_count > 0 and file_size > 1024 # 简易校验：行数 > 0 且文件 > 1KB
        
        return VerificationResult(
            filename=filename,
            file_size_bytes=file_size,
            row_count=row_count,
            column_count=column_count,
            headers=headers,
            download_time=datetime.now().isoformat(),
            is_valid=is_valid
        )

    def _analyze_csv(self, filepath: str):
        with open(filepath, 'r', encoding='utf-8-sig', errors='ignore') as f:
            reader = csv.reader(f)
            headers = next(reader, [])
            count = sum(1 for _ in reader) # 高效统计行数
            return count, len(headers), headers[:10] # 只取前10列头

    def _analyze_xlsx(self, filepath: str):
        # 使用 read_only=True 节省内存
        wb = load_workbook(filepath, read_only=True)
        ws = wb.active
        # 获取最大行数和列数
        row_count = ws.max_row - 1 if ws.max_row else 0
        col_count = ws.max_column or 0
        
        headers = []
        # 读取第一行作为表头
        for cell in next(ws.iter_rows(min_row=1, max_row=1), []):
            headers.append(str(cell.value))
            
        wb.close()
        return row_count, col_count, headers[:10]
