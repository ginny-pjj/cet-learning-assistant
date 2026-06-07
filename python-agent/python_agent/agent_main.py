# agent_main.py
"""
Python Agent — Multi-Agent 架构
================================
用户 → Flask → Router Agent（Function Calling 决策）
                   ├─ Knowledge Agent → RAG 知识库
                   ├─ Writing Agent → 作文批改 + OCR
                   ├─ Tool Agent → MCP 工具（http_tool）
                   └─ 直接回答
"""
import json
import os
import sys
import time

from dotenv import load_dotenv

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))

import dashscope
dashscope.api_key = os.getenv("DASHSCOPE_API_KEY")

from agents.router_agent import RouterAgent
from mcp_bridge import MCPClientBridge

# ── MCP Server 注册 ─────────────────────────────
MCP_SERVERS = [
    ("http_tool", "mcp_service/http_tool.py"),
]


class AIAgent:
    """AI Agent 主类 — MCP Host + Router + Specialist Agents"""

    def __init__(self):
        print("=" * 50)
        print("初始化 AI Agent...")
        print("=" * 50)

        # 1) MCP Client Bridge — 连接所有 MCP Server
        self.mcp = MCPClientBridge()
        self._connect_mcp_servers()

        # 2) Router Agent — 传入 MCP bridge + API 参考
        self.router = RouterAgent(mcp_bridge=self.mcp)

        self.conversation_history = []
        print("Agent 初始化完成！")

    def _connect_mcp_servers(self):
        base = os.path.dirname(os.path.abspath(__file__))
        for name, rel_path in MCP_SERVERS:
            script = os.path.join(base, rel_path)
            if os.path.isfile(script):
                try:
                    self.mcp.connect_stdio(name, sys.executable, [script])
                except Exception as e:
                    print(f"  [WARN] MCP '{name}' 连接失败: {e}")
            else:
                print(f"  [WARN] 未找到 MCP 脚本: {script}")

    def _cleanup_mcp(self):
        try:
            self.mcp.cleanup()
        except Exception as e:
            print(f"[MCP 清理] {e}")

    def process(self, user_input: str, image_base64: str = None,
                session_id: str = "default") -> str:
        print(f"\n>>> {user_input}  session_id={session_id}")
        try:
            return ''.join(
                chunk for chunk in self.router.process_stream(user_input, session_id, image_base64)
                if chunk
            )
        except Exception as e:
            import traceback
            traceback.print_exc()
            return f"抱歉，出错了：{str(e)[:200]}"


# ══════════════════════════════════════════════════════
# Flask Web 服务
# ══════════════════════════════════════════════════════

from flask import Flask, request, jsonify, Response, stream_with_context
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

agent = None


def get_agent():
    global agent
    if agent is None:
        agent = AIAgent()
    return agent


def _sse(data: dict) -> bytes:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n".encode("utf-8")


def success_response(data):
    return jsonify({"success": True, "data": data})


def error_response(message, code=400):
    return jsonify({"success": False, "error": message}), code


def _extract_java_context(data: dict):
    session_id = data.get('session_id', 'default')
    history = data.get('history') or []
    user_profile = data.get('user_profile') or data.get('profile') or {}
    return session_id, history, user_profile


# ── 路由 ───────────────────────────────────────────

@app.route('/')
def index():
    return jsonify({
        "service": "CET-4/6 AI Service (Multi-Agent)",
        "version": "2.0",
        "mcp_servers": [n for n, _ in MCP_SERVERS],
        "endpoints": {
            "POST /api/chat/stream": "AI对话 · SSE 逐字流式",
            "GET /health": "健康检查"
        }
    })

# ── 非流式对话 / 图片分析 ─────────────────────────────

@app.route('/api/chat', methods=['POST'])
def api_chat():
    data = request.get_json()
    if not data or 'msg' not in data:
        return error_response("缺少 msg 参数")

    msg = data['msg']
    image_base64 = data.get('image_base64')
    session_id, history, user_profile = _extract_java_context(data)

    ag = get_agent()
    chunks = []
    try:
        for chunk in ag.router.process_stream(msg, session_id, image_base64, history, user_profile):
            if chunk:
                chunks.append(chunk)
    except Exception as e:
        return error_response(f"AI 服务处理失败：{e}", 500)

    return success_response({
        "response": ''.join(chunks)
    })


# ── SSE 流式对话 ──────────────────────────────────

@app.route('/api/chat/stream', methods=['POST'])
def api_chat_stream():
    data = request.get_json()
    if not data or 'msg' not in data:
        return error_response("缺少 msg 参数")

    msg = data['msg']
    image_base64 = data.get('image_base64')
    session_id, history, user_profile = _extract_java_context(data)

    def generate():
        ag = get_agent()

        try:
            for chunk in ag.router.process_stream(msg, session_id, image_base64, history, user_profile):
                if chunk:
                    yield _sse({"content": chunk, "done": False})
                    time.sleep(0.005)
        except Exception as e:
            yield _sse({"content": f"出错：{e}", "done": False})
        yield _sse({"content": "", "done": True})
    return Response(
        stream_with_context(generate()),
        content_type='text/event-stream',
        direct_passthrough=True,
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
        }
    )

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok', 'agent': 'running'})


# ── 启动 ───────────────────────────────────────────

if __name__ == '__main__':
    print("\n" + "=" * 50)
    print(">> AI Agent (Multi-Agent) 启动 v2")
    print("=" * 50)
    print("接口:")
    print("  POST /api/chat         AI对话（Router → Specialist）")
    print("  POST /api/chat/stream  SSE 逐字流式")
    print("  POST /api/grade        作文批改")
    print("  GET  /health           健康检查")
    print("-" * 50)
    print("MCP Server: http_tool")
    print("-" * 50)
    print("启动地址: http://127.0.0.1:5001")
    print("=" * 50 + "\n")
    try:
        from waitress import serve
        serve(app, host='127.0.0.1', port=5001, send_bytes=1)
    except ImportError:
        app.run(host='127.0.0.1', port=5001, debug=False, use_reloader=False)
    except Exception as e:
        print(f"启动失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if agent is not None:
            agent._cleanup_mcp()
