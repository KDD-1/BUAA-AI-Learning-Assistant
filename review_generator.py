"""
复习提纲生成模块
===============
调用 DeepSeek API 自动生成课程复习提纲。
根据课程名称和章节列表，生成包含重点概念、核心知识点、
常见考点和学习建议的系统化复习资料。

核心类：
    ReviewGenerator —— 复习提纲生成器

使用方法：
    from ai_client import AIClient
    from review_generator import ReviewGenerator

    client = AIClient()
    gen = ReviewGenerator(client)
    outline = gen.generate("人工智能导论")
"""

from config import SYSTEM_PROMPT_REVIEW, BUAA_AI_CHAPTERS, PRESET_COURSES


class ReviewGenerator:
    """复习提纲生成器 —— 为指定课程生成结构化复习提纲。

    提纲四大模块（每章）：
        1. 📌 重点概念 —— 核心术语及定义
        2. 📖 核心知识点 —— 详细的知识点说明
        3. 🎯 常见考点 —— 典型考查方式
        4. 💡 学习建议 —— 学习方法指导

    Attributes:
        ai_client: AIClient 实例，用于 API 调用
    """

    def __init__(self, ai_client):
        """初始化复习提纲生成器。

        Args:
            ai_client: 已配置好的 AIClient 实例
        """
        self.ai_client = ai_client

    def generate(self, course_name, chapters=None):
        """生成课程复习提纲 —— 主入口方法。

        Args:
            course_name: 课程名称（如 "人工智能导论"）
            chapters: 可选的自定义章节列表，默认使用 BUAA_AI_CHAPTERS

        Returns:
            str: 格式化后的完整复习提纲文本

        Raises:
            ValueError: 课程名称为空时抛出
            ConnectionError: 网络连接失败
            Exception: API 调用错误
        """
        # ---- 参数校验 ----
        if not course_name or not course_name.strip():
            raise ValueError("请输入有效的课程名称。")

        course_name = course_name.strip()

        # 默认使用北航课程章节
        if chapters is None:
            chapters = BUAA_AI_CHAPTERS

        # ---- 构建提示词 ----
        prompt = self._build_prompt(course_name, chapters)

        # ---- 调用 API ----
        try:
            result = self.ai_client.chat_once(
                user_message=prompt,
                system_prompt=SYSTEM_PROMPT_REVIEW,
            )
            return result
        except (ValueError, ConnectionError):
            raise
        except Exception as e:
            raise Exception(f"复习提纲生成遇到问题：{str(e)}")

    def _build_prompt(self, course_name, chapters):
        """构造发送给 AI 的复习提纲生成指令。

        Args:
            course_name: 课程名称
            chapters: 章节列表（含描述）

        Returns:
            str: 构造好的完整提示词
        """
        # 编号章节
        chapter_lines = []
        for i, ch in enumerate(chapters, 1):
            chapter_lines.append(f"  {i}. {ch}")

        chapter_text = "\n".join(chapter_lines)

        prompt = f"""请为《{course_name}》课程生成一份完整、详细的复习提纲。

本课程的章节结构如下：
{chapter_text}

请为以上每一章生成复习内容，每章必须包含以下四个部分：
1. 📌 重点概念 —— 列出本章最重要的概念并给出清晰定义
2. 📖 核心知识点 —— 详细阐述本章的核心知识点（含原理、公式、应用）
3. 🎯 常见考点 —— 说明本章在考试中常见的考查角度和题型
4. 💡 学习建议 —— 针对本章特点给出具体的学习和复习方法

整体要求：
- 内容充实、系统全面，适合期末复习使用
- 概念解释准确，知识点覆盖无遗漏
- 重点突出、层次分明、便于记忆
- 使用中文，语言清晰专业"""

        return prompt

    @staticmethod
    def get_preset_courses():
        """返回预设课程列表（供 GUI 下拉选择）。

        Returns:
            list[str]: 预设课程名称列表
        """
        return list(PRESET_COURSES)
