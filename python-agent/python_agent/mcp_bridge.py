import asyncio
import threading
from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters
from contextlib import AsyncExitStack

class MCPClientBridge:
    def __init__(self):
        self.sessions = {}          # name -> ClientSession
        self._pending = {}          # name -> {"command": command, "args": args}
        self._exit_stacks = {}      # name -> AsyncExitStack
        self._lock = threading.Lock()   # 用于保护并发连接
        self._loop: asyncio.AbstractEventLoop | None = None

    # ---------- 懒加载核心 ----------
    def connect_stdio(self, name: str, command: str, args: list[str] | None = None):
        """
        只记录服务器参数，不真正连接。
        真正的连接推迟到第一次调用 call_tool 时。
        """
        self._pending[name] = {"command": command, "args": args or []}
        print(f"  ⏳ MCP '{name}' 已注册（延迟连接）")

    def _ensure_connected(self, name: str):
        """确保某个服务器已经连接（线程安全）"""
        if name in self.sessions:
            return                      # 已连接
        if name not in self._pending:
            raise RuntimeError(f"未注册的 MCP 服务器: {name}")

        with self._lock:
            # 双重检查：可能另一个线程已经连好了
            if name in self.sessions:
                return
            info = self._pending[name]
            # 真正执行连接（同步阻塞，但只发生一次）
            self._do_connect(name, info["command"], info["args"])

    def _do_connect(self, name: str, command: str, args: list[str]):
        """
        执行实际的连接操作（同步阻塞，内部使用 run_until_complete）
        """
        loop = self._get_loop()
        exit_stack = AsyncExitStack()

        async def _connect():
            server_params = StdioServerParameters(command=command, args=args)
            transport = await exit_stack.enter_async_context(
                stdio_client(server_params)#启动一个子进程  并且创建他的stdin,stdout的通道
            )
            read, write = transport
            session = await exit_stack.enter_async_context(
                ClientSession(read, write)
            )
            await session.initialize()
            # 保存
            self.sessions[name] = session
            self._exit_stacks[name] = exit_stack
            # 可选：列出工具
            tools_result = await session.list_tools()
            tools_list = [t.name for t in tools_result.tools]
            print(f"  ✅ MCP '{name}' 已连接  工具: {tools_list}")

        loop.run_until_complete(_connect())

    # ---------- 公开调用接口 ----------
    def call_tool(self, server_name: str, tool_name: str, arguments: dict | None = None):
        self._ensure_connected(server_name)   # 懒加载：第一次调用时连接
        session = self.sessions[server_name]
        return self._run(session.call_tool(tool_name, arguments or {}))

    def list_tools(self, server_name: str):
        self._ensure_connected(server_name)
        session = self.sessions[server_name]
        return self._run(session.list_tools())

    # ---------- 辅助方法（与原来相同） ----------
    def _get_loop(self):
        if self._loop is None:
            try:
                self._loop = asyncio.get_running_loop()
            except RuntimeError:
                self._loop = asyncio.new_event_loop()
                asyncio.set_event_loop(self._loop)
        return self._loop

    def _run(self, coro):
        return self._get_loop().run_until_complete(coro)

    def cleanup(self):
        """同步关闭所有连接"""
        if not self._loop:
            return
        for name in list(self._exit_stacks.keys()):
            try:
                self._run(self._exit_stacks[name].aclose())
                print(f"  🔌 MCP '{name}' 已断开")
            except Exception as e:
                print(f"  ⚠️  MCP '{name}' 清理异常: {e}")
        self.sessions.clear()
        self._pending.clear()
        self._exit_stacks.clear()