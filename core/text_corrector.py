# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 文本纠错模块
实现中英文的文本纠错、拼写检查和语法建议功能
"""

import re
import os
from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass, field
from collections import defaultdict
import difflib

# 导入核心模块
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.text_processor import TextProcessor
from config import CORRECTION_CONFIG


@dataclass
class Correction:
    """
    单个纠错建议数据类
    """
    original: str
    corrected: str
    start_index: int
    end_index: int
    confidence: float
    correction_type: str  # "spelling", "grammar", "punctuation", "typo"
    description: str = ""


@dataclass
class CorrectionResult:
    """
    文本纠错结果数据类
    """
    original_text: str
    corrected_text: str
    corrections: List[Correction]
    language: str
    correction_count: int
    metadata: Dict = field(default_factory=dict)


class TextCorrector:
    """
    文本纠错器类
    实现中英文的文本纠错、拼写检查和语法建议
    """
    
    def __init__(self, language: str = "auto", auto_correct: bool = None):
        """
        初始化文本纠错器
        
        Args:
            language: 文本语言，默认"auto"自动检测
            auto_correct: 是否自动应用所有纠正，默认使用配置
        """
        self.processor = TextProcessor(language)
        self.language = language
        
        # 设置自动纠正
        if auto_correct is None:
            self.auto_correct = CORRECTION_CONFIG["auto_correct"]
        else:
            self.auto_correct = auto_correct
        
        self.confidence_threshold = CORRECTION_CONFIG["confidence_threshold"]
        
        # 尝试导入专业纠错库
        self.pycorrector_available = False
        self.autocorrect_available = False
        
        # 尝试导入pycorrector（中文纠错）
        try:
            import pycorrector
            self.pycorrector = pycorrector
            self.pycorrector_available = True
        except ImportError:
            print("警告: pycorrector库未安装，中文专业纠错功能将不可用")
        
        # 尝试导入autocorrect（英文拼写纠错）
        try:
            from autocorrect import Speller
            self.speller = Speller()
            self.autocorrect_available = True
        except ImportError:
            print("警告: autocorrect库未安装，英文专业拼写纠错功能将不可用")
        
        # 加载内置的常见错误词典
        self.common_errors = self._load_common_errors()
    
    def _load_common_errors(self) -> Dict[str, Dict[str, str]]:
        """
        加载常见错误词典
        
        Returns:
            包含中英文常见错误的字典
        """
        common_errors = {
            "zh": {
                # 常见中文错别字
                "在次": "再次",
                "在见": "再见",
                "在说": "再说",
                "在也": "再也",
                "坐座": "座位",
                "坐位": "座位",
                "做作": "作业",
                "做文": "作文",
                "坐事": "做事",
                "作工": "做工",
                "进劲": "干劲",
                "尽步": "进步",
                "近步": "进步",
                "公工": "工作",
                "功作": "工作",
                "到道": "道理",
                "倒理": "道理",
                "得的": "是的",
                "地的": "是的",
                "已以": "已经",
                "己经": "已经",
                "在再": "现在",
                "那哪": "哪里",
                "那有": "哪有",
                "的地": "的/地",
                "地得": "地/得",
                "的得": "的/得",
            },
            "en": {
                # 常见英文拼写错误
                "teh": "the",
                "teh ": "the ",
                " hte ": " the ",
                " recieve ": " receive ",
                " beleive ": " believe ",
                " acheive ": " achieve ",
                " occure ": " occur ",
                " seperate ": " separate ",
                " definately ": " definitely ",
                " accomodate ": " accommodate ",
                " occurence ": " occurrence ",
                " untill ": " until ",
                " begining ": " beginning ",
                " dependant ": " dependent ",
                " enviroment ": " environment ",
                " goverment ": " government ",
                " guidence ": " guidance ",
                " liason ": " liaison ",
                " millenium ": " millennium ",
                " minature ": " miniature ",
                " neccessary ": " necessary ",
                " ocasion ": " occasion ",
                " occurence ": " occurrence ",
                " paralell ": " parallel ",
                " parrallel ": " parallel ",
                " permenent ": " permanent ",
                " posession ": " possession ",
                " preffer ": " prefer ",
                " priviledge ": " privilege ",
                " profesional ": " professional ",
                " pronounciation ": " pronunciation ",
                " recomend ": " recommend ",
                " referance ": " reference ",
                " rythm ": " rhythm ",
                " seperate ": " separate ",
                " suprise ": " surprise ",
                " tendancy ": " tendency ",
                " truely ": " truly ",
                " untill ": " until ",
                " wierd ": " weird ",
            }
        }
        
        return common_errors
    
    def correct(
        self,
        text: str,
        language: str = None,
        auto_apply: bool = None
    ) -> CorrectionResult:
        """
        进行文本纠错
        
        Args:
            text: 输入文本
            language: 文本语言，如果不指定则自动检测
            auto_apply: 是否自动应用纠正，如果不指定则使用初始化时的设置
            
        Returns:
            CorrectionResult对象，包含纠错的完整信息
        """
        if not text or not text.strip():
            return CorrectionResult(
                original_text="",
                corrected_text="",
                corrections=[],
                language="unknown",
                correction_count=0
            )
        
        # 确定语言
        if language is None:
            language = self.processor.get_language(text)
        
        # 确定是否自动应用
        if auto_apply is None:
            auto_apply = self.auto_correct
        
        # 收集所有纠错建议
        all_corrections = []
        
        # 1. 检查常见错误
        common_corrections = self._check_common_errors(text, language)
        all_corrections.extend(common_corrections)
        
        # 2. 检查标点符号
        punctuation_corrections = self._check_punctuation(text, language)
        all_corrections.extend(punctuation_corrections)
        
        # 3. 使用专业库进行纠错
        library_corrections = self._check_with_libraries(text, language)
        all_corrections.extend(library_corrections)
        
        # 4. 去重和排序
        all_corrections = self._deduplicate_corrections(all_corrections)
        all_corrections.sort(key=lambda c: c.start_index)
        
        # 过滤掉置信度低的建议
        all_corrections = [c for c in all_corrections if c.confidence >= self.confidence_threshold]
        
        # 计算纠正后的文本
        corrected_text = text
        if auto_apply and all_corrections:
            # 从后往前替换，避免索引问题
            for correction in reversed(all_corrections):
                if correction.start_index < len(corrected_text):
                    corrected_text = (
                        corrected_text[:correction.start_index] +
                        correction.corrected +
                        corrected_text[correction.end_index:]
                    )
        
        return CorrectionResult(
            original_text=text,
            corrected_text=corrected_text,
            corrections=all_corrections,
            language=language,
            correction_count=len(all_corrections)
        )
    
    def _check_common_errors(self, text: str, language: str) -> List[Correction]:
        """
        检查常见错误
        
        Args:
            text: 输入文本
            language: 文本语言
            
        Returns:
            纠错建议列表
        """
        corrections = []
        
        if language not in self.common_errors:
            return corrections
        
        errors = self.common_errors[language]
        
        for wrong, right in errors.items():
            # 使用正则表达式查找
            pattern = re.escape(wrong)
            matches = list(re.finditer(pattern, text, re.IGNORECASE))
            
            for match in matches:
                # 检查是否是独立的词（英文需要）
                if language == "en":
                    # 检查边界
                    start = match.start()
                    end = match.end()
                    
                    # 检查前一个字符是否是字母
                    if start > 0 and text[start - 1].isalpha():
                        continue
                    # 检查后一个字符是否是字母
                    if end < len(text) and text[end].isalpha():
                        continue
                
                correction = Correction(
                    original=match.group(),
                    corrected=right,
                    start_index=match.start(),
                    end_index=match.end(),
                    confidence=0.9,
                    correction_type="spelling",
                    description=f"常见拼写错误: {wrong} → {right}"
                )
                corrections.append(correction)
        
        return corrections
    
    def _check_punctuation(self, text: str, language: str) -> List[Correction]:
        """
        检查标点符号错误
        
        Args:
            text: 输入文本
            language: 文本语言
            
        Returns:
            纠错建议列表
        """
        corrections = []
        
        # 检查中文标点和英文标点的混合使用
        if language == "zh":
            # 中文应该使用中文标点
            # 检查英文逗号、句号、问号、感叹号
            patterns = [
                (r',', '，', "英文逗号"),
                (r'\.', '。', "英文句号"),
                (r'\?', '？', "英文问号"),
                (r'!', '！', "英文感叹号"),
                (r':', '：', "英文冒号"),
                (r';', '；', "英文分号"),
            ]
            
            for pattern, replacement, desc in patterns:
                matches = list(re.finditer(pattern, text))
                
                for match in matches:
                    # 检查上下文是否是英文
                    start = match.start()
                    end = match.end()
                    
                    # 简单检查：如果前后都是英文，则可能是正确的
                    is_english_context = False
                    if start > 0:
                        prev_char = text[start - 1]
                        if re.match(r'[a-zA-Z0-9]', prev_char):
                            is_english_context = True
                    if end < len(text):
                        next_char = text[end]
                        if re.match(r'[a-zA-Z0-9]', next_char):
                            is_english_context = True
                    
                    if not is_english_context:
                        correction = Correction(
                            original=match.group(),
                            corrected=replacement,
                            start_index=start,
                            end_index=end,
                            confidence=0.7,
                            correction_type="punctuation",
                            description=f"{desc}应改为中文标点: {match.group()} → {replacement}"
                        )
                        corrections.append(correction)
        
        else:  # 英文
            # 英文标点后应该有空格
            # 检查: .,!?;:等标点后没有空格的情况
            pattern = r'([.,!?;:])([a-zA-Z])'
            matches = list(re.finditer(pattern, text))
            
            for match in matches:
                original = match.group()
                corrected = match.group(1) + ' ' + match.group(2)
                
                correction = Correction(
                    original=original,
                    corrected=corrected,
                    start_index=match.start(),
                    end_index=match.end(),
                    confidence=0.8,
                    correction_type="punctuation",
                    description=f"标点后缺少空格: {original} → {corrected}"
                )
                corrections.append(correction)
        
        return corrections
    
    def _check_with_libraries(self, text: str, language: str) -> List[Correction]:
        """
        使用专业库进行纠错
        
        Args:
            text: 输入文本
            language: 文本语言
            
        Returns:
            纠错建议列表
        """
        corrections = []
        
        if language == "zh" and self.pycorrector_available:
            try:
                # 使用pycorrector进行中文纠错
                corrected_sent, detail = self.pycorrector.correct(text)
                
                for wrong_word, right_word, start_idx, end_idx in detail:
                    correction = Correction(
                        original=wrong_word,
                        corrected=right_word,
                        start_index=start_idx,
                        end_index=end_idx,
                        confidence=0.85,
                        correction_type="spelling",
                        description=f"中文纠错: {wrong_word} → {right_word}"
                    )
                    corrections.append(correction)
            except Exception as e:
                print(f"pycorrector纠错出错: {e}")
        
        elif language == "en" and self.autocorrect_available:
            try:
                # 使用autocorrect进行英文拼写纠错
                # 分词后逐个检查
                tokens = self.processor.tokenize(text, "en")
                
                current_pos = 0
                for token in tokens:
                    # 只检查看起来是英文单词的词
                    if not re.match(r'^[a-zA-Z]+$', token):
                        current_pos = text.find(token, current_pos) + len(token)
                        continue
                    
                    # 查找词的位置
                    start_idx = text.lower().find(token.lower(), current_pos)
                    if start_idx < 0:
                        continue
                    
                    end_idx = start_idx + len(token)
                    current_pos = end_idx
                    
                    # 检查拼写
                    corrected = self.speller(token)
                    
                    if corrected != token.lower() and corrected != token:
                        # 保持大小写
                        if token.isupper():
                            corrected = corrected.upper()
                        elif token[0].isupper():
                            corrected = corrected.capitalize()
                        
                        correction = Correction(
                            original=token,
                            corrected=corrected,
                            start_index=start_idx,
                            end_index=end_idx,
                            confidence=0.8,
                            correction_type="spelling",
                            description=f"英文拼写纠错: {token} → {corrected}"
                        )
                        corrections.append(correction)
            except Exception as e:
                print(f"autocorrect纠错出错: {e}")
        
        return corrections
    
    def _deduplicate_corrections(self, corrections: List[Correction]) -> List[Correction]:
        """
        去重纠错建议
        
        Args:
            corrections: 纠错建议列表
            
        Returns:
            去重后的列表
        """
        if not corrections:
            return corrections
        
        # 按开始位置分组
        by_position = defaultdict(list)
        for correction in corrections:
            by_position[(correction.start_index, correction.end_index)].append(correction)
        
        # 对每个位置的多个建议，选择置信度最高的
        deduplicated = []
        for (start, end), corrs in by_position.items():
            # 按置信度排序
            corrs.sort(key=lambda c: c.confidence, reverse=True)
            # 选择置信度最高的
            deduplicated.append(corrs[0])
        
        return deduplicated
    
    def suggest_corrections(
        self,
        text: str,
        language: str = None
    ) -> List[Dict]:
        """
        获取所有纠错建议（用于交互式选择）
        
        Args:
            text: 输入文本
            language: 文本语言
            
        Returns:
            纠错建议的字典列表，便于前端展示
        """
        result = self.correct(text, language, auto_apply=False)
        
        suggestions = []
        for correction in result.corrections:
            suggestion = {
                "original": correction.original,
                "corrected": correction.corrected,
                "start_index": correction.start_index,
                "end_index": correction.end_index,
                "confidence": correction.confidence,
                "type": correction.correction_type,
                "description": correction.description,
                "context_before": text[max(0, correction.start_index - 20):correction.start_index],
                "context_after": text[correction.end_index:min(len(text), correction.end_index + 20)]
            }
            suggestions.append(suggestion)
        
        return suggestions
    
    def apply_correction(
        self,
        text: str,
        correction: Correction
    ) -> str:
        """
        应用单个纠错建议
        
        Args:
            text: 原始文本
            correction: 纠错建议
            
        Returns:
            纠正后的文本
        """
        if correction.start_index < 0 or correction.end_index > len(text):
            return text
        
        return (
            text[:correction.start_index] +
            correction.corrected +
            text[correction.end_index:]
        )
    
    def apply_selected_corrections(
        self,
        text: str,
        corrections: List[Correction]
    ) -> str:
        """
        应用多个纠错建议
        
        Args:
            text: 原始文本
            corrections: 纠错建议列表
            
        Returns:
            纠正后的文本
        """
        result = text
        
        # 从后往前替换，避免索引问题
        sorted_corrections = sorted(corrections, key=lambda c: c.start_index, reverse=True)
        
        for correction in sorted_corrections:
            result = self.apply_correction(result, correction)
        
        return result


# 测试代码
if __name__ == "__main__":
    # 创建文本纠错器
    corrector = TextCorrector()
    
    # 测试中文文本
    zh_text = "这是一个测式文本，在次检查一下常见的错误，比如做文和做作业。"
    
    print("=== 测试中文文本纠错 ===")
    print(f"原文: {zh_text}")
    
    result = corrector.correct(zh_text, auto_apply=True)
    print(f"\n纠正后: {result.corrected_text}")
    print(f"纠错数量: {result.correction_count}")
    
    if result.corrections:
        print(f"\n纠错详情:")
        for correction in result.corrections:
            print(f"  {correction.original} → {correction.corrected}")
            print(f"    类型: {correction.correction_type}, 置信度: {correction.confidence}")
            print(f"    描述: {correction.description}")
    
    # 测试英文文本
    en_text = "This is a tset text. lets check some common speling errors like recieve and beleive."
    
    print("\n\n=== 测试英文文本纠错 ===")
    print(f"原文: {en_text}")
    
    result = corrector.correct(en_text, auto_apply=True)
    print(f"\n纠正后: {result.corrected_text}")
    print(f"纠错数量: {result.correction_count}")
    
    if result.corrections:
        print(f"\n纠错详情:")
        for correction in result.corrections:
            print(f"  {correction.original} → {correction.corrected}")
            print(f"    类型: {correction.correction_type}, 置信度: {correction.confidence}")
    
    # 测试获取建议列表
    print("\n\n=== 测试获取纠错建议 ===")
    suggestions = corrector.suggest_corrections(zh_text)
    for i, suggestion in enumerate(suggestions, 1):
        print(f"\n建议 {i}:")
        print(f"  原文: {suggestion['original']}")
        print(f"  建议: {suggestion['corrected']}")
        print(f"  描述: {suggestion['description']}")
