# 智能文本摘要与关键词提取系统

## 📋 项目简介

这是一个功能完整的智能文本处理系统，集成了文本摘要、关键词提取、词性分析、文本纠错等多种NLP功能。系统采用模块化设计，支持中英文文本处理，提供友好的Web用户界面，适合练手和课程作业。

### 🔧 主要功能

| 功能模块 | 功能描述 |
|---------|---------|
| **文本摘要** | 支持TextRank、LSA、LexRank、SumBasic等多种算法，可自定义摘要长度 |
| **关键词提取** | 支持TF-IDF、TextRank、RAKE算法，可自定义关键词数量 |
| **词性分析** | 中英文词性标注，词性统计分析，可视化展示 |
| **文本纠错** | 拼写检查、标点校正、常见错误修正 |
| **批量处理** | 支持多文件同时处理，进度跟踪 |
| **结果导出** | 支持TXT、JSON、CSV、Excel、Word多种格式导出 |
| **文件导入** | 支持TXT、DOCX、PDF、PPTX、XLSX等多种格式文件 |
| **权限管理** | 多级权限控制（访客、用户、管理员） |

## 🛠️ 技术架构

### 核心技术栈

- **编程语言**: Python 3.8+
- **Web框架**: Streamlit（友好的Web界面）
- **NLP库**: 
  - `jieba` - 中文分词和词性标注
  - `nltk` - 英文NLP处理
  - `gensim` - 高级文本处理
- **文件处理**:
  - `python-docx` - Word文档处理
  - `PyPDF2` - PDF文件处理
  - `python-pptx` - PowerPoint处理
  - `openpyxl` - Excel处理
- **数据处理**:
  - `pandas` - 数据分析
  - `numpy` - 数值计算
  - `scikit-learn` - 机器学习工具
- **可选库**:
  - `pycorrector` - 中文文本纠错
  - `autocorrect` - 英文拼写纠错
  - `langdetect` - 语言检测

### 项目结构

```
text_summarizer/
├── app.py                    # 主应用程序（Streamlit界面）
├── config.py                 # 系统配置文件
├── requirements.txt          # 依赖配置
├── README.md                 # 本文档
├── core/                     # 核心NLP模块
│   ├── __init__.py
│   ├── text_processor.py     # 文本预处理（分词、分句、语言检测）
│   ├── summarizer.py         # 文本摘要（多种算法）
│   ├── keyword_extractor.py  # 关键词提取（多种算法）
│   ├── pos_analyzer.py       # 词性分析
│   └── text_corrector.py     # 文本纠错
├── models/                   # 数据模型
│   ├── __init__.py
│   └── user_manager.py       # 用户管理、权限控制
├── utils/                    # 工具模块
│   ├── __init__.py
│   ├── file_handler.py       # 文件处理（多种格式读取、批量处理）
│   └── result_exporter.py    # 结果导出（多种格式）
├── data/                     # 数据目录
│   ├── inputs/               # 输入文件目录
│   ├── outputs/              # 输出结果目录
│   └── ...
├── models/                   # 模型数据目录
│   └── users.json            # 用户数据文件
└── logs/                     # 日志目录
```

## 📦 环境要求

### 软件要求

- **Python版本**: 3.8 或更高
- **操作系统**: Windows / macOS / Linux
- **推荐IDE**: PyCharm / VS Code / Jupyter Notebook

### 硬件要求

- **内存**: 建议 4GB 以上（处理大文件时需要更多）
- **存储**: 至少 500MB 可用空间
- **CPU**: 无特殊要求，现代处理器即可

## 🚀 安装步骤

### 步骤1: 检查Python环境

打开终端（Windows: PowerShell/CMD，macOS/Linux: Terminal），运行以下命令检查Python版本：

```bash
python --version
# 或
python3 --version
```

确保版本为 3.8 或更高。

### 步骤2: 创建虚拟环境（推荐）

为了避免依赖冲突，建议创建虚拟环境：

```bash
# 进入项目目录
cd d:\ai_code\033

# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# Windows (CMD):
.\venv\Scripts\activate.bat
# macOS/Linux:
source venv/bin/activate
```

激活成功后，终端提示符会显示 `(venv)`。

### 步骤3: 安装依赖

```bash
# 安装基础依赖
pip install -r requirements.txt

# 或者手动安装核心依赖（如果上面命令失败）
pip install streamlit jieba nltk gensim pandas numpy scikit-learn
pip install python-docx PyPDF2 python-pptx openpyxl chardet
```

### 步骤4: 下载NLTK数据（可选但推荐）

如果需要使用英文词性分析等功能，需要下载NLTK数据：

```python
# 在Python中运行
import nltk
nltk.download('punkt')
nltk.download('averaged_perceptron_tagger')
```

或者创建一个临时脚本 `download_nltk.py`：

```python
import nltk
nltk.download('punkt')
nltk.download('averaged_perceptron_tagger')
print("NLTK数据下载完成！")
```

然后运行：
```bash
python download_nltk.py
```

### 步骤5: 安装可选依赖（增强功能）

```bash
# 中文文本纠错
pip install pycorrector

# 英文拼写纠错
pip install autocorrect

# 语言检测
pip install langdetect
```

## ▶️ 运行系统

### 方式1: 使用Streamlit Web界面（推荐）

这是最友好的使用方式，提供完整的图形界面。

```bash
# 确保在项目目录并激活虚拟环境
cd d:\ai_code\033

# 启动Streamlit应用
streamlit run app.py
```

系统会自动打开浏览器，访问地址通常是：
- 本地地址: `http://localhost:8501`
- 网络地址: `http://你的IP:8501`

### 方式2: 命令行测试

可以直接测试核心模块：

```bash
# 测试文本处理器
python -c "from core import TextProcessor; p = TextProcessor(); print(p.get_text_info('人工智能是计算机科学的重要分支'))"

# 测试文本摘要
python -c "
from core import TextSummarizer
text = '''人工智能是计算机科学的一个分支，它企图了解智能的实质，并生产出一种新的能以人类智能相似的方式做出反应的智能机器。
该领域的研究包括机器人、语言识别、图像识别、自然语言处理和专家系统等。
人工智能从诞生以来，理论和技术日益成熟，应用领域也不断扩大。'''
summarizer = TextSummarizer()
result = summarizer.summarize(text, sentence_count=2)
print('摘要:', result.summary)
"
```

### 方式3: 在Python代码中使用

```python
# 导入模块
from core import TextSummarizer, KeywordExtractor, POSAnalyzer
from utils import ResultExporter, TextProcessingResult

# 示例文本
text = """
人工智能是计算机科学的一个重要分支，它正在快速发展并改变着我们的生活。
机器学习是人工智能的核心技术，包括深度学习、强化学习等多个子领域。
自然语言处理（NLP）是人工智能的重要应用方向，用于理解和处理人类语言。
"""

# 1. 文本摘要
summarizer = TextSummarizer()
summary_result = summarizer.summarize(text, sentence_count=2)
print("摘要:", summary_result.summary)

# 2. 关键词提取
extractor = KeywordExtractor()
keyword_result = extractor.extract_keywords(text, count=5)
print("关键词:", [kw.word for kw in keyword_result.keywords])

# 3. 词性分析
analyzer = POSAnalyzer()
pos_result = analyzer.analyze(text)
print("词性统计:", pos_result.pos_stats)

# 4. 导出结果
exporter = ResultExporter()
export_data = TextProcessingResult(
    original_text=text,
    summary=summary_result.summary,
    summary_algorithm=summary_result.algorithm,
    keywords=[{"rank": kw.rank, "word": kw.word, "score": kw.score} 
               for kw in keyword_result.keywords]
)

result = exporter.export(export_data, format="txt")
if result.success:
    print(f"导出成功: {result.file_path}")
```

## 📖 使用指南

### 1. 登录/注册

首次访问系统时，会显示登录页面：

- **以访客身份使用**: 点击「以访客身份使用」按钮，无需登录即可使用基本功能
- **登录账户**: 输入用户名和密码登录
- **注册账户**: 切换到「注册」标签页，填写信息注册新用户

**默认管理员账户**:
- 用户名: `admin`
- 密码: `admin123`

**角色权限说明**:

| 角色 | 最大文本长度 | 批量处理 | 结果导出 | 管理权限 |
|------|------------|---------|---------|---------|
| 访客 | 5,000 字符 | ❌ 否 | ❌ 否 | ❌ 否 |
| 用户 | 50,000 字符 | ✅ 是（最多10个） | ✅ 是 | ❌ 否 |
| 管理员 | 100,000 字符 | ✅ 是（最多50个） | ✅ 是 | ✅ 是 |

### 2. 文本输入

#### 方式A: 在线输入

1. 选择「文本输入」标签页
2. 选择「在线文本输入」
3. 在文本框中输入或粘贴文本
4. 选择文本语言（自动检测/中文/英文）

#### 方式B: 文件上传

1. 选择「文本输入」标签页
2. 选择「文件上传」
3. 点击「选择文件」按钮，选择本地文件

**支持的文件格式**:
- 文本文件: `.txt`, `.md`, `.rst`
- 文档: `.doc`, `.docx`, `.pdf`, `.rtf`
- 演示文稿: `.ppt`, `.pptx`
- 电子表格: `.xls`, `.xlsx`, `.csv`

### 3. 处理选项设置

在「处理选项」区域设置处理参数：

#### 摘要设置
- **摘要算法**: 
  - TextRank（推荐）: 基于图的排序算法
  - LSA: 潜在语义分析
  - LexRank: 基于余弦相似度
  - SumBasic: 基于词频
- **摘要长度**: 
  - 按句子数: 滑动条选择（2-20句）
  - 按比例: 原文的百分比（10%-90%）

#### 关键词设置
- **关键词算法**:
  - TF-IDF（推荐）: 词频-逆文档频率
  - TextRank: 基于图的排序
  - RAKE: 快速自动关键词提取
- **关键词数量**: 滑动条选择（3-30个）

#### 功能选择
勾选需要执行的处理功能：
- ✅ 文本摘要
- ✅ 关键词提取
- 词性分析（需要用户权限）
- 文本纠错（需要用户权限）

### 4. 执行处理

点击「🚀 开始处理」按钮，系统会：

1. 验证输入内容
2. 执行选中的处理功能
3. 显示处理进度
4. 完成后跳转到结果页面

### 5. 查看结果

切换到「处理结果」标签页查看：

#### 摘要结果
- 摘要内容
- 原文句子数 vs 摘要句子数
- 压缩比例
- 使用的算法

#### 关键词结果
- 关键词列表（排名、关键词、得分、词频）
- 关键词权重分布图表

#### 词性分析结果
- 词性统计表
- 词性分布条形图
- 标注结果预览

#### 文本纠错结果
- 纠错建议列表
- 纠正后的文本

### 6. 导出结果

切换到「导出结果」标签页：

1. 选择导出格式：
   - TXT: 纯文本报告
   - JSON: 结构化数据
   - CSV: 表格数据
   - XLSX: Excel电子表格（需要openpyxl）
   - DOCX: Word文档（需要python-docx）

2. 输入导出文件名（可选）

3. 点击「💾 导出结果」按钮

4. 成功后可以点击「📥 下载文件」按钮下载

### 7. 批量处理

在侧边栏选择「批量处理」页面：

1. 上传多个文件（按住Ctrl/Cmd键多选）
2. 设置处理选项（摘要算法、关键词算法等）
3. 点击「🚀 开始批量处理」
4. 查看处理进度
5. 导出批量结果

## 🔧 算法详解

### 文本摘要算法

#### 1. TextRank算法（推荐）
**原理**:
- 将每个句子视为图中的节点
- 计算句子间的相似度作为边权重
- 使用PageRank算法计算句子重要性
- 选择得分最高的句子作为摘要

**优点**:
- 不依赖外部语料库
- 效果稳定
- 适合多种文本类型

#### 2. LSA（潜在语义分析）
**原理**:
- 构建词-句子矩阵
- 使用SVD（奇异值分解）降维
- 捕获潜在语义结构
- 选择最具代表性的句子

**优点**:
- 能识别语义相关的句子
- 适合长文档

#### 3. LexRank算法
**原理**:
- 类似TextRank，但使用余弦相似度
- 基于TF-IDF权重计算句子向量
- 构建相似度图

**优点**:
- 考虑了词的重要性
- 效果通常优于基础TextRank

#### 4. SumBasic算法
**原理**:
- 基于词概率计算句子得分
- 选择得分最高的句子
- 降低已选句子中词的概率
- 迭代直到达到目标长度

**优点**:
- 简单高效
- 适合快速处理

### 关键词提取算法

#### 1. TF-IDF算法（推荐）
**公式**:
```
TF(词频) = 词在文档中出现次数 / 文档总词数
IDF(逆文档频率) = log(文档总数 / 包含该词的文档数 + 1)
TF-IDF = TF * IDF
```

**优点**:
- 经典且有效
- 计算简单
- 适合大多数场景

#### 2. TextRank算法
**原理**:
- 构建词共现图（固定窗口大小）
- 使用PageRank计算词的重要性
- 选择得分最高的词

**优点**:
- 考虑词的上下文关系
- 能提取重要的多词短语

#### 3. RAKE算法
**原理**:
- 使用停用词作为分隔符
- 提取候选关键词短语
- 计算词的得分（度/词频）
- 短语得分为所含词得分之和

**优点**:
- 快速高效
- 无需外部资源

## ⚠️ 常见问题

### Q1: 安装依赖时出错怎么办？

**解决方案**:
1. 检查Python版本（需要3.8+）
2. 更新pip: `pip install --upgrade pip`
3. 尝试使用国内镜像源:
   ```bash
   pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
   ```
4. 逐个安装依赖，定位具体问题

### Q2: Streamlit无法启动？

**解决方案**:
1. 检查是否正确安装: `pip show streamlit`
2. 检查端口8501是否被占用
3. 尝试指定端口: `streamlit run app.py --server.port 8502`
4. 检查防火墙设置

### Q3: 无法读取PDF/Word文件？

**解决方案**:
1. 确认已安装相应库:
   - Word: `pip install python-docx`
   - PDF: `pip install PyPDF2`
2. 检查文件是否损坏
3. PDF文件可能是扫描件（图片格式），无法直接提取文本

### Q4: 中文分词效果不好？

**解决方案**:
1. 确认已安装jieba: `pip install jieba`
2. 对于专业领域，可以添加自定义词典:
   ```python
   import jieba
   jieba.load_userdict("your_dict.txt")
   ```
3. 使用jieba-fast提升速度: `pip install jieba-fast`

### Q5: 内存不足或处理缓慢？

**解决方案**:
1. 减少文本长度
2. 减少批量处理的文件数量
3. 关闭其他占用内存的程序
4. 对于超大型文件，考虑分段处理

### Q6: 如何添加新的用户？

**解决方案**:
1. 使用管理员账户登录
2. 在侧边栏选择「用户管理」
3. 切换到「添加用户」标签页
4. 填写用户名、密码等信息
5. 选择用户角色（用户/管理员）
6. 点击「添加用户」

### Q7: 结果导出失败？

**解决方案**:
1. 检查是否有权限导出（需要用户或管理员角色）
2. 对于Excel/Word导出，确认已安装库:
   - Excel: `pip install openpyxl`
   - Word: `pip install python-docx`
3. 检查输出目录权限

## 📝 开发指南

### 添加新的摘要算法

1. 在 `core/summarizer.py` 中添加新方法:
```python
def _summarize_new_algo(self, sentences, target_count, language):
    # 实现新算法
    pass
```

2. 在 `__init__` 中添加算法映射:
```python
self.algorithm_functions = {
    # ... 现有算法
    "new_algo": self._summarize_new_algo
}
```

3. 在 `config.py` 中更新算法配置:
```python
SUMMARIZATION_CONFIG = {
    "algorithms": {
        # ... 现有算法
        "new_algo": {
            "name": "新算法名称",
            "description": "算法描述"
        }
    }
}
```

### 修改系统配置

编辑 `config.py` 文件，可以调整：
- 支持的语言
- 摘要算法参数
- 关键词算法参数
- 用户权限配置
- 文件处理设置
- 界面配置

## 📄 许可证

本项目仅用于学习和教学目的。

## 🤝 贡献

欢迎提交Issue和Pull Request！

---

## 📞 技术支持

如遇问题，请检查：
1. Python版本是否正确
2. 依赖是否完整安装
3. 是否按照教程步骤操作
4. 查看终端错误信息

**祝您使用愉快！** 🎉
