# CET Learning Assistant

四六级英语学习助手：Java 业务后端 + Python AI Agent，支持流式对话、作文/翻译批改、RAG 知识检索与工具调用。

## 预览

| 对话界面 | 流式输出 | 作文图片批改 |
|:---:|:---:|:---:|
| ![聊天](docs/screenshots/03-chat-demo.png) | ![流式](docs/screenshots/10-streaming-output.png) | ![批改](docs/screenshots/09-essay-image-grading.png) |

## 架构

![架构图](docs/architecture.png)

```mermaid
flowchart LR
    UI[Web 前端] --> Java[Spring Boot :8080]
    Java --> DB[(MySQL)]
    Java --> Redis[(Redis)]
    Java --> Py[Flask Agent :5001]
    Py --> LLM[DashScope / Qwen]
    Py --> OCR[百度 OCR]
    Py --> MCP[MCP 工具]
```

## 功能

| 模块 | 说明 |
|------|------|
| 学习问答 | 词汇、语法、听力、阅读等四六级相关问题 |
| 流式对话 | SSE 实时输出，前端语音播报 |
| 作文批改 | 文本或图片 OCR 后按 rubric 评分 |
| 翻译批改 | 中英翻译质量评估 |
| 用户画像 | Redis 缓存 + MySQL 历史对话 |
| 工具调用 | 天气查询、HTTP MCP、知识库检索 |

## 目录结构

```text
cet-learning-assistant/
├── backend-java/          # Spring Boot 后端
├── python-agent/          # Flask AI Agent
├── docs/                  # API 文档、数据库脚本
├── eval_harness/          # 评测脚本
└── .env.example           # 环境变量模板
```

## 快速开始

### 1. 环境要求

- JDK 17+
- Maven 3.8+
- Python 3.10+
- MySQL 8、Redis（本地或远程）

### 2. 配置

复制根目录 `.env.example`，在 `python-agent/python_agent/.env` 填入密钥：

```bash
cp .env.example python-agent/python_agent/.env
```

必填项：`DASHSCOPE_API_KEY`。图片批改需配置百度 OCR；天气功能需 `OPENWEATHER_API_KEY`。

数据库初始化见 [`docs/schema.sql`](docs/schema.sql)。

### 3. 启动服务

**Python Agent（端口 5001）**

```bash
cd python-agent
pip install -r requirements.txt
python python_agent/agent_main.py
```

Windows 也可双击 `python-agent/start.bat`。

**Java 后端（端口 8080）**

```bash
cd backend-java
mvn spring-boot:run
```

浏览器访问 `http://localhost:8080`。

## 接口概览

| 服务 | 端点 | 说明 |
|------|------|------|
| Java | `GET /chat` | 非流式聊天 |
| Java | `GET /chat/stream` | SSE 流式聊天 |
| Java | `POST /chat/image` | 图片分析 |
| Python | `POST /api/chat/stream` | Agent 流式接口 |
| Python | `GET /health` | 健康检查 |

完整说明见 [`docs/API.md`](docs/API.md)。

## 技术栈

Spring Boot · MyBatis · MySQL · Redis · Flask · DashScope · Chroma RAG · MCP · SSE

## License

MIT
