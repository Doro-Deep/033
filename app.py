# -*- coding: utf-8 -*-
"""
智能文本摘要与关键词提取系统 - 主应用程序
使用Streamlit创建友好的Web用户界面
"""

import os
import sys
from datetime import datetime
from typing import Dict, List, Any, Optional
import tempfile

# 导入项目模块
from config import (
    SYSTEM_NAME, SYSTEM_VERSION, UI_CONFIG,
    SUMMARIZATION_CONFIG, KEYWORD_CONFIG,
    AUTH_CONFIG, EXPORT_CONFIG
)

from core import (
    TextProcessor, TextSummarizer, KeywordExtractor,
    POSAnalyzer, TextCorrector
)

from models import UserManager, PermissionManager, Role
from utils import FileHandler, BatchProcessor, ResultExporter, TextProcessingResult

# 尝试导入Streamlit
try:
    import streamlit as st
    STREAMLIT_AVAILABLE = True
except ImportError:
    STREAMLIT_AVAILABLE = False
    print("警告: Streamlit库未安装，无法运行Web界面")


# ==================== 会话状态管理 ====================
def init_session_state():
    """
    初始化会话状态
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    # 用户相关
    if 'user' not in st.session_state:
        st.session_state.user = None  # 当前登录用户
    
    if 'session_id' not in st.session_state:
        st.session_state.session_id = None  # 当前会话ID
    
    if 'user_manager' not in st.session_state:
        st.session_state.user_manager = UserManager()
    
    # 处理结果相关
    if 'current_text' not in st.session_state:
        st.session_state.current_text = ""
    
    if 'summary_result' not in st.session_state:
        st.session_state.summary_result = None
    
    if 'keyword_result' not in st.session_state:
        st.session_state.keyword_result = None
    
    if 'pos_result' not in st.session_state:
        st.session_state.pos_result = None
    
    if 'correction_result' not in st.session_state:
        st.session_state.correction_result = None
    
    if 'processed_files' not in st.session_state:
        st.session_state.processed_files = []
    
    # 页面导航
    if 'current_page' not in st.session_state:
        st.session_state.current_page = "登录" if AUTH_CONFIG else "主功能"
    
    # 权限管理器
    if 'permission_manager' not in st.session_state:
        st.session_state.permission_manager = PermissionManager()


# ==================== 权限检查装饰器/函数 ====================
def check_permission(permission: str) -> bool:
    """
    检查当前用户是否有指定权限
    
    Args:
        permission: 权限名称
        
    Returns:
        是否有权限
    """
    if not STREAMLIT_AVAILABLE:
        return True
    
    user = st.session_state.user
    pm = st.session_state.permission_manager
    
    if user is None:
        # 未登录用户使用访客权限
        guest_role = Role.GUEST.value
        return pm.has_permission(guest_role, permission)
    
    return pm.has_permission(user.role, permission)


def get_max_text_length() -> int:
    """
    获取当前用户允许的最大文本长度
    
    Returns:
        最大文本长度
    """
    if not STREAMLIT_AVAILABLE:
        return 50000
    
    user = st.session_state.user
    pm = st.session_state.permission_manager
    
    if user is None:
        return pm.get_max_text_length(Role.GUEST.value)
    
    return pm.get_max_text_length(user.role)


def can_export() -> bool:
    """
    检查当前用户是否可以导出结果
    
    Returns:
        是否可以导出
    """
    if not STREAMLIT_AVAILABLE:
        return True
    
    user = st.session_state.user
    pm = st.session_state.permission_manager
    
    if user is None:
        return pm.can_export(Role.GUEST.value)
    
    return pm.can_export(user.role)


# ==================== 页面组件 ====================
def render_login_page():
    """
    渲染登录/注册页面
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    st.title(f"🔐 {SYSTEM_NAME} - 登录")
    st.markdown(f"**版本 {SYSTEM_VERSION}**")
    
    # 标签页：登录和注册
    tab_login, tab_register = st.tabs(["登录", "注册"])
    
    with tab_login:
        st.subheader("用户登录")
        
        login_username = st.text_input("用户名", key="login_username")
        login_password = st.text_input("密码", type="password", key="login_password")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("登录", type="primary", use_container_width=True):
                if not login_username or not login_password:
                    st.error("请输入用户名和密码")
                else:
                    user_manager = st.session_state.user_manager
                    session = user_manager.login(login_username, login_password)
                    
                    if session:
                        user = user_manager.validate_session(session.session_id)
                        st.session_state.user = user
                        st.session_state.session_id = session.session_id
                        st.session_state.current_page = "主功能"
                        st.success(f"登录成功！欢迎回来，{user.display_name}")
                        st.rerun()
                    else:
                        st.error("用户名或密码错误")
        
        with col2:
            if st.button("以访客身份使用", use_container_width=True):
                st.session_state.current_page = "主功能"
                st.rerun()
        
        # 显示默认账户信息
        st.info("💡 测试账户：用户名 `admin`，密码 `admin123`（管理员）")
    
    with tab_register:
        st.subheader("用户注册")
        
        reg_username = st.text_input("用户名（至少3个字符）", key="reg_username")
        reg_email = st.text_input("邮箱（可选）", key="reg_email")
        reg_display_name = st.text_input("显示名称（可选）", key="reg_display_name")
        reg_password = st.text_input("密码（至少6个字符）", type="password", key="reg_password")
        reg_confirm_password = st.text_input("确认密码", type="password", key="reg_confirm_password")
        
        if st.button("注册", type="primary", use_container_width=True):
            if not reg_username or len(reg_username) < 3:
                st.error("用户名至少需要3个字符")
            elif not reg_password or len(reg_password) < 6:
                st.error("密码至少需要6个字符")
            elif reg_password != reg_confirm_password:
                st.error("两次输入的密码不一致")
            else:
                user_manager = st.session_state.user_manager
                user = user_manager.register(
                    username=reg_username,
                    password=reg_password,
                    email=reg_email,
                    display_name=reg_display_name,
                    role=Role.USER.value
                )
                
                if user:
                    st.success(f"注册成功！您现在可以使用用户名 `{reg_username}` 登录了")
                else:
                    st.error("注册失败，用户名可能已存在")


def render_logout_button():
    """
    渲染登出按钮
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    user = st.session_state.user
    
    if user:
        st.sidebar.markdown(f"👤 **{user.display_name}**")
        st.sidebar.markdown(f"角色: {AUTH_CONFIG['roles'][user.role]['name']}")
        
        if st.sidebar.button("登出", use_container_width=True):
            if st.session_state.session_id:
                st.session_state.user_manager.logout(st.session_state.session_id)
            st.session_state.user = None
            st.session_state.session_id = None
            st.session_state.current_page = "登录"
            st.rerun()
    else:
        st.sidebar.markdown("👤 **访客用户**")
        st.sidebar.markdown(f"角色: {AUTH_CONFIG['roles'][Role.GUEST.value]['name']}")
        
        if st.sidebar.button("登录", use_container_width=True):
            st.session_state.current_page = "登录"
            st.rerun()


def render_sidebar():
    """
    渲染侧边栏
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    with st.sidebar:
        st.title(f"📝 {SYSTEM_NAME}")
        st.markdown(f"版本 {SYSTEM_VERSION}")
        st.markdown("---")
        
        # 用户信息和登出
        render_logout_button()
        
        st.markdown("---")
        
        # 功能导航
        st.subheader("功能导航")
        
        nav_options = ["主功能", "批量处理", "使用说明"]
        
        # 根据权限显示不同的选项
        if check_permission("manage_users"):
            nav_options.append("用户管理")
        
        if check_permission("view_logs"):
            nav_options.append("系统日志")
        
        selected = st.radio(
            "选择页面",
            nav_options,
            label_visibility="collapsed"
        )
        
        st.session_state.current_page = selected
        
        st.markdown("---")
        
        # 系统信息
        st.subheader("系统信息")
        max_length = get_max_text_length()
        st.markdown(f"- 最大文本长度: {max_length:,} 字符")
        st.markdown(f"- 可导出结果: {'✓ 是' if can_export() else '✗ 否'}")


def render_main_function_page():
    """
    渲染主功能页面
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    st.title(f"📝 {SYSTEM_NAME}")
    st.markdown("智能文本摘要与关键词提取 - 支持中英文文本处理")
    
    # 标签页
    tab_input, tab_results, tab_export = st.tabs(
        ["📥 文本输入", "📊 处理结果", "💾 导出结果"]
    )
    
    with tab_input:
        render_input_section()
    
    with tab_results:
        render_results_section()
    
    with tab_export:
        render_export_section()


def render_input_section():
    """
    渲染文本输入区域
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    st.subheader("文本输入")
    
    # 输入方式选择
    input_method = st.radio(
        "选择输入方式",
        ["在线文本输入", "文件上传"],
        horizontal=True
    )
    
    text_content = ""
    
    if input_method == "在线文本输入":
        max_length = get_max_text_length()
        
        # 语言选择
        col1, col2 = st.columns(2)
        
        with col1:
            language = st.selectbox(
                "文本语言",
                ["自动检测", "中文", "英文"],
                index=0
            )
        
        with col2:
            # 检测语言的提示
            if language == "自动检测":
                st.info("系统将自动检测文本语言")
        
        # 文本输入区域
        text_content = st.text_area(
            "请输入要处理的文本",
            value=st.session_state.current_text,
            height=300,
            max_chars=max_length,
            placeholder=f"请在此输入文本（最多 {max_length:,} 字符）..."
        )
        
        # 显示字符数
        st.markdown(f"**当前字符数: {len(text_content):,} / {max_length:,}**")
        
        if len(text_content) > max_length * 0.9:
            st.warning(f"文本已接近最大长度限制（{max_length:,} 字符）")
    
    else:  # 文件上传
        st.subheader("文件上传")
        
        # 支持的文件格式
        supported_extensions = []
        for exts in FileHandler().get_supported_formats().values():
            supported_extensions.extend(exts)
        
        # 去重
        supported_extensions = list(set(supported_extensions))
        
        uploaded_file = st.file_uploader(
            "选择文件",
            type=supported_extensions,
            accept_multiple_files=False,
            help=f"支持的格式: {', '.join(supported_extensions)}"
        )
        
        if uploaded_file:
            # 保存到临时文件
            with tempfile.NamedTemporaryFile(delete=False, suffix=uploaded_file.name) as tmp_file:
                tmp_file.write(uploaded_file.getvalue())
                tmp_path = tmp_file.name
            
            # 读取文件
            handler = FileHandler()
            file_info = handler.read_file(tmp_path)
            
            # 清理临时文件
            try:
                os.unlink(tmp_path)
            except:
                pass
            
            if file_info.is_successful:
                st.success(f"成功读取文件: {file_info.file_name}")
                st.markdown(f"**文件类型:** {file_info.file_type}")
                st.markdown(f"**文件大小:** {file_info.file_size} 字节")
                st.markdown(f"**文本长度:** {len(file_info.text_content):,} 字符")
                
                # 检查长度
                max_length = get_max_text_length()
                if len(file_info.text_content) > max_length:
                    st.error(f"文件文本过长（{len(file_info.text_content):,} 字符），超过限制（{max_length:,} 字符）")
                    text_content = ""
                else:
                    text_content = file_info.text_content
                    # 显示预览
                    with st.expander("文本预览", expanded=False):
                        st.text(text_content[:2000] + "..." if len(text_content) > 2000 else text_content)
            else:
                st.error(f"读取文件失败: {file_info.error_message}")
    
    # 处理选项
    st.markdown("---")
    st.subheader("处理选项")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # 摘要算法
        summary_algorithms = list(SUMMARIZATION_CONFIG["algorithms"].keys())
        summary_algo_names = [SUMMARIZATION_CONFIG["algorithms"][a]["name"] for a in summary_algorithms]
        
        selected_summary_algo_name = st.selectbox(
            "摘要算法",
            summary_algo_names,
            index=summary_algorithms.index(SUMMARIZATION_CONFIG["default_algorithm"])
        )
        
        # 找到对应的算法代码
        summary_algo = summary_algorithms[summary_algo_names.index(selected_summary_algo_name)]
        
        # 摘要长度
        summary_length_type = st.radio(
            "摘要长度设置",
            ["按句子数", "按比例"],
            horizontal=True
        )
        
        if summary_length_type == "按句子数":
            sentence_count = st.slider(
                "摘要句子数",
                min_value=SUMMARIZATION_CONFIG["min_sentence_count"],
                max_value=SUMMARIZATION_CONFIG["max_sentence_count"],
                value=SUMMARIZATION_CONFIG["default_sentence_count"]
            )
            ratio = None
        else:
            ratio = st.slider(
                "摘要比例",
                min_value=0.1,
                max_value=0.9,
                value=SUMMARIZATION_CONFIG["default_ratio"],
                step=0.1
            )
            sentence_count = None
    
    with col2:
        # 关键词算法
        keyword_algorithms = list(KEYWORD_CONFIG["algorithms"].keys())
        keyword_algo_names = [KEYWORD_CONFIG["algorithms"][a]["name"] for a in keyword_algorithms]
        
        selected_keyword_algo_name = st.selectbox(
            "关键词提取算法",
            keyword_algo_names,
            index=keyword_algorithms.index(KEYWORD_CONFIG["default_algorithm"])
        )
        
        keyword_algo = keyword_algorithms[keyword_algo_names.index(selected_keyword_algo_name)]
        
        # 关键词数量
        keyword_count = st.slider(
            "关键词数量",
            min_value=KEYWORD_CONFIG["min_count"],
            max_value=KEYWORD_CONFIG["max_count"],
            value=KEYWORD_CONFIG["default_count"]
        )
        
        # 处理功能选择
        st.markdown("**选择要执行的处理:**")
        
        do_summary = st.checkbox("文本摘要", value=True)
        do_keywords = st.checkbox("关键词提取", value=True)
        do_pos = st.checkbox("词性分析", value=check_permission("pos_analysis"))
        do_correction = st.checkbox("文本纠错", value=check_permission("text_correction"))
    
    # 执行处理按钮
    st.markdown("---")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        if st.button("🚀 开始处理", type="primary", use_container_width=True):
            if not text_content or not text_content.strip():
                st.error("请输入或上传文本内容")
            else:
                # 保存当前文本
                st.session_state.current_text = text_content
                
                # 执行处理
                with st.spinner("正在处理文本..."):
                    process_text(
                        text=text_content,
                        language=language,
                        do_summary=do_summary,
                        do_keywords=do_keywords,
                        do_pos=do_pos,
                        do_correction=do_correction,
                        summary_algo=summary_algo,
                        sentence_count=sentence_count,
                        ratio=ratio,
                        keyword_algo=keyword_algo,
                        keyword_count=keyword_count
                    )
                
                st.success("处理完成！请查看「处理结果」标签页")


def process_text(
    text: str,
    language: str = "自动检测",
    do_summary: bool = True,
    do_keywords: bool = True,
    do_pos: bool = False,
    do_correction: bool = False,
    summary_algo: str = "textrank",
    sentence_count: int = None,
    ratio: float = None,
    keyword_algo: str = "tfidf",
    keyword_count: int = 10
):
    """
    执行文本处理
    
    Args:
        text: 输入文本
        language: 语言
        do_summary: 是否执行摘要
        do_keywords: 是否提取关键词
        do_pos: 是否进行词性分析
        do_correction: 是否进行文本纠错
        summary_algo: 摘要算法
        sentence_count: 摘要句子数
        ratio: 摘要比例
        keyword_algo: 关键词算法
        keyword_count: 关键词数量
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    # 转换语言参数
    lang_map = {
        "自动检测": "auto",
        "中文": "zh",
        "英文": "en"
    }
    lang = lang_map.get(language, "auto")
    
    # 重置结果
    st.session_state.summary_result = None
    st.session_state.keyword_result = None
    st.session_state.pos_result = None
    st.session_state.correction_result = None
    
    # 文本摘要
    if do_summary:
        try:
            summarizer = TextSummarizer(language=lang, algorithm=summary_algo)
            result = summarizer.summarize(
                text,
                sentence_count=sentence_count,
                ratio=ratio,
                algorithm=summary_algo
            )
            st.session_state.summary_result = result
        except Exception as e:
            st.error(f"摘要生成出错: {str(e)}")
    
    # 关键词提取
    if do_keywords:
        try:
            extractor = KeywordExtractor(language=lang, algorithm=keyword_algo)
            result = extractor.extract_keywords(
                text,
                count=keyword_count,
                algorithm=keyword_algo
            )
            st.session_state.keyword_result = result
        except Exception as e:
            st.error(f"关键词提取出错: {str(e)}")
    
    # 词性分析
    if do_pos and check_permission("pos_analysis"):
        try:
            analyzer = POSAnalyzer(language=lang)
            result = analyzer.analyze(text)
            st.session_state.pos_result = result
        except Exception as e:
            st.error(f"词性分析出错: {str(e)}")
    
    # 文本纠错
    if do_correction and check_permission("text_correction"):
        try:
            corrector = TextCorrector(language=lang)
            result = corrector.correct(text, auto_apply=True)
            st.session_state.correction_result = result
        except Exception as e:
            st.error(f"文本纠错出错: {str(e)}")


def render_results_section():
    """
    渲染处理结果区域
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    st.subheader("处理结果")
    
    # 检查是否有处理结果
    has_results = (
        st.session_state.summary_result is not None or
        st.session_state.keyword_result is not None or
        st.session_state.pos_result is not None or
        st.session_state.correction_result is not None
    )
    
    if not has_results:
        st.info("暂无处理结果，请先在「文本输入」标签页中输入文本并执行处理")
        return
    
    # 显示结果
    col1, col2 = st.columns(2)
    
    with col1:
        # 摘要结果
        if st.session_state.summary_result:
            with st.expander("📝 文本摘要", expanded=True):
                result = st.session_state.summary_result
                
                st.markdown("**摘要内容:**")
                st.write(result.summary)
                
                st.markdown("---")
                st.markdown("**摘要信息:**")
                col_info1, col_info2, col_info3 = st.columns(3)
                
                with col_info1:
                    st.metric("原文句子数", result.original_sentence_count)
                
                with col_info2:
                    st.metric("摘要句子数", result.summary_sentence_count)
                
                with col_info3:
                    st.metric("压缩比例", f"{result.compression_ratio:.1%}")
                
                st.markdown(f"**使用算法:** {SUMMARIZATION_CONFIG['algorithms'][result.algorithm]['name']}")
        
        # 词性分析结果
        if st.session_state.pos_result:
            with st.expander("📊 词性分析", expanded=False):
                result = st.session_state.pos_result
                
                st.markdown("**词性统计:**")
                
                if result.pos_stats:
                    # 转换为DataFrame显示
                    import pandas as pd
                    df = pd.DataFrame(
                        list(result.pos_stats.items()),
                        columns=["词性", "数量"]
                    ).sort_values("数量", ascending=False)
                    
                    st.dataframe(df, use_container_width=True, hide_index=True)
                    
                    # 可视化
                    st.bar_chart(df.set_index("词性"))
                else:
                    st.info("无词性统计信息")
                
                # 标注结果预览
                if result.tagged_words:
                    st.markdown("**标注结果预览（前20个词）:**")
                    
                    preview_text = ""
                    for tw in result.tagged_words[:20]:
                        preview_text += f"`{tw.word}`[{tw.pos_description}] "
                    
                    st.markdown(preview_text)
    
    with col2:
        # 关键词结果
        if st.session_state.keyword_result:
            with st.expander("🔑 关键词提取", expanded=True):
                result = st.session_state.keyword_result
                
                st.markdown("**提取的关键词:**")
                
                if result.keywords:
                    import pandas as pd
                    
                    # 准备数据
                    data = []
                    for kw in result.keywords:
                        data.append({
                            "排名": kw.rank,
                            "关键词": kw.word,
                            "得分": round(kw.score, 4),
                            "词频": kw.frequency
                        })
                    
                    df = pd.DataFrame(data)
                    
                    # 显示表格
                    st.dataframe(df, use_container_width=True, hide_index=True)
                    
                    # 可视化（词云效果替代）
                    st.markdown("**关键词权重分布:**")
                    
                    # 简单的条形图
                    chart_data = df[["关键词", "得分"]].set_index("关键词")
                    st.bar_chart(chart_data)
                else:
                    st.info("未提取到关键词")
                
                st.markdown(f"**使用算法:** {KEYWORD_CONFIG['algorithms'][result.algorithm]['name']}")
        
        # 文本纠错结果
        if st.session_state.correction_result:
            with st.expander("🔧 文本纠错", expanded=False):
                result = st.session_state.correction_result
                
                if result.correction_count > 0:
                    st.markdown(f"**发现 {result.correction_count} 处纠错建议:**")
                    
                    for i, corr in enumerate(result.corrections, 1):
                        st.markdown(f"""
                        **{i}. 纠错建议:**
                        - 原文: `{corr.original}`
                        - 建议: `{corr.corrected}`
                        - 类型: {corr.correction_type}
                        - 置信度: {corr.confidence:.1%}
                        """)
                    
                    if result.corrected_text != result.original_text:
                        st.markdown("---")
                        st.markdown("**纠正后的文本:**")
                        st.write(result.corrected_text)
                else:
                    st.success("文本中未发现明显错误")


def render_export_section():
    """
    渲染导出结果区域
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    st.subheader("导出结果")
    
    # 检查权限
    if not can_export():
        st.warning("您当前的权限不允许导出结果，请登录获取完整权限")
        return
    
    # 检查是否有处理结果
    has_results = (
        st.session_state.summary_result is not None or
        st.session_state.keyword_result is not None
    )
    
    if not has_results:
        st.info("暂无处理结果可导出")
        return
    
    # 导出选项
    col1, col2 = st.columns(2)
    
    with col1:
        export_format = st.selectbox(
            "导出格式",
            EXPORT_CONFIG["supported_formats"],
            format_func=lambda x: x.upper()
        )
    
    with col2:
        export_name = st.text_input(
            "导出文件名（可选）",
            value="text_analysis_result",
            placeholder="输入文件名（不含扩展名）"
        )
    
    # 构建导出数据
    export_data = TextProcessingResult()
    
    if st.session_state.current_text:
        export_data.original_text = st.session_state.current_text
    
    if st.session_state.summary_result:
        result = st.session_state.summary_result
        export_data.summary = result.summary
        export_data.summary_sentences = result.summary_sentences
        export_data.summary_algorithm = result.algorithm
        export_data.compression_ratio = result.compression_ratio
        export_data.language = result.language
    
    if st.session_state.keyword_result:
        result = st.session_state.keyword_result
        export_data.keywords = [
            {
                "rank": kw.rank,
                "word": kw.word,
                "score": kw.score,
                "frequency": kw.frequency
            }
            for kw in result.keywords
        ]
    
    if st.session_state.pos_result:
        result = st.session_state.pos_result
        export_data.pos_stats = result.pos_stats
        export_data.tagged_words = [
            {
                "word": tw.word,
                "pos_tag": tw.pos_tag,
                "pos_description": tw.pos_description
            }
            for tw in result.tagged_words[:100]  # 限制数量
        ]
    
    if st.session_state.correction_result:
        result = st.session_state.correction_result
        export_data.corrected_text = result.corrected_text
        export_data.corrections = [
            {
                "original": corr.original,
                "corrected": corr.corrected,
                "type": corr.correction_type
            }
            for corr in result.corrections
        ]
    
    # 执行导出
    if st.button("💾 导出结果", type="primary", use_container_width=True):
        with st.spinner("正在导出..."):
            exporter = ResultExporter()
            
            export_result = exporter.export(
                export_data,
                format=export_format,
                base_name=export_name
            )
            
            if export_result.success:
                st.success(f"导出成功！")
                st.markdown(f"**文件路径:** {export_result.file_path}")
                st.markdown(f"**文件大小:** {export_result.file_size} 字节")
                
                # 提供下载按钮（如果是Streamlit环境）
                try:
                    with open(export_result.file_path, "rb") as f:
                        file_bytes = f.read()
                    
                    st.download_button(
                        label="📥 下载文件",
                        data=file_bytes,
                        file_name=os.path.basename(export_result.file_path),
                        mime=self._get_mime_type(export_format),
                        type="secondary"
                    )
                except Exception as e:
                    st.warning(f"无法提供直接下载: {str(e)}")
            else:
                st.error(f"导出失败: {export_result.error_message}")


def _get_mime_type(format: str) -> str:
    """
    获取文件的MIME类型
    
    Args:
        format: 文件格式
        
    Returns:
        MIME类型
    """
    mime_types = {
        "txt": "text/plain",
        "json": "application/json",
        "csv": "text/csv",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    }
    return mime_types.get(format, "application/octet-stream")


def render_batch_processing_page():
    """
    渲染批量处理页面
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    st.title("📦 批量处理")
    
    # 检查权限
    if not check_permission("batch_processing"):
        st.warning("您当前的权限不允许批量处理，请登录获取完整权限")
        return
    
    st.markdown("上传多个文件进行批量处理，支持文本、Word、PDF、PPT、Excel等格式")
    
    # 文件上传
    st.subheader("上传文件")
    
    supported_extensions = []
    for exts in FileHandler().get_supported_formats().values():
        supported_extensions.extend(exts)
    supported_extensions = list(set(supported_extensions))
    
    uploaded_files = st.file_uploader(
        "选择多个文件（按住Ctrl/Cmd多选）",
        type=supported_extensions,
        accept_multiple_files=True,
        help=f"支持的格式: {', '.join(supported_extensions)}"
    )
    
    if not uploaded_files:
        st.info("请上传文件")
        return
    
    # 显示上传的文件
    st.subheader(f"已上传 {len(uploaded_files)} 个文件")
    
    for i, file in enumerate(uploaded_files, 1):
        st.markdown(f"{i}. **{file.name}** ({file.size} 字节)")
    
    # 处理选项
    st.markdown("---")
    st.subheader("处理选项")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # 摘要算法
        summary_algorithms = list(SUMMARIZATION_CONFIG["algorithms"].keys())
        summary_algo_names = [SUMMARIZATION_CONFIG["algorithms"][a]["name"] for a in summary_algorithms]
        
        batch_summary_algo_name = st.selectbox(
            "摘要算法",
            summary_algo_names,
            key="batch_summary_algo"
        )
        batch_summary_algo = summary_algorithms[summary_algo_names.index(batch_summary_algo_name)]
        
        # 摘要长度
        batch_sentence_count = st.slider(
            "摘要句子数",
            min_value=2,
            max_value=10,
            value=5,
            key="batch_sentence_count"
        )
    
    with col2:
        # 关键词算法
        keyword_algorithms = list(KEYWORD_CONFIG["algorithms"].keys())
        keyword_algo_names = [KEYWORD_CONFIG["algorithms"][a]["name"] for a in keyword_algorithms]
        
        batch_keyword_algo_name = st.selectbox(
            "关键词提取算法",
            keyword_algo_names,
            key="batch_keyword_algo"
        )
        batch_keyword_algo = keyword_algorithms[keyword_algo_names.index(batch_keyword_algo_name)]
        
        # 关键词数量
        batch_keyword_count = st.slider(
            "关键词数量",
            min_value=5,
            max_value=20,
            value=10,
            key="batch_keyword_count"
        )
    
    # 执行批量处理
    st.markdown("---")
    
    if st.button("🚀 开始批量处理", type="primary", use_container_width=True):
        # 创建进度条
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        # 保存临时文件
        temp_files = []
        for uploaded_file in uploaded_files:
            with tempfile.NamedTemporaryFile(delete=False, suffix=uploaded_file.name) as tmp_file:
                tmp_file.write(uploaded_file.getvalue())
                temp_files.append(tmp_file.name)
        
        try:
            # 定义处理函数
            def process_file(file_info):
                if not file_info.is_successful:
                    return None
                
                text = file_info.text_content
                
                # 摘要
                summarizer = TextSummarizer(algorithm=batch_summary_algo)
                summary_result = summarizer.summarize(
                    text, sentence_count=batch_sentence_count
                )
                
                # 关键词
                extractor = KeywordExtractor(algorithm=batch_keyword_algo)
                keyword_result = extractor.extract_keywords(
                    text, count=batch_keyword_count
                )
                
                return {
                    "file_name": file_info.file_name,
                    "file_path": file_info.file_path,
                    "text_length": len(text),
                    "summary": summary_result.summary,
                    "compression_ratio": summary_result.compression_ratio,
                    "keywords": [kw.word for kw in keyword_result.keywords],
                    "keyword_scores": [kw.score for kw in keyword_result.keywords]
                }
            
            # 批量处理
            handler = FileHandler()
            processor = BatchProcessor(handler)
            
            # 进度回调
            def progress_callback(progress):
                pct = progress.processed_files / progress.total_files if progress.total_files > 0 else 0
                progress_bar.progress(pct)
                status_text.markdown(f"处理中: {progress.processed_files}/{progress.total_files} "
                                    f"(成功: {progress.successful_files}, 失败: {progress.failed_files})")
            
            results, final_progress = processor.process_files(
                temp_files,
                processor_func=process_file,
                callback=progress_callback
            )
            
            # 保存结果到会话
            st.session_state.processed_files = [r for r in results if r is not None]
            
            # 显示结果
            progress_bar.progress(1.0)
            status_text.markdown(f"✅ 处理完成！成功: {final_progress.successful_files}, 失败: {final_progress.failed_files}")
            
            # 显示结果摘要
            st.markdown("---")
            st.subheader("处理结果摘要")
            
            for i, result in enumerate(st.session_state.processed_files, 1):
                with st.expander(f"📄 {i}. {result['file_name']}", expanded=(i == 1)):
                    col_a, col_b = st.columns(2)
                    
                    with col_a:
                        st.markdown(f"**文本长度:** {result['text_length']:,} 字符")
                        st.markdown(f"**压缩比例:** {result['compression_ratio']:.1%}")
                    
                    with col_b:
                        st.markdown("**关键词:**")
                        st.markdown(", ".join(result['keywords'][:5]))
                    
                    st.markdown("**摘要:**")
                    st.write(result['summary'])
            
            # 导出选项
            st.markdown("---")
            st.subheader("导出批量处理结果")
            
            batch_export_format = st.selectbox(
                "导出格式",
                ["csv", "json", "xlsx"],
                key="batch_export_format"
            )
            
            if st.button("💾 导出批量结果", type="secondary"):
                # 构建导出数据
                import pandas as pd
                
                export_rows = []
                for result in st.session_state.processed_files:
                    row = {
                        "文件名": result['file_name'],
                        "文本长度": result['text_length'],
                        "压缩比例": f"{result['compression_ratio']:.1%}",
                        "摘要": result['summary'],
                        "关键词": ", ".join(result['keywords'])
                    }
                    export_rows.append(row)
                
                df = pd.DataFrame(export_rows)
                
                # 导出
                with tempfile.NamedTemporaryFile(delete=False, suffix=f".{batch_export_format}") as tmp:
                    if batch_export_format == "csv":
                        df.to_csv(tmp.name, index=False, encoding='utf-8-sig')
                    elif batch_export_format == "xlsx":
                        df.to_excel(tmp.name, index=False)
                    else:  # json
                        with open(tmp.name, 'w', encoding='utf-8') as f:
                            json.dump(export_rows, f, ensure_ascii=False, indent=2)
                    
                    # 提供下载
                    with open(tmp.name, "rb") as f:
                        file_bytes = f.read()
                    
                    st.download_button(
                        label=f"📥 下载 {batch_export_format.upper()} 文件",
                        data=file_bytes,
                        file_name=f"batch_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{batch_export_format}",
                        type="primary"
                    )
                    
                    # 清理
                    try:
                        os.unlink(tmp.name)
                    except:
                        pass
        
        finally:
            # 清理临时文件
            for tmp_file in temp_files:
                try:
                    os.unlink(tmp_file)
                except:
                    pass


def render_help_page():
    """
    渲染使用说明页面
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    st.title("📖 使用说明")
    
    st.markdown(f"""
    ## 关于 {SYSTEM_NAME}
    
    {SYSTEM_NAME} 是一个智能文本处理系统，提供以下核心功能：
    
    ### 主要功能
    
    1. **文本摘要**
       - 支持多种摘要算法（TextRank、LSA、LexRank、SumBasic）
       - 可自定义摘要长度（按句子数或比例）
       - 支持中英文文本
    
    2. **关键词提取**
       - 支持多种提取算法（TF-IDF、TextRank、RAKE）
       - 可自定义关键词数量
       - 包含词频和得分信息
    
    3. **词性分析**
       - 中英文词性标注
       - 词性统计分析
       - 可视化展示
    
    4. **文本纠错**
       - 拼写检查
       - 标点符号校正
       - 常见错误修正
    
    5. **批量处理**
       - 支持多文件同时处理
       - 进度跟踪
       - 批量导出结果
    
    6. **结果导出**
       - 支持多种格式：TXT、JSON、CSV、Excel、Word
       - 完整的报告格式
    
    ### 用户角色与权限
    
    | 角色 | 权限 | 限制 |
    |------|------|------|
    | 访客 | 基本文本处理 | 最大5000字符，无法导出 |
    | 用户 | 完整功能 | 最大50000字符，支持导出 |
    | 管理员 | 所有权限 | 最大100000字符，用户管理 |
    
    ### 支持的文件格式
    
    - **文本文件**: .txt, .md, .rst
    - **文档**: .doc, .docx, .pdf, .rtf
    - **演示文稿**: .ppt, .pptx
    - **电子表格**: .xls, .xlsx, .csv
    
    ### 快速开始
    
    1. 在「文本输入」标签页输入或上传文本
    2. 选择需要的处理选项和算法
    3. 点击「开始处理」
    4. 在「处理结果」标签页查看结果
    5. 在「导出结果」标签页导出处理报告
    
    ### 默认账户
    
    - 管理员: `admin` / `admin123`
    - 您可以注册新用户获取完整权限
    
    ---
    
    **版本**: {SYSTEM_VERSION}
    """)


def render_user_management_page():
    """
    渲染用户管理页面
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    st.title("👥 用户管理")
    
    # 检查权限
    if not check_permission("manage_users"):
        st.warning("您没有权限访问此页面")
        return
    
    user_manager = st.session_state.user_manager
    
    # 标签页
    tab_list, tab_add, tab_edit = st.tabs(["用户列表", "添加用户", "编辑/禁用用户"])
    
    with tab_list:
        users = user_manager.list_users()
        
        st.subheader(f"系统用户（共 {len(users)} 个）")
        
        for user in users:
            with st.expander(f"👤 {user.username} ({user.role})", expanded=False):
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown(f"**用户ID:** {user.user_id}")
                    st.markdown(f"**显示名称:** {user.display_name}")
                    st.markdown(f"**邮箱:** {user.email or '未设置'}")
                
                with col2:
                    st.markdown(f"**角色:** {AUTH_CONFIG['roles'][user.role]['name']}")
                    st.markdown(f"**状态:** {'✅ 活跃' if user.is_active else '❌ 禁用'}")
                    st.markdown(f"**创建时间:** {user.created_at[:19] if user.created_at else '未知'}")
                    if user.last_login:
                        st.markdown(f"**最后登录:** {user.last_login[:19]}")
    
    with tab_add:
        st.subheader("添加新用户")
        
        new_username = st.text_input("用户名 *", key="new_username")
        new_email = st.text_input("邮箱", key="new_email")
        new_display_name = st.text_input("显示名称", key="new_display_name")
        new_password = st.text_input("密码 *", type="password", key="new_password")
        new_role = st.selectbox(
            "角色",
            [Role.USER.value, Role.ADMIN.value],
            format_func=lambda x: AUTH_CONFIG['roles'][x]['name']
        )
        
        if st.button("添加用户", type="primary"):
            if not new_username or len(new_username) < 3:
                st.error("用户名至少需要3个字符")
            elif not new_password or len(new_password) < 6:
                st.error("密码至少需要6个字符")
            else:
                user = user_manager.register(
                    username=new_username,
                    password=new_password,
                    email=new_email,
                    display_name=new_display_name,
                    role=new_role
                )
                
                if user:
                    st.success(f"用户 '{new_username}' 创建成功！")
                else:
                    st.error("创建失败，用户名可能已存在")
    
    with tab_edit:
        st.subheader("编辑/禁用用户")
        
        # 获取用户名列表
        usernames = [u.username for u in user_manager.list_users()]
        
        if not usernames:
            st.info("暂无用户")
            return
        
        selected_username = st.selectbox("选择用户", usernames)
        
        if selected_username:
            user = user_manager.get_user_by_username(selected_username)
            
            if user:
                st.markdown(f"**当前用户:** {user.username}")
                st.markdown(f"**当前状态:** {'活跃' if user.is_active else '禁用'}")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    if st.button("重置密码"):
                        # 简单实现：显示重置后的密码
                        new_pwd = f"{user.username}123"
                        user.password_hash = user_manager._hash_password(new_pwd)
                        user_manager._save_users()
                        st.success(f"密码已重置为: {new_pwd}")
                
                with col2:
                    if user.is_active:
                        if st.button("禁用用户", type="secondary"):
                            if user_manager.deactivate_user(user.user_id):
                                st.success(f"用户 '{user.username}' 已禁用")
                                st.rerun()
                    else:
                        st.warning("用户已被禁用")


def render_logs_page():
    """
    渲染系统日志页面
    """
    if not STREAMLIT_AVAILABLE:
        return
    
    st.title("📋 系统日志")
    
    # 检查权限
    if not check_permission("view_logs"):
        st.warning("您没有权限访问此页面")
        return
    
    from config import LOG_CONFIG
    
    log_file = LOG_CONFIG["file"]
    
    if not os.path.exists(log_file):
        st.info("暂无日志文件")
        return
    
    try:
        with open(log_file, 'r', encoding='utf-8') as f:
            log_content = f.read()
        
        st.code(log_content, language="text")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.download_button(
                "下载日志文件",
                log_content,
                file_name=os.path.basename(log_file),
                mime="text/plain"
            )
        
        with col2:
            if st.button("清空日志", type="secondary"):
                try:
                    with open(log_file, 'w', encoding='utf-8') as f:
                        f.write(f"日志清空时间: {datetime.now().isoformat()}\n")
                    st.success("日志已清空")
                    st.rerun()
                except Exception as e:
                    st.error(f"清空失败: {str(e)}")
    
    except Exception as e:
        st.error(f"读取日志失败: {str(e)}")


# ==================== 主应用 ====================
def main():
    """
    主应用入口
    """
    if not STREAMLIT_AVAILABLE:
        print("错误: Streamlit库未安装")
        print("请运行: pip install streamlit")
        return
    
    # 配置页面
    st.set_page_config(
        page_title=UI_CONFIG["page_title"],
        page_icon=UI_CONFIG["page_icon"],
        layout=UI_CONFIG["layout"],
        initial_sidebar_state=UI_CONFIG["initial_sidebar_state"]
    )
    
    # 初始化会话状态
    init_session_state()
    
    # 渲染侧边栏
    render_sidebar()
    
    # 根据当前页面渲染内容
    current_page = st.session_state.current_page
    
    if current_page == "登录":
        render_login_page()
    elif current_page == "主功能":
        render_main_function_page()
    elif current_page == "批量处理":
        render_batch_processing_page()
    elif current_page == "使用说明":
        render_help_page()
    elif current_page == "用户管理":
        render_user_management_page()
    elif current_page == "系统日志":
        render_logs_page()
    else:
        render_main_function_page()


if __name__ == "__main__":
    main()
