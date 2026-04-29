# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 核心文本处理器
提供文本预处理、语言检测、句子分割等基础功能
"""

import re
import os
import chardet
from typing import List, Tuple, Optional
from dataclasses import dataclass

# 尝试导入语言检测库
try:
    import langdetect
    from langdetect import detect, LangDetectException
    LANGDETECT_AVAILABLE = True
except ImportError:
    LANGDETECT_AVAILABLE = False
    print("警告: langdetect库未安装，语言检测功能将受到限制")

# 导入配置
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DEFAULT_ENCODING, LANGUAGE_DETECTION


@dataclass
class TextInfo:
    """
    文本信息数据类
    用于存储文本的基本信息
    """
    text: str
    language: str = "unknown"
    sentence_count: int = 0
    word_count: int = 0
    char_count: int = 0
    avg_sentence_length: float = 0.0


class TextProcessor:
    """
    核心文本处理器类
    提供文本预处理、语言检测、句子分割、词形还原等功能
    """
    
    def __init__(self, language: str = "auto"):
        """
        初始化文本处理器
        
        Args:
            language: 文本语言，默认为"auto"表示自动检测
                     支持的值: "zh"(中文), "en"(英文), "auto"(自动检测)
        """
        self.language = language
        self._detected_language = None
        
        # 中文正则表达式模式
        self.chinese_pattern = re.compile(r'[\u4e00-\u9fff]')
        
        # 英文句子分割模式
        self.english_sentence_pattern = re.compile(r'(?<=[.!?])\s+')
        
        # 中文句子分割模式
        self.chinese_sentence_pattern = re.compile(r'(?<=[。！？\.\!\?])\s*')
        
        # 停用词集合
        self.stopwords = self._load_stopwords()
    
    def _load_stopwords(self) -> dict:
        """
        加载停用词
        
        Returns:
            包含中英文停用词的字典
        """
        stopwords = {
            "zh": set(),
            "en": set()
        }
        
        # 尝试加载自定义停用词文件
        # 这里先使用内置的基本停用词
        basic_zh_stopwords = {
            "的", "了", "是", "在", "我", "有", "和", "就",
            "不", "人", "都", "一", "一个", "上", "也", "很",
            "到", "说", "要", "去", "你", "会", "着", "没有",
            "看", "好", "自己", "这", "那", "她", "他", "它",
            "们", "什么", "这个", "那个", "与", "或", "但",
            "如果", "因为", "所以", "虽然", "但是", "然而",
            "而且", "不仅", "还", "既", "又", "之", "于",
            "而", "也", "则", "乃", "即", "及", "等", "等等"
        }
        
        basic_en_stopwords = {
            "a", "an", "the", "and", "or", "but", "in", "on",
            "at", "to", "for", "of", "with", "by", "from",
            "is", "are", "was", "were", "be", "been", "being",
            "have", "has", "had", "do", "does", "did", "will",
            "would", "could", "should", "may", "might", "must",
            "i", "you", "he", "she", "it", "we", "they", "me",
            "him", "her", "us", "them", "my", "your", "his",
            "its", "our", "their", "this", "that", "these", "those",
            "what", "which", "who", "whom", "when", "where", "why",
            "how", "all", "each", "every", "both", "few", "more",
            "most", "other", "some", "such", "no", "nor", "not",
            "only", "own", "same", "so", "than", "too", "very",
            "just", "as", "if", "then", "than", "because", "until",
            "while", "of", "at", "by", "for", "with", "about",
            "against", "between", "into", "through", "during",
            "before", "after", "above", "below", "up", "down",
            "out", "off", "over", "under", "again", "further",
            "once", "here", "there", "when", "where", "why", "how"
        }
        
        stopwords["zh"] = basic_zh_stopwords
        stopwords["en"] = basic_en_stopwords
        
        return stopwords
    
    def detect_language(self, text: str) -> str:
        """
        检测文本语言
        
        Args:
            text: 要检测的文本
            
        Returns:
            检测到的语言代码: "zh"(中文), "en"(英文), "unknown"(未知)
        """
        # 如果文本太短，无法可靠检测
        if len(text) < LANGUAGE_DETECTION["min_length"]:
            # 尝试简单的基于字符的检测
            chinese_chars = len(self.chinese_pattern.findall(text))
            if chinese_chars > len(text) * 0.3:
                return "zh"
            elif re.search(r'[a-zA-Z]', text):
                return "en"
            return "unknown"
        
        # 尝试使用langdetect库
        if LANGDETECT_AVAILABLE:
            try:
                detected = detect(text)
                # langdetect返回的语言代码映射
                lang_mapping = {
                    "zh-cn": "zh",
                    "zh-tw": "zh",
                    "zh": "zh",
                    "en": "en"
                }
                self._detected_language = lang_mapping.get(detected, "unknown")
                return self._detected_language
            except LangDetectException:
                pass
        
        # 备用方法：基于字符类型统计
        chinese_chars = len(self.chinese_pattern.findall(text))
        total_chars = len(text)
        
        if chinese_chars > total_chars * 0.5:
            self._detected_language = "zh"
            return "zh"
        elif re.search(r'[a-zA-Z]', text):
            self._detected_language = "en"
            return "en"
        
        self._detected_language = "unknown"
        return "unknown"
    
    def get_language(self, text: str = None) -> str:
        """
        获取文本语言
        
        Args:
            text: 可选的文本，如果提供且当前语言设置为auto，则自动检测
            
        Returns:
            语言代码
        """
        if self.language == "auto" and text:
            return self.detect_language(text)
        elif self.language == "auto" and self._detected_language:
            return self._detected_language
        elif self.language == "auto":
            return "zh"  # 默认中文
        return self.language
    
    def clean_text(self, text: str) -> str:
        """
        清洗文本，移除多余的空白字符、特殊字符等
        
        Args:
            text: 原始文本
            
        Returns:
            清洗后的文本
        """
        if not text or not text.strip():
            return ""
        
        # 移除多余的空白字符
        text = re.sub(r'\s+', ' ', text)
        
        # 移除控制字符
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', text)
        
        # 移除多余的换行
        text = re.sub(r'\n+', '\n', text)
        
        return text.strip()
    
    def split_sentences(self, text: str, language: str = None) -> List[str]:
        """
        将文本分割为句子
        
        Args:
            text: 要分割的文本
            language: 文本语言，如果为None则自动检测
            
        Returns:
            句子列表
        """
        if not text or not text.strip():
            return []
        
        # 确定语言
        if language is None:
            language = self.get_language(text)
        
        # 清洗文本
        text = self.clean_text(text)
        
        # 根据语言选择不同的分割策略
        if language == "zh":
            # 中文句子分割
            sentences = self.chinese_sentence_pattern.split(text)
        elif language == "en":
            # 英文句子分割
            sentences = self.english_sentence_pattern.split(text)
        else:
            # 未知语言，尝试两种方法
            chinese_chars = len(self.chinese_pattern.findall(text))
            if chinese_chars > len(text) * 0.5:
                sentences = self.chinese_sentence_pattern.split(text)
            else:
                sentences = self.english_sentence_pattern.split(text)
        
        # 过滤空句子
        sentences = [s.strip() for s in sentences if s and s.strip()]
        
        return sentences
    
    def tokenize(self, text: str, language: str = None) -> List[str]:
        """
        文本分词
        
        Args:
            text: 要分词的文本
            language: 文本语言
            
        Returns:
            词列表
        """
        if not text or not text.strip():
            return []
        
        # 确定语言
        if language is None:
            language = self.get_language(text)
        
        if language == "zh":
            # 中文分词，使用jieba
            try:
                import jieba
                return list(jieba.cut(text))
            except ImportError:
                # 如果没有jieba，简单按字符分割
                return list(text)
        elif language == "en":
            # 英文分词，按空格和标点分割
            tokens = re.findall(r'\w+|[^\w\s]', text, re.UNICODE)
            return tokens
        else:
            # 未知语言，尝试两种方法
            chinese_chars = len(self.chinese_pattern.findall(text))
            if chinese_chars > len(text) * 0.5:
                try:
                    import jieba
                    return list(jieba.cut(text))
                except ImportError:
                    return list(text)
            else:
                tokens = re.findall(r'\w+|[^\w\s]', text, re.UNICODE)
                return tokens
    
    def get_text_info(self, text: str) -> TextInfo:
        """
        获取文本基本信息
        
        Args:
            text: 要分析的文本
            
        Returns:
            包含文本信息的TextInfo对象
        """
        if not text or not text.strip():
            return TextInfo(text="")
        
        # 检测语言
        language = self.detect_language(text)
        
        # 分割句子
        sentences = self.split_sentences(text, language)
        sentence_count = len(sentences)
        
        # 分词
        tokens = self.tokenize(text, language)
        # 过滤掉标点符号
        words = [t for t in tokens if re.search(r'\w', t, re.UNICODE)]
        word_count = len(words)
        
        # 字符数（含空格）
        char_count = len(text)
        
        # 平均句子长度
        avg_sentence_length = word_count / sentence_count if sentence_count > 0 else 0.0
        
        return TextInfo(
            text=text,
            language=language,
            sentence_count=sentence_count,
            word_count=word_count,
            char_count=char_count,
            avg_sentence_length=avg_sentence_length
        )
    
    def remove_stopwords(self, tokens: List[str], language: str = "zh") -> List[str]:
        """
        移除停用词
        
        Args:
            tokens: 词列表
            language: 语言代码
            
        Returns:
            移除停用词后的词列表
        """
        if not tokens:
            return []
        
        stopwords = self.stopwords.get(language, set())
        return [token for token in tokens if token.lower() not in stopwords and token.strip()]
    
    def extract_words(self, text: str, remove_stop: bool = True) -> List[str]:
        """
        从文本中提取单词/词语
        
        Args:
            text: 输入文本
            remove_stop: 是否移除停用词
            
        Returns:
            词列表
        """
        language = self.get_language(text)
        tokens = self.tokenize(text, language)
        
        if remove_stop:
            tokens = self.remove_stopwords(tokens, language)
        
        return tokens
    
    def normalize_text(self, text: str, language: str = None) -> str:
        """
        规范化文本（统一标点、大小写等）
        
        Args:
            text: 原始文本
            language: 语言代码
            
        Returns:
            规范化后的文本
        """
        if not text:
            return ""
        
        if language is None:
            language = self.get_language(text)
        
        # 统一英文标点为中文标点（针对中文文本）
        if language == "zh":
            # 英文标点转中文标点
            text = text.replace(',', '，')
            text = text.replace('.', '。')
            text = text.replace('!', '！')
            text = text.replace('?', '？')
            text = text.replace(':', '：')
            text = text.replace(';', '；')
            text = text.replace('(', '（')
            text = text.replace(')', '）')
            text = text.replace('[', '【')
            text = text.replace(']', '】')
            text = text.replace('\"', '“')
            text = text.replace('\'', '‘')
        else:
            # 英文文本转小写
            text = text.lower()
        
        return text


# 测试代码
if __name__ == "__main__":
    # 创建处理器实例
    processor = TextProcessor()
    
    # 测试中文文本
    zh_text = "这是一个测试文本。它包含多个句子。这是一个非常简单的例子。"
    print("=== 测试中文文本 ===")
    info = processor.get_text_info(zh_text)
    print(f"语言: {info.language}")
    print(f"句子数: {info.sentence_count}")
    print(f"词数: {info.word_count}")
    
    sentences = processor.split_sentences(zh_text)
    print(f"句子列表: {sentences}")
    
    tokens = processor.tokenize(zh_text)
    print(f"分词结果: {tokens}")
    
    # 测试英文文本
    en_text = "This is a test text. It contains multiple sentences. This is a very simple example."
    print("\n=== 测试英文文本 ===")
    info = processor.get_text_info(en_text)
    print(f"语言: {info.language}")
    print(f"句子数: {info.sentence_count}")
    print(f"词数: {info.word_count}")
    
    sentences = processor.split_sentences(en_text)
    print(f"句子列表: {sentences}")
    
    tokens = processor.tokenize(en_text)
    print(f"分词结果: {tokens}")
