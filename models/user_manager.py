# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 用户管理模块
实现用户模型、角色管理、权限控制和用户认证功能
"""

import os
import json
import hashlib
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Any
from dataclasses import dataclass, field, asdict
from enum import Enum
from collections import defaultdict

# 导入配置
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import AUTH_CONFIG, USER_CONFIG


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
        """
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
        检查会话是否过期
        """
        try:
            expires_at = datetime.fromisoformat(self.expires_at)
            return datetime.now() > expires_at
        except:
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
    """
    
    def __init__(self, data_file: str = None):
        """
        初始化用户管理器
        
        Args:
            data_file: 用户数据文件路径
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
        
        # 加载用户数据
        self._load_users()
        
        # 初始化默认管理员
        self._init_default_admin()
    
    def _hash_password(self, password: str) -> str:
        """
        对密码进行哈希处理
        
        Args:
            password: 原始密码
            
        Returns:
            哈希后的密码
        """
        # 使用SHA-256进行哈希
        salt = "text_summarizer_salt_2024"
        password_with_salt = password + salt
        return hashlib.sha256(password_with_salt.encode('utf-8')).hexdigest()
    
    def _verify_password(self, password: str, password_hash: str) -> bool:
        """
        验证密码
        
        Args:
            password: 输入的密码
            password_hash: 存储的密码哈希
            
        Returns:
            密码是否匹配
        """
        return self._hash_password(password) == password_hash
    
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
        """
        # 检查是否已存在管理员
        admin_exists = any(
            user.role == Role.ADMIN.value and user.is_active
            for user in self._users.values()
        )
        
        if admin_exists:
            return
        
        # 创建默认管理员
        default_admin = USER_CONFIG["default_admin"]
        
        # 检查用户名是否已存在
        if default_admin["username"] in self._username_to_id:
            return
        
        user_id = self._generate_user_id()
        now = datetime.now().isoformat()
        
        admin_user = User(
            user_id=user_id,
            username=default_admin["username"],
            password_hash=self._hash_password(default_admin["password"]),
            email=default_admin["email"],
            role=Role.ADMIN.value,
            display_name="系统管理员",
            created_at=now,
            last_login="",
            is_active=True,
            permissions=self.permission_manager.get_role_permissions(Role.ADMIN.value),
            settings={}
        )
        
        self._users[user_id] = admin_user
        self._username_to_id[admin_user.username] = user_id
        
        self._save_users()
        print(f"已创建默认管理员账户: {default_admin['username']} / {default_admin['password']}")
    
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
        用户登录
        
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
        
        # 创建会话
        session_id = self._generate_session_id()
        now = datetime.now()
        expires_at = now + timedelta(seconds=AUTH_CONFIG["session_timeout"])
        
        session = Session(
            session_id=session_id,
            user_id=user_id,
            username=user.username,
            role=user.role,
            created_at=now.isoformat(),
            expires_at=expires_at.isoformat(),
            is_valid=True
        )
        
        # 更新用户最后登录时间
        user.last_login = now.isoformat()
        
        # 保存会话
        self._sessions[session_id] = session
        self._save_users()
        
        return session
    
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
        
        Args:
            session_id: 会话ID
            
        Returns:
            会话有效返回用户对象，否则返回None
        """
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
