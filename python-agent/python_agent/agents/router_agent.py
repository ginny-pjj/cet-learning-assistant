"""
Multi-Agent 架构
================
Router Agent（决策）→ Specialist Agents（执行）

Router 只负责用 Function Calling 判断派给谁，
不负责具体干活。每个 Specialist 只负责自己的领域。
"""
import json
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import dashscope
import config_data as config
from knowledge.rag_provider import RAGSkill
from skills.essay_grader import EssayGraderSkill
from skills.translation_grader import TranslationGraderSkill
from knowledge.file_history_store import get_history
from langchain_core.messages import HumanMessage, AIMessage

# ============================================================
# Specialist Agent 1: 知识库 Agent
# ============================================================
class KnowledgeAgent:
    """专门负责知识库检索的 Agent"""
    def __init__(self):
        self.rag = RAGSkill()

    def search(self, query: str, session_id: str = "default") -> str:
        """查知识库并返回答案"""
        return self.rag.search_knowledge(query, session_id)
# ============================================================
# Specialist Agent 2: 作文批改 Agent
# ============================================================
class WritingAgent:
    """专门负责作文批改的 Agent"""

    def __init__(self):
        self.grader = EssayGraderSkill()

    def grade_text(self, essay_text: str) -> str:
        """批改文字作文"""
        result = self.grader.grade(essay_text)
        return self._format(result)

    def grade_image(self, image_base64: str) -> str:
        """批改图片作文（OCR + 评分）"""
        result = self.grader.grade_from_image(image_base64)
        if "error" in result:
            return f"批改出错: {result['error']}"
        return self._format(result)

    def _format(self, result: dict) -> str:
        parts = [
            f"总分：{result.get('total_score', 0)}/15",
            f"内容：{result.get('content_score', 0)}/5 | "
            f"语言：{result.get('language_score', 0)}/5 | "
            f"结构：{result.get('structure_score', 0)}/5",
        ]
        for i, s in enumerate(result.get("suggestions", []), 1):
            parts.append(f"{i}. {s}")
        if result.get("corrected_version"):
            parts.append(f"\n修改示例：\n{result['corrected_version']}")
        return "\n".join(parts)


# ============================================================
# Specialist Agent 3: MCP 工具 Agent
# ============================================================
class ToolAgent:
    """专门负责调用 MCP 工具的 Agent"""

    def __init__(self, mcp_bridge=None):
        self.mcp = mcp_bridge

    def call(self, server: str, tool: str, args: dict) -> str:
        if not self.mcp:
            return "MCP 服务未连接"
        try:
            r = self.mcp.call_tool(server, tool, args)
            raw = r.content[0].text if hasattr(r, "content") and r.content else str(r)
            try:
                data = json.loads(raw)
                if isinstance(data, dict):
                    return data.get("body", data.get("data", raw))
            except Exception:
                pass
            return raw[:2000]
        except Exception as e:
            return f"工具调用失败: {e}"
# ============================================================
# Specialist Agent4: 翻译批改 Agent
# ============================================================
class TranslationAgent:
    """专门负责翻译批改的 Agent"""

    def __init__(self):
        # 假设有一个 TranslationGraderSkill 用于调用大模型评分
        self.grader = TranslationGraderSkill()

    def grade(self, target_text: str) -> str:
        """
        批改翻译
        :param source_text: 原文（如中文）
        :param target_text: 译文（如英文）
        :return: 格式化后的评分和建议
        """
        result = self.grader.grade(target_text)
        if "error" in result:
            return f"批改出错: {result['error']}"
        return self._format(result)

    def _format(self, result: dict) -> str:
        parts = [
            f"总分：{result.get('total_score', 0)}/10",
            f"准确性：{result.get('accuracy_score', 0)}/5 | "
            f"流畅度：{result.get('fluency_score', 0)}/5",
        ]
        for i, s in enumerate(result.get("suggestions", []), 1):
            parts.append(f"{i}. {s}")
        if result.get("corrected_version"):
            parts.append(f"\n修改示例：\n{result['corrected_version']}")
        return "\n".join(parts)

# ============================================================
# Router Agent：只负责决策，不负责执行
# ============================================================

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": "查知识库",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "用户的搜索问题"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "grade_essay",
            "description": "批改英语作文，按四六级标准评分",
            "parameters": {
                "type": "object",
                "properties": {
                    "essay_text": {"type": "string", "description": "作文的完整文字"}
                },
                "required": ["essay_text"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "call_mcp_tool",
            "description": "调用 MCP 工具获取实时数据，如天气查询",
            "parameters": {
                "type": "object",
                "properties": {
                    "server": {"type": "string", "description": "MCP 服务器名称"},
                    "tool": {"type": "string", "description": "工具名称"},
                    "args": {"type": "object", "description": "工具参数"}
                },
                "required": ["server", "tool", "args"]
            }
        }
    },
    {
      "type": "function",
      "function": {
          "name": "grade_translation",
          "description":
    "批改英语翻译，按四六级翻译标准评分",
          "parameters": {
              "type": "object",
              "properties": {
                  "translation_text": {
                      "type": "string",
                      "description": "翻译的完整文字"
                  }
              },
              "required": ["translation_text"]
          }
      }
    },
    {
      "type": "function",
      "function": {
          "name": "get_weather",
          "description": "查询指定城市的实时天气、温度、湿度",
          "parameters": {
              "type": "object",
              "properties": {
                  "city": {"type": "string", "description": "城市英文名，如 Beijing, Shanghai,London"}
              },
              "required": ["city"]
          }
      }
    },
    {
        "type": "function",
        "function": {
            "name": "get_news",
            "description": "获取最新英语新闻，作为阅读学习素材，关键词如 technology",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string", "description": "新闻关键词，如technology"}
                },
                "required": ["keyword"]
            }
        }
      }
  ]

def _needs_router(user_input: str) -> bool:
    router_keywords = [
        "批改", "评分", "打分", "改作文", "修改作文", "帮我改", "润色",
        "翻译批改", "修改翻译", "查天气", "天气", "新闻", "最新新闻"
    ]
    return any(keyword in user_input for keyword in router_keywords)


def _format_user_profile(user_profile) -> str:
    if not isinstance(user_profile, dict) or not user_profile:
        return "暂无明确用户画像。"

    labels = {
        "exam_type": "考试类型",
        "exam_goal": "目标",
        "level": "水平",
        "weak_points": "薄弱点",
        "message_count": "历史对话次数",
    }
    parts = []
    for key, label in labels.items():
        value = user_profile.get(key)
        if value not in (None, ""):
            parts.append(f"{label}：{value}")
    return "；".join(parts) if parts else "暂无明确用户画像。"


def _format_java_history(history, limit: int = 8) -> list[dict]:
    if not isinstance(history, list):
        return []

    messages = []
    for item in history[-limit:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in ("user", "assistant") or not content:
            continue
        messages.append({"role": role, "content": str(content)[:1000]})
    return messages


class RouterAgent:
    def __init__(self,mcp_bridge=None):
       
        self.knowledge_agent=KnowledgeAgent()
        self.writing_agent=WritingAgent()
        self.translation_agent=TranslationAgent()
        self.tool_agent=ToolAgent(mcp_bridge )
    


    def process_stream(self,user_input:str,session_id:str="default",image_base64:str=None,java_history:list=None,user_profile:dict=None):
        print("=== process_stream 被调用啦 ===", flush=True) 
        java_history_messages = _format_java_history(java_history)
        profile_text = _format_user_profile(user_profile)

        local_history = get_history(session_id)
        local_history_messages = []
        for msg in local_history.messages:
          role = "user" if msg.type == "human" else "assistant"
          local_history_messages.append({
             "role": role,
             "content": msg.content
    })

        history_messages = java_history_messages or local_history_messages
        final_text = []
        if image_base64:
            from skills.ocr_util import extract_text_from_image
            text=extract_text_from_image(image_base64)
            if text.startswith("OCR 识别失败") or text.startswith("无法识别"):
               full_text = text
            elif any('\u4e00'<=c<='\u9fff' for c in text):
               full_text=self.translation_agent.grade(text)
            else:
               full_text=self.writing_agent.grade_text(text)
            
            for ch in full_text:
                final_text.append(ch)
                yield ch 
            history = get_history(session_id)       
            history.add_messages([                  
            HumanMessage(content=user_input),   
            AIMessage(content=''.join(final_text))      
         ])
            return 
                
            
        # 普通文字问答直接回答；只有明确批改/工具类任务才走 Function Calling 路由
        if _needs_router(user_input):
            tool_calls,messages=self._route(user_input,session_id,history_messages,profile_text)
        else:
            tool_calls, messages = [], []
        if not tool_calls:
         chat_messages = [{
    "role": "system",
    "content": (
        "你是四六级英语助教 NaNa，解答 CET-4/6 相关问题（词汇、语法、听力、阅读、写作、翻译）。\n"
        "默认中文作答，举例说明，分点回答，300 字以内。\n"
        f"用户画像：{profile_text}"
    )
}]     
         recent_context = "\n".join(
          f"{m['role']}：{m['content'][:300]}"
         for m in history_messages[-4:]
)

         chat_messages.extend(history_messages[-6:])
         chat_messages.append({
    "role": "user",
    "content": (
        f"最近对话：\n{recent_context or '无'}\n\n"
        f"问题：{user_input}"
    )
})
         response=dashscope.Generation.call(
            model=config.chat_model_name,
            messages=chat_messages,
            result_format="message",
            stream=True,


        )
         for chunk in response:
            output = getattr(chunk, "output", None)
            choices = getattr(output, "choices", None) if output else None
            if not choices:
                continue
            message = choices[0].message
            content = message.get("content") if hasattr(message, "get") else getattr(message, "content", None)
            if not content:
                continue
            for ch in content:
                final_text.append(ch)
                yield ch
        
         
        else:
            for chunk in self.dispath(user_input,tool_calls,messages,history_messages,profile_text):
                final_text.append(chunk)
                yield chunk
           
           

        history = get_history(session_id)       
        history.add_messages([                  
            HumanMessage(content=user_input),   
            AIMessage(content=''.join(final_text))      
         ])
        return 
    
    def _format_weather(self, raw: str) -> str:
        """把 OpenWeatherMap 结果转成简洁中文，避免天气二次总结拖慢流式。"""
        try:
            data = json.loads(raw)
            if isinstance(data, dict) and "body" in data:
                data = json.loads(data["body"])
            if str(data.get("cod")) != "200":
                return f"天气查询失败：{data.get('message', '未知错误')}"
            weather = data.get("weather", [{}])[0]
            main = data.get("main", {})
            wind = data.get("wind", {})
            city = data.get("name", "该城市")
            desc_map = {
                "clear sky": "晴", "few clouds": "少云", "scattered clouds": "多云",
                "broken clouds": "阴", "shower rain": "阵雨", "rain": "雨",
                "thunderstorm": "雷雨", "snow": "雪", "mist": "雾", "haze": "霾"
            }
            desc = desc_map.get(weather.get("description", "").lower(), weather.get("description", "未知"))
            return (
                f"{city}当前天气{desc}，"
                f"气温 {main.get('temp', '未知')}°C（体感 {main.get('feels_like', '未知')}°C），"
                f"湿度 {main.get('humidity', '未知')}%，"
                f"风速 {wind.get('speed', 0)} m/s。"
            )
        except Exception as e:
            return f"天气数据解析失败：{e}"

    def _yield_chars(self, text: str):
        for ch in text or "":
            yield ch

    def _route(self,user_input:str,session_id:str="default",java_history_messages:list=None,profile_text:str="暂无明确用户画像。")->str:
        print(f"[决策] 收到问题: {user_input}") 
        history=get_history(session_id)
        history_messages=[]
        for msg in history.messages:
            if msg.type=="human":
                role="user"
            else:
                role="assistant"
            history_messages.append({"role":role,"content":msg.content})


        messages = [{
    "role": "system",
    "content": (
        "你是 Router Agent，只负责判断用户问题需要调用哪个工具。\n"
        "不要回答问题，只需要输出 tool_calls。\n\n"
        f"当前用户画像：{profile_text}\n\n"
        "判断规则：\n"
        "1. 查知识库（单词、语法、学习方法、真题）→ search_knowledge\n"
        "2. 批改作文 → grade_essay\n"
        "3. 批改翻译 → grade_translation\n"
        "4. 查天气 → get_weather\n"
        "5. 查新闻 → get_news\n"
        "6. 其他问题（闲聊、简单问答）→ 不调用任何工具\n\n"
        "输出格式：直接返回 tool_calls，不要输出任何文字内容。"
    )
}]
        messages.extend((java_history_messages or [])[-6:])
        messages.extend(history_messages[-6:])
        messages.append({"role": "user", "content": user_input})
        response=dashscope.Generation.call(
            model=config.chat_model_name,
            messages=messages,
            tools=TOOL_DEFINITIONS,
            result_format="message",
            stream=False
            

        )
        message=response.output.choices[0].message
        
        tool_calls=message.get("tool_calls",[])
        print(f"[决策] tool_calls: {tool_calls}")
        return tool_calls,messages
       
    def dispath(self,user_input:str,tool_calls:list,messages:list,history_messages: list = None, profile_text: str = "暂无明确用户画像。"):
        messages.append({"role":"assistant","content":None,"tool_calls":tool_calls})
        for tc in tool_calls:
            func=tc.get("function")
            name=func.get("name")
            try:
               args=json.loads(func.get("arguments","{ }"))
            except json.JSONDecodeError:
               args={ }
            if name=="search_knowledge":
                result= self.knowledge_agent.search(args.get("query"),user_input)
     
            elif name =="grade_essay":
                essay_text = args.get("essay_text", "").strip()
                if len(essay_text) < 80:
                    result = "内容过短，暂不适合作文批改。请提交完整作文段落。"
                else:
                    result = self.writing_agent.grade_text(essay_text)
            elif name=="grade_translation":
                translation_text = args.get("translation_text", "").strip()
                if len(translation_text) < 20:
                    result = "内容过短，暂不适用翻译批改。"
                else:
                    result = self.translation_agent.grade(translation_text)
            elif name=="get_weather":
                 city=args.get("city","")
                 from call_api import calls_api
                 import requests
                 url=calls_api("weather",city=city)
                 print(f"🔍 拼出的URL: {url}")
                 result = self.tool_agent.call("http_tool", "http_request", {"url": url})
                 if result.startswith("工具调用失败") or result.startswith("MCP 服务未连接"):
                     print("⚠️ MCP 调用失败，改用直连 HTTP")
                     result = requests.get(url, timeout=30).text
                 print(f"🔍 天气返回结果: {result[:200]}")
                 yield from self._yield_chars(self._format_weather(result))
                 return
            elif name == "get_news":
                 keyword = args.get("keyword", "")
                 url =f"https://newsapi.org/v2/everything?q={keyword}&apiKey={config.news_api_key}"
                 result = self.tool_agent.call("http_tool", "http_request", {"url": url})
            elif name =="call_mcp_tool":
                 result = self.tool_agent.call(
                    args.get("server", ""),
                    args.get("tool", ""),
                    args.get("args", {})
                )
            else:
                result = f"未知工具: {name}"

            messages.append({
                "role": "tool",
                "tool_call_id": tc.get("id", ""),
                "content": result[:2000]
            })
        history_messages = history_messages or []
        recent_context = "\n".join(
          f"{m['role']}：{m['content'][:300]}"
          for m in history_messages[-4:]
)

        messages.append({
           "role": "user",
            "content": (
        f"最近对话：\n{recent_context or '无'}\n\n"
        f"问题：{user_input}\n\n"
        "结合工具结果作答。"
    )
})

        # Specialist 执行完，把结果送回 LLM 生成最终回答
        response= dashscope.Generation.call(
            model=config.chat_tool_model_name,
            messages=messages,
            result_format="message",
            stream= True,

        )
   
        for chunk in response:
            output = getattr(chunk, "output", None)
            choices = getattr(output, "choices", None) if output else None
            if not choices:
                continue
            message = choices[0].message
            content = message.get("content") if hasattr(message, "get") else getattr(message, "content", None)
            if content:
                yield content