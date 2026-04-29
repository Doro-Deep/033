# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 核心模块包
包含文本处理的核心功能模块
"""

from .text_processor import TextProcessor
from .summarizer import TextSummarizer
from .keyword_extractor import KeywordExtractor
from .pos_analyzer import POSAnalyzer
from .text_corrector import TextCorrector

__all__ = [
    'TextProcessor',
    'TextSummarizer',
    'KeywordExtractor',
    'POSAnalyzer',
    'TextCorrector'
]
