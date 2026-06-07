# skills/essay_grader.py
"""
作文批改 Skill：按四六级标准评分作文
"""
import sys
import os
import json

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_core.prompts import ChatPromptTemplate
from langchain_community.chat_models.tongyi import ChatTongyi
import config_data as config
from skills.ocr_util import extract_text_from_image


class EssayGraderSkill:
    """作文批改技能"""

    def __init__(self):
        print("初始化作文批改 Skill...")
        self.model = ChatTongyi(model=config.chat_model_name)
        self.rubric = self._load_rubric()
        print("作文批改 Skill 初始化完成")

    def _load_rubric(self) -> str:
        rubric_path = os.path.join(os.path.dirname(__file__), "essay_rubric.txt")
        if os.path.exists(rubric_path):
            with open(rubric_path, "r", encoding="utf-8") as f:
                return f.read()
        # fallback 默认评分标准
        return """你是四六级作文评分专家。严格按以下标准评分（满分15分）：
        【评分标准】
         1. 内容完整性（0-5分）：是否切题、论点是否充分、例证是否恰当
         2. 语言准确性（0-5分）：语法、拼写、用词是否正确
         3. 结构连贯性（0-5分）：逻辑、衔接、段落结构
        【输出格式】
         输出JSON，包含 total_score, content_score, language_score, structure_score, suggestions, corrected_version"""

    def grade(self, essay_text: str) -> dict:
        """
        批改作文文字内容

        参数:
            essay_text: 作文文字

        返回:
            评分结果字典
        """
        print(f"批改作文，长度: {len(essay_text)}")

        prompt_template = ChatPromptTemplate.from_messages([
            ("system", self.rubric),
            ("user", "请批改以下作文：\n\n{essay}")
        ])

        chain = prompt_template | self.model
        response = chain.invoke({"essay": essay_text})

        # 解析 JSON
        try:
            # 提取 JSON 内容（可能被 markdown 包裹）
            content = response.content
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]

            result = json.loads(content.strip())
        except Exception as e:
            print(f"JSON解析失败: {e}")
            result = {
                "total_score": 0,
                "content_score": 0,
                "language_score": 0,
                "structure_score": 0,
                "suggestions": ["解析失败，请重试"],
                "corrected_version": essay_text
            }

        return result

    def grade_from_image(self, image_base64: str) -> dict:

        print("从图片识别作文...")

        # 1. 提取图片文字
        essay_text = extract_text_from_image(image_base64)

        if "无法识别" in essay_text or "失败" in essay_text:
            return {
                "total_score": 0,
                "error": essay_text,
                "suggestions": ["请确保图片清晰，重新上传"]
            }

        if not essay_text:
            return {
                "total_score": 0,
                "error": "无法识别图片中的文字",
                "suggestions": ["请确保图片清晰，重新上传"]
            }

        print(f"识别出的文字: {essay_text[:100]}...")

        # 2. 评分
        return self.grade(essay_text)
