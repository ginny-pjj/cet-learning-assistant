# config_data.py
import os

# 获取当前文件所在目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# MD5 记录文件路径（放在 data 目录下）
md5_path = os.path.join(BASE_DIR, "data", "md5.text")

# Chroma 数据库路径（放在 data 目录下）
persist_directory = os.path.join(BASE_DIR, "data", "chroma_db")

# 聊天历史路径
chat_history_path = os.path.join(BASE_DIR, "data", "chat_history")

# Chroma
collection_name = "rag"


# spliter
chunk_size = 1000
chunk_overlap = 100
separators = ["\n\n", "\n", ".", "!", "?", "。", "！", "？", " ", ""]
max_split_char_number = 1000
similarity_threshold = 5

embedding_model_name = "text-embedding-v4"
chat_model_name = "qwen3-max"
chat_tool_model_name="qwen3.5-turbo"
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY")

def get_session_config(session_id: str = "default") -> dict:
    """根据 session_id 生成可配置的会话配置"""
    return {
        "configurable": {
            "session_id": session_id,
        }
    }
APIS={
    "weather":
    {"url_template":"https://api.openweathermap.org/data/2.5/weather?q={city}&appid={key}&units=metric",
    "key": os.getenv("OPENWEATHER_API_KEY", ""),
    "params":["city"]}


}