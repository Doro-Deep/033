# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 用户管理模块
实现用户模型、角色管理、权限控制和用户认证功能

安全改进:
1. 使用随机盐或bcrypt进行密码哈希（替代固定盐）
2. 统一使用UTC时间处理会话过期
3. 从环境变量读取管理员密码，首次启动强制修改
4. 添加过期会话清理机制
"""

import os
import json
import hashlib
import hmac
import secrets
import base64
import uuid
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Set, Any, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
from collections import defaultdict

# 尝试导入bcrypt
try:
    import bcrypt
    BCRYPT_AVAILABLE = True
except ImportError:
    BCRYPT_AVAILABLE = False
    print("警告: bcrypt库未安装，将使用PBKDF2作为备用密码哈希方法")

# 导入配置
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import AUTH_CONFIG, USER_CONFIG, SECURITY_CONFIG


# 密码哈希前缀，用于区分不同的哈希方法
PREFIX_BCRYPT = "$2b$"
PREFIX_PBKDF2 = "$pbkdf2$"


# ==================== UTC时间工具函数 ====================
def get_utc_now() -> datetime:
    """
    获取当前UTC时间
    
    Returns:
        带UTC时区信息的datetime对象
    """
    if SECURITY_CONFIG["timezone"]["use_utc"]:
        return datetime.now(timezone.utc)
    else:
        return datetime.now()


def datetime_to_iso(dt: datetime) -> str:
    """
    将datetime转换为ISO格式字符串（带时区信息）
    
    Args:
        dt: datetime对象
        
    Returns:
        ISO格式字符串
    """
    return dt.isoformat()


def iso_to_datetime(iso_str: str) -> datetime:
    """
    将ISO格式字符串转换为datetime对象
    
    Args:
        iso_str: ISO格式字符串
        
    Returns:
        datetime对象
    """
    # 尝试解析带时区的格式
    try:
        dt = datetime.fromisoformat(iso_str)
        # 如果没有时区信息且配置使用UTC，则假设是UTC时间
        if dt.tzinfo is None and SECURITY_CONFIG["timezone"]["use_utc"]:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except:
        # 回退到旧格式
        return datetime.fromisoformat(iso_str)


class Role(str, Enum):
    """
    用户角色枚举
    """
    GUEST = "guest"
    USER = "user"
    ADMIN = "admin"


@dataclass
class User:
    """
    用户数据类
    存储用户的基本信息
    """
    user_id: str
    username: str
    password_hash: str
    email: str = ""
    role: str = Role.GUEST.value
    display_name: str = ""
    created_at: str = ""
    last_login: str = ""
    is_active: bool = True
    force_password_change: bool = False  # 是否需要强制修改密码（首次登录或使用默认密码）
    permissions: List[str] = field(default_factory=list)
    settings: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """
        转换为字典
        """
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'User':
        """
        从字典创建用户对象
        处理向后兼容（旧数据没有force_password_change字段）
        """
        # 处理向后兼容：如果数据中没有force_password_change字段，默认设为False
        if 'force_password_change' not in data:
            data['force_password_change'] = False
        return cls(**data)


@dataclass
class Session:
    """
    会话数据类
    存储用户登录会话信息
    """
    session_id: str
    user_id: str
    username: str
    role: str
    created_at: str
    expires_at: str
    is_valid: bool = True
    
    def is_expired(self) -> bool:
        """
        检查会话是否过期（使用UTC时间）
        
        Returns:
            会话是否过期
        """
        try:
            expires_at = iso_to_datetime(self.expires_at)
            now = get_utc_now()
            
            # 确保两个时间都有时区信息
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            
            return now > expires_at
        except Exception as e:
            print(f"检查会话过期时出错: {e}")
            return True


class PermissionManager:
    """
    权限管理器类
    管理角色、权限和访问控制
    """
    
    def __init__(self):
        """
        初始化权限管理器
        """
        # 角色配置
        self.roles = AUTH_CONFIG["roles"]
        
        # 权限定义
        self.permissions = {
            # 文本处理相关
            "text_input": "文本输入",
            "basic_summary": "基本摘要",
            "advanced_summary": "高级摘要",
            "basic_keywords": "基本关键词提取",
            "advanced_keywords": "高级关键词提取",
            "pos_analysis": "词性分析",
            "text_correction": "文本纠错",
            
            # 结果相关
            "view_results": "查看结果",
            "export_results": "导出结果",
            
            # 批量处理
            "batch_processing": "批量处理",
            
            # 管理相关
            "manage_users": "管理用户",
            "configure_system": "配置系统",
            "view_logs": "查看日志"
        }
    
    def get_role_permissions(self, role: str) -> List[str]:
        """
        获取指定角色的权限列表
        
        Args:
            role: 角色名称
            
        Returns:
            权限列表
        """
        if role not in self.roles:
            return self.roles[AUTH_CONFIG["default_role"]]["permissions"]
        
        return self.roles[role]["permissions"]
    
    def has_permission(self, role: str, permission: str) -> bool:
        """
        检查角色是否有指定权限
        
        Args:
            role: 角色名称
            permission: 权限名称
            
        Returns:
            是否有权限
        """
        permissions = self.get_role_permissions(role)
        return permission in permissions
    
    def check_access(
        self,
        user_role: str,
        required_permissions: List[str],
        require_all: bool = True
    ) -> bool:
        """
        检查用户角色是否满足访问要求
        
        Args:
            user_role: 用户角色
            required_permissions: 要求的权限列表
            require_all: 是否需要所有权限（True=需要全部，False=只需任意一个）
            
        Returns:
            是否满足要求
        """
        if not required_permissions:
            return True
        
        user_permissions = set(self.get_role_permissions(user_role))
        required = set(required_permissions)
        
        if require_all:
            return required.issubset(user_permissions)
        else:
            return len(required & user_permissions) > 0
    
    def get_role_config(self, role: str) -> Dict[str, Any]:
        """
        获取角色的完整配置
        
        Args:
            role: 角色名称
            
        Returns:
            角色配置字典
        """
        if role not in self.roles:
            return self.roles[AUTH_CONFIG["default_role"]]
        
        return self.roles[role]
    
    def get_max_text_length(self, role: str) -> int:
        """
        获取指定角色允许的最大文本长度
        
        Args:
            role: 角色名称
            
        Returns:
            最大文本长度
        """
        config = self.get_role_config(role)
        return config.get("max_text_length", 5000)
    
    def get_max_batch_files(self, role: str) -> int:
        """
        获取指定角色允许的最大批量文件数
        
        Args:
            role: 角色名称
            
        Returns:
            最大批量文件数
        """
        config = self.get_role_config(role)
        return config.get("max_batch_files", 1)
    
    def can_export(self, role: str) -> bool:
        """
        检查角色是否可以导出结果
        
        Args:
            role: 角色名称
            
        Returns:
            是否可以导出
        """
        config = self.get_role_config(role)
        return config.get("can_export", False)
    
    def get_available_roles(self) -> Dict[str, Dict[str, Any]]:
        """
        获取所有可用角色的配置
        
        Returns:
            角色配置字典
        """
        return self.roles.copy()


class UserManager:
    """
    用户管理器类
    管理用户注册、登录、权限验证等功能
    
    安全改进:
    1. 添加过期会话清理机制
    2. 支持定期清理和按需清理
    """
    
    # 类级别的共享清理状态（用于Streamlit等多实例场景）
    _shared_cleanup_state = {
        "last_cleanup_time": None,
        "lock": threading.Lock()
    }
    
    def __init__(self, data_file: str = None, enable_cleanup: bool = True):
        """
        初始化用户管理器
        
        Args:
            data_file: 用户数据文件路径
            enable_cleanup: 是否启用会话清理
        """
        if data_file is None:
            self.data_file = USER_CONFIG["data_file"]
        else:
            self.data_file = data_file
        
        # 权限管理器
        self.permission_manager = PermissionManager()
        
        # 用户数据缓存
        self._users: Dict[str, User] = {}
        self._username_to_id: Dict[str, str] = {}
        
        # 会话管理
        self._sessions: Dict[str, Session] = {}
        
        # 清理配置
        self._enable_cleanup = enable_cleanup
        self._cleanup_interval = SECURITY_CONFIG["session_cleanup"]["interval_seconds"]
        self._expired_ratio_threshold = SECURITY_CONFIG["session_cleanup"]["expired_ratio_threshold"]
        
        # 加载用户数据
        self._load_users()
        
        # 初始化默认管理员
        self._init_default_admin()
        
        # 启动时执行一次清理（如果启用）
        if self._enable_cleanup:
            self._cleanup_expired_sessions_if_needed()
    
    def _cleanup_expired_sessions(self) -> int:
        """
        清理过期会话
        
        Returns:
            清理的会话数量
        """
        if not self._sessions:
            return 0
        
        expired_count = 0
        session_ids_to_remove = []
        
        # 找出所有过期的会话
        for session_id, session in self._sessions.items():
            if session.is_expired():
                session_ids_to_remove.append(session_id)
                expired_count += 1
        
        # 移除过期会话
        for session_id in session_ids_to_remove:
            del self._sessions[session_id]
        
        # 保存更改（如果有移除）
        if expired_count > 0:
            self._save_users()
            print(f"已清理 {expired_count} 个过期会话")
        
        return expired_count
    
    def _cleanup_expired_sessions_if_needed(self) -> int:
        """
        检查是否需要清理过期会话，并在需要时执行清理
        
        清理触发条件:
        1. 距离上次清理超过清理间隔
        2. 过期会话比例超过阈值
        
        Returns:
            清理的会话数量
        """
        if not self._enable_cleanup:
            return 0
        
        now = get_utc_now()
        cleanup_state = UserManager._shared_cleanup_state
        
        # 使用锁确保线程安全
        with cleanup_state["lock"]:
            # 检查是否需要清理（基于时间间隔）
            last_cleanup = cleanup_state["last_cleanup_time"]
            should_cleanup = False
            
            if last_cleanup is None:
                should_cleanup = True
            else:
                # 转换时间格式进行比较
                try:
                    if isinstance(last_cleanup, str):
                        last_cleanup_dt = iso_to_datetime(last_cleanup)
                    else:
                        last_cleanup_dt = last_cleanup
                    
                    time_since_last_cleanup = (now - last_cleanup_dt).total_seconds()
                    
                    if time_since_last_cleanup >= self._cleanup_interval:
                        should_cleanup = True
                except:
                    should_cleanup = True
            
            # 检查过期会话比例
            if not should_cleanup and self._sessions:
                # 快速检查过期比例（不遍历所有）
                # 抽样检查前10个会话
                sample_size = min(10, len(self._sessions))
                expired_sample = 0
                
                for i, (sid, session) in enumerate(self._sessions.items()):
                    if i >= sample_size:
                        break
                    if session.is_expired():
                        expired_sample += 1
                
                expired_ratio = expired_sample / sample_size
                if expired_ratio >= self._expired_ratio_threshold:
                    should_cleanup = True
            
            # 执行清理
            if should_cleanup:
                cleaned_count = self._cleanup_expired_sessions()
                cleanup_state["last_cleanup_time"] = datetime_to_iso(now)
                return cleaned_count
            
            return 0
    
    def get_session_count(self) -> Dict[str, int]:
        """
        获取会话统计
        
        Returns:
            包含会话数量统计的字典
        """
        total = len(self._sessions)
        valid = 0
        expired = 0
        
        for session in self._sessions.values():
            if session.is_expired():
                expired += 1
            else:
                valid += 1
        
        return {
            "total": total,
            "valid": valid,
            "expired": expired
        }
    
    def force_cleanup(self) -> int:
        """
        强制执行会话清理（用于管理界面）
        
        Returns:
            清理的会话数量
        """
        return self._cleanup_expired_sessions()
    
    def _hash_password(self, password: str) -> str:
        """
        对密码进行哈希处理（使用安全的随机盐）
        
        优先使用bcrypt（需要bcrypt库），
        否则使用PBKDF2+HMAC+SHA256（内置，不需要额外库）
        
        Args:
            password: 原始密码
            
        Returns:
            哈希后的密码字符串，格式包含前缀和盐值
        """
        password_bytes = password.encode('utf-8')
        
        # 优先使用bcrypt
        if BCRYPT_AVAILABLE and SECURITY_CONFIG["password_hash"]["use_bcrypt"]:
            # bcrypt自动处理盐值，返回的字符串包含salt和hash
            # 使用固定的work factor = 12（安全性和性能的平衡）
            hashed = bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=12))
            return hashed.decode('utf-8')
        
        # 回退到PBKDF2
        return self._hash_password_pbkdf2(password)
    
    def _hash_password_pbkdf2(self, password: str) -> str:
        """
        使用PBKDF2进行密码哈希
        
        格式: $pbkdf2$迭代次数$盐(hex)$哈希(hex)
        
        Args:
            password: 原始密码
            
        Returns:
            格式化的哈希字符串
        """
        hash_config = SECURITY_CONFIG["password_hash"]
        iterations = hash_config["pbkdf2_iterations"]
        salt_bytes = hash_config["salt_bytes"]
        hash_name = hash_config["hash_name"]
        
        # 生成随机盐
        salt = secrets.token_bytes(salt_bytes)
        
        # 计算PBKDF2哈希
        dk = hashlib.pbkdf2_hmac(
            hash_name,
            password.encode('utf-8'),
            salt,
            iterations
        )
        
        # 转换为十六进制字符串
        salt_hex = base64.b64encode(salt).decode('utf-8')
        hash_hex = base64.b64encode(dk).decode('utf-8')
        
        # 组合成格式化字符串: $pbkdf2$迭代次数$盐$哈希
        return f"{PREFIX_PBKDF2}{iterations}${salt_hex}${hash_hex}"
    
    def _verify_password(self, password: str, password_hash: str) -> bool:
        """
        验证密码（支持多种哈希格式，向后兼容）
        
        支持的格式:
        1. bcrypt格式 ($2b$...) - 新格式，推荐
        2. PBKDF2格式 ($pbkdf2$...) - 新格式
        3. 旧SHA256格式（64个十六进制字符） - 向后兼容
        
        Args:
            password: 输入的密码
            password_hash: 存储的密码哈希
            
        Returns:
            密码是否匹配
        """
        if not password or not password_hash:
            return False
        
        # 检查是否是bcrypt格式
        if password_hash.startswith(PREFIX_BCRYPT):
            if BCRYPT_AVAILABLE:
                try:
                    return bcrypt.checkpw(
                        password.encode('utf-8'),
                        password_hash.encode('utf-8')
                    )
                except Exception as e:
                    print(f"bcrypt验证出错: {e}")
                    return False
            else:
                print("错误: 密码使用bcrypt哈希，但bcrypt库未安装")
                return False
        
        # 检查是否是PBKDF2格式
        if password_hash.startswith(PREFIX_PBKDF2):
            return self._verify_password_pbkdf2(password, password_hash)
        
        # 检查是否是旧SHA256格式（64个十六进制字符）
        if len(password_hash) == 64 and all(c in '0123456789abcdefABCDEF' for c in password_hash):
            # 旧格式: 使用固定盐的SHA256
            # 为了向后兼容，我们仍然支持验证旧密码
            old_salt = "text_summarizer_salt_2024"
            password_with_salt = password + old_salt
            old_hash = hashlib.sha256(password_with_salt.encode('utf-8')).hexdigest()
            return old_hash == password_hash
        
        # 未知格式
        print(f"警告: 未知的密码哈希格式")
        return False
    
    def _verify_password_pbkdf2(self, password: str, password_hash: str) -> bool:
        """
        使用PBKDF2验证密码
        
        格式: $pbkdf2$迭代次数$盐(hex)$哈希(hex)
        
        Args:
            password: 输入的密码
            password_hash: 存储的PBKDF2哈希字符串
            
        Returns:
            密码是否匹配
        """
        try:
            # 解析格式
            parts = password_hash.split('$')
            # 格式: $pbkdf2$迭代次数$盐$哈希
            # 所以parts = ['', 'pbkdf2', '迭代次数', '盐', '哈希']
            
            if len(parts) < 5:
                return False
            
            iterations = int(parts[2])
            salt_b64 = parts[3]
            hash_b64 = parts[4]
            
            # 解码盐和哈希
            salt = base64.b64decode(salt_b64)
            stored_hash = base64.b64decode(hash_b64)
            
            # 使用相同参数重新计算哈希
            hash_name = SECURITY_CONFIG["password_hash"]["hash_name"]
            computed_hash = hashlib.pbkdf2_hmac(
                hash_name,
                password.encode('utf-8'),
                salt,
                iterations
            )
            
            # 使用hmac.compare_digest避免时序攻击
            return hmac.compare_digest(computed_hash, stored_hash)
            
        except Exception as e:
            print(f"PBKDF2验证出错: {e}")
            return False
    
    def needs_password_rehash(self, password_hash: str) -> bool:
        """
        检查密码哈希是否需要重新哈希（例如使用了旧的不安全方法）
        
        Args:
            password_hash: 存储的密码哈希
            
        Returns:
            是否需要重新哈希（用户下次登录时应该更新）
        """
        if not password_hash:
            return True
        
        # 检查是否是新的安全格式
        if password_hash.startswith(PREFIX_BCRYPT) or password_hash.startswith(PREFIX_PBKDF2):
            return False
        
        # 旧格式需要重新哈希
        return True
    
    def _generate_user_id(self) -> str:
        """
        生成唯一用户ID
        
        Returns:
            用户ID
        """
        return "usr_" + uuid.uuid4().hex[:12]
    
    def _generate_session_id(self) -> str:
        """
        生成会话ID
        
        Returns:
            会话ID
        """
        return "sess_" + uuid.uuid4().hex
    
    def _load_users(self):
        """
        从文件加载用户数据
        """
        if not os.path.exists(self.data_file):
            self._users = {}
            self._username_to_id = {}
            return
        
        try:
            with open(self.data_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self._users = {}
            self._username_to_id = {}
            
            for user_id, user_data in data.get("users", {}).items():
                user = User.from_dict(user_data)
                self._users[user_id] = user
                self._username_to_id[user.username] = user_id
                
                # 加载会话
                if "sessions" in data:
                    for session_id, session_data in data["sessions"].items():
                        session = Session(**session_data)
                        self._sessions[session_id] = session
                        
        except Exception as e:
            print(f"加载用户数据出错: {e}")
            self._users = {}
            self._username_to_id = {}
    
    def _save_users(self):
        """
        保存用户数据到文件
        """
        try:
            # 确保目录存在
            dir_path = os.path.dirname(self.data_file)
            if dir_path and not os.path.exists(dir_path):
                os.makedirs(dir_path, exist_ok=True)
            
            data = {
                "users": {user_id: user.to_dict() for user_id, user in self._users.items()},
                "sessions": {
                    session_id: {
                        "session_id": session.session_id,
                        "user_id": session.user_id,
                        "username": session.username,
                        "role": session.role,
                        "created_at": session.created_at,
                        "expires_at": session.expires_at,
                        "is_valid": session.is_valid
                    }
                    for session_id, session in self._sessions.items()
                    if session.is_valid and not session.is_expired()
                }
            }
            
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            print(f"保存用户数据出错: {e}")
    
    def _init_default_admin(self):
        """
        初始化默认管理员账户
        
        安全改进:
        1. 从环境变量读取管理员密码
        2. 如果密码为None或使用默认值，设置强制修改密码标志
        3. 使用UTC时间
        """
        # 检查是否已存在管理员
        admin_exists = any(
            user.role == Role.ADMIN.value and user.is_active
            for user in self._users.values()
        )
        
        if admin_exists:
            return
        
        # 从配置获取默认管理员信息
        default_admin = USER_CONFIG["default_admin"]
        username = default_admin["username"]
        email = default_admin["email"]
        
        # 获取密码（从环境变量或生成随机临时密码）
        password = default_admin.get("password")
        
        # 如果密码为None，检查配置是否要求强制修改
        force_change = USER_CONFIG.get("force_change_admin_password_on_first_run", True)
        
        # 如果没有设置密码或密码是默认值"admin123"，生成随机密码
        if password is None or password == "admin123":
            # 生成安全的随机临时密码
            password = self._generate_temp_password()
            print(f"\n{'='*60}")
            print("⚠️  安全提示: 使用了临时管理员密码")
            print(f"{'='*60}")
            print(f"用户名: {username}")
            print(f"临时密码: {password}")
            print(f"\n请在首次登录后立即修改密码！")
            print(f"{'='*60}\n")
            force_change = True
        
        # 检查用户名是否已存在
        if username in self._username_to_id:
            return
        
        user_id = self._generate_user_id()
        now = datetime_to_iso(get_utc_now())
        
        admin_user = User(
            user_id=user_id,
            username=username,
            password_hash=self._hash_password(password),
            email=email,
            role=Role.ADMIN.value,
            display_name="系统管理员",
            created_at=now,
            last_login="",
            is_active=True,
            force_password_change=force_change,
            permissions=self.permission_manager.get_role_permissions(Role.ADMIN.value),
            settings={}
        )
        
        self._users[user_id] = admin_user
        self._username_to_id[admin_user.username] = user_id
        
        self._save_users()
        print(f"已创建默认管理员账户: {username}")
        if force_change:
            print("⚠️  该账户需要在首次登录时修改密码")
    
    def _generate_temp_password(self, length: int = 16) -> str:
        """
        生成安全的临时密码
        
        Args:
            length: 密码长度
            
        Returns:
            随机生成的密码
        """
        import string
        
        # 密码字符集：大小写字母 + 数字
        chars = string.ascii_letters + string.digits
        
        # 确保包含至少一个大写、一个小写、一个数字
        password = [
            secrets.choice(string.ascii_uppercase),
            secrets.choice(string.ascii_lowercase),
            secrets.choice(string.digits)
        ]
        
        # 填充剩余字符
        for _ in range(length - 3):
            password.append(secrets.choice(chars))
        
        # 打乱顺序
        secrets.SystemRandom().shuffle(password)
        
        return ''.join(password)
    
    def register(
        self,
        username: str,
        password: str,
        email: str = "",
        display_name: str = "",
        role: str = Role.USER.value
    ) -> Optional[User]:
        """
        用户注册
        
        Args:
            username: 用户名
            password: 密码
            email: 邮箱
            display_name: 显示名称
            role: 角色（默认USER）
            
        Returns:
            注册成功返回用户对象，失败返回None
        """
        # 验证用户名
        if not username or len(username) < 3:
            print("用户名至少需要3个字符")
            return None
        
        # 检查用户名是否已存在
        if username in self._username_to_id:
            print("用户名已存在")
            return None
        
        # 验证密码
        if not password or len(password) < 6:
            print("密码至少需要6个字符")
            return None
        
        # 创建用户
        user_id = self._generate_user_id()
        now = datetime.now().isoformat()
        
        user = User(
            user_id=user_id,
            username=username,
            password_hash=self._hash_password(password),
            email=email,
            role=role,
            display_name=display_name or username,
            created_at=now,
            last_login="",
            is_active=True,
            permissions=self.permission_manager.get_role_permissions(role),
            settings={}
        )
        
        self._users[user_id] = user
        self._username_to_id[username] = user_id
        
        self._save_users()
        
        return user
    
    def login(self, username: str, password: str) -> Optional[Session]:
        """
        用户登录（安全改进版本）
        
        安全改进:
        1. 使用UTC时间
        2. 检查并升级旧的密码哈希
        3. 检查是否需要强制修改密码
        
        Args:
            username: 用户名
            password: 密码
            
        Returns:
            登录成功返回会话对象，失败返回None
        """
        # 查找用户
        if username not in self._username_to_id:
            print("用户不存在")
            return None
        
        user_id = self._username_to_id[username]
        user = self._users.get(user_id)
        
        if not user:
            print("用户不存在")
            return None
        
        # 检查账户是否激活
        if not user.is_active:
            print("账户已被禁用")
            return None
        
        # 验证密码
        if not self._verify_password(password, user.password_hash):
            print("密码错误")
            return None
        
        # 安全改进1: 检查并升级旧的密码哈希
        # 如果密码使用了旧的不安全哈希方法，在登录时自动升级
        if self.needs_password_rehash(user.password_hash):
            print(f"正在升级用户 '{username}' 的密码哈希为更安全的格式...")
            user.password_hash = self._hash_password(password)
            print(f"用户 '{username}' 的密码哈希已升级")
        
        # 安全改进2: 创建会话（使用UTC时间）
        session_id = self._generate_session_id()
        now = get_utc_now()
        expires_at = now + timedelta(seconds=AUTH_CONFIG["session_timeout"])
        
        session = Session(
            session_id=session_id,
            user_id=user_id,
            username=user.username,
            role=user.role,
            created_at=datetime_to_iso(now),
            expires_at=datetime_to_iso(expires_at),
            is_valid=True
        )
        
        # 更新用户最后登录时间（UTC时间）
        user.last_login = datetime_to_iso(now)
        
        # 保存会话
        self._sessions[session_id] = session
        self._save_users()
        
        # 安全改进3: 检查是否需要强制修改密码
        if user.force_password_change:
            print(f"⚠️  用户 '{username}' 需要修改密码")
        
        return session
    
    def force_change_password(self, user_id: str, old_password: str, new_password: str) -> bool:
        """
        强制修改密码（用于首次登录或密码过期）
        
        Args:
            user_id: 用户ID
            old_password: 旧密码
            new_password: 新密码
            
        Returns:
            是否成功
        """
        if user_id not in self._users:
            return False
        
        user = self._users[user_id]
        
        # 验证旧密码
        if not self._verify_password(old_password, user.password_hash):
            print("旧密码错误")
            return False
        
        # 验证新密码强度
        if not self._is_strong_password(new_password):
            print("新密码强度不够")
            return False
        
        # 更新密码
        user.password_hash = self._hash_password(new_password)
        user.force_password_change = False  # 清除强制修改标志
        
        self._save_users()
        
        print(f"用户 '{user.username}' 的密码已更新，强制修改标志已清除")
        return True
    
    def _is_strong_password(self, password: str) -> bool:
        """
        检查密码强度
        
        Args:
            password: 密码
            
        Returns:
            是否足够安全
        """
        # 基本长度要求
        if not password or len(password) < 8:
            return False
        
        # 检查是否包含大小写字母、数字
        has_upper = any(c.isupper() for c in password)
        has_lower = any(c.islower() for c in password)
        has_digit = any(c.isdigit() for c in password)
        
        # 至少满足3种中的2种
        strength_score = sum([has_upper, has_lower, has_digit])
        
        return strength_score >= 2
    
    def logout(self, session_id: str) -> bool:
        """
        用户登出
        
        Args:
            session_id: 会话ID
            
        Returns:
            是否成功
        """
        if session_id in self._sessions:
            session = self._sessions[session_id]
            session.is_valid = False
            self._save_users()
            return True
        
        return False
    
    def validate_session(self, session_id: str) -> Optional[User]:
        """
        验证会话并获取用户
        
        安全改进:
        1. 在每次验证时检查是否需要清理过期会话
        2. 确保线程安全
        
        Args:
            session_id: 会话ID
            
        Returns:
            会话有效返回用户对象，否则返回None
        """
        # 安全改进: 在每次验证时检查是否需要清理过期会话
        # 这确保在Streamlit等环境中也能定期清理
        if self._enable_cleanup:
            # 我们使用 try-except 来确保即使清理出错也不影响验证
            try:
                self._cleanup_expired_sessions_if_needed()
            except Exception as e:
                # 静默处理清理错误
                pass
        
        if not session_id or session_id not in self._sessions:
            return None
        
        session = self._sessions[session_id]
        
        # 检查会话是否有效
        if not session.is_valid:
            return None
        
        # 检查会话是否过期
        if session.is_expired():
            session.is_valid = False
            self._save_users()
            return None
        
        # 获取用户
        if session.user_id not in self._users:
            return None
        
        user = self._users[session.user_id]
        
        # 检查用户是否激活
        if not user.is_active:
            return None
        
        return user
    
    def get_user_by_id(self, user_id: str) -> Optional[User]:
        """
        根据用户ID获取用户
        
        Args:
            user_id: 用户ID
            
        Returns:
            用户对象或None
        """
        return self._users.get(user_id)
    
    def get_user_by_username(self, username: str) -> Optional[User]:
        """
        根据用户名获取用户
        
        Args:
            username: 用户名
            
        Returns:
            用户对象或None
        """
        if username not in self._username_to_id:
            return None
        
        user_id = self._username_to_id[username]
        return self._users.get(user_id)
    
    def update_user(
        self,
        user_id: str,
        **kwargs
    ) -> Optional[User]:
        """
        更新用户信息
        
        Args:
            user_id: 用户ID
            **kwargs: 要更新的字段
            
        Returns:
            更新后的用户对象或None
        """
        if user_id not in self._users:
            return None
        
        user = self._users[user_id]
        
        # 允许更新的字段
        allowed_fields = [
            'email', 'display_name', 'settings'
        ]
        
        for key, value in kwargs.items():
            if key in allowed_fields:
                setattr(user, key, value)
        
        self._save_users()
        
        return user
    
    def change_password(
        self,
        user_id: str,
        old_password: str,
        new_password: str
    ) -> bool:
        """
        修改密码
        
        Args:
            user_id: 用户ID
            old_password: 旧密码
            new_password: 新密码
            
        Returns:
            是否成功
        """
        if user_id not in self._users:
            return False
        
        user = self._users[user_id]
        
        # 验证旧密码
        if not self._verify_password(old_password, user.password_hash):
            print("旧密码错误")
            return False
        
        # 验证新密码
        if not new_password or len(new_password) < 6:
            print("新密码至少需要6个字符")
            return False
        
        # 更新密码
        user.password_hash = self._hash_password(new_password)
        self._save_users()
        
        return True
    
    def deactivate_user(self, user_id: str) -> bool:
        """
        禁用用户账户
        
        Args:
            user_id: 用户ID
            
        Returns:
            是否成功
        """
        if user_id not in self._users:
            return False
        
        user = self._users[user_id]
        user.is_active = False
        self._save_users()
        
        return True
    
    def list_users(self, role: str = None) -> List[User]:
        """
        列出所有用户
        
        Args:
            role: 可选的角色过滤
            
        Returns:
            用户列表
        """
        users = list(self._users.values())
        
        if role:
            users = [u for u in users if u.role == role]
        
        return users
    
    def get_guest_user(self) -> User:
        """
        获取访客用户（用于未登录用户）
        
        Returns:
            访客用户对象
        """
        # 创建一个临时的访客用户
        return User(
            user_id="guest_" + uuid.uuid4().hex[:8],
            username="guest",
            password_hash="",
            email="",
            role=Role.GUEST.value,
            display_name="访客用户",
            created_at=datetime.now().isoformat(),
            last_login="",
            is_active=True,
            permissions=self.permission_manager.get_role_permissions(Role.GUEST.value),
            settings={}
        )
    
    def has_permission(
        self,
        user: Optional[User],
        permission: str
    ) -> bool:
        """
        检查用户是否有指定权限
        
        Args:
            user: 用户对象（如果为None则视为访客）
            permission: 权限名称
            
        Returns:
            是否有权限
        """
        if user is None:
            user = self.get_guest_user()
        
        return self.permission_manager.has_permission(user.role, permission)


# 测试代码
if __name__ == "__main__":
    # 创建用户管理器
    user_manager = UserManager()
    
    print("=== 测试用户注册 ===")
    # 注册一个测试用户
    test_user = user_manager.register(
        username="testuser",
        password="test123456",
        email="test@example.com",
        display_name="测试用户"
    )
    
    if test_user:
        print(f"注册成功: {test_user.username} (ID: {test_user.user_id})")
    else:
        print("用户可能已存在")
    
    print("\n=== 测试用户登录 ===")
    session = user_manager.login("testuser", "test123456")
    if session:
        print(f"登录成功，会话ID: {session.session_id}")
        print(f"用户角色: {session.role}")
    else:
        print("登录失败")
    
    print("\n=== 测试权限检查 ===")
    # 验证会话
    user = user_manager.validate_session(session.session_id if session else "")
    
    if user:
        print(f"用户: {user.username}, 角色: {user.role}")
        
        # 检查权限
        pm = user_manager.permission_manager
        print(f"是否可以导出结果: {pm.can_export(user.role)}")
        print(f"最大文本长度: {pm.get_max_text_length(user.role)}")
        print(f"最大批量文件数: {pm.get_max_batch_files(user.role)}")
    
    print("\n=== 测试管理员登录 ===")
    # 登录管理员
    admin_session = user_manager.login("admin", "admin123")
    if admin_session:
        print(f"管理员登录成功")
        admin = user_manager.validate_session(admin_session.session_id)
        if admin:
            print(f"管理员权限: {admin.permissions}")
    
    # 测试访客用户
    print("\n=== 测试访客权限 ===")
    guest = user_manager.get_guest_user()
    print(f"访客角色: {guest.role}")
    print(f"访客是否可以导出: {user_manager.permission_manager.can_export(guest.role)}")
