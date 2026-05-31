"""
自动出题模块
===========
调用 DeepSeek API 自动生成课程题目。
支持三种题型：选择题（4选项）、判断题、简答题。
用户可指定题目数量（1-20道）和知识点范围。

核心类：
    QuestionGenerator —— 题目生成器

使用方法：
    from ai_client import AIClient
    from question_generator import QuestionGenerator

    client = AIClient()
    gen = QuestionGenerator(client)
    questions = gen.generate("选择题", count=5, topic="搜索算法")
"""

from config import SYSTEM_PROMPT_QUIZ


class QuestionGenerator:
    """题目生成器 —— 调用 AI 生成指定类型和数量的课程题目。

    支持的题型：
        - 选择题（multiple_choice）：4个选项，含正确答案和解析
        - 判断题（true_false）：判断正误，含解析
        - 简答题（short_answer）：含参考答案和评分要点

    Attributes:
        ai_client: AIClient 实例，用于 API 调用
    """

    # 题型名称到内部标识的映射
    QUESTION_TYPES = {
        "选择题": "multiple_choice",
        "判断题": "true_false",
        "简答题": "short_answer",
    }

    def __init__(self, ai_client):
        """初始化题目生成器。

        Args:
            ai_client: 已配置好的 AIClient 实例
        """
        self.ai_client = ai_client

    def generate(self, question_type, count=5, topic=None):
        """生成题目 —— 主入口方法。

        Args:
            question_type: 题型名称，必须为 "选择题" / "判断题" / "简答题"
            count: 题目数量，范围 1~20，默认 5
            topic: 可选的知识点范围（如 "搜索算法"），不传则覆盖全课程

        Returns:
            str: 格式化后的完整题目文本（含题目、答案、解析）

        Raises:
            ValueError: 题型无效或数量超出范围
            ConnectionError: 网络连接失败
            Exception: API 调用错误
        """
        # ---- 参数校验 ----
        if question_type not in self.QUESTION_TYPES:
            supported = "、".join(self.QUESTION_TYPES.keys())
            raise ValueError(
                f"不支持的题型「{question_type}」，请选择：{supported}"
            )

        if not isinstance(count, int) or count < 1 or count > 20:
            raise ValueError("题目数量应为 1~20 之间的整数。")

        # ---- 构建提示词并调用 API ----
        prompt = self._build_prompt(question_type, count, topic)
        try:
            result = self.ai_client.chat_once(
                user_message=prompt,
                system_prompt=SYSTEM_PROMPT_QUIZ,
            )
            return result
        except (ValueError, ConnectionError):
            raise  # 直接向上抛出，由 GUI 层处理
        except Exception as e:
            raise Exception(f"题目生成遇到问题：{str(e)}")

    def _build_prompt(self, question_type, count, topic):
        """根据参数构造发送给 AI 的出题指令。

        Args:
            question_type: 题型名称
            count: 题目数量
            topic: 知识点范围（可为 None）

        Returns:
            str: 构造好的完整提示词
        """
        # 每种题型的描述模板
        type_templates = {
            "选择题": (
                f"请生成 {count} 道单项选择题。\n"
                "要求：每题4个选项（A/B/C/D），只有一个正确答案。\n"
                "选项要有一定迷惑性，考查学生对概念的准确理解。"
            ),
            "判断题": (
                f"请生成 {count} 道判断题。\n"
                "要求：题目考查对核心概念、算法原理的准确理解。\n"
                "要能区分容易混淆的知识点。"
            ),
            "简答题": (
                f"请生成 {count} 道简答题。\n"
                "要求：考查学生对重要概念的理解深度和表达能力。\n"
                "参考答案要完整，解析要说明评分要点。"
            ),
        }

        prompt = type_templates[question_type]

        # 限定知识点范围
        if topic and topic.strip():
            prompt += f"\n\n知识点范围：请围绕「{topic.strip()}」相关知识出题。"
        else:
            prompt += (
                "\n\n知识点范围：请覆盖北航《人工智能导论》课程的核心知识点，"
                "包括AI概述、搜索算法、知识表示、专家系统、机器学习、"
                "神经网络、计算机视觉、自然语言处理、大语言模型、AI伦理等。"
            )

        prompt += (
            "\n\n请严格按照系统提示词中规定的格式输出每道题目。"
            "确保每道题都包含完整的题目、正确答案和详细解析。"
        )

        return prompt

    @staticmethod
    def get_supported_types():
        """返回所有支持的题型名称列表。

        Returns:
            list[str]: 题型名称列表
        """
        return list(QuestionGenerator.QUESTION_TYPES.keys())
