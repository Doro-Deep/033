# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 配置文件
包含系统的全局配置参数和设置
"""

import os
import secrets
from datetime import datetime, timezone

# ==================== 系统基础配置 ====================
# 系统名称
SYSTEM_NAME = "智能文本摘要与关键词提取系统"
# 系统版本
SYSTEM_VERSION = "1.0.0"
# 系统作者
SYSTEM_AUTHOR = "Course Project"
# 默认编码
DEFAULT_ENCODING = "utf-8"

# ==================== 路径配置 ====================
# 项目根目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# 数据目录
DATA_DIR = os.path.join(BASE_DIR, "data")
# 输入文件目录
INPUT_DIR = os.path.join(DATA_DIR, "inputs")
# 输出结果目录
OUTPUT_DIR = os.path.join(DATA_DIR, "outputs")
# 模型数据目录
MODEL_DIR = os.path.join(BASE_DIR, "models")
# 日志目录
LOG_DIR = os.path.join(BASE_DIR, "logs")

# 创建必要的目录
for dir_path in [DATA_DIR, INPUT_DIR, OUTPUT_DIR, MODEL_DIR, LOG_DIR]:
    if not os.path.exists(dir_path):
        os.makedirs(dir_path, exist_ok=True)

# ==================== 语言支持配置 ====================
# 支持的语言列表
SUPPORTED_LANGUAGES = {
    "zh": "中文",
    "en": "英文",
    "auto": "自动检测"
}

# 语言检测配置
LANGUAGE_DETECTION = {
    "min_length": 50,  # 最小文本长度用于语言检测
    "confidence_threshold": 0.7  # 语言检测置信度阈值
}

# ==================== 文本摘要配置 ====================
SUMMARIZATION_CONFIG = {
    # 默认摘要长度（句子数量）
    "default_sentence_count": 5,
    # 默认摘要长度比例（相对于原文）
    "default_ratio": 0.3,
    # 最小摘要长度
    "min_sentence_count": 2,
    # 最大摘要长度
    "max_sentence_count": 20,
    # 算法配置
    "algorithms": {
        "textrank": {
            "name": "TextRank算法",
            "description": "基于图的排序算法，模拟PageRank原理"
        },
        "lsa": {
            "name": "LSA算法",
            "description": "潜在语义分析，基于矩阵分解"
        },
        "lexrank": {
            "name": "LexRank算法",
            "description": "基于图的排序算法，使用余弦相似度"
        },
        "sum_basic": {
            "name": "SumBasic算法",
            "description": "基于词频的简单算法"
        }
    },
    "default_algorithm": "textrank"
}

# ==================== 关键词提取配置 ====================
KEYWORD_CONFIG = {
    # 默认关键词数量
    "default_count": 10,
    # 最小关键词数量
    "min_count": 3,
    # 最大关键词数量
    "max_count": 30,
    # 算法配置
    "algorithms": {
        "tfidf": {
            "name": "TF-IDF算法",
            "description": "词频-逆文档频率算法"
        },
        "textrank": {
            "name": "TextRank算法",
            "description": "基于图的排序算法"
        },
        "rake": {
            "name": "RAKE算法",
            "description": "快速自动关键词提取算法"
        }
    },
    "default_algorithm": "tfidf",
    # 停用词配置
    "stopwords": {
        "zh": os.path.join(MODEL_DIR, "stopwords_zh.txt"),
        "en": os.path.join(MODEL_DIR, "stopwords_en.txt")
    }
}

# ==================== 词性分析配置 ====================
POS_CONFIG = {
    # 词性映射
    "zh_pos_mapping": {
        "n": "名词",
        "v": "动词",
        "a": "形容词",
        "d": "副词",
        "r": "代词",
        "p": "介词",
        "c": "连词",
        "u": "助词",
        "x": "非语素字",
        "m": "数词",
        "q": "量词",
        "t": "时间词",
        "s": "处所词",
        "f": "方位词",
        "i": "成语",
        "l": "习用语",
        "j": "简称略语",
        "h": "前接成分",
        "k": "后接成分",
        "g": "语素字",
        "x": "非语素字"
    },
    "en_pos_mapping": {
        "NN": "名词",
        "NNS": "名词复数",
        "VB": "动词",
        "VBD": "动词过去式",
        "VBG": "动名词",
        "VBN": "过去分词",
        "VBP": "非第三人称单数现在时",
        "VBZ": "第三人称单数现在时",
        "JJ": "形容词",
        "JJR": "形容词比较级",
        "JJS": "形容词最高级",
        "RB": "副词",
        "RBR": "副词比较级",
        "RBS": "副词最高级",
        "IN": "介词",
        "DT": "限定词",
        "PRP": "人称代词",
        "PRP$": "物主代词",
        "CC": "连词",
        "MD": "情态动词",
        "CD": "数词",
        "UH": "感叹词",
        "TO": "不定式符号"
    }
}

# ==================== 文本纠错配置 ====================
CORRECTION_CONFIG = {
    # 是否启用自动纠错
    "auto_correct": False,
    # 置信度阈值
    "confidence_threshold": 0.8,
    # 最大编辑距离
    "max_edit_distance": 2
}

# ==================== 权限管理配置 ====================
AUTH_CONFIG = {
    # 角色定义
    "roles": {
        "guest": {
            "name": "访客",
            "description": "未登录用户，只能进行基本操作",
            "permissions": [
                "text_input",  # 文本输入
                "basic_summary",  # 基本摘要
                "basic_keywords",  # 基本关键词
                "view_results"  # 查看结果
            ],
            "max_text_length": 5000,  # 最大文本长度
            "max_batch_files": 1,  # 最大批量文件数
            "can_export": False  # 是否可以导出结果
        },
        "user": {
            "name": "普通用户",
            "description": "注册用户，拥有完整功能",
            "permissions": [
                "text_input",
                "basic_summary",
                "advanced_summary",  # 高级摘要
                "basic_keywords",
                "advanced_keywords",  # 高级关键词
                "pos_analysis",  # 词性分析
                "text_correction",  # 文本纠错
                "view_results",
                "export_results",  # 导出结果
                "batch_processing"  # 批量处理
            ],
            "max_text_length": 50000,
            "max_batch_files": 10,
            "can_export": True
        },
        "admin": {
            "name": "管理员",
            "description": "系统管理员，拥有所有权限",
            "permissions": [
                "text_input",
                "basic_summary",
                "advanced_summary",
                "basic_keywords",
                "advanced_keywords",
                "pos_analysis",
                "text_correction",
                "view_results",
                "export_results",
                "batch_processing",
                "manage_users",  # 管理用户
                "configure_system",  # 配置系统
                "view_logs"  # 查看日志
            ],
            "max_text_length": 100000,
            "max_batch_files": 50,
            "can_export": True
        }
    },
    # 默认角色
    "default_role": "guest",
    # 会话超时时间（秒）
    "session_timeout": 3600
}

# ==================== 文件处理配置 ====================
FILE_CONFIG = {
    # 支持的文件类型
    "supported_formats": {
        "text": [".txt", ".md", ".rst"],
        "document": [".doc", ".docx", ".pdf", ".rtf"],
        "presentation": [".ppt", ".pptx"],
        "spreadsheet": [".xls", ".xlsx", ".csv"]
    },
    # 最大文件大小（MB）
    "max_file_size": 50,
    # 批量处理配置
    "batch_processing": {
        "max_concurrent": 5,  # 最大并发处理数
        "timeout": 300  # 超时时间（秒）
    }
}

# ==================== 导出配置 ====================
EXPORT_CONFIG = {
    # 支持的导出格式
    "supported_formats": ["txt", "json", "csv", "xlsx", "docx"],
    # 默认导出格式
    "default_format": "txt",
    # 导出目录
    "export_dir": OUTPUT_DIR
}

# ==================== 日志配置 ====================
LOG_CONFIG = {
    # 日志级别
    "level": "INFO",
    # 日志格式
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    # 日志文件
    "file": os.path.join(LOG_DIR, f"app_{datetime.now().strftime('%Y%m%d')}.log"),
    # 最大文件大小（MB）
    "max_file_size": 10,
    # 备份文件数量
    "backup_count": 5
}

# ==================== 安全配置 ====================
SECURITY_CONFIG = {
    # 密码哈希配置
    "password_hash": {
        # 使用bcrypt需要安装: pip install bcrypt
        # 如果bcrypt不可用，则使用PBKDF2+HMAC+SHA256
        "use_bcrypt": True,
        "pbkdf2_iterations": 600000,
        "salt_bytes": 16,
        "hash_name": "sha256",
    },
    
    # 时间配置
    "timezone": {
        # 统一使用UTC时间，避免时区问题
        "use_utc": True,
        "default_tz": timezone.utc
    },
    
    # 会话清理配置
    "session_cleanup": {
        # 清理间隔（秒），默认每小时清理一次
        "interval_seconds": 3600,
        # 清理过期会话的比例阈值（超过时强制清理）
        "expired_ratio_threshold": 0.5
    }
}

# ==================== 用户数据配置 ====================
USER_CONFIG = {
    # 用户数据文件
    "data_file": os.path.join(MODEL_DIR, "users.json"),
    # 默认管理员账户（密码从环境变量读取，或首次启动强制修改）
    "default_admin": {
        "username": os.environ.get("TEXT_SUMMARIZER_ADMIN_USER", "admin"),
        "password": os.environ.get("TEXT_SUMMARIZER_ADMIN_PASSWORD", None),
        "email": os.environ.get("TEXT_SUMMARIZER_ADMIN_EMAIL", "admin@example.com"),
        "role": "admin",
        "created_at": None  # 运行时设置
    },
    # 首次启动强制修改管理员密码
    "force_change_admin_password_on_first_run": True
}

# ==================== 界面配置 ====================
UI_CONFIG = {
    # 页面标题
    "page_title": SYSTEM_NAME,
    # 页面图标
    "page_icon": "📝",
    # 布局方式
    "layout": "wide",
    # 初始侧边栏状态
    "initial_sidebar_state": "expanded",
    # 主题配置
    "theme": {
        "primary_color": "#1f77b4",
        "background_color": "#ffffff",
        "secondary_background_color": "#f0f2f6",
        "text_color": "#31333F"
    }
}
