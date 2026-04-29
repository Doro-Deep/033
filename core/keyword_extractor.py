# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 关键词提取模块
实现多种关键词提取算法，支持中英文，可自定义关键词数量
"""

import re
import os
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from collections import defaultdict, Counter
import math

# 导入核心模块
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.text_processor import TextProcessor, TextInfo
from config import KEYWORD_CONFIG


@dataclass
class Keyword:
    """
    关键词数据类
    存储单个关键词的信息
    """
    word: str
    score: float
    rank: int
    frequency: int = 0
    pos: str = ""  # 词性


@dataclass
class KeywordExtractionResult:
    """
    关键词提取结果数据类
    存储关键词提取的完整信息
    """
    original_text: str
    keywords: List[Keyword]
    total_words: int
    unique_words: int
    algorithm: str
    language: str
    metadata: Dict = field(default_factory=dict)


class KeywordExtractor:
    """
    关键词提取器类
    实现多种关键词提取算法，支持中英文文本
    """
    
    def __init__(self, language: str = "auto", algorithm: str = None):
        """
        初始化关键词提取器
        
        Args:
            language: 文本语言，默认"auto"自动检测
            algorithm: 使用的关键词提取算法，默认使用配置中的默认算法
                      支持: "tfidf", "textrank", "rake"
        """
        self.processor = TextProcessor(language)
        self.language = language
        
        # 设置算法
        if algorithm is None:
            self.algorithm = KEYWORD_CONFIG["default_algorithm"]
        else:
            self.algorithm = algorithm
        
        # 验证算法有效性
        if self.algorithm not in KEYWORD_CONFIG["algorithms"]:
            raise ValueError(
                f"不支持的关键词提取算法: {algorithm}。"
                f"支持的算法: {list(KEYWORD_CONFIG['algorithms'].keys())}"
            )
        
        # 算法映射
        self.algorithm_functions = {
            "tfidf": self._extract_tfidf,
            "textrank": self._extract_textrank,
            "rake": self._extract_rake
        }
    
    def extract_keywords(
        self,
        text: str,
        count: int = None,
        algorithm: str = None,
        language: str = None,
        with_scores: bool = True,
        filter_stopwords: bool = True
    ) -> KeywordExtractionResult:
        """
        提取关键词
        
        Args:
            text: 原始文本
            count: 关键词数量，如果不指定则使用默认值
            algorithm: 使用的算法，如果不指定则使用初始化时的算法
            language: 文本语言，如果不指定则自动检测
            with_scores: 是否包含得分
            filter_stopwords: 是否过滤停用词
            
        Returns:
            KeywordExtractionResult对象，包含关键词提取的完整信息
        """
        if not text or not text.strip():
            return KeywordExtractionResult(
                original_text="",
                keywords=[],
                total_words=0,
                unique_words=0,
                algorithm=self.algorithm,
                language="unknown"
            )
        
        # 确定使用的算法
        if algorithm is None:
            algorithm = self.algorithm
        
        # 确定语言
        if language is None:
            language = self.processor.get_language(text)
        
        # 获取文本信息
        text_info = self.processor.get_text_info(text)
        total_words = text_info.word_count
        
        # 分词
        tokens = self.processor.tokenize(text, language)
        
        # 过滤
        if filter_stopwords:
            tokens = self.processor.remove_stopwords(tokens, language)
        
        # 过滤掉标点符号和单字符（中文除外）
        filtered_tokens = []
        for token in tokens:
            if language == "zh":
            # 中文：保留有实际意义的词
                if token and re.search(r'[\u4e00-\u9fff]', token):
                    filtered_tokens.append(token)
            else:
            # 英文：保留长度>=2且包含字母的词
                if len(token) >= 2 and re.search(r'[a-zA-Z]', token):
                    filtered_tokens.append(token.lower())
        
        tokens = filtered_tokens
        
        # 统计词频
        word_freq = Counter(tokens)
        unique_words = len(word_freq)
        
        # 计算目标关键词数量
        if count is None:
            count = KEYWORD_CONFIG["default_count"]
        
        count = max(KEYWORD_CONFIG["min_count"], count)
        count = min(KEYWORD_CONFIG["max_count"], count)
        count = min(count, unique_words)
        
        if count <= 0:
            return KeywordExtractionResult(
                original_text=text,
                keywords=[],
                total_words=total_words,
                unique_words=unique_words,
                algorithm=algorithm,
                language=language
            )
        
        # 选择算法并执行
        algorithm_func = self.algorithm_functions.get(algorithm, self._extract_tfidf)
        keyword_scores, metadata = algorithm_func(tokens, word_freq, language)
        
        # 构建关键词列表
        keywords = []
        for rank, (word, score) in enumerate(
            sorted(keyword_scores.items(), key=lambda x: x[1], reverse=True)[:count], 1
        ):
            keyword = Keyword(
                word=word,
                score=score,
                rank=rank,
                frequency=word_freq.get(word, 0)
            )
            keywords.append(keyword)
        
        return KeywordExtractionResult(
            original_text=text,
            keywords=keywords,
            total_words=total_words,
            unique_words=unique_words,
            algorithm=algorithm,
            language=language,
            metadata=metadata
        )
    
    def _extract_tfidf(
        self,
        tokens: List[str],
        word_freq: Counter,
        language: str
    ) -> Tuple[Dict[str, float], Dict]:
        """
        使用TF-IDF算法提取关键词
        
        TF-IDF原理：
        TF（词频）= 词在文档中出现的次数 / 文档总词数
        IDF（逆文档频率）= log(文档总数 / 包含该词的文档数 + 1)
        TF-IDF = TF * IDF
        
        这里使用简化版本，使用词频作为TF，使用词在文档中的重要性作为IDF
        
        Args:
            tokens: 词列表
            word_freq: 词频统计
            language: 文本语言
            
        Returns:
            (词到得分的映射, 元数据)
        """
        n = len(tokens)
        if n == 0:
            return {}, {}
        
        # 计算文档频率（这里使用简化版本，使用词的出现位置）
        # 计算每个词的首次出现位置
        first_occurrence = {}
        for i, token in enumerate(tokens):
            if token not in first_occurrence:
                first_occurrence[token] = i
        
        # 计算TF-IDF风格的得分
        keyword_scores = {}
        total_words = len(word_freq)
        
        for word, freq in word_freq.items():
            # TF：词频因子
            tf = freq / n
            
            # IDF：使用词的稀有性
            # 这里简化处理，使用频率的倒数作为IDF
            idf = math.log(total_words / (freq + 1))
            
            # 位置因子：较早出现的词更重要
            pos = first_occurrence.get(word, n)
            position_factor = 1.0 / (1 + pos / n)
            
            # 综合得分
            score = tf * idf * position_factor
            keyword_scores[word] = score
        
        # 归一化得分
        if keyword_scores:
            max_score = max(keyword_scores.values())
            if max_score > 0:
                keyword_scores = {word: score / max_score 
                                   for word, score in keyword_scores.items()}
        
        metadata = {
            "algorithm": "tfidf",
            "total_tokens": n,
            "unique_words": len(word_freq)
        }
        
        return keyword_scores, metadata
    
    def _extract_textrank(
        self,
        tokens: List[str],
        word_freq: Counter,
        language: str
    ) -> Tuple[Dict[str, float], Dict]:
        """
        使用TextRank算法提取关键词
        
        TextRank原理：
        1. 构建词共现图
        2. 使用PageRank算法计算每个词的重要性
        
        Args:
            tokens: 词列表
            word_freq: 词频统计
            language: 文本语言
            
        Returns:
            (词到得分的映射, 元数据)
        """
        n = len(tokens)
        if n == 0:
            return {}, {}
        
        # 构建词图
        # 使用固定窗口大小
        window_size = 5
        
        # 构建共现矩阵
        unique_words = list(word_freq.keys())
        word_index = {word: i for i, word in enumerate(unique_words)}
        m = len(unique_words)
        
        # 初始化共现矩阵
        cooccurrence = [[0.0 for _ in range(m)] for _ in range(m)]
        
        # 滑动窗口统计共现
        for i in range(n):
            # 当前词
            current_word = tokens[i]
            if current_word not in word_index:
                continue
            
            current_idx = word_index[current_word]
            
            # 窗口内的词
            start = max(0, i - window_size // 2)
            end = min(n, i + window_size // 2 + 1)
            
            for j in range(start, end):
                if i == j:
                    continue
                
                neighbor_word = tokens[j]
                if neighbor_word not in word_index:
                    continue
                
                neighbor_idx = word_index[neighbor_word]
                
                # 增加共现计数
                cooccurrence[current_idx][neighbor_idx] += 1.0
                cooccurrence[neighbor_idx][current_idx] += 1.0
        
        # 归一化共现矩阵
        for i in range(m):
            row_sum = sum(cooccurrence[i])
            if row_sum > 0:
                for j in range(m):
                    cooccurrence[i][j] /= row_sum
        
        # PageRank算法
        scores = self._pagerank(cooccurrence, m)
        
        # 构建词到得分的映射
        keyword_scores = {word: scores[word_index[word]] 
                       for word in unique_words}
        
        # 归一化得分
        if keyword_scores:
            max_score = max(keyword_scores.values())
            if max_score > 0:
                keyword_scores = {word: score / max_score 
                                   for word, score in keyword_scores.items()}
        
        metadata = {
            "algorithm": "textrank",
            "window_size": window_size,
            "total_tokens": n,
            "unique_words": len(word_freq)
        }
        
        return keyword_scores, metadata
    
    def _extract_rake(
        self,
        tokens: List[str],
        word_freq: Counter,
        language: str
    ) -> Tuple[Dict[str, float], Dict]:
        """
        使用RAKE（快速自动关键词提取）算法提取关键词
        
        RAKE原理：
        1. 使用停用词作为分隔符，将文本分割为候选关键词短语
        2. 计算每个词的得分（词频/词的共现次数）
        3. 候选短语得分是其包含词的得分之和
        
        Args:
            tokens: 词列表
            word_freq: 词频统计
            language: 文本语言
            
        Returns:
            (词到得分的映射, 元数据)
        """
        n = len(tokens)
        if n == 0:
            return {}, {}
        
        # 1. 识别停用词位置
        # 这里简化版本：使用词频作为停用词判断（非常高频的词）
        # 或者使用更简单的方法：基于词的重要性
        
        # 计算词的共现频率
        # 使用滑动窗口
        window_size = 5
        word_degree = defaultdict(int)
        
        for i in range(n):
            # 窗口内的词
            start = max(0, i - window_size // 2)
            end = min(n, i + window_size // 2 + 1)
            
            # 统计每个词在窗口中出现的次数
            for j in range(start, end):
                word = tokens[j]
                word_degree[word] += 1
        
        # 2. 计算词的得分
        # 得分 = 词的度 / 词频
        keyword_scores = {}
        for word, freq in word_freq.items():
            degree = word_degree.get(word, freq)
            if freq > 0:
                score = degree / freq
            else:
                score = 0.0
            keyword_scores[word] = score
        
        # 3. 也考虑词的长度（中文单字权重较低）
        for word in keyword_scores:
            if language == "zh":
            # 中文：多字词更可能是关键词
                length = len(word)
                if length >= 2:
                    keyword_scores[word] *= (1 + length * 0.1)
                elif length == 1:
                    keyword_scores[word] *= 0.5
            else:
            # 英文：中等长度的词更重要
                length = len(word)
                if 3 <= length <= 10:
                    keyword_scores[word] *= 1.2
                elif length > 10:
                    keyword_scores[word] *= 1.1
        
        # 归一化得分
        if keyword_scores:
            max_score = max(keyword_scores.values())
            if max_score > 0:
                keyword_scores = {word: score / max_score 
                                   for word, score in keyword_scores.items()}
        
        metadata = {
            "algorithm": "rake",
            "window_size": window_size,
            "total_tokens": n,
            "unique_words": len(word_freq)
        }
        
        return keyword_scores, metadata
    
    def _pagerank(
        self,
        transition_matrix: List[List[float]],
        n: int,
        damping_factor: float = 0.85,
        max_iterations: int = 100,
        tolerance: float = 0.0001
    ) -> List[float]:
        """
        PageRank算法实现
        
        Args:
            transition_matrix: 转移概率矩阵
            n: 节点数量
            damping_factor: 阻尼因子
            max_iterations: 最大迭代次数
            tolerance: 收敛容忍度
            
        Returns:
            每个节点的得分
        """
        if n == 0:
            return []
        
        # 初始化得分
        scores = [1.0 / n] * n
        
        for _ in range(max_iterations):
            new_scores = [0.0] * n
            
            for i in range(n):
                # 随机跳转
                new_score = (1 - damping_factor) / n
                
                # 来自其他节点的贡献
                for j in range(n):
                    new_score += damping_factor * transition_matrix[j][i] * scores[j]
                
                new_scores[i] = new_score
            
            # 检查收敛
            delta = sum(abs(new_scores[i] - scores[i]) for i in range(n))
            scores = new_scores
            
            if delta < tolerance:
                break
        
        return scores
    
    def get_available_algorithms(self) -> Dict[str, Dict]:
        """
        获取可用的关键词提取算法信息
        
        Returns:
            包含算法信息的字典
        """
        return KEYWORD_CONFIG["algorithms"].copy()
    
    def extract_key_phrases(
        self,
        text: str,
        count: int = None,
        language: str = None
    ) -> List[Tuple[str, float]]:
        """
        提取关键短语（多词组合）
        
        Args:
            text: 原始文本
            count: 关键短语数量
            language: 文本语言
            
        Returns:
            (关键短语, 得分)的列表
        """
        if language is None:
            language = self.processor.get_language(text)
        
        tokens = self.processor.tokenize(text, language)
        tokens = self.processor.remove_stopwords(tokens, language)
        
        # 生成候选短语（相邻词组合）
        candidates = []
        
        # 2-gram
        for i in range(len(tokens) - 1):
            # 中文：相邻词组合
            if language == "zh":
                phrase = tokens[i] + tokens[i + 1]
                candidates.append(phrase)
            else:
            # 英文：空格分隔
                phrase = tokens[i] + " " + tokens[i + 1]
                candidates.append(phrase)
        
        # 3-gram
        for i in range(len(tokens) - 2):
            if language == "zh":
                phrase = tokens[i] + tokens[i + 1] + tokens[i + 2]
                candidates.append(phrase)
            else:
                phrase = tokens[i] + " " + tokens[i + 1] + " " + tokens[i + 2]
                candidates.append(phrase)
        
        # 统计短语频率
        phrase_freq = Counter(candidates)
        
        # 简单得分
        phrase_scores = {}
        for phrase, freq in phrase_freq.items():
            # 结合词频和长度
            length_factor = 1.0
            if language == "zh":
                length_factor = len(phrase) * 0.1
            else:
                word_count = len(phrase.split())
                length_factor = word_count * 0.1
            
            phrase_scores[phrase] = freq * (1 + length_factor)
        
        # 排序
        sorted_phrases = sorted(phrase_scores.items(), key=lambda x: x[1], reverse=True)
        
        if count is None:
            count = KEYWORD_CONFIG["default_count"]
        
        return sorted_phrases[:count]


# 测试代码
if __name__ == "__main__":
    # 创建关键词提取器
    extractor = KeywordExtractor()
    
    # 测试中文文本
    zh_text = """
人工智能是计算机科学的一个分支，它企图了解智能的实质，并生产出一种新的能以人类智能相似的方式做出反应的智能机器。
该领域的研究包括机器人、语言识别、图像识别、自然语言处理和专家系统等。
人工智能从诞生以来，理论和技术日益成熟，应用领域也不断扩大。
可以设想，未来人工智能带来的科技产品，将会是人类智慧的"容器"。
"""
    
    print("=== 测试中文关键词提取 ===")
    print(f"原文: {zh_text[:100]}...")
    
    # 测试不同算法
    for algo in ["tfidf", "textrank", "rake"]:
        print(f"\n--- 使用 {algo} 算法 ---")
        result = extractor.extract_keywords(zh_text, count=5, algorithm=algo)
        print(f"提取的关键词:")
        for kw in result.keywords:
            print(f"  {kw.rank}. {kw.word} (得分: {kw.score:.4f}, 词频: {kw.frequency})")
    
    # 测试英文文本
    en_text = """
Artificial intelligence (AI) is intelligence demonstrated by machines, as opposed to natural intelligence displayed by animals including humans.
AI research has been defined as the field of study of intelligent agents, which refers to any system that perceives its environment and takes actions that maximize its chance of achieving its goals.
The term "artificial intelligence" had previously been used to describe machines that mimic and display human cognitive skills that are associated with the human mind, such as learning and problem-solving.
"""
    
    print("\n\n=== 测试英文关键词提取 ===")
    print(f"原文: {en_text[:100]}...")
    
    result = extractor.extract_keywords(en_text, count=5)
    print(f"\n提取的关键词:")
    for kw in result.keywords:
        print(f"  {kw.rank}. {kw.word} (得分: {kw.score:.4f}, 词频: {kw.frequency})")
    
    # 测试关键短语提取
    print("\n\n=== 测试关键短语提取 ===")
    phrases = extractor.extract_key_phrases(zh_text, count=5)
    print(f"中文关键短语:")
    for phrase, score in phrases:
        print(f"  {phrase} (得分: {score:.2f})")
