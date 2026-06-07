"""
通用 HTTP 请求 MCP Server
AI Agent 可通过此工具发起任何 HTTP 请求（GET/POST/PUT/DELETE）
"""
import json
import requests
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent


server = Server("http-tool")


@server.list_tools()
async def handle_list_tools():
    return [
        Tool(
            name="http_request",
            description="发起 HTTP 请求，支持 GET/POST/PUT/DELETE，可调用任意外部 REST API",
            inputSchema={
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "请求 URL（必填）"
                    },
                    "method": {
                        "type": "string",
                        "description": "HTTP 方法，默认 GET",
                        "enum": ["GET", "POST", "PUT", "DELETE"]
                    },
                    "headers": {
                        "type": "object",
                        "description": "请求头字典，可选",
                        "additionalProperties": {"type": "string"}
                    },
                    "body": {
                        "type": "string",
                        "description": "请求体（POST/PUT 时需要）"
                    }
                },
                "required": ["url"]
            }
        )
    ]


@server.call_tool()
async def handle_call_tool(name: str, arguments: dict):
    if name != "http_request":
        return [TextContent(type="text", text=f"未知工具: {name}")]

    url = arguments.get("url")
    method = arguments.get("method", "GET").upper()
    headers = arguments.get("headers", {})
    body = arguments.get("body")

    if not url:
        return [TextContent(type="text", text="错误: 缺少 url 参数")]

    try:
        resp = requests.request(
            method=method,
            url=url,
            headers=headers,
            data=body,
            timeout=30
        )
        result = {
            "status": resp.status_code,
            "body": resp.text
        }
        # 如果返回的是 JSON，解析展示
        try:
            result["data"] = resp.json()
        except Exception:
            pass
        return [TextContent(
            type="text",
            text=json.dumps(result, ensure_ascii=False, indent=2)
        )]
    except Exception as e:
        return [TextContent(type="text", text=f"HTTP 请求失败: {str(e)}")]


if __name__ == "__main__":
    import asyncio
    async def main():
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())
    asyncio.run(main())
