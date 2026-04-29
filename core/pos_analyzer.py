# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 词性分析模块
实现中英文的词性标注和分析功能
"""

import re
import os
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from collections import defaultdict, Counter

# 导入核心模块
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.text_processor import TextProcessor, TextInfo
from config import POS_CONFIG


@dataclass
class TaggedWord:
    """
    带词性标注的词数据类
    """
    word: str
    pos_tag: str
    pos_description: str = ""
    start_index: int = -1
    end_index: int = -1


@dataclass
class POSAnalysisResult:
    """
    词性分析结果数据类
    """
    original_text: str
    tagged_words: List[TaggedWord]
    pos_stats: Dict[str, int]
    language: str
    total_words: int
    metadata: Dict = field(default_factory=dict)


class POSAnalyzer:
    """
    词性分析器类
    实现中英文的词性标注和统计分析
    """
    
    def __init__(self, language: str = "auto"):
        """
        初始化词性分析器
        
        Args:
            language: 文本语言，默认"auto"自动检测
        """
        self.processor = TextProcessor(language)
        self.language = language
        
        # 词性映射
        self.zh_pos_mapping = POS_CONFIG["zh_pos_mapping"]
        self.en_pos_mapping = POS_CONFIG["en_pos_mapping"]
        
        # 尝试导入jieba用于中文词性标注
        self.jieba_available = False
        try:
            import jieba.posseg as pseg
            self.jieba_pseg = pseg
            self.jieba_available = True
        except ImportError:
            print("警告: jieba库未安装，中文词性标注功能将受到限制")
        
        # 尝试导入nltk用于英文词性标注
        self.nltk_available = False
        try:
            import nltk
            self.nltk = nltk
            self.nltk_available = True
        except ImportError:
            print("警告: nltk库未安装，英文词性标注功能将受到限制")
    
    def analyze(
        self,
        text: str,
        language: str = None,
        return_stats: bool = True
    ) -> POSAnalysisResult:
        """
        进行词性分析
        
        Args:
            text: 输入文本
            language: 文本语言，如果不指定则自动检测
            return_stats: 是否返回词性统计信息
            
        Returns:
            POSAnalysisResult对象，包含词性分析的完整信息
        """
        if not text or not text.strip():
            return POSAnalysisResult(
                original_text="",
                tagged_words=[],
                pos_stats={},
                language="unknown",
                total_words=0
            )
        
        # 确定语言
        if language is None:
            language = self.processor.get_language(text)
        
        # 根据语言选择不同的标注方法
        if language == "zh":
            tagged_words = self._tag_chinese(text)
        elif language == "en":
            tagged_words = self._tag_english(text)
        else:
            # 未知语言，尝试两种方法
            chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
            if chinese_chars > len(text) * 0.5:
                tagged_words = self._tag_chinese(text)
                language = "zh"
            else:
                tagged_words = self._tag_english(text)
                language = "en"
        
        # 计算词性统计
        pos_stats = {}
        if return_stats:
            pos_stats = self._calculate_pos_stats(tagged_words)
        
        # 统计总词数
        total_words = len([tw for tw in tagged_words if tw.pos_tag not in ['x', 'PUNCT', 'SYM']])
        
        return POSAnalysisResult(
            original_text=text,
            tagged_words=tagged_words,
            pos_stats=pos_stats,
            language=language,
            total_words=total_words
        )
    
    def _tag_chinese(self, text: str) -> List[TaggedWord]:
        """
        标注中文词性
        
        Args:
            text: 中文文本
            
        Returns:
            带词性标注的词列表
        """
        tagged_words = []
        
        # 尝试使用jieba进行词性标注
        if self.jieba_available:
            try:
                words = self.jieba_pseg.cut(text)
                current_pos = 0
                
                for word, flag in words:
                    # 查找词在文本中的位置
                    start_idx = text.find(word, current_pos)
                    if start_idx >= 0:
                        end_idx = start_idx + len(word)
                        current_pos = end_idx
                    else:
                        start_idx = current_pos
                        end_idx = current_pos + len(word)
                        current_pos = end_idx
                    
                    # 获取词性描述
                    pos_description = self._get_zh_pos_description(flag)
                    
                    tagged_word = TaggedWord(
                        word=word,
                        pos_tag=flag,
                        pos_description=pos_description,
                        start_index=start_idx,
                        end_index=end_idx
                    )
                    tagged_words.append(tagged_word)
                
                return tagged_words
            except Exception as e:
                print(f"jieba词性标注出错: {e}")
        
        # 备用方法：简单的基于规则的标注
        tokens = self.processor.tokenize(text, "zh")
        current_pos = 0
        
        for token in tokens:
            start_idx = text.find(token, current_pos)
            if start_idx >= 0:
                end_idx = start_idx + len(token)
                current_pos = end_idx
            else:
                start_idx = current_pos
                end_idx = current_pos + len(token)
                current_pos = end_idx
            
            # 简单规则判断
            pos_tag, pos_description = self._simple_zh_pos_guess(token)
            
            tagged_word = TaggedWord(
                word=token,
                pos_tag=pos_tag,
                pos_description=pos_description,
                start_index=start_idx,
                end_index=end_idx
            )
            tagged_words.append(tagged_word)
        
        return tagged_words
    
    def _tag_english(self, text: str) -> List[TaggedWord]:
        """
        标注英文词性
        
        Args:
            text: 英文文本
            
        Returns:
            带词性标注的词列表
        """
        tagged_words = []
        
        # 尝试使用nltk进行词性标注
        if self.nltk_available:
            try:
                # 分词
                tokens = self.nltk.word_tokenize(text)
                # 词性标注
                tagged = self.nltk.pos_tag(tokens)
                
                current_pos = 0
                for word, tag in tagged:
                    # 查找词在文本中的位置
                    # 简单处理：从当前位置查找
                    start_idx = text.lower().find(word.lower(), current_pos)
                    if start_idx >= 0:
                        end_idx = start_idx + len(word)
                        current_pos = end_idx
                    else:
                        start_idx = current_pos
                        end_idx = current_pos + len(word)
                        current_pos = end_idx
                    
                    # 获取词性描述
                    pos_description = self._get_en_pos_description(tag)
                    
                    tagged_word = TaggedWord(
                        word=word,
                        pos_tag=tag,
                        pos_description=pos_description,
                        start_index=start_idx,
                        end_index=end_idx
                    )
                    tagged_words.append(tagged_word)
                
                return tagged_words
            except Exception as e:
                print(f"nltk词性标注出错: {e}")
                # 可能需要下载nltk数据
                print("提示: 可能需要下载nltk数据，运行: nltk.download('punkt') 和 nltk.download('averaged_perceptron_tagger')")
        
        # 备用方法：简单的基于规则的标注
        tokens = self.processor.tokenize(text, "en")
        current_pos = 0
        
        for token in tokens:
            start_idx = text.lower().find(token.lower(), current_pos)
            if start_idx >= 0:
                end_idx = start_idx + len(token)
                current_pos = end_idx
            else:
                start_idx = current_pos
                end_idx = current_pos + len(token)
                current_pos = end_idx
            
            # 简单规则判断
            pos_tag, pos_description = self._simple_en_pos_guess(token)
            
            tagged_word = TaggedWord(
                word=token,
                pos_tag=pos_tag,
                pos_description=pos_description,
                start_index=start_idx,
                end_index=end_idx
            )
            tagged_words.append(tagged_word)
        
        return tagged_words
    
    def _get_zh_pos_description(self, pos_tag: str) -> str:
        """
        获取中文词性标签的描述
        
        Args:
            pos_tag: 词性标签
            
        Returns:
            词性描述
        """
        # jieba词性标签格式通常是: n, v, a, 等，可能带有后缀如 n-s, v-d 等
        # 提取主要标签
        main_tag = pos_tag.split('-')[0] if '-' in pos_tag else pos_tag
        
        return self.zh_pos_mapping.get(main_tag, "未知词性")
    
    def _get_en_pos_description(self, pos_tag: str) -> str:
        """
        获取英文词性标签的描述
        
        Args:
            pos_tag: 词性标签
            
        Returns:
            词性描述
        """
        return self.en_pos_mapping.get(pos_tag, "未知词性")
    
    def _simple_zh_pos_guess(self, word: str) -> Tuple[str, str]:
        """
        简单的中文词性猜测（备用方法）
        
        Args:
            word: 词
            
        Returns:
            (词性标签, 词性描述)
        """
        # 简单规则判断
        if len(word) == 1:
            # 单字
            if re.match(r'[。，、；：？！…—《》〈〉「」『』【】〔〕（）]', word):
                return ("x", "标点符号")
            if re.match(r'[\d一二三四五六七八九十零百千万亿]', word):
                return ("m", "数词")
            if word in ['是', '有', '在', '做', '去', '来', '说', '看', '听', '想']:
                return ("v", "动词")
            return ("n", "名词")
        
        # 多字词
        if any(suffix in word for suffix in ['的', '地', '得']):
            if len(word) > 1:
                if word[-1] == '的':
                    return ("a", "形容词")
                elif word[-1] == '地':
                    return ("d", "副词")
                elif word[-1] == '得':
                    return ("u", "助词")
        
        if any(suffix in word for suffix in ['了', '着', '过']):
            return ("v", "动词")
        
        if re.match(r'^[\d一二三四五六七八九十零百千万亿]+$', word):
            return ("m", "数词")
        
        # 默认认为是名词
        return ("n", "名词")
    
    def _simple_en_pos_guess(self, word: str) -> Tuple[str, str]:
        """
        简单的英文词性猜测（备用方法）
        
        Args:
            word: 词
            
        Returns:
            (词性标签, 词性描述)
        """
        word_lower = word.lower()
        
        # 标点符号
        if word in ['.', ',', ';', ':', '?', '!', '-', '"', "'", '(', ')', '[', ']', '{', '}']:
            return ("PUNCT", "标点符号")
        
        # 动词常见后缀
        if len(word) > 2:
            if word.endswith('ing'):
                return ("VBG", "动名词")
            if word.endswith('ed'):
                return ("VBD", "动词过去式")
            if word.endswith('ly'):
                return ("RB", "副词")
        
        # 形容词常见后缀
        if len(word) > 2:
            if word.endswith('ful') or word.endswith('ous') or word.endswith('ive'):
                return ("JJ", "形容词")
            if word.endswith('est'):
                return ("JJS", "形容词最高级")
            if word.endswith('er') and len(word) > 3:
                return ("JJR", "形容词比较级")
        
        # 名词常见后缀
        if len(word) > 2:
            if word.endswith('tion') or word.endswith('ment') or word.endswith('ness'):
                return ("NN", "名词")
            if word.endswith('s') and not word.endswith('ss'):
                return ("NNS", "名词复数")
        
        # 常见代词
        pronouns = ['i', 'you', 'he', 'she', 'it', 'we', 'they', 'me', 'him', 'her', 'us', 'them']
        possessive_pronouns = ['my', 'your', 'his', 'her', 'its', 'our', 'their']
        
        if word_lower in pronouns:
            return ("PRP", "人称代词")
        if word_lower in possessive_pronouns:
            return ("PRP$", "物主代词")
        
        # 常见限定词
        determiners = ['the', 'a', 'an', 'this', 'that', 'these', 'those']
        if word_lower in determiners:
            return ("DT", "限定词")
        
        # 常见介词
        prepositions = ['in', 'on', 'at', 'to', 'for', 'of', 'with', 'by', 'from', 'about', 'against', 'between']
        if word_lower in prepositions:
            return ("IN", "介词")
        
        # 常见连词
        conjunctions = ['and', 'or', 'but', 'so', 'because', 'if', 'when', 'where', 'while', 'though']
        if word_lower in conjunctions:
            return ("CC", "连词")
        
        # 常见助动词
        auxiliaries = ['is', 'are', 'was', 'were', 'be', 'been', 'being', 
                      'have', 'has', 'had', 'do', 'does', 'did', 
                      'will', 'would', 'could', 'should', 'may', 'might', 'must']
        if word_lower in auxiliaries:
            return ("MD", "助动词/系动词")
        
        # 默认认为是名词
        return ("NN", "名词")
    
    def _calculate_pos_stats(self, tagged_words: List[TaggedWord]) -> Dict[str, int]:
        """
        计算词性统计
        
        Args:
            tagged_words: 带词性标注的词列表
            
        Returns:
            词性统计字典
        """
        pos_counts = defaultdict(int)
        
        for tw in tagged_words:
            # 合并相似的词性
            main_tag = self._get_main_pos_category(tw.pos_tag)
            pos_counts[main_tag] += 1
        
        return dict(pos_counts)
    
    def _get_main_pos_category(self, pos_tag: str) -> str:
        """
        获取词性的主要类别（用于统计）
        
        Args:
            pos_tag: 词性标签
            
        Returns:
            主要类别名称
        """
        tag = pos_tag.lower()
        
        # 名词
        if tag.startswith('n'):
            return "名词"
        # 动词
        if tag.startswith('v') or tag in ['md']:
            return "动词"
        # 形容词
        if tag.startswith('j') or tag.startswith('a'):
            return "形容词"
        # 副词
        if tag.startswith('r') or tag.startswith('d'):
            return "副词"
        # 代词
        if 'prp' in tag:
            return "代词"
        # 介词
        if tag in ['in']:
            return "介词"
        # 连词
        if tag in ['cc', 'in'] and tag != 'in':  # 需要更精确的判断
            pass
        if tag in ['cc']:
            return "连词"
        # 数词
        if tag.startswith('m') or tag in ['cd']:
            return "数词"
        # 助词
        if tag.startswith('u'):
            return "助词"
        # 标点
        if tag in ['x', 'punct', 'sym'] or pos_tag in ['.', ',', ';', ':']:
            return "标点符号"
        # 其他
        return "其他"
    
    def get_nouns(self, text: str, language: str = None) -> List[str]:
        """
        提取文本中的名词
        
        Args:
            text: 输入文本
            language: 文本语言
            
        Returns:
            名词列表
        """
        result = self.analyze(text, language)
        nouns = []
        
        for tw in result.tagged_words:
            tag = tw.pos_tag.lower()
            # 中文名词: n, 英文名词: nn, nns 等
            if tag.startswith('n') or tag in ['nn', 'nns', 'nnp', 'nnps']:
                nouns.append(tw.word)
        
        return nouns
    
    def get_verbs(self, text: str, language: str = None) -> List[str]:
        """
        提取文本中的动词
        
        Args:
            text: 输入文本
            language: 文本语言
            
        Returns:
            动词列表
        """
        result = self.analyze(text, language)
        verbs = []
        
        for tw in result.tagged_words:
            tag = tw.pos_tag.lower()
            # 中文动词: v, 英文动词: vb, vbd, vbg 等
            if tag.startswith('v') or tag in ['md', 'vb', 'vbd', 'vbg', 'vbn', 'vbp', 'vbz']:
                verbs.append(tw.word)
        
        return verbs
    
    def get_adjectives(self, text: str, language: str = None) -> List[str]:
        """
        提取文本中的形容词
        
        Args:
            text: 输入文本
            language: 文本语言
            
        Returns:
            形容词列表
        """
        result = self.analyze(text, language)
        adjectives = []
        
        for tw in result.tagged_words:
            tag = tw.pos_tag.lower()
            # 中文形容词: a, 英文形容词: jj, jjr, jjs
            if tag.startswith('a') or tag.startswith('j'):
                adjectives.append(tw.word)
        
        return adjectives


# 测试代码
if __name__ == "__main__":
    # 创建词性分析器
    analyzer = POSAnalyzer()
    
    # 测试中文文本
    zh_text = "人工智能是计算机科学的一个重要分支，它正在快速发展并改变着我们的生活。"
    
    print("=== 测试中文词性分析 ===")
    print(f"原文: {zh_text}")
    
    result = analyzer.analyze(zh_text)
    print(f"\n词性标注结果:")
    for tw in result.tagged_words:
        print(f"  {tw.word}: {tw.pos_tag} ({tw.pos_description})")
    
    print(f"\n词性统计:")
    for pos, count in result.pos_stats.items():
        print(f"  {pos}: {count}")
    
    # 提取各类词
    print(f"\n名词: {analyzer.get_nouns(zh_text)}")
    print(f"动词: {analyzer.get_verbs(zh_text)}")
    print(f"形容词: {analyzer.get_adjectives(zh_text)}")
    
    # 测试英文文本
    en_text = "Artificial intelligence is an important branch of computer science, and it is developing rapidly to change our lives."
    
    print("\n\n=== 测试英文词性分析 ===")
    print(f"原文: {en_text}")
    
    result = analyzer.analyze(en_text)
    print(f"\n词性标注结果:")
    for tw in result.tagged_words:
        print(f"  {tw.word}: {tw.pos_tag} ({tw.pos_description})")
    
    print(f"\n词性统计:")
    for pos, count in result.pos_stats.items():
        print(f"  {pos}: {count}")
