# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 文件处理模块
实现多种格式文件的读取、批量处理和进度跟踪功能
"""

import os
import re
import chardet
from typing import List, Dict, Tuple, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

# 导入配置
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import FILE_CONFIG, INPUT_DIR, OUTPUT_DIR


@dataclass
class FileInfo:
    """
    文件信息数据类
    """
    file_path: str
    file_name: str
    file_ext: str
    file_size: int
    file_type: str  # "text", "document", "presentation", "spreadsheet"
    encoding: str = "utf-8"
    text_content: str = ""
    error_message: str = ""
    is_successful: bool = True


@dataclass
class BatchProgress:
    """
    批量处理进度数据类
    """
    total_files: int
    processed_files: int
    successful_files: int
    failed_files: int
    current_file: str = ""
    current_progress: float = 0.0
    is_complete: bool = False
    errors: List[Tuple[str, str]] = field(default_factory=list)  # (文件名, 错误信息)


class FileHandler:
    """
    文件处理器类
    支持读取多种格式的文件并提取文本内容
    """
    
    def __init__(self):
        """
        初始化文件处理器
        """
        self.supported_formats = FILE_CONFIG["supported_formats"]
        self.max_file_size = FILE_CONFIG["max_file_size"] * 1024 * 1024  # 转换为字节
        
        # 尝试导入各种文件处理库
        self._init_libraries()
    
    def _init_libraries(self):
        """
        初始化文件处理库
        """
        # Word文档处理
        self.docx_available = False
        try:
            from docx import Document
            self.Document = Document
            self.docx_available = True
        except ImportError:
            pass
        
        # PDF处理
        self.pdf_available = False
        try:
            import PyPDF2
            self.PyPDF2 = PyPDF2
            self.pdf_available = True
        except ImportError:
            pass
        
        # PowerPoint处理
        self.pptx_available = False
        try:
            from pptx import Presentation
            self.Presentation = Presentation
            self.pptx_available = True
        except ImportError:
            pass
        
        # Excel处理
        self.excel_available = False
        try:
            import openpyxl
            self.openpyxl = openpyxl
            self.excel_available = True
        except ImportError:
            pass
    
    def detect_encoding(self, file_path: str) -> str:
        """
        检测文件编码
        
        Args:
            file_path: 文件路径
            
        Returns:
            检测到的编码
        """
        try:
            with open(file_path, 'rb') as f:
                raw_data = f.read(10000)  # 读取前10KB进行检测
                result = chardet.detect(raw_data)
                encoding = result['encoding'] if result else 'utf-8'
                
                # 处理常见编码别名
                encoding_aliases = {
                    'GB2312': 'gbk',
                    'GBK': 'gbk',
                    'GB18030': 'gb18030',
                    'Big5': 'big5',
                }
                
                if encoding:
                    encoding = encoding_aliases.get(encoding.upper(), encoding)
                
                return encoding or 'utf-8'
        except Exception as e:
            print(f"编码检测出错: {e}")
            return 'utf-8'
    
    def get_file_type(self, file_ext: str) -> str:
        """
        获取文件类型
        
        Args:
            file_ext: 文件扩展名（带点）
            
        Returns:
            文件类型: "text", "document", "presentation", "spreadsheet", "unknown"
        """
        ext_lower = file_ext.lower()
        
        for file_type, extensions in self.supported_formats.items():
            if ext_lower in extensions:
                return file_type
        
        return "unknown"
    
    def read_text_file(self, file_path: str, encoding: str = None) -> str:
        """
        读取文本文件
        
        Args:
            file_path: 文件路径
            encoding: 编码格式，如果不指定则自动检测
            
        Returns:
            文件内容文本
        """
        if encoding is None:
            encoding = self.detect_encoding(file_path)
        
        # 尝试多种编码
        encodings_to_try = [encoding, 'utf-8', 'gbk', 'gb18030', 'big5', 'latin-1']
        
        for enc in encodings_to_try:
            try:
                with open(file_path, 'r', encoding=enc) as f:
                    return f.read()
            except (UnicodeDecodeError, UnicodeError):
                continue
            except Exception as e:
                raise e
        
        raise ValueError(f"无法读取文件，尝试了多种编码: {file_path}")
    
    def read_docx_file(self, file_path: str) -> str:
        """
        读取Word文档（.docx）
        
        Args:
            file_path: 文件路径
            
        Returns:
            文档内容文本
        """
        if not self.docx_available:
            raise ImportError("python-docx库未安装，无法读取.docx文件")
        
        doc = self.Document(file_path)
        
        text_parts = []
        
        # 读取段落
        for para in doc.paragraphs:
            text_parts.append(para.text)
        
        # 读取表格
        for table in doc.tables:
            for row in table.rows:
                row_text = " ".join(cell.text for cell in row.cells)
                if row_text.strip():
                    text_parts.append(row_text)
        
        return "\n".join(text_parts)
    
    def read_pdf_file(self, file_path: str) -> str:
        """
        读取PDF文件
        
        Args:
            file_path: 文件路径
            
        Returns:
            PDF内容文本
        """
        if not self.pdf_available:
            raise ImportError("PyPDF2库未安装，无法读取.pdf文件")
        
        text_parts = []
        
        with open(file_path, 'rb') as f:
            reader = self.PyPDF2.PdfReader(f)
            
            for page_num in range(len(reader.pages)):
                page = reader.pages[page_num]
                text = page.extract_text()
                if text:
                    text_parts.append(text)
        
        return "\n".join(text_parts)
    
    def read_pptx_file(self, file_path: str) -> str:
        """
        读取PowerPoint文件（.pptx）
        
        Args:
            file_path: 文件路径
            
        Returns:
            PPT内容文本
        """
        if not self.pptx_available:
            raise ImportError("python-pptx库未安装，无法读取.pptx文件")
        
        prs = self.Presentation(file_path)
        text_parts = []
        
        for slide in prs.slides:
            # 读取形状中的文本
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    text = shape.text
                    if text.strip():
                        text_parts.append(text)
                
                # 读取表格
                if hasattr(shape, "table"):
                    table = shape.table
                    for row in table.rows:
                        row_text = " ".join(cell.text for cell in row.cells)
                        if row_text.strip():
                            text_parts.append(row_text)
        
        return "\n".join(text_parts)
    
    def read_excel_file(self, file_path: str) -> str:
        """
        读取Excel文件（.xlsx, .xls）
        
        Args:
            file_path: 文件路径
            
        Returns:
            Excel内容文本
        """
        if not self.excel_available:
            raise ImportError("openpyxl库未安装，无法读取.xlsx文件")
        
        text_parts = []
        
        wb = self.openpyxl.load_workbook(file_path, read_only=True, data_only=True)
        
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            text_parts.append(f"=== 工作表: {sheet_name} ===")
            
            for row in ws.iter_rows(values_only=True):
                row_text = " ".join(str(cell) for cell in row if cell is not None)
                if row_text.strip():
                    text_parts.append(row_text)
        
        return "\n".join(text_parts)
    
    def read_file(self, file_path: str) -> FileInfo:
        """
        读取文件内容，自动检测文件格式
        
        Args:
            file_path: 文件路径
            
        Returns:
            FileInfo对象，包含文件信息和内容
        """
        if not os.path.exists(file_path):
            return FileInfo(
                file_path=file_path,
                file_name=os.path.basename(file_path),
                file_ext=os.path.splitext(file_path)[1],
                file_size=0,
                file_type="unknown",
                is_successful=False,
                error_message="文件不存在"
            )
        
        # 获取文件信息
        file_name = os.path.basename(file_path)
        file_ext = os.path.splitext(file_name)[1].lower()
        file_size = os.path.getsize(file_path)
        file_type = self.get_file_type(file_ext)
        
        # 检查文件大小
        if file_size > self.max_file_size:
            return FileInfo(
                file_path=file_path,
                file_name=file_name,
                file_ext=file_ext,
                file_size=file_size,
                file_type=file_type,
                is_successful=False,
                error_message=f"文件过大，最大允许{self.max_file_size / 1024 / 1024}MB"
            )
        
        try:
            # 根据文件类型选择不同的读取方法
            if file_type == "text":
                text_content = self.read_text_file(file_path)
                encoding = self.detect_encoding(file_path)
                
            elif file_type == "document":
                if file_ext == ".docx":
                    text_content = self.read_docx_file(file_path)
                elif file_ext == ".pdf":
                    text_content = self.read_pdf_file(file_path)
                else:
                    # 尝试作为文本文件读取
                    text_content = self.read_text_file(file_path)
                encoding = "utf-8"
                
            elif file_type == "presentation":
                if file_ext == ".pptx":
                    text_content = self.read_pptx_file(file_path)
                else:
                    text_content = ""
                encoding = "utf-8"
                
            elif file_type == "spreadsheet":
                if file_ext in [".xlsx", ".xls"]:
                    text_content = self.read_excel_file(file_path)
                elif file_ext == ".csv":
                    text_content = self.read_text_file(file_path)
                else:
                    text_content = ""
                encoding = "utf-8"
                
            else:
                # 未知类型，尝试作为文本文件读取
                try:
                    text_content = self.read_text_file(file_path)
                    encoding = self.detect_encoding(file_path)
                except:
                    return FileInfo(
                        file_path=file_path,
                        file_name=file_name,
                        file_ext=file_ext,
                        file_size=file_size,
                        file_type=file_type,
                        is_successful=False,
                        error_message=f"不支持的文件格式: {file_ext}"
                    )
            
            # 清理文本
            text_content = self._clean_text(text_content)
            
            return FileInfo(
                file_path=file_path,
                file_name=file_name,
                file_ext=file_ext,
                file_size=file_size,
                file_type=file_type,
                encoding=encoding,
                text_content=text_content,
                is_successful=True
            )
            
        except Exception as e:
            return FileInfo(
                file_path=file_path,
                file_name=file_name,
                file_ext=file_ext,
                file_size=file_size,
                file_type=file_type,
                is_successful=False,
                error_message=f"读取文件出错: {str(e)}"
            )
    
    def _clean_text(self, text: str) -> str:
        """
        清理提取的文本
        
        Args:
            text: 原始文本
            
        Returns:
            清理后的文本
        """
        if not text:
            return ""
        
        # 移除多余的空白字符
        text = re.sub(r'[ \t]+', ' ', text)
        # 移除多余的换行
        text = re.sub(r'\n{3,}', '\n\n', text)
        # 移除控制字符
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', text)
        
        return text.strip()
    
    def get_supported_formats(self) -> Dict[str, List[str]]:
        """
        获取支持的文件格式
        
        Returns:
            支持的文件格式字典
        """
        return self.supported_formats.copy()


class BatchProcessor:
    """
    批量处理器类
    支持批量处理多个文件，并跟踪处理进度
    """
    
    def __init__(self, file_handler: FileHandler = None, max_workers: int = 5):
        """
        初始化批量处理器
        
        Args:
            file_handler: 文件处理器，如果不指定则创建新的
            max_workers: 最大并发线程数
        """
        self.file_handler = file_handler or FileHandler()
        self.max_workers = min(max_workers, FILE_CONFIG["batch_processing"]["max_concurrent"])
        
        # 进度锁
        self._progress_lock = threading.Lock()
        self._current_progress = BatchProgress(
            total_files=0,
            processed_files=0,
            successful_files=0,
            failed_files=0
        )
    
    def process_files(
        self,
        file_paths: List[str],
        processor_func: Callable[[FileInfo], Any] = None,
        callback: Callable[[BatchProgress], None] = None
    ) -> Tuple[List[Any], BatchProgress]:
        """
        批量处理文件
        
        Args:
            file_paths: 文件路径列表
            processor_func: 处理每个文件的函数，接收FileInfo参数，返回处理结果
                           如果不指定，只读取文件内容
            callback: 进度回调函数，接收BatchProgress参数
            
        Returns:
            (处理结果列表, 最终进度)
        """
        total_files = len(file_paths)
        
        # 初始化进度
        with self._progress_lock:
            self._current_progress = BatchProgress(
                total_files=total_files,
                processed_files=0,
                successful_files=0,
                failed_files=0,
                is_complete=False
            )
        
        if callback:
            callback(self._current_progress)
        
        results = []
        
        # 使用线程池处理
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            # 提交所有任务
            future_to_file = {
                executor.submit(
                    self._process_single_file,
                    file_path,
                    processor_func
                ): file_path
                for file_path in file_paths
            }
            
            # 处理完成的任务
            for future in as_completed(future_to_file):
                file_path = future_to_file[future]
                
                try:
                    result, file_info = future.result()
                    
                    with self._progress_lock:
                        self._current_progress.processed_files += 1
                        
                        if file_info.is_successful:
                            self._current_progress.successful_files += 1
                        else:
                            self._current_progress.failed_files += 1
                            self._current_progress.errors.append(
                                (file_info.file_name, file_info.error_message)
                            )
                        
                        self._current_progress.current_file = file_info.file_name
                        self._current_progress.current_progress = (
                            self._current_progress.processed_files / 
                            self._current_progress.total_files
                            if self._current_progress.total_files > 0 else 0
                        )
                    
                    results.append(result)
                    
                except Exception as e:
                    with self._progress_lock:
                        self._current_progress.processed_files += 1
                        self._current_progress.failed_files += 1
                        self._current_progress.errors.append(
                            (os.path.basename(file_path), str(e))
                        )
                        self._current_progress.current_progress = (
                            self._current_progress.processed_files / 
                            self._current_progress.total_files
                            if self._current_progress.total_files > 0 else 0
                        )
                    
                    results.append(None)
                
                # 调用进度回调
                if callback:
                    callback(self._current_progress)
        
        # 标记完成
        with self._progress_lock:
            self._current_progress.is_complete = True
        
        if callback:
            callback(self._current_progress)
        
        return results, self._current_progress
    
    def _process_single_file(
        self,
        file_path: str,
        processor_func: Callable[[FileInfo], Any]
    ) -> Tuple[Any, FileInfo]:
        """
        处理单个文件
        
        Args:
            file_path: 文件路径
            processor_func: 处理函数
            
        Returns:
            (处理结果, 文件信息)
        """
        # 读取文件
        file_info = self.file_handler.read_file(file_path)
        
        if not file_info.is_successful:
            return None, file_info
        
        # 如果有处理函数，执行处理
        if processor_func:
            try:
                result = processor_func(file_info)
                return result, file_info
            except Exception as e:
                file_info.is_successful = False
                file_info.error_message = f"处理文件出错: {str(e)}"
                return None, file_info
        
        return file_info, file_info
    
    def process_directory(
        self,
        directory: str,
        recursive: bool = False,
        extensions: List[str] = None,
        processor_func: Callable[[FileInfo], Any] = None,
        callback: Callable[[BatchProgress], None] = None
    ) -> Tuple[List[Any], BatchProgress]:
        """
        处理整个目录下的文件
        
        Args:
            directory: 目录路径
            recursive: 是否递归处理子目录
            extensions: 指定处理的文件扩展名列表，如[".txt", ".docx"]
                        如果不指定，处理所有支持的格式
            processor_func: 处理函数
            callback: 进度回调
            
        Returns:
            (处理结果列表, 最终进度)
        """
        if not os.path.isdir(directory):
            raise ValueError(f"目录不存在: {directory}")
        
        # 获取目录下的所有文件
        file_paths = []
        
        if recursive:
            for root, dirs, files in os.walk(directory):
                for file_name in files:
                    file_path = os.path.join(root, file_name)
                    file_paths.append(file_path)
        else:
            for file_name in os.listdir(directory):
                file_path = os.path.join(directory, file_name)
                if os.path.isfile(file_path):
                    file_paths.append(file_path)
        
        # 按扩展名过滤
        if extensions:
            extensions = [ext.lower() for ext in extensions]
            file_paths = [
                fp for fp in file_paths
                if os.path.splitext(fp)[1].lower() in extensions
            ]
        else:
            # 只处理支持的格式
            supported_extensions = []
            for exts in self.file_handler.get_supported_formats().values():
                supported_extensions.extend(exts)
            supported_extensions = [ext.lower() for ext in supported_extensions]
            
            file_paths = [
                fp for fp in file_paths
                if os.path.splitext(fp)[1].lower() in supported_extensions
            ]
        
        return self.process_files(file_paths, processor_func, callback)


# 测试代码
if __name__ == "__main__":
    # 创建文件处理器
    handler = FileHandler()
    
    print("=== 测试文件处理器 ===")
    print(f"支持的文件格式: {handler.get_supported_formats()}")
    
    # 测试获取输入目录
    print(f"\n输入目录: {INPUT_DIR}")
    print(f"输出目录: {OUTPUT_DIR}")
    
    # 创建测试文件
    test_file = os.path.join(INPUT_DIR, "test.txt")
    test_content = """
这是一个测试文本文件。
人工智能是计算机科学的一个重要分支。
它包括机器学习、自然语言处理、计算机视觉等多个领域。
本文将介绍人工智能的基本概念和应用场景。
"""
    
    # 确保目录存在
    os.makedirs(INPUT_DIR, exist_ok=True)
    
    # 写入测试文件
    with open(test_file, 'w', encoding='utf-8') as f:
        f.write(test_content)
    
    print(f"\n已创建测试文件: {test_file}")
    
    # 读取测试文件
    print("\n=== 读取测试文件 ===")
    file_info = handler.read_file(test_file)
    
    if file_info.is_successful:
        print(f"文件名: {file_info.file_name}")
        print(f"文件类型: {file_info.file_type}")
        print(f"文件大小: {file_info.file_size} 字节")
        print(f"编码: {file_info.encoding}")
        print(f"内容预览: {file_info.text_content[:100]}...")
    else:
        print(f"读取失败: {file_info.error_message}")
    
    # 测试批量处理
    print("\n=== 测试批量处理 ===")
    
    # 创建另一个测试文件
    test_file2 = os.path.join(INPUT_DIR, "test2.txt")
    with open(test_file2, 'w', encoding='utf-8') as f:
        f.write("这是第二个测试文件。\n自然语言处理是人工智能的重要组成部分。")
    
    # 定义进度回调
    def progress_callback(progress: BatchProgress):
        print(f"进度: {progress.processed_files}/{progress.total_files} "
              f"(成功: {progress.successful_files}, 失败: {progress.failed_files})")
    
    # 定义处理函数
    def process_func(file_info: FileInfo):
        # 简单统计字符数
        return {
            "file_name": file_info.file_name,
            "char_count": len(file_info.text_content),
            "line_count": file_info.text_content.count('\n') + 1
        }
    
    # 批量处理
    processor = BatchProcessor(handler)
    results, progress = processor.process_files(
        [test_file, test_file2],
        processor_func=process_func,
        callback=progress_callback
    )
    
    print(f"\n批量处理完成:")
    print(f"总文件数: {progress.total_files}")
    print(f"成功: {progress.successful_files}")
    print(f"失败: {progress.failed_files}")
    
    for i, result in enumerate(results):
        if result:
            print(f"\n文件 {i+1} 结果: {result}")
