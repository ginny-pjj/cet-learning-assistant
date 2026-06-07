# skills/translation_grader.py
"""
翻译批改 Skill：按四六级标准评分翻译
"""
import sys
import os
import json

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_core.prompts import ChatPromptTemplate
from langchain_community.chat_models.tongyi import ChatTongyi
import config_data as config
from skills.ocr_util import extract_text_from_image


class TranslationGraderSkill:
    """翻译批改技能"""

    def __init__(self):
        print("初始化翻译批改 Skill...")
        self.model = ChatTongyi(model=config.chat_model_name)
        self.rubric = self._load_rubric()
        print("翻译批改 Skill 初始化完成")

    def _load_rubric(self) -> str:
        rubric_path = os.path.join(os.path.dirname(__file__), "translation_rubric.txt")
        if os.path.exists(rubric_path):
            with open(rubric_path, "r", encoding="utf-8") as f:
                return f.read()
        # fallback 默认评分标准
        return """你是四六级英语翻译评分专家。请严格按以下标准评分（满分15分）：

【评分标准】
1. 忠实度（0-5分）：是否准确表达原文意思，有无漏译/误译
2. 语法准确（0-5分）：时态、单复数、句式是否正确
3. 表达地道（0-5分）：用词是否自然地道，是否符合英语习惯

【输出格式】
输出JSON，包含 total_score, fidelity_score, grammar_score, naturalness_score, suggestions, corrected_version"""

    def grade(self, translation_text: str) -> dict:
        print(f"批改翻译，长度: {len(translation_text)}")

        prompt_template = ChatPromptTemplate.from_messages([
            ("system", self.rubric),
            ("user", "请批改以下翻译：\n\n{translation}")
        ])

        chain = prompt_template | self.model
        response = chain.invoke({"translation": translation_text})

        # 解析 JSON
        try:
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
                "fidelity_score": 0,
                "grammar_score": 0,
                "naturalness_score": 0,
                "suggestions": ["解析失败，请重试"],
                "corrected_version": translation_text
            }

        return result

    def grade_from_image(self, image_base64: str) -> dict:
        print("从图片识别翻译...")

        translation_text = extract_text_from_image(image_base64)

        if "无法识别" in translation_text or "失败" in translation_text:
            return {
                "total_score": 0,
                "error": translation_text,
                "suggestions": ["请确保图片清晰，重新上传"]
            }

        if not translation_text:
            return {
                "total_score": 0,
                "error": "无法识别图片中的文字",
                "suggestions": ["请确保图片清晰，重新上传"]
            }

        print(f"识别出的文字: {translation_text[:100]}...")

        return self.grade(translation_text)
