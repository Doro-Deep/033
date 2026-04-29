# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 结果导出模块
实现将处理结果导出为多种格式：TXT、JSON、CSV、Excel、Word
"""

import os
import json
import csv
from typing import Dict, List, Any, Optional
from datetime import datetime
from dataclasses import dataclass, asdict

# 导入配置
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import EXPORT_CONFIG

# 尝试导入Excel和Word处理库
try:
    import openpyxl
    from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

try:
    from docx import Document
    from docx.shared import Pt, Inches, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False


@dataclass
class ExportResult:
    """
    导出结果数据类
    """
    success: bool
    file_path: str
    format: str
    error_message: str = ""
    file_size: int = 0


@dataclass
class TextProcessingResult:
    """
    文本处理结果数据类（用于导出）
    """
    # 基本信息
    original_text: str = ""
    processed_at: str = ""
    language: str = "unknown"
    
    # 摘要结果
    summary: str = ""
    summary_sentences: List[str] = None
    summary_algorithm: str = ""
    compression_ratio: float = 0.0
    
    # 关键词结果
    keywords: List[Dict] = None  # 每个元素包含: word, score, rank, frequency
    
    # 词性分析结果
    pos_stats: Dict[str, int] = None
    tagged_words: List[Dict] = None  # 每个元素包含: word, pos_tag, pos_description
    
    # 文本纠错结果
    corrected_text: str = ""
    corrections: List[Dict] = None  # 每个元素包含: original, corrected, type
    
    # 元数据
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        """
        初始化后处理
        """
        if self.summary_sentences is None:
            self.summary_sentences = []
        if self.keywords is None:
            self.keywords = []
        if self.pos_stats is None:
            self.pos_stats = {}
        if self.tagged_words is None:
            self.tagged_words = []
        if self.corrections is None:
            self.corrections = []
        if self.metadata is None:
            self.metadata = {}


class ResultExporter:
    """
    结果导出器类
    支持将处理结果导出为多种格式
    """
    
    def __init__(self, export_dir: str = None):
        """
        初始化结果导出器
        
        Args:
            export_dir: 导出目录，如果不指定则使用配置中的默认目录
        """
        if export_dir is None:
            self.export_dir = EXPORT_CONFIG["export_dir"]
        else:
            self.export_dir = export_dir
        
        # 确保导出目录存在
        if not os.path.exists(self.export_dir):
            os.makedirs(self.export_dir, exist_ok=True)
        
        # 支持的导出格式
        self.supported_formats = EXPORT_CONFIG["supported_formats"]
        
        # 格式到文件扩展名的映射
        self.format_extensions = {
            "txt": ".txt",
            "json": ".json",
            "csv": ".csv",
            "xlsx": ".xlsx",
            "docx": ".docx"
        }
    
    def _generate_file_name(self, base_name: str = None, format: str = "txt") -> str:
        """
        生成导出文件名
        
        Args:
            base_name: 基础文件名
            format: 导出格式
            
        Returns:
            完整的文件路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if base_name:
            # 清理基础文件名中的非法字符
            base_name = re.sub(r'[<>:"/\\|?*]', '', base_name)
            base_name = base_name[:50]  # 限制长度
        else:
            base_name = "result"
        
        ext = self.format_extensions.get(format, ".txt")
        file_name = f"{base_name}_{timestamp}{ext}"
        
        return os.path.join(self.export_dir, file_name)
    
    def export_to_txt(
        self,
        result: TextProcessingResult,
        file_path: str = None,
        base_name: str = None
    ) -> ExportResult:
        """
        导出为纯文本文件
        
        Args:
            result: 处理结果
            file_path: 完整文件路径（可选）
            base_name: 基础文件名（可选）
            
        Returns:
            ExportResult对象
        """
        try:
            if file_path is None:
                file_path = self._generate_file_name(base_name, "txt")
            
            # 构建文本内容
            content_parts = []
            
            # 标题
            content_parts.append("=" * 60)
            content_parts.append("智能文本摘要与关键词提取系统 - 处理报告")
            content_parts.append("=" * 60)
            content_parts.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            content_parts.append(f"检测语言: {result.language}")
            content_parts.append("")
            
            # 摘要部分
            content_parts.append("-" * 40)
            content_parts.append("一、文本摘要")
            content_parts.append("-" * 40)
            content_parts.append(f"摘要算法: {result.summary_algorithm}")
            content_parts.append(f"压缩比例: {result.compression_ratio:.2%}")
            content_parts.append("")
            content_parts.append("摘要内容:")
            content_parts.append("-" * 30)
            content_parts.append(result.summary if result.summary else "无")
            content_parts.append("")
            
            # 关键词部分
            content_parts.append("-" * 40)
            content_parts.append("二、关键词提取")
            content_parts.append("-" * 40)
            
            if result.keywords:
                content_parts.append(f"共提取 {len(result.keywords)} 个关键词:")
                content_parts.append("")
                for kw in result.keywords:
                    content_parts.append(
                        f"  {kw['rank']}. {kw['word']} "
                        f"(得分: {kw['score']:.4f}, 词频: {kw.get('frequency', 0)})"
                    )
            else:
                content_parts.append("未提取到关键词")
            content_parts.append("")
            
            # 词性分析部分
            content_parts.append("-" * 40)
            content_parts.append("三、词性分析")
            content_parts.append("-" * 40)
            
            if result.pos_stats:
                content_parts.append("词性统计:")
                for pos, count in result.pos_stats.items():
                    content_parts.append(f"  {pos}: {count}")
            else:
                content_parts.append("无性分析结果")
            content_parts.append("")
            
            # 文本纠错部分
            if result.corrections or result.corrected_text:
                content_parts.append("-" * 40)
                content_parts.append("四、文本纠错")
                content_parts.append("-" * 40)
                
                if result.corrections:
                    content_parts.append(f"共发现 {len(result.corrections)} 处纠错建议:")
                    content_parts.append("")
                    for i, corr in enumerate(result.corrections, 1):
                        content_parts(
                            f"  {i}. 原文: {corr['original']} "
                            f"→ 建议: {corr['corrected']} "
                            f"[类型: {corr.get('type', '未知')}]"
                        )
                else:
                    content_parts.append("无纠错建议")
                
                if result.corrected_text:
                    content_parts.append("")
                    content_parts.append("纠正后的文本:")
                    content_parts.append("-" * 30)
                    content_parts.append(result.corrected_text)
                
                content_parts.append("")
            
            # 原文预览
            content_parts.append("-" * 40)
            content_parts.append("五、原文预览")
            content_parts.append("-" * 40)
            preview = result.original_text[:500]
            if len(result.original_text) > 500:
                preview += "\n...（全文过长，已截断）"
            content_parts.append(preview)
            content_parts.append("")
            
            # 页脚
            content_parts.append("=" * 60)
            content_parts.append("报告结束")
            content_parts.append("=" * 60)
            
            # 写入文件
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(content_parts))
            
            file_size = os.path.getsize(file_path)
            
            return ExportResult(
                success=True,
                file_path=file_path,
                format="txt",
                file_size=file_size
            )
            
        except Exception as e:
            return ExportResult(
                success=False,
                file_path=file_path or "",
                format="txt",
                error_message=str(e)
            )
    
    def export_to_json(
        self,
        result: TextProcessingResult,
        file_path: str = None,
        base_name: str = None
    ) -> ExportResult:
        """
        导出为JSON文件
        
        Args:
            result: 处理结果
            file_path: 完整文件路径（可选）
            base_name: 基础文件名（可选）
            
        Returns:
            ExportResult对象
        """
        try:
            if file_path is None:
                file_path = self._generate_file_name(base_name, "json")
            
            # 转换为字典
            data = {
                "basic_info": {
                    "original_text": result.original_text,
                    "processed_at": result.processed_at or datetime.now().isoformat(),
                    "language": result.language
                },
                "summary": {
                    "content": result.summary,
                    "sentences": result.summary_sentences,
                    "algorithm": result.summary_algorithm,
                    "compression_ratio": result.compression_ratio
                },
                "keywords": result.keywords,
                "pos_analysis": {
                    "statistics": result.pos_stats,
                    "tagged_words": result.tagged_words
                },
                "text_correction": {
                    "corrected_text": result.corrected_text,
                    "corrections": result.corrections
                },
                "metadata": result.metadata
            }
            
            # 写入文件
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            
            file_size = os.path.getsize(file_path)
            
            return ExportResult(
                success=True,
                file_path=file_path,
                format="json",
                file_size=file_size
            )
            
        except Exception as e:
            return ExportResult(
                success=False,
                file_path=file_path or "",
                format="json",
                error_message=str(e)
            )
    
    def export_to_csv(
        self,
        result: TextProcessingResult,
        file_path: str = None,
        base_name: str = None
    ) -> ExportResult:
        """
        导出为CSV文件
        注意：CSV适合导出表格数据（如关键词列表）
        
        Args:
            result: 处理结果
            file_path: 完整文件路径（可选）
            base_name: 基础文件名（可选）
            
        Returns:
            ExportResult对象
        """
        try:
            if file_path is None:
                file_path = self._generate_file_name(base_name, "csv")
            
            # 导出关键词列表
            with open(file_path, 'w', encoding='utf-8-sig', newline='') as f:
                writer = csv.writer(f)
                
                # 写入基本信息
                writer.writerow(["智能文本摘要与关键词提取系统 - 处理报告"])
                writer.writerow(["生成时间", datetime.now().strftime('%Y-%m-%d %H:%M:%S')])
                writer.writerow(["检测语言", result.language])
                writer.writerow([])
                
                # 摘要信息
                writer.writerow(["一、文本摘要"])
                writer.writerow(["摘要算法", result.summary_algorithm])
                writer.writerow(["压缩比例", f"{result.compression_ratio:.2%}"])
                writer.writerow(["摘要内容", result.summary])
                writer.writerow([])
                
                # 关键词列表
                writer.writerow(["二、关键词列表"])
                writer.writerow(["排名", "关键词", "得分", "词频"])
                
                for kw in result.keywords:
                    writer.writerow([
                        kw.get('rank', ''),
                        kw.get('word', ''),
                        f"{kw.get('score', 0):.4f}",
                        kw.get('frequency', 0)
                    ])
                
                writer.writerow([])
                
                # 词性统计
                if result.pos_stats:
                    writer.writerow(["三、词性统计"])
                    writer.writerow(["词性", "数量"])
                    for pos, count in result.pos_stats.items():
                        writer.writerow([pos, count])
            
            file_size = os.path.getsize(file_path)
            
            return ExportResult(
                success=True,
                file_path=file_path,
                format="csv",
                file_size=file_size
            )
            
        except Exception as e:
            return ExportResult(
                success=False,
                file_path=file_path or "",
                format="csv",
                error_message=str(e)
            )
    
    def export_to_excel(
        self,
        result: TextProcessingResult,
        file_path: str = None,
        base_name: str = None
    ) -> ExportResult:
        """
        导出为Excel文件
        
        Args:
            result: 处理结果
            file_path: 完整文件路径（可选）
            base_name: 基础文件名（可选）
            
        Returns:
            ExportResult对象
        """
        if not OPENPYXL_AVAILABLE:
            return ExportResult(
                success=False,
                file_path="",
                format="xlsx",
                error_message="openpyxl库未安装，无法导出Excel文件"
            )
        
        try:
            if file_path is None:
                file_path = self._generate_file_name(base_name, "xlsx")
            
            # 创建工作簿
            wb = openpyxl.Workbook()
            
            # 定义样式
            title_font = Font(bold=True, size=14, color="FFFFFF")
            header_font = Font(bold=True, size=11)
            normal_font = Font(size=10)
            
            title_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            header_fill = PatternFill(start_color="D9E2F3", end_color="D9E2F3", fill_type="solid")
            
            thin_border = Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )
            
            # 1. 概览工作表
            ws_overview = wb.active
            ws_overview.title = "概览"
            
            # 标题
            ws_overview.merge_cells('A1:D1')
            cell = ws_overview['A1']
            cell.value = "智能文本摘要与关键词提取系统 - 处理报告"
            cell.font = title_font
            cell.fill = title_fill
            cell.alignment = Alignment(horizontal='center', vertical='center')
            ws_overview.row_dimensions[1].height = 30
            
            # 基本信息
            info_data = [
                ["生成时间", datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
                ["检测语言", result.language],
                ["摘要算法", result.summary_algorithm],
                ["压缩比例", f"{result.compression_ratio:.2%}"],
                ["关键词数量", len(result.keywords)]
            ]
            
            for i, (label, value) in enumerate(info_data, start=3):
                ws_overview.cell(row=i, column=1, value=label).font = header_font
                ws_overview.cell(row=i, column=2, value=value).font = normal_font
            
            # 摘要内容
            ws_overview.cell(row=10, column=1, value="文本摘要").font = header_font
            ws_overview.cell(row=10, column=1).fill = header_fill
            
            ws_overview.merge_cells('A11:D20')
            cell = ws_overview['A11']
            cell.value = result.summary
            cell.alignment = Alignment(wrap_text=True, vertical='top')
            
            # 2. 关键词工作表
            ws_keywords = wb.create_sheet("关键词")
            
            # 标题
            ws_keywords.merge_cells('A1:D1')
            cell = ws_keywords['A1']
            cell.value = "关键词列表"
            cell.font = title_font
            cell.fill = title_fill
            cell.alignment = Alignment(horizontal='center')
            
            # 表头
            headers = ["排名", "关键词", "得分", "词频"]
            for col, header in enumerate(headers, start=1):
                cell = ws_keywords.cell(row=2, column=col, value=header)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = Alignment(horizontal='center')
                cell.border = thin_border
            
            # 数据
            for row_idx, kw in enumerate(result.keywords, start=3):
                ws_keywords.cell(row=row_idx, column=1, value=kw.get('rank', '')).border = thin_border
                ws_keywords.cell(row=row_idx, column=2, value=kw.get('word', '')).border = thin_border
                ws_keywords.cell(row=row_idx, column=3, value=kw.get('score', 0)).border = thin_border
                ws_keywords.cell(row=row_idx, column=4, value=kw.get('frequency', 0)).border = thin_border
            
            # 调整列宽
            ws_keywords.column_dimensions['A'].width = 8
            ws_keywords.column_dimensions['B'].width = 20
            ws_keywords.column_dimensions['C'].width = 15
            ws_keywords.column_dimensions['D'].width = 10
            
            # 3. 词性分析工作表
            if result.pos_stats:
                ws_pos = wb.create_sheet("词性分析")
                
                # 标题
                ws_pos.merge_cells('A1:B1')
                cell = ws_pos['A1']
                cell.value = "词性统计"
                cell.font = title_font
                cell.fill = title_fill
                cell.alignment = Alignment(horizontal='center')
                
                # 表头
                ws_pos.cell(row=2, column=1, value="词性").font = header_font
                ws_pos.cell(row=2, column=2, value="数量").font = header_font
                
                # 数据
                for row_idx, (pos, count) in enumerate(result.pos_stats.items(), start=3):
                    ws_pos.cell(row=row_idx, column=1, value=pos)
                    ws_pos.cell(row=row_idx, column=2, value=count)
            
            # 保存文件
            wb.save(file_path)
            
            file_size = os.path.getsize(file_path)
            
            return ExportResult(
                success=True,
                file_path=file_path,
                format="xlsx",
                file_size=file_size
            )
            
        except Exception as e:
            return ExportResult(
                success=False,
                file_path=file_path or "",
                format="xlsx",
                error_message=str(e)
            )
    
    def export_to_docx(
        self,
        result: TextProcessingResult,
        file_path: str = None,
        base_name: str = None
    ) -> ExportResult:
        """
        导出为Word文档
        
        Args:
            result: 处理结果
            file_path: 完整文件路径（可选）
            base_name: 基础文件名（可选）
            
        Returns:
            ExportResult对象
        """
        if not DOCX_AVAILABLE:
            return ExportResult(
                success=False,
                file_path="",
                format="docx",
                error_message="python-docx库未安装，无法导出Word文件"
            )
        
        try:
            if file_path is None:
                file_path = self._generate_file_name(base_name, "docx")
            
            # 创建文档
            doc = Document()
            
            # 设置默认字体
            doc.styles['Normal'].font.name = '宋体'
            doc.styles['Normal']._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
            
            # 标题
            title = doc.add_heading('智能文本摘要与关键词提取系统 - 处理报告', level=0)
            title.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # 基本信息
            doc.add_heading('一、基本信息', level=1)
            
            info_paragraph = doc.add_paragraph()
            info_paragraph.add_run(f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            info_paragraph.add_run(f"检测语言：{result.language}\n")
            info_paragraph.add_run(f"摘要算法：{result.summary_algorithm}\n")
            info_paragraph.add_run(f"压缩比例：{result.compression_ratio:.2%}\n")
            info_paragraph.add_run(f"关键词数量：{len(result.keywords)}")
            
            # 摘要
            doc.add_heading('二、文本摘要', level=1)
            
            if result.summary:
                summary_paragraph = doc.add_paragraph(result.summary)
                summary_paragraph.paragraph_format.first_line_indent = Inches(0.2)
            else:
                doc.add_paragraph("无摘要内容")
            
            # 关键词
            doc.add_heading('三、关键词提取', level=1)
            
            if result.keywords:
                # 创建表格
                table = doc.add_table(rows=1, cols=4)
                table.style = 'Table Grid'
                
                # 表头
                hdr_cells = table.rows[0].cells
                headers = ['排名', '关键词', '得分', '词频']
                for i, header in enumerate(headers):
                    hdr_cells[i].text = header
                    # 设置表头加粗
                    for para in hdr_cells[i].paragraphs:
                        for run in para.runs:
                            run.bold = True
                
                # 数据
                for kw in result.keywords:
                    row_cells = table.add_row().cells
                    row_cells[0].text = str(kw.get('rank', ''))
                    row_cells[1].text = kw.get('word', '')
                    row_cells[2].text = f"{kw.get('score', 0):.4f}"
                    row_cells[3].text = str(kw.get('frequency', 0))
            else:
                doc.add_paragraph("未提取到关键词")
            
            # 词性分析
            if result.pos_stats:
                doc.add_heading('四、词性分析', level=1)
                
                # 词性统计
                doc.add_heading('词性统计', level=2)
                
                table = doc.add_table(rows=1, cols=2)
                table.style = 'Table Grid'
                
                hdr_cells = table.rows[0].cells
                hdr_cells[0].text = '词性'
                hdr_cells[1].text = '数量'
                for para in hdr_cells[0].paragraphs:
                    for run in para.runs:
                        run.bold = True
                for para in hdr_cells[1].paragraphs:
                    for run in para.runs:
                        run.bold = True
                
                for pos, count in result.pos_stats.items():
                    row_cells = table.add_row().cells
                    row_cells[0].text = pos
                    row_cells[1].text = str(count)
            
            # 文本纠错
            if result.corrections or result.corrected_text:
                doc.add_heading('五、文本纠错', level=1)
                
                if result.corrections:
                    doc.add_heading('纠错建议', level=2)
                    
                    for i, corr in enumerate(result.corrections, 1):
                        para = doc.add_paragraph()
                        para.add_run(f"{i}. 原文：").bold = True
                        para.add_run(f"{corr['original']}")
                        para.add_run(" → 建议：").bold = True
                        para.add_run(f"{corr['corrected']}")
                        para.add_run(f" [类型：{corr.get('type', '未知')}]")
                
                if result.corrected_text:
                    doc.add_heading('纠正后的文本', level=2)
                    corrected_para = doc.add_paragraph(result.corrected_text)
                    corrected_para.paragraph_format.first_line_indent = Inches(0.2)
            
            # 页脚
            doc.add_paragraph()
            footer = doc.add_paragraph("—— 报告结束 ——")
            footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # 保存文档
            doc.save(file_path)
            
            file_size = os.path.getsize(file_path)
            
            return ExportResult(
                success=True,
                file_path=file_path,
                format="docx",
                file_size=file_size
            )
            
        except Exception as e:
            return ExportResult(
                success=False,
                file_path=file_path or "",
                format="docx",
                error_message=str(e)
            )
    
    def export(
        self,
        result: TextProcessingResult,
        format: str = "txt",
        file_path: str = None,
        base_name: str = None
    ) -> ExportResult:
        """
        导出结果（通用方法）
        
        Args:
            result: 处理结果
            format: 导出格式: "txt", "json", "csv", "xlsx", "docx"
            file_path: 完整文件路径（可选）
            base_name: 基础文件名（可选）
            
        Returns:
            ExportResult对象
        """
        format = format.lower()
        
        if format not in self.supported_formats:
            return ExportResult(
                success=False,
                file_path="",
                format=format,
                error_message=f"不支持的导出格式: {format}。支持的格式: {self.supported_formats}"
            )
        
        export_methods = {
            "txt": self.export_to_txt,
            "json": self.export_to_json,
            "csv": self.export_to_csv,
            "xlsx": self.export_to_excel,
            "docx": self.export_to_docx
        }
        
        method = export_methods[format]
        return method(result, file_path, base_name)
    
    def export_multiple(
        self,
        results: List[TextProcessingResult],
        format: str = "txt",
        base_name: str = None
    ) -> List[ExportResult]:
        """
        批量导出多个结果
        
        Args:
            results: 处理结果列表
            format: 导出格式
            base_name: 基础文件名
            
        Returns:
            导出结果列表
        """
        export_results = []
        
        for i, result in enumerate(results):
            current_base = f"{base_name or 'result'}_{i+1}" if len(results) > 1 else base_name
            export_result = self.export(result, format, base_name=current_base)
            export_results.append(export_result)
        
        return export_results


# 测试代码
if __name__ == "__main__":
    # 创建导出器
    exporter = ResultExporter()
    
    print("=== 测试结果导出器 ===")
    print(f"支持的导出格式: {exporter.supported_formats}")
    print(f"导出目录: {exporter.export_dir}")
    
    # 创建测试结果
    test_result = TextProcessingResult(
        original_text="这是一个测试文本。人工智能是计算机科学的重要分支。机器学习是人工智能的核心技术。",
        processed_at=datetime.now().isoformat(),
        language="zh",
        summary="人工智能是计算机科学的重要分支，机器学习是其核心技术。",
        summary_sentences=[
            "人工智能是计算机科学的重要分支。",
            "机器学习是人工智能的核心技术。"
        ],
        summary_algorithm="textrank",
        compression_ratio=0.5,
        keywords=[
            {"rank": 1, "word": "人工智能", "score": 0.95, "frequency": 3},
            {"rank": 2, "word": "机器学习", "score": 0.85, "frequency": 2},
            {"rank": 3, "word": "计算机科学", "score": 0.75, "frequency": 1}
        ],
        pos_stats={"名词": 5, "动词": 3, "形容词": 2},
        tagged_words=[
            {"word": "人工智能", "pos_tag": "n", "pos_description": "名词"},
            {"word": "是", "pos_tag": "v", "pos_description": "动词"},
            {"word": "计算机科学", "pos_tag": "n", "pos_description": "名词"}
        ],
        corrected_text="",
        corrections=[]
    )
    
    # 测试导出为TXT
    print("\n=== 测试导出为TXT ===")
    result = exporter.export_to_txt(test_result, base_name="test_report")
    if result.success:
        print(f"导出成功: {result.file_path}")
        print(f"文件大小: {result.file_size} 字节")
    else:
        print(f"导出失败: {result.error_message}")
    
    # 测试导出为JSON
    print("\n=== 测试导出为JSON ===")
    result = exporter.export_to_json(test_result, base_name="test_report")
    if result.success:
        print(f"导出成功: {result.file_path}")
        print(f"文件大小: {result.file_size} 字节")
    else:
        print(f"导出失败: {result.error_message}")
    
    # 测试导出为CSV
    print("\n=== 测试导出为CSV ===")
    result = exporter.export_to_csv(test_result, base_name="test_report")
    if result.success:
        print(f"导出成功: {result.file_path}")
        print(f"文件大小: {result.file_size} 字节")
    else:
        print(f"导出失败: {result.error_message}")
    
    # 测试导出为Excel（如果库可用）
    if OPENPYXL_AVAILABLE:
        print("\n=== 测试导出为Excel ===")
        result = exporter.export_to_excel(test_result, base_name="test_report")
        if result.success:
            print(f"导出成功: {result.file_path}")
            print(f"文件大小: {result.file_size} 字节")
        else:
            print(f"导出失败: {result.error_message}")
    
    # 测试导出为Word（如果库可用）
    if DOCX_AVAILABLE:
        print("\n=== 测试导出为Word ===")
        result = exporter.export_to_docx(test_result, base_name="test_report")
        if result.success:
            print(f"导出成功: {result.file_path}")
            print(f"文件大小: {result.file_size} 字节")
        else:
            print(f"导出失败: {result.error_message}")
