"""
AI客户端模块
============
封装 DeepSeek API（OpenAI 兼容接口）调用，提供统一的聊天接口。
支持多轮对话（维护历史记录）、单次问答、历史管理和异常处理。

核心类：
    AIClient —— DeepSeek API 客户端

使用方法：
    from ai_client import AIClient

    client = AIClient()
    reply = client.chat("什么是A*算法？")   # 多轮对话
    reply = client.chat_once("生成5道选择题")  # 单次问答（不记历史）
    client.clear_history()                    # 清空对话历史
"""

from openai import OpenAI
from config import (
    API_KEY, BASE_URL, MODEL_NAME,
    MAX_TOKENS, TEMPERATURE, SYSTEM_PROMPT_CHAT,
)


class AIClient:
    """DeepSeek API 客户端类。

    职责：
        - 管理与 DeepSeek API 的连接
        - 维护多轮对话的完整历史
        - 提供 chat()（多轮）和 chat_once()（单次）两种调用方式
        - 统一处理各类 API 异常并转换为中文提示

    Attributes:
        chat_history: 对话历史列表，每个元素为 {"role": ..., "content": ...}
        system_prompt: 当前使用的系统提示词
    """

    def __init__(self, api_key=None, base_url=None, model=None):
        """初始化 AI 客户端。

        Args:
            api_key: DeepSeek API 密钥，不传则从 config.py 读取
            base_url: API 基础地址，不传则使用默认 DeepSeek 地址
            model: 模型标识，不传则使用默认 deepseek-chat
        """
        self.api_key = api_key if api_key else API_KEY
        self.base_url = base_url if base_url else BASE_URL
        self.model = model if model else MODEL_NAME

        # 创建 OpenAI 兼容客户端实例
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
        )

        # 对话历史 —— 仅 chat() 方法使用，chat_once() 不记录
        self.chat_history = []

        # 当前生效的系统提示词
        self.system_prompt = SYSTEM_PROMPT_CHAT

    # ==================== 提示词管理 ====================

    def set_system_prompt(self, prompt):
        """设置当前系统提示词（用于切换功能模式）。

        Args:
            prompt: 新的系统提示词文本
        """
        self.system_prompt = prompt

    def reset_system_prompt(self):
        """将系统提示词重置为默认的课程问答模式。"""
        self.system_prompt = SYSTEM_PROMPT_CHAT

    # ==================== API Key 校验 ====================

    def _validate_api_key(self):
        """检查 API Key 是否已配置。

        Raises:
            ValueError: API Key 为占位符或空值时抛出，附带配置指引
        """
        if not self.api_key or self.api_key == "sk-your-deepseek-api-key-here":
            raise ValueError(
                "⚠️ 请先配置 DeepSeek API Key！\n\n"
                "📌 配置方法（任选其一）：\n"
                "   1. 编辑 config.py，将 API_KEY 替换为您的真实 Key\n"
                "   2. 设置环境变量：set DEEPSEEK_API_KEY=your-key\n\n"
                "🔗 获取 API Key：https://platform.deepseek.com/api_keys\n"
                "💰 新用户通常有免费额度"
            )

    # ==================== 异常转换 ====================

    def _translate_error(self, error_msg):
        """将 API / 网络异常转换为带中文说明的异常。

        Args:
            error_msg: 原始错误消息字符串

        Raises:
            ConnectionError: 网络相关错误
            ValueError: 认证相关错误
            Exception: 其他错误
        """
        msg_lower = error_msg.lower()
        if "connection" in msg_lower or "connect" in msg_lower or "timeout" in msg_lower:
            raise ConnectionError(
                "🌐 网络连接失败，请检查：\n"
                "   • 网络是否正常连接\n"
                "   • 是否需要配置代理\n"
                f"\n原始错误：{error_msg}"
            )
        elif "api_key" in msg_lower or "authentication" in msg_lower or "unauthorized" in msg_lower:
            raise ValueError(
                "🔑 API Key 无效或已过期，请检查：\n"
                "   • config.py 中的 API_KEY 是否正确\n"
                "   • API Key 是否还有余额\n"
                f"\n原始错误：{error_msg}"
            )
        elif "rate" in msg_lower or "quota" in msg_lower:
            raise Exception(
                "⏳ API 请求频率过高或配额不足，请稍后重试。\n"
                f"原始错误：{error_msg}"
            )
        else:
            raise Exception(f"❌ API 调用失败：{error_msg}")

    # ==================== 核心 API 调用 ====================

    def _call_api(self, messages):
        """执行单次 API 调用的底层方法。

        Args:
            messages: 完整的消息列表（含 system prompt）

        Returns:
            str: 模型回复文本

        Raises:
            ValueError / ConnectionError / Exception: 各类异常
        """
        self._validate_api_key()
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=TEMPERATURE,
                max_tokens=MAX_TOKENS,
            )
            return response.choices[0].message.content
        except Exception as e:
            self._translate_error(str(e))

    # ==================== 多轮对话 ====================

    def chat(self, user_message):
        """发送消息并获取回复 —— 多轮对话模式。
        自动将本轮用户消息和助手回复追加到对话历史中。

        Args:
            user_message: 用户输入的问题文本

        Returns:
            str: AI 助手的回复文本
        """
        # 将用户消息加入历史
        self.chat_history.append({"role": "user", "content": user_message})

        # 构建完整消息列表：系统提示 + 完整历史
        messages = [{"role": "system", "content": self.system_prompt}]
        messages.extend(self.chat_history)

        try:
            assistant_reply = self._call_api(messages)
            # 将助手回复加入历史
            self.chat_history.append({"role": "assistant", "content": assistant_reply})
            return assistant_reply
        except Exception:
            # 调用失败时回滚用户消息（保持历史干净）
            self.chat_history.pop()
            raise

    # ==================== 单次问答（不记历史） ====================

    def chat_once(self, user_message, system_prompt=None):
        """发送消息并获取回复 —— 单次问答模式。
        不保存到对话历史，适用于复习提纲生成、出题、知识点总结等场景。

        Args:
            user_message: 用户输入的消息文本
            system_prompt: 可选的系统提示词，不传则使用当前提示词

        Returns:
            str: AI 回复文本
        """
        prompt = system_prompt if system_prompt else self.system_prompt
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": user_message},
        ]
        return self._call_api(messages)

    # ==================== 历史管理 ====================

    def get_history(self):
        """获取完整对话历史的副本。

        Returns:
            list[dict]: 对话历史列表
        """
        return self.chat_history.copy()

    def clear_history(self):
        """清空对话历史，开始新的对话。"""
        self.chat_history.clear()

    def get_history_text(self):
        """以可读文本格式返回对话历史，供 GUI 显示。

        Returns:
            str: 格式化的对话文本，无人发言时返回空字符串
        """
        if not self.chat_history:
            return ""

        lines = []
        for msg in self.chat_history:
            if msg["role"] == "user":
                lines.append(f"🧑 你：\n{msg['content']}\n")
            elif msg["role"] == "assistant":
                lines.append(f"🤖 AI助手：\n{msg['content']}\n")
            lines.append("─" * 60 + "\n")
        return "".join(lines)
