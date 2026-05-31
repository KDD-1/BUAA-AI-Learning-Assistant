"""
GUI 图形界面模块
================
基于 Tkinter / ttk 构建的北航 AI 学习助手图形用户界面。

布局结构：
    +--------------------------------------------------+
    |  📚 北航 AI 学习助手                              |
    +-----------+--------------------------------------+
    | 功能导航   |                                      |
    |           |     内容显示区域                       |
    | [课程问答] |     （滚动文本框）                    |
    | [生成提纲] |                                      |
    | [自动出题] |                                      |
    | [知识总结] |                                      |
    |           |                                      |
    | [清空对话] |                                      |
    +-----------+--------------------------------------+
    |           |     控制区域（随功能模式动态切换）      |
    +-----------+--------------------------------------+

核心类：
    BUAAAssistantApp —— 主 GUI 应用程序类

功能模式：
    1. chat    —— 课程问答（多轮对话）
    2. review  —— 生成复习提纲
    3. quiz    —— 自动出题
    4. summary —— 知识点总结

异步处理：
    所有 API 调用均在后台线程执行，不阻塞界面；
    通过队列将结果传回主线程更新 GUI。
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import threading
import queue
import sys
import os

# 将项目根目录加入 Python 路径，确保模块导入正确
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import (
    SYSTEM_PROMPT_CHAT, SYSTEM_PROMPT_REVIEW,
    SYSTEM_PROMPT_QUIZ, SYSTEM_PROMPT_SUMMARY,
    BUAA_AI_CHAPTERS,
)
from ai_client import AIClient
from question_generator import QuestionGenerator
from review_generator import ReviewGenerator


# ==================== 主应用程序类 ====================

class BUAAAssistantApp:
    """北航 AI 学习助手主 GUI 应用。

    负责：
        - 构建和管理所有 GUI 组件
        - 响应用户操作，切换功能模式
        - 异步调用 AI 接口并更新界面
        - 统一处理异常并以弹窗提示

    Attributes:
        root: Tkinter 根窗口
        current_mode: 当前功能模式标识
        ai_client: AI 客户端实例
        question_gen: 题目生成器实例
        review_gen: 复习提纲生成器实例
        result_queue: 后台线程结果队列
    """

    def __init__(self, root):
        """初始化应用程序 —— 创建 AI 客户端、构建界面、启动队列监听。

        Args:
            root: Tkinter 根窗口对象
        """
        self.root = root
        self.root.title("📚 北航 AI 学习助手 —— 人工智能导论")
        self.root.geometry("1050x720")
        self.root.minsize(900, 600)

        # ---- 初始化业务组件 ----
        self.ai_client = AIClient()
        self.question_gen = QuestionGenerator(self.ai_client)
        self.review_gen = ReviewGenerator(self.ai_client)

        # ---- 后台线程通信队列 ----
        self.result_queue = queue.Queue()

        # ---- 当前功能模式 ----
        self.current_mode = "chat"  # chat | review | quiz | summary

        # ---- 各模式的内容缓存（切换模式时保存/恢复显示内容）----
        self._cache = {
            "chat": "",
            "review": "",
            "quiz": "",
            "summary": "",
        }

        # ---- 构建界面 ----
        self._setup_styles()
        self._create_widgets()
        self._switch_mode("chat")  # 默认进入课程问答模式

        # ---- 启动队列轮询 ----
        self._poll_queue()

        # ---- 绑定快捷键 ----
        self.root.bind("<Return>", self._on_enter_key)
        self.root.bind("<Escape>", self._on_escape_key)

        # ---- 窗口关闭事件 ----
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ==================== 样式配置 ====================

    def _setup_styles(self):
        """配置 ttk 样式 —— 自定义颜色、字体和组件外观。"""
        style = ttk.Style()
        # 使用 clam 主题（跨平台外观较一致）
        available = style.theme_names()
        if "clam" in available:
            style.theme_use("clam")

        # 通用字体
        self.FONT_TITLE = ("微软雅黑", 16, "bold")
        self.FONT_HEADING = ("微软雅黑", 12, "bold")
        self.FONT_NORMAL = ("微软雅黑", 10)
        self.FONT_SMALL = ("微软雅黑", 9)
        self.FONT_BUTTON = ("微软雅黑", 11)

        # 配色方案
        self.COLOR_BG = "#f5f6fa"           # 主背景
        self.COLOR_SIDEBAR = "#2c3e50"      # 侧边栏背景
        self.COLOR_SIDEBAR_TEXT = "#ecf0f1" # 侧边栏文字
        self.COLOR_ACCENT = "#3498db"       # 强调色（蓝色）
        self.COLOR_ACCENT_HOVER = "#2980b9" # 强调色（深）
        self.COLOR_DISPLAY_BG = "#ffffff"   # 显示区域背景
        self.COLOR_INPUT_BG = "#ffffff"     # 输入区域背景

        # 自定义侧边栏按钮样式
        style.configure(
            "Sidebar.TButton",
            font=self.FONT_BUTTON,
            background=self.COLOR_SIDEBAR,
            foreground=self.COLOR_SIDEBAR_TEXT,
            padding=(15, 12),
            borderwidth=0,
            anchor="center",
        )
        style.map(
            "Sidebar.TButton",
            background=[("active", self.COLOR_ACCENT)],
            foreground=[("active", "#ffffff")],
        )

        # 当前选中模式按钮样式
        style.configure(
            "Active.TButton",
            font=self.FONT_BUTTON,
            background=self.COLOR_ACCENT,
            foreground="#ffffff",
            padding=(15, 12),
            borderwidth=0,
            anchor="center",
        )

        # 清空按钮样式
        style.configure(
            "Clear.TButton",
            font=self.FONT_SMALL,
            padding=(10, 8),
        )

        # 发送按钮样式
        style.configure(
            "Send.TButton",
            font=self.FONT_BUTTON,
            padding=(20, 6),
        )

        # 标签样式
        style.configure("Title.TLabel", font=self.FONT_TITLE, background=self.COLOR_BG)
        style.configure("Heading.TLabel", font=self.FONT_HEADING, background=self.COLOR_BG)
        style.configure("Normal.TLabel", font=self.FONT_NORMAL, background=self.COLOR_BG)

        self.root.configure(bg=self.COLOR_BG)

    # ==================== 界面构建 ====================

    def _create_widgets(self):
        """创建所有 GUI 组件 —— 主容器、侧边栏、显示区、控制区。"""
        # ---- 根窗口网格配置 ----
        self.root.grid_rowconfigure(0, weight=1)  # 主内容行可伸展
        self.root.grid_columnconfigure(1, weight=1)  # 右侧内容列可伸展

        # ---- 创建三大区域 ----
        self._create_sidebar()
        self._create_main_area()

    def _create_sidebar(self):
        """创建左侧功能导航栏。"""
        # 侧边栏容器
        sidebar = tk.Frame(
            self.root,
            bg=self.COLOR_SIDEBAR,
            width=170,
        )
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)  # 固定宽度

        # ---- 顶部标题 ----
        title_frame = tk.Frame(sidebar, bg=self.COLOR_SIDEBAR)
        title_frame.pack(fill="x", pady=(20, 10))
        tk.Label(
            title_frame,
            text="🎓 功能导航",
            font=("微软雅黑", 13, "bold"),
            bg=self.COLOR_SIDEBAR,
            fg=self.COLOR_SIDEBAR_TEXT,
        ).pack()

        # 分隔线
        ttk.Separator(sidebar, orient="horizontal").pack(fill="x", padx=15, pady=8)

        # ---- 功能按钮 ----
        self._btn_chat = tk.Button(
            sidebar,
            text="💬  课程问答",
            font=self.FONT_BUTTON,
            bg=self.COLOR_SIDEBAR,
            fg=self.COLOR_SIDEBAR_TEXT,
            activebackground=self.COLOR_ACCENT,
            activeforeground="#ffffff",
            bd=0,
            cursor="hand2",
            padx=15, pady=12,
            anchor="w",
            command=lambda: self._switch_mode("chat"),
        )
        self._btn_chat.pack(fill="x", padx=8, pady=3)

        self._btn_review = tk.Button(
            sidebar,
            text="📋  生成提纲",
            font=self.FONT_BUTTON,
            bg=self.COLOR_SIDEBAR,
            fg=self.COLOR_SIDEBAR_TEXT,
            activebackground=self.COLOR_ACCENT,
            activeforeground="#ffffff",
            bd=0,
            cursor="hand2",
            padx=15, pady=12,
            anchor="w",
            command=lambda: self._switch_mode("review"),
        )
        self._btn_review.pack(fill="x", padx=8, pady=3)

        self._btn_quiz = tk.Button(
            sidebar,
            text="📝  自动出题",
            font=self.FONT_BUTTON,
            bg=self.COLOR_SIDEBAR,
            fg=self.COLOR_SIDEBAR_TEXT,
            activebackground=self.COLOR_ACCENT,
            activeforeground="#ffffff",
            bd=0,
            cursor="hand2",
            padx=15, pady=12,
            anchor="w",
            command=lambda: self._switch_mode("quiz"),
        )
        self._btn_quiz.pack(fill="x", padx=8, pady=3)

        self._btn_summary = tk.Button(
            sidebar,
            text="📖  知识总结",
            font=self.FONT_BUTTON,
            bg=self.COLOR_SIDEBAR,
            fg=self.COLOR_SIDEBAR_TEXT,
            activebackground=self.COLOR_ACCENT,
            activeforeground="#ffffff",
            bd=0,
            cursor="hand2",
            padx=15, pady=12,
            anchor="w",
            command=lambda: self._switch_mode("summary"),
        )
        self._btn_summary.pack(fill="x", padx=8, pady=3)

        # ---- 弹簧 + 清空对话按钮 ----
        tk.Frame(sidebar, bg=self.COLOR_SIDEBAR).pack(fill="both", expand=True)

        ttk.Separator(sidebar, orient="horizontal").pack(fill="x", padx=15, pady=5)

        tk.Button(
            sidebar,
            text="🗑  清空对话",
            font=self.FONT_BUTTON,
            bg="#c0392b",
            fg="#ffffff",
            activebackground="#e74c3c",
            activeforeground="#ffffff",
            bd=0,
            cursor="hand2",
            padx=15, pady=10,
            anchor="w",
            command=self._clear_chat,
        ).pack(fill="x", padx=8, pady=(3, 15))

        # 保存侧边栏所有按钮引用，方便切换高亮
        self._sidebar_buttons = [
            self._btn_chat, self._btn_review,
            self._btn_quiz, self._btn_summary,
        ]

    def _create_main_area(self):
        """创建右侧主内容区域 —— 包含标题栏、显示区和控制区。"""
        main_frame = tk.Frame(self.root, bg=self.COLOR_BG)
        main_frame.grid(row=0, column=1, sticky="nsew")
        main_frame.grid_rowconfigure(1, weight=1)  # 显示区可伸展
        main_frame.grid_columnconfigure(0, weight=1)

        # ---- 顶部标题栏 ----
        self._mode_title_var = tk.StringVar(value="💬 课程问答")
        title_bar = tk.Frame(main_frame, bg=self.COLOR_BG)
        title_bar.grid(row=0, column=0, sticky="ew", padx=15, pady=(12, 5))
        tk.Label(
            title_bar,
            textvariable=self._mode_title_var,
            font=self.FONT_TITLE,
            bg=self.COLOR_BG,
            fg="#2c3e50",
        ).pack(side="left")
        # 状态指示器
        self._status_var = tk.StringVar(value="✅ 就绪")
        tk.Label(
            title_bar,
            textvariable=self._status_var,
            font=self.FONT_SMALL,
            bg=self.COLOR_BG,
            fg="#7f8c8d",
        ).pack(side="right")

        # ---- 内容显示区 ----
        display_frame = tk.Frame(main_frame, bg=self.COLOR_DISPLAY_BG, bd=1, relief="solid")
        display_frame.grid(row=1, column=0, sticky="nsew", padx=15, pady=(2, 0))
        display_frame.grid_rowconfigure(0, weight=1)
        display_frame.grid_columnconfigure(0, weight=1)

        self.display_text = tk.Text(
            display_frame,
            font=("微软雅黑", 11),
            bg=self.COLOR_DISPLAY_BG,
            fg="#2c3e50",
            wrap="word",
            padx=18,
            pady=15,
            spacing1=3,
            spacing2=2,
            spacing3=3,
            relief="flat",
            borderwidth=0,
            state="disabled",
        )
        self.display_text.grid(row=0, column=0, sticky="nsew")

        # 垂直滚动条
        display_scroll = ttk.Scrollbar(display_frame, orient="vertical", command=self.display_text.yview)
        display_scroll.grid(row=0, column=1, sticky="ns")
        self.display_text.configure(yscrollcommand=display_scroll.set)

        # ---- 底部控制区（动态内容）----
        self._control_frame = tk.Frame(main_frame, bg=self.COLOR_BG, height=70)
        self._control_frame.grid(row=2, column=0, sticky="ew", padx=15, pady=(8, 12))
        self._control_frame.grid_propagate(False)

    # ==================== 模式切换 ====================

    def _switch_mode(self, mode):
        """切换到指定功能模式 —— 保存当前内容、更新界面、恢复目标模式内容。

        Args:
            mode: 目标模式标识（"chat" / "review" / "quiz" / "summary"）
        """
        if mode == self.current_mode:
            return

        # 1. 保存当前显示内容到缓存
        self._cache[self.current_mode] = self._get_display_content()

        # 2. 切换模式
        self.current_mode = mode

        # 3. 更新侧边栏按钮高亮
        mode_to_btn = {
            "chat": self._btn_chat,
            "review": self._btn_review,
            "quiz": self._btn_quiz,
            "summary": self._btn_summary,
        }
        for m, btn in mode_to_btn.items():
            if m == mode:
                btn.configure(
                    bg=self.COLOR_ACCENT,
                    fg="#ffffff",
                )
            else:
                btn.configure(
                    bg=self.COLOR_SIDEBAR,
                    fg=self.COLOR_SIDEBAR_TEXT,
                )

        # 4. 更新标题
        mode_titles = {
            "chat": "💬 课程问答",
            "review": "📋 生成复习提纲",
            "quiz": "📝 自动出题",
            "summary": "📖 知识点总结",
        }
        self._mode_title_var.set(mode_titles.get(mode, ""))

        # 5. 恢复该模式的内容
        self._set_display_content(self._cache.get(mode, ""))

        # 6. 重建底部控制区
        self._rebuild_control_area()

    def _rebuild_control_area(self):
        """清空并重建底部控制区域（根据当前模式显示不同控件）。"""
        # 清空旧控件
        for w in self._control_frame.winfo_children():
            w.destroy()

        if self.current_mode == "chat":
            self._build_chat_controls()
        elif self.current_mode == "review":
            self._build_review_controls()
        elif self.current_mode == "quiz":
            self._build_quiz_controls()
        elif self.current_mode == "summary":
            self._build_summary_controls()

    # ==================== 各模式控件 ====================

    def _build_chat_controls(self):
        """构建课程问答模式的控制区 —— 输入框 + 发送按钮 + 清空按钮。"""
        ctrl = self._control_frame

        # 输入框
        self._chat_entry = tk.Entry(
            ctrl,
            font=("微软雅黑", 12),
            bg=self.COLOR_INPUT_BG,
            fg="#2c3e50",
            relief="solid",
            bd=1,
        )
        self._chat_entry.pack(side="left", fill="both", expand=True, padx=(0, 10), ipady=4)
        self._chat_entry.focus_set()

        # 提示文本
        self._chat_entry.insert(0, "在这里输入你的问题...")
        self._chat_entry.bind("<FocusIn>", self._on_entry_focus_in)
        self._chat_entry.bind("<FocusOut>", self._on_entry_focus_out)

        # 发送按钮
        tk.Button(
            ctrl,
            text="🚀  发送",
            font=self.FONT_BUTTON,
            bg=self.COLOR_ACCENT,
            fg="#ffffff",
            activebackground=self.COLOR_ACCENT_HOVER,
            activeforeground="#ffffff",
            bd=0,
            padx=22, pady=8,
            cursor="hand2",
            command=self._on_send_chat,
        ).pack(side="left", padx=(0, 8))

        # 清空按钮
        tk.Button(
            ctrl,
            text="🗑  清空",
            font=self.FONT_BUTTON,
            bg="#95a5a6",
            fg="#ffffff",
            activebackground="#7f8c8d",
            activeforeground="#ffffff",
            bd=0,
            padx=18, pady=8,
            cursor="hand2",
            command=self._clear_chat,
        ).pack(side="left")

    def _build_review_controls(self):
        """构建生成提纲模式的控制区 —— 课程选择 + 生成按钮。"""
        ctrl = self._control_frame

        tk.Label(
            ctrl, text="📚 课程名称：",
            font=self.FONT_NORMAL, bg=self.COLOR_BG,
        ).pack(side="left", padx=(0, 8))

        # 课程名称下拉框
        self._review_combo = ttk.Combobox(
            ctrl,
            font=self.FONT_NORMAL,
            values=ReviewGenerator.get_preset_courses(),
            width=22,
        )
        self._review_combo.set("人工智能导论")
        self._review_combo.pack(side="left", padx=(0, 12), ipady=2)

        # 生成按钮
        tk.Button(
            ctrl,
            text="📋  生成复习提纲",
            font=self.FONT_BUTTON,
            bg=self.COLOR_ACCENT,
            fg="#ffffff",
            activebackground=self.COLOR_ACCENT_HOVER,
            activeforeground="#ffffff",
            bd=0,
            padx=18, pady=8,
            cursor="hand2",
            command=self._on_generate_review,
        ).pack(side="left")

    def _build_quiz_controls(self):
        """构建自动出题模式的控制区 —— 题型选择 + 数量选择 + 生成按钮。"""
        ctrl = self._control_frame

        # 题型标签
        tk.Label(
            ctrl, text="📝 题型：",
            font=self.FONT_NORMAL, bg=self.COLOR_BG,
        ).pack(side="left", padx=(0, 6))

        # 题型下拉
        self._quiz_type_var = tk.StringVar(value="选择题")
        quiz_types = QuestionGenerator.get_supported_types()
        self._quiz_type_combo = ttk.Combobox(
            ctrl,
            font=self.FONT_NORMAL,
            textvariable=self._quiz_type_var,
            values=quiz_types,
            state="readonly",
            width=10,
        )
        self._quiz_type_combo.pack(side="left", padx=(0, 16), ipady=2)

        # 数量标签
        tk.Label(
            ctrl, text="🔢 数量：",
            font=self.FONT_NORMAL, bg=self.COLOR_BG,
        ).pack(side="left", padx=(0, 6))

        # 数量选择
        self._quiz_count_var = tk.IntVar(value=5)
        ttk.Spinbox(
            ctrl,
            from_=1, to=20,
            textvariable=self._quiz_count_var,
            font=self.FONT_NORMAL,
            width=5,
        ).pack(side="left", padx=(0, 16))

        # 生成按钮
        tk.Button(
            ctrl,
            text="📝  生成题目",
            font=self.FONT_BUTTON,
            bg=self.COLOR_ACCENT,
            fg="#ffffff",
            activebackground=self.COLOR_ACCENT_HOVER,
            activeforeground="#ffffff",
            bd=0,
            padx=18, pady=8,
            cursor="hand2",
            command=self._on_generate_quiz,
        ).pack(side="left")

    def _build_summary_controls(self):
        """构建知识总结模式的控制区 —— 知识点输入 + 生成按钮。"""
        ctrl = self._control_frame

        tk.Label(
            ctrl, text="🔍 知识点：",
            font=self.FONT_NORMAL, bg=self.COLOR_BG,
        ).pack(side="left", padx=(0, 8))

        # 知识点输入框
        self._summary_entry = tk.Entry(
            ctrl,
            font=("微软雅黑", 12),
            bg=self.COLOR_INPUT_BG,
            fg="#2c3e50",
            relief="solid",
            bd=1,
            width=35,
        )
        self._summary_entry.pack(side="left", fill="x", expand=True, padx=(0, 12), ipady=4)
        self._summary_entry.insert(0, "神经网络")
        self._summary_entry.bind("<Return>", lambda e: self._on_generate_summary())

        # 生成按钮
        tk.Button(
            ctrl,
            text="📖  生成总结",
            font=self.FONT_BUTTON,
            bg=self.COLOR_ACCENT,
            fg="#ffffff",
            activebackground=self.COLOR_ACCENT_HOVER,
            activeforeground="#ffffff",
            bd=0,
            padx=18, pady=8,
            cursor="hand2",
            command=self._on_generate_summary,
        ).pack(side="left")

    # ==================== 显示区操作 ====================

    def _get_display_content(self):
        """获取当前显示区的全部文本内容。

        Returns:
            str: 显示区文本
        """
        self.display_text.configure(state="normal")
        content = self.display_text.get("1.0", "end-1c")
        self.display_text.configure(state="disabled")
        return content

    def _set_display_content(self, text):
        """设置显示区的文本内容（替换全部内容）。

        Args:
            text: 要显示的文本，空字符串则清空
        """
        self.display_text.configure(state="normal")
        self.display_text.delete("1.0", "end")
        if text:
            self.display_text.insert("end", text)
        self.display_text.configure(state="disabled")
        self._scroll_to_bottom()

    def _append_to_display(self, text):
        """在显示区末尾追加文本。

        Args:
            text: 要追加的文本
        """
        self.display_text.configure(state="normal")
        self.display_text.insert("end", text)
        self.display_text.configure(state="disabled")
        self._scroll_to_bottom()

    def _scroll_to_bottom(self):
        """将显示区滚动到最底部。"""
        self.display_text.see("end")

    # ==================== 业务事件处理 ====================

    def _on_send_chat(self):
        """课程问答 —— 发送消息。"""
        user_input = self._get_chat_input()
        if not user_input:
            messagebox.showwarning("提示", "请输入您的问题。")
            return

        # 在显示区追加用户消息
        self._append_to_display(f"\n🧑 你：\n{user_input}\n\n🤖 AI助手：\n")
        self._set_status("⏳ AI 正在思考...")

        # 清空输入框
        self._chat_entry.delete(0, "end")

        # 异步调用 AI
        self._run_async(
            target=lambda: self.ai_client.chat(user_input),
            on_done=self._on_chat_response,
        )

    def _on_chat_response(self, result, error):
        """处理课程问答的 AI 回复。

        Args:
            result: 成功时的回复文本
            error: 失败时的错误消息
        """
        if error:
            self._show_error("课程问答失败", error)
            self._set_status("❌ 出错")
            return

        self._append_to_display(f"{result}\n{'─' * 60}\n")
        self._set_status("✅ 就绪")
        # 更新缓存
        self._cache["chat"] = self._get_display_content()

    def _on_generate_review(self):
        """生成复习提纲。"""
        course_name = self._review_combo.get().strip()
        if not course_name:
            messagebox.showwarning("提示", "请输入或选择课程名称。")
            return

        self._set_display_content(f"⏳ 正在为《{course_name}》生成复习提纲，请稍候...\n")
        self._set_status("⏳ 正在生成...")

        self._run_async(
            target=lambda: self.review_gen.generate(course_name),
            on_done=self._on_review_response,
        )

    def _on_review_response(self, result, error):
        """处理复习提纲生成结果。

        Args:
            result: 成功时的提纲文本
            error: 失败时的错误消息
        """
        if error:
            self._show_error("生成提纲失败", error)
            self._set_status("❌ 出错")
            return

        self._set_display_content(result)
        self._set_status("✅ 提纲生成完成")
        self._cache["review"] = result

    def _on_generate_quiz(self):
        """自动出题。"""
        question_type = self._quiz_type_var.get()
        try:
            count = self._quiz_count_var.get()
        except Exception:
            count = 5

        if count < 1 or count > 20:
            messagebox.showwarning("提示", "题目数量应为 1~20 之间。")
            return

        self._set_display_content(
            f"⏳ 正在生成 {count} 道{question_type}，请稍候...\n"
        )
        self._set_status("⏳ 正在出题...")

        self._run_async(
            target=lambda: self.question_gen.generate(question_type, count),
            on_done=self._on_quiz_response,
        )

    def _on_quiz_response(self, result, error):
        """处理出题结果。

        Args:
            result: 成功时的题目文本
            error: 失败时的错误消息
        """
        if error:
            self._show_error("出题失败", error)
            self._set_status("❌ 出错")
            return

        self._set_display_content(result)
        self._set_status("✅ 题目生成完成")
        self._cache["quiz"] = result

    def _on_generate_summary(self):
        """知识点总结。"""
        topic = self._summary_entry.get().strip()
        if not topic:
            messagebox.showwarning("提示", "请输入要总结的知识点。")
            return

        self._set_display_content(f"⏳ 正在为「{topic}」生成知识点总结，请稍候...\n")
        self._set_status("⏳ 正在生成...")

        self._run_async(
            target=lambda: self.ai_client.chat_once(
                f"请对「{topic}」这个知识点进行全面总结。",
                system_prompt=SYSTEM_PROMPT_SUMMARY,
            ),
            on_done=self._on_summary_response,
        )

    def _on_summary_response(self, result, error):
        """处理知识总结结果。

        Args:
            result: 成功时的总结文本
            error: 失败时的错误消息
        """
        if error:
            self._show_error("知识总结失败", error)
            self._set_status("❌ 出错")
            return

        self._set_display_content(result)
        self._set_status("✅ 知识总结完成")
        self._cache["summary"] = result

    def _clear_chat(self):
        """清空对话历史和当前显示内容。"""
        self.ai_client.clear_history()
        self._set_display_content("")
        self._cache["chat"] = ""
        if self.current_mode == "chat":
            self._set_status("✅ 对话已清空")
            # 显示欢迎信息
            self._append_to_display(
                "👋 欢迎使用北航 AI 学习助手！\n\n"
                "我是你的《人工智能导论》课程学习伙伴。\n"
                "你可以在下方输入任何课程相关问题，我会尽力为你解答。\n\n"
                "💡 提示：\n"
                "  • 点击左侧「生成提纲」生成复习资料\n"
                "  • 点击左侧「自动出题」练习课程题目\n"
                "  • 点击左侧「知识总结」获取知识点整理\n"
                "─" * 60 + "\n"
            )
        else:
            self._switch_mode("chat")

    # ==================== 异步任务调度 ====================

    def _run_async(self, target, on_done):
        """在后台线程中执行耗时操作（API 调用），完成后在主线程回调。

        Args:
            target: 无参数的可调用对象，在后台线程中执行
            on_done: 回调函数，签名为 on_done(result, error)
                     成功时 error=None，失败时 result=None
        """
        def worker():
            try:
                result = target()
                self.result_queue.put((on_done, result, None))
            except Exception as e:
                self.result_queue.put((on_done, None, str(e)))

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()

    def _poll_queue(self):
        """定时轮询结果队列，在主线程中执行回调以更新 GUI。"""
        try:
            while True:
                callback, result, error = self.result_queue.get_nowait()
                callback(result, error)
        except queue.Empty:
            pass
        # 每 100ms 轮询一次
        self.root.after(100, self._poll_queue)

    # ==================== 键盘快捷键 ====================

    def _on_enter_key(self, event):
        """回车键响应 —— 课程问答模式下发送消息。"""
        if self.current_mode == "chat":
            # 检查焦点是否在输入框上
            if hasattr(self, '_chat_entry') and str(self.root.focus_get()) == str(self._chat_entry):
                self._on_send_chat()

    def _on_escape_key(self, event):
        """ESC 键响应 —— 清空当前输入。"""
        if self.current_mode == "chat" and hasattr(self, '_chat_entry'):
            self._chat_entry.delete(0, "end")

    # ==================== 输入框交互 ====================

    def _on_entry_focus_in(self, event):
        """输入框获得焦点时清除提示文本。"""
        if self._chat_entry.get() == "在这里输入你的问题...":
            self._chat_entry.delete(0, "end")
            self._chat_entry.configure(fg="#2c3e50")

    def _on_entry_focus_out(self, event):
        """输入框失去焦点时恢复提示文本。"""
        if not self._chat_entry.get():
            self._chat_entry.insert(0, "在这里输入你的问题...")
            self._chat_entry.configure(fg="#95a5a6")

    def _get_chat_input(self):
        """获取聊天输入框的有效内容。

        Returns:
            str: 用户输入，若为占位文本则返回空字符串
        """
        text = self._chat_entry.get().strip()
        if text == "在这里输入你的问题..." or not text:
            return ""
        return text

    # ==================== 辅助方法 ====================

    def _set_status(self, text):
        """更新状态栏文字。

        Args:
            text: 状态文字
        """
        self._status_var.set(text)

    def _show_error(self, title, message):
        """以弹窗形式显示错误信息。

        Args:
            title: 弹窗标题
            message: 错误详情
        """
        self.root.after(0, lambda: messagebox.showerror(title, message))

    def _on_close(self):
        """窗口关闭时的清理操作。"""
        try:
            self.ai_client.clear_history()
        except Exception:
            pass
        self.root.destroy()


# ==================== 应用入口 ====================

def run_app():
    """启动 GUI 应用程序。"""
    root = tk.Tk()
    app = BUAAAssistantApp(root)

    # 显示初始欢迎信息
    app._append_to_display(
        "👋 欢迎使用北航 AI 学习助手！\n\n"
        "我是你的《人工智能导论》课程学习伙伴。\n"
        "你可以在下方输入任何课程相关问题，我会尽力为你解答。\n\n"
        "💡 提示：\n"
        "  • 点击左侧「生成提纲」生成复习资料\n"
        "  • 点击左侧「自动出题」练习课程题目\n"
        "  • 点击左侧「知识总结」获取知识点整理\n"
        "─" * 60 + "\n"
    )

    root.mainloop()


if __name__ == "__main__":
    run_app()
