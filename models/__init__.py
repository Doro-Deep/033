# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 模型包
包含用户模型、权限模型等数据模型
"""

from .user_manager import User, UserManager, Role, PermissionManager

__all__ = [
    'User',
    'UserManager',
    'Role',
    'PermissionManager'
]
