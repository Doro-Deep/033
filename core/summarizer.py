# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 文本摘要模块
实现多种文本摘要算法，支持中英文，可自定义摘要长度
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
from config import SUMMARIZATION_CONFIG


@dataclass
class SummarizationResult:
    """
    摘要结果数据类
    存储文本摘要的完整信息
    """
    original_text: str
    summary: str
    summary_sentences: List[str]
    original_sentence_count: int
    summary_sentence_count: int
    algorithm: str
    language: str
    compression_ratio: float  # 压缩比例
    metadata: Dict = field(default_factory=dict)


class TextSummarizer:
    """
    文本摘要器类
    实现多种文本摘要算法，支持中英文文本
    """
    
    def __init__(self, language: str = "auto", algorithm: str = None):
        """
        初始化文本摘要器
        
        Args:
            language: 文本语言，默认"auto"自动检测
            algorithm: 使用的摘要算法，默认使用配置中的默认算法
                      支持: "textrank", "lsa", "lexrank", "sum_basic"
        """
        self.processor = TextProcessor(language)
        self.language = language
        
        # 设置算法
        if algorithm is None:
            self.algorithm = SUMMARIZATION_CONFIG["default_algorithm"]
        else:
            self.algorithm = algorithm
        
        # 验证算法有效性
        if self.algorithm not in SUMMARIZATION_CONFIG["algorithms"]:
            raise ValueError(
                f"不支持的摘要算法: {algorithm}。"
                f"支持的算法: {list(SUMMARIZATION_CONFIG['algorithms'].keys())}"
            )
        
        # 算法映射
        self.algorithm_functions = {
            "textrank": self._summarize_textrank,
            "lexrank": self._summarize_lexrank,
            "sum_basic": self._summarize_sum_basic,
            "lsa": self._summarize_lsa
        }
    
    def summarize(
        self,
        text: str,
        sentence_count: int = None,
        ratio: float = None,
        algorithm: str = None,
        language: str = None
    ) -> SummarizationResult:
        """
        生成文本摘要
        
        Args:
            text: 原始文本
            sentence_count: 摘要的句子数量，如果提供则优先使用
            ratio: 摘要相对于原文的比例（0-1之间）
            algorithm: 使用的摘要算法，如果不指定则使用初始化时的算法
            language: 文本语言，如果不指定则自动检测
            
        Returns:
            SummarizationResult对象，包含摘要的完整信息
        """
        if not text or not text.strip():
            return SummarizationResult(
                original_text="",
                summary="",
                summary_sentences=[],
                original_sentence_count=0,
                summary_sentence_count=0,
                algorithm=self.algorithm,
                language="unknown",
                compression_ratio=0.0
            )
        
        # 确定使用的算法
        if algorithm is None:
            algorithm = self.algorithm
        
        # 确定语言
        if language is None:
            language = self.processor.get_language(text)
        
        # 获取文本信息
        text_info = self.processor.get_text_info(text)
        original_sentence_count = text_info.sentence_count
        
        # 分割句子
        sentences = self.processor.split_sentences(text, language)
        
        # 如果句子太少，直接返回原文
        if original_sentence_count <= 2:
            return SummarizationResult(
                original_text=text,
                summary=text,
                summary_sentences=sentences,
                original_sentence_count=original_sentence_count,
                summary_sentence_count=original_sentence_count,
                algorithm=algorithm,
                language=language,
                compression_ratio=1.0
            )
        
        # 计算目标句子数量
        target_count = self._calculate_target_sentence_count(
            original_sentence_count,
            sentence_count,
            ratio
        )
        
        # 选择算法并执行
        algorithm_func = self.algorithm_functions.get(algorithm, self._summarize_textrank)
        summary_sentences, metadata = algorithm_func(sentences, target_count, language)
        
        # 计算压缩比例
        compression_ratio = len(summary_sentences) / original_sentence_count
        
        # 构建摘要文本
        if language == "zh":
            summary = "".join(summary_sentences)
        else:
            summary = " ".join(summary_sentences)
        
        return SummarizationResult(
            original_text=text,
            summary=summary,
            summary_sentences=summary_sentences,
            original_sentence_count=original_sentence_count,
            summary_sentence_count=len(summary_sentences),
            algorithm=algorithm,
            language=language,
            compression_ratio=compression_ratio,
            metadata=metadata
        )
    
    def _calculate_target_sentence_count(
        self,
        original_count: int,
        sentence_count: int = None,
        ratio: float = None
    ) -> int:
        """
        计算目标摘要句子数量
        
        Args:
            original_count: 原文句子数量
            sentence_count: 指定的句子数量
            ratio: 指定的比例
            
        Returns:
            目标句子数量
        """
        # 如果指定了句子数量
        if sentence_count is not None:
            target = sentence_count
        # 如果指定了比例
        elif ratio is not None:
            target = int(original_count * ratio)
        # 使用默认值
        else:
            target = SUMMARIZATION_CONFIG["default_sentence_count"]
        
        # 限制范围
        target = max(SUMMARIZATION_CONFIG["min_sentence_count"], target)
        target = min(SUMMARIZATION_CONFIG["max_sentence_count"], target)
        target = min(target, original_count)
        
        return target
    
    def _summarize_textrank(
        self,
        sentences: List[str],
        target_count: int,
        language: str
    ) -> Tuple[List[str], Dict]:
        """
        使用TextRank算法进行摘要
        
        TextRank原理：
        1. 将每个句子视为图中的一个节点
        2. 计算句子之间的相似度作为边的权重
        3. 使用PageRank算法计算每个句子的重要性得分
        4. 选择得分最高的句子作为摘要
        
        Args:
            sentences: 句子列表
            target_count: 目标句子数量
            language: 文本语言
            
        Returns:
            (摘要句子列表, 元数据)
        """
        n = len(sentences)
        if n <= 0:
            return [], {}
        
        # 1. 构建词袋模型
        sentence_tokens = []
        for sentence in sentences:
            tokens = self.processor.tokenize(sentence, language)
            tokens = [t.lower() for t in tokens if re.search(r'\w', t, re.UNICODE)]
            sentence_tokens.append(tokens)
        
        # 2. 构建相似度矩阵
        similarity_matrix = [[0.0 for _ in range(n)] for _ in range(n)]
        
        for i in range(n):
            for j in range(i + 1, n):
                tokens_i = sentence_tokens[i]
                tokens_j = sentence_tokens[j]
                
                # 计算Jaccard相似度
                if len(tokens_i) == 0 or len(tokens_j) == 0:
                    sim = 0.0
                else:
                    intersection = len(set(tokens_i) & set(tokens_j))
                    union = len(set(tokens_i) | set(tokens_j))
                    sim = intersection / union if union > 0 else 0.0
                
                similarity_matrix[i][j] = sim
                similarity_matrix[j][i] = sim
        
        # 3. PageRank算法计算句子重要性
        scores = self._pagerank(similarity_matrix, n)
        
        # 4. 选择得分最高的句子，并保持原文顺序
        ranked_indices = sorted(range(n), key=lambda i: scores[i], reverse=True)
        selected_indices = ranked_indices[:target_count]
        selected_indices.sort()  # 保持原文顺序
        
        summary_sentences = [sentences[i] for i in selected_indices]
        
        # 元数据
        metadata = {
            "scores": {i: scores[i] for i in selected_indices},
            "algorithm": "textrank"
        }
        
        return summary_sentences, metadata
    
    def _summarize_lexrank(
        self,
        sentences: List[str],
        target_count: int,
        language: str
    ) -> Tuple[List[str], Dict]:
        """
        使用LexRank算法进行摘要
        
        LexRank原理：
        与TextRank类似，但使用余弦相似度而不是Jaccard相似度，
        并且使用TF-IDF权重来计算句子向量。
        
        Args:
            sentences: 句子列表
            target_count: 目标句子数量
            language: 文本语言
            
        Returns:
            (摘要句子列表, 元数据)
        """
        n = len(sentences)
        if n <= 0:
            return [], {}
        
        # 1. 构建词袋模型并计算TF-IDF
        # 先收集所有词语
        all_tokens = []
        sentence_tokens = []
        
        for sentence in sentences:
            tokens = self.processor.tokenize(sentence, language)
            tokens = [t.lower() for t in tokens if re.search(r'\w', t, re.UNICODE)]
            sentence_tokens.append(tokens)
            all_tokens.extend(tokens)
        
        # 计算文档频率
        df = Counter()
        for tokens in sentence_tokens:
            unique_tokens = set(tokens)
            for token in unique_tokens:
                df[token] += 1
        
        # 计算TF-IDF向量
        sentence_vectors = []
        for tokens in sentence_tokens:
            tf = Counter(tokens)
            vector = {}
            for token, count in tf.items():
                tf_val = count / len(tokens) if tokens else 0
                idf_val = math.log(n / (df[token] + 1))
                vector[token] = tf_val * idf_val
            sentence_vectors.append(vector)
        
        # 2. 构建余弦相似度矩阵
        similarity_matrix = [[0.0 for _ in range(n)] for _ in range(n)]
        
        for i in range(n):
            for j in range(i + 1, n):
                sim = self._cosine_similarity(sentence_vectors[i], sentence_vectors[j])
                similarity_matrix[i][j] = sim
                similarity_matrix[j][i] = sim
        
        # 3. PageRank算法
        scores = self._pagerank(similarity_matrix, n)
        
        # 4. 选择句子
        ranked_indices = sorted(range(n), key=lambda i: scores[i], reverse=True)
        selected_indices = ranked_indices[:target_count]
        selected_indices.sort()
        
        summary_sentences = [sentences[i] for i in selected_indices]
        
        metadata = {
            "scores": {i: scores[i] for i in selected_indices},
            "algorithm": "lexrank"
        }
        
        return summary_sentences, metadata
    
    def _summarize_sum_basic(
        self,
        sentences: List[str],
        target_count: int,
        language: str
    ) -> Tuple[List[str], Dict]:
        """
        使用SumBasic算法进行摘要
        
        SumBasic原理：
        1. 计算每个词的概率（词频/总词数）
        2. 对于每个句子，计算其平均词概率作为句子得分
        3. 选择得分最高的句子
        4. 降低已选句子中词的概率，重新计算
        5. 重复直到选择足够的句子
        
        Args:
            sentences: 句子列表
            target_count: 目标句子数量
            language: 文本语言
            
        Returns:
            (摘要句子列表, 元数据)
        """
        n = len(sentences)
        if n <= 0:
            return [], {}
        
        # 1. 分词并计算词频
        sentence_tokens = []
        all_tokens = []
        
        for sentence in sentences:
            tokens = self.processor.tokenize(sentence, language)
            tokens = [t.lower() for t in tokens if re.search(r'\w', t, re.UNICODE)]
            sentence_tokens.append(tokens)
            all_tokens.extend(tokens)
        
        # 2. 计算词概率
        total_words = len(all_tokens)
        word_freq = Counter(all_tokens)
        word_prob = {word: freq / total_words for word, freq in word_freq.items()}
        
        # 3. SumBasic算法迭代
        selected_indices = []
        iteration_scores = {}
        
        for _ in range(target_count):
            if len(selected_indices) >= n:
                break
            
            # 计算每个句子的得分
            sentence_scores = {}
            for i, tokens in enumerate(sentence_tokens):
                if i in selected_indices:
                    continue
                
                if len(tokens) == 0:
                    sentence_scores[i] = 0.0
                    continue
                
                # 平均词概率
                avg_prob = sum(word_prob.get(t, 0.0) for t in tokens) / len(tokens)
                sentence_scores[i] = avg_prob
            
            if not sentence_scores:
                break
            
            # 选择得分最高的句子
            best_idx = max(sentence_scores, key=lambda i: sentence_scores[i])
            iteration_scores[best_idx] = sentence_scores[best_idx]
            selected_indices.append(best_idx)
            
            # 降低已选句子中词的概率
            for token in sentence_tokens[best_idx]:
                word_prob[token] *= word_prob[token]  # 平方降权
        
        # 保持原文顺序
        selected_indices.sort()
        summary_sentences = [sentences[i] for i in selected_indices]
        
        metadata = {
            "scores": iteration_scores,
            "algorithm": "sum_basic"
        }
        
        return summary_sentences, metadata
    
    def _summarize_lsa(
        self,
        sentences: List[str],
        target_count: int,
        language: str
    ) -> Tuple[List[str], Dict]:
        """
        使用LSA（潜在语义分析）算法进行摘要
        
        LSA原理：
        1. 构建词-句子矩阵
        2. 使用SVD进行矩阵分解
        3. 选择最重要的句子
        
        简化实现：使用基于特征值的方法
        
        Args:
            sentences: 句子列表
            target_count: 目标句子数量
            language: 文本语言
            
        Returns:
            (摘要句子列表, 元数据)
        """
        n = len(sentences)
        if n <= 0:
            return [], {}
        
        # 简化版本：使用句子位置和长度的加权组合
        # 同时考虑词的重要性
        
        # 1. 分词
        sentence_tokens = []
        for sentence in sentences:
            tokens = self.processor.tokenize(sentence, language)
            tokens = [t.lower() for t in tokens if re.search(r'\w', t, re.UNICODE)]
            sentence_tokens.append(tokens)
        
        # 2. 计算词频和IDF
        all_tokens = []
        for tokens in sentence_tokens:
            all_tokens.extend(tokens)
        
        df = Counter()
        for tokens in sentence_tokens:
            unique_tokens = set(tokens)
            for token in unique_tokens:
                df[token] += 1
        
        # 3. 计算句子得分
        scores = []
        for i, tokens in enumerate(sentence_tokens):
            # 位置权重（首尾句子重要）
            position_score = 1.0
            if i == 0:
                position_score = 1.5
            elif i == n - 1:
                position_score = 1.3
            elif i < 3:
                position_score = 1.2
            
            # 长度权重（中等长度的句子较好）
            length = len(tokens)
            if 5 <= length <= 20:
                length_score = 1.2
            elif length > 20:
                length_score = 1.0
            else:
                length_score = 0.8
            
            # 内容权重（含较多重要词）
            content_score = 0.0
            if tokens:
                tf = Counter(tokens)
                for token, count in tf.items():
                    idf = math.log(n / (df[token] + 1))
                    content_score += count * idf
                content_score /= len(tokens)
            
            # 综合得分
            total_score = position_score * length_score * (1 + content_score)
            scores.append(total_score)
        
        # 4. 选择句子
        ranked_indices = sorted(range(n), key=lambda i: scores[i], reverse=True)
        selected_indices = ranked_indices[:target_count]
        selected_indices.sort()
        
        summary_sentences = [sentences[i] for i in selected_indices]
        
        metadata = {
            "scores": {i: scores[i] for i in selected_indices},
            "algorithm": "lsa"
        }
        
        return summary_sentences, metadata
    
    def _pagerank(
        self,
        similarity_matrix: List[List[float]],
        n: int,
        damping_factor: float = 0.85,
        max_iterations: int = 100,
        tolerance: float = 0.0001
    ) -> List[float]:
        """
        PageRank算法实现
        
        Args:
            similarity_matrix: 相似度矩阵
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
        
        # 构建转移概率矩阵
        # 对每行进行归一化
        transition_matrix = [[0.0 for _ in range(n)] for _ in range(n)]
        
        for i in range(n):
            row_sum = sum(similarity_matrix[i])
            if row_sum > 0:
                for j in range(n):
                    transition_matrix[i][j] = similarity_matrix[i][j] / row_sum
            else:
                # 如果没有相似句子，均匀分布
                for j in range(n):
                    transition_matrix[i][j] = 1.0 / n
        
        # 迭代计算
        for _ in range(max_iterations):
            new_scores = [0.0] * n
            
            for i in range(n):
                # 计算新得分
                new_score = (1 - damping_factor) / n  # 随机跳转
                for j in range(n):
                    new_score += damping_factor * transition_matrix[j][i] * scores[j]
                new_scores[i] = new_score
            
            # 检查收敛
            delta = sum(abs(new_scores[i] - scores[i]) for i in range(n))
            scores = new_scores
            
            if delta < tolerance:
                break
        
        return scores
    
    def _cosine_similarity(self, vector1: Dict[str, float], vector2: Dict[str, float]) -> float:
        """
        计算两个向量的余弦相似度
        
        Args:
            vector1: 第一个向量（词到权重的映射）
            vector2: 第二个向量
            
        Returns:
            余弦相似度
        """
        if not vector1 or not vector2:
            return 0.0
        
        # 计算点积
        dot_product = 0.0
        common_tokens = set(vector1.keys()) & set(vector2.keys())
        for token in common_tokens:
            dot_product += vector1[token] * vector2[token]
        
        # 计算模长
        norm1 = math.sqrt(sum(v * v for v in vector1.values()))
        norm2 = math.sqrt(sum(v * v for v in vector2.values()))
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return dot_product / (norm1 * norm2)
    
    def get_available_algorithms(self) -> Dict[str, Dict]:
        """
        获取可用的摘要算法信息
        
        Returns:
            包含算法信息的字典
        """
        return SUMMARIZATION_CONFIG["algorithms"].copy()


# 测试代码
if __name__ == "__main__":
    # 创建摘要器
    summarizer = TextSummarizer()
    
    # 测试中文文本
    zh_text = """
人工智能是计算机科学的一个分支，它企图了解智能的实质，并生产出一种新的能以人类智能相似的方式做出反应的智能机器。
该领域的研究包括机器人、语言识别、图像识别、自然语言处理和专家系统等。
人工智能从诞生以来，理论和技术日益成熟，应用领域也不断扩大。
可以设想，未来人工智能带来的科技产品，将会是人类智慧的"容器"。
人工智能可以对人的意识、思维的信息过程的模拟。
人工智能不是人的智能，但能像人那样思考、也可能超过人的智能。
人工智能是一门极富挑战性的科学，从事这项工作的人必须懂得计算机知识，心理学和哲学。
人工智能是包括十分广泛的科学，它由不同的领域组成，如机器学习，计算机视觉等等。
总的说来，人工智能研究的一个主要目标是使机器能够胜任一些通常需要人类智能才能完成的复杂工作。
但不同的时代、不同的人对这种"复杂工作"的理解是不同的。
"""
    
    print("=== 测试中文文本摘要 ===")
    print(f"原文长度: {len(zh_text)} 字符")
    print(f"原文句子数: {len(summarizer.processor.split_sentences(zh_text))}")
    
    # 测试不同算法
    for algo in ["textrank", "lexrank", "sum_basic", "lsa"]:
        print(f"\n--- 使用 {algo} 算法 ---")
        result = summarizer.summarize(zh_text, sentence_count=3, algorithm=algo)
        print(f"摘要: {result.summary}")
        print(f"压缩比例: {result.compression_ratio:.2%}")
    
    # 测试英文文本
    en_text = """
Artificial intelligence (AI) is intelligence demonstrated by machines, as opposed to natural intelligence displayed by animals including humans.
AI research has been defined as the field of study of intelligent agents, which refers to any system that perceives its environment and takes actions that maximize its chance of achieving its goals.
The term "artificial intelligence" had previously been used to describe machines that mimic and display human cognitive skills that are associated with the human mind, such as learning and problem-solving.
This definition has since been rejected by major AI researchers who now describe AI in terms of rationality and acting rationally, which does not limit how intelligence can be articulated.
AI applications include advanced web search engines, recommendation systems, understanding human speech, self-driving cars, automated decision-making and competing at the highest level in strategic game systems.
As machines become increasingly capable, tasks considered to require intelligence are often removed from the definition of AI, a phenomenon known as the AI effect.
For instance, optical character recognition is frequently excluded from things considered to be AI, having become a routine technology.
"""
    
    print("\n\n=== 测试英文文本摘要 ===")
    print(f"原文长度: {len(en_text)} 字符")
    
    result = summarizer.summarize(en_text, sentence_count=3)
    print(f"\n摘要: {result.summary}")
    print(f"压缩比例: {result.compression_ratio:.2%}")
