"""
OCR 工具：使用百度 OCR API 从图片中提取文字
"""
import os
import logging
import urllib.parse

from dotenv import load_dotenv
import requests

# 加载 .env 文件（优先加载项目根目录的 .env）
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

# 配置日志
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("ocr_util")


# ============ 百度 OCR 配置（从环境变量读取） ============
BAIDU_OCR_API_KEY = os.getenv("BAIDU_OCR_API_KEY", "")
BAIDU_OCR_SECRET_KEY = os.getenv("BAIDU_OCR_SECRET_KEY", "")

# Token 缓存，避免每次请求都获取
_ACCESS_TOKEN = None


def get_access_token() -> str:
    
    global _ACCESS_TOKEN
    if _ACCESS_TOKEN:
        return _ACCESS_TOKEN

    if not BAIDU_OCR_API_KEY or not BAIDU_OCR_SECRET_KEY:
        raise ValueError(
            "百度 OCR API Key 或 Secret Key 未配置！\n"
            "请在 .env 文件中设置以下环境变量：\n"
            "  BAIDU_OCR_API_KEY=你的API Key\n"
            "  BAIDU_OCR_SECRET_KEY=你的Secret Key\n"
            "或者在系统环境变量中设置以上两项。"
        )

    token_url = "https://aip.baidubce.com/oauth/2.0/token"
    params = {
        "grant_type": "client_credentials",
        "client_id": BAIDU_OCR_API_KEY,
        "client_secret": BAIDU_OCR_SECRET_KEY,
    }

    logger.info("正在获取百度 OCR access_token ...")
    try:
        resp = requests.post(token_url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"获取 access_token 时网络请求失败: {e}")
    except ValueError as e:
        raise RuntimeError(f"获取 access_token 时返回非 JSON 数据: {e}")

    if "error" in data:
        raise RuntimeError(
            f"百度 API 返回错误: {data.get('error_description', data.get('error', '未知错误'))}"
        )

    _ACCESS_TOKEN = data.get("access_token")
    if not _ACCESS_TOKEN:
        raise RuntimeError("获取 access_token 失败：响应中未包含 access_token")

    logger.info("获取 access_token 成功")
    return _ACCESS_TOKEN


def extract_text_from_image(image_base64: str) -> str:
   
    # 1. 清理 base64 数据（去掉 data:image/...;base64, 前缀）
    if "," in image_base64:
        image_base64 = image_base64.split(",")[1].strip()
    #.split以逗号为分隔符去提取逗号后面的内容 .strip把这个文本前后空格都取消

    # 2. URL 编码（百度 API 要求 form-urlencoded 格式）
    image_data = urllib.parse.urlencode({"image": image_base64})


    # 3. 获取 access_token
    try:
        token = get_access_token()
    except Exception as e:
        logger.error(f"获取 access_token 失败: {e}")
        return f"OCR 识别失败: {e}"

    # 4. 调用百度 OCR API
    ocr_url = f"https://aip.baidubce.com/rest/2.0/ocr/v1/general_basic?access_token={token}"
    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    logger.info("正在调用百度 OCR API 识别图片...")
    try:
        resp = requests.post(ocr_url, data=image_data, headers=headers, timeout=30)
        resp.raise_for_status()
        result = resp.json()
    except requests.exceptions.Timeout:
        return "OCR 识别失败: 请求百度 OCR API 超时，请检查网络连接"
    except requests.exceptions.RequestException as e:
        return f"OCR 识别失败: 请求百度 OCR API 失败 - {e}"
    except ValueError as e:
        return f"OCR 识别失败: 百度 OCR API 返回非 JSON 数据 - {e}"

    # 5. 检查 API 错误
    if "error_code" in result:
        error_msg = f"百度 API 错误码 {result['error_code']}: {result.get('error_msg', '未知错误')}"
        logger.error(error_msg)
        return f"OCR 识别失败: {error_msg}"

    # 6. 提取文字
    words_result = result.get("words_result", [])
    if not words_result:
        logger.warning("百度 OCR 未识别到任何文字")
        return "无法识别图片中的文字"

    text_list = [item["words"] for item in words_result if "words" in item]
    full_text = "\n".join(text_list).strip()

    logger.info(f"OCR 识别成功，共 {len(text_list)} 行文字")
    return full_text if full_text else "无法识别图片中的文字"


