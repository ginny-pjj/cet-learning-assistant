# API 接口文档

本文档说明 CET Learning Assistant 项目中 Java 后端与 Python Agent 的主要接口、请求参数、返回格式和调用链路。

## 1. 服务地址

| 服务 | 默认地址 | 说明 |
|---|---|---|
| Java Spring Boot | `http://localhost:8080` | 面向前端页面的业务后端 |
| Python Flask Agent | `http://localhost:5001` | 面向 Java 后端的 AI Agent 服务 |

整体调用关系：

```text
前端页面 → Java Spring Boot → Python Flask Agent → DashScope / OCR / MCP Tools
```

## 2. Java 后端接口

### 2.1 普通非流式聊天

- URL：`/chat`
- 方法：`GET`
- 说明：前端普通聊天入口，Java 后端调用 Python `/api/chat` 获取完整回复。

#### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `msg` | string | 是 | 用户输入的消息 |

#### 请求示例

```http
GET http://localhost:8080/chat?msg=四级作文怎么练习
```

#### 返回示例

```text
四级作文可以从审题、结构、句型和高频话题四个方面练习...
```

#### 后端处理流程

```text
/chat
  ↓
ChatController.chat
  ↓
ChatService.processMessage
  ↓
callPythonAI
  ↓
Python /api/chat
  ↓
保存用户消息和 AI 回复到 MySQL
```

---

### 2.2 SSE 流式聊天

- URL：`/chat/stream`
- 方法：`GET`
- 说明：前端文字聊天的流式接口，Java 使用 `SseEmitter` 将 Python SSE 内容转发给前端。

#### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `msg` | string | 是 | 用户输入的消息 |

#### 请求示例

```http
GET http://localhost:8080/chat/stream?msg=北京天气怎么样
```

#### 返回格式

该接口返回 SSE 事件流，前端通过 `EventSource` 接收。

#### 后端处理流程

```text
/chat/stream
  ↓
ChatController.chatStream
  ↓
ChatService.processMessageStream
  ↓
callPythonAIStream
  ↓
Python /api/chat/stream
  ↓
逐段读取 Python SSE 响应
  ↓
通过 SseEmitter 转发给前端
  ↓
保存完整 AI 回复到 MySQL
```

---

### 2.3 图片上传分析 / 作文图片批改

- URL：`/chat/image`
- 方法：`POST`
- 说明：前端上传图片后，Java 将图片 Base64 传给 Python `/api/chat`，由 Python 进行 OCR 和作文批改。

#### 请求体

```json
{
  "msg": "请分析这张图片",
  "image": "data:image/png;base64,..."
}
```

#### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `msg` | string | 否 | 用户说明，默认值为“请分析这张图片” |
| `image` | string | 是 | 前端上传图片的 Base64 字符串 |

#### 返回示例

```text
总分：12/15
内容：4/5 | 语言：4/5 | 结构：4/5
1. 文章结构较完整...
2. 部分句子表达可以更自然...
```

#### 后端处理流程

```text
/chat/image
  ↓
ChatController.chatWithImage
  ↓
ChatService.processMessageWithImage
  ↓
Python /api/chat，参数 image_base64
  ↓
OCR 识别图片文字
  ↓
Writing Agent 作文批改
  ↓
保存用户消息和 AI 回复到 MySQL
```

## 3. Python Flask Agent 接口

### 3.1 非流式聊天 / 图片分析

- URL：`/api/chat`
- 方法：`POST`
- 说明：Python Agent 的非流式接口。文字聊天和图片分析都可以使用该接口。

#### 请求体

```json
{
  "msg": "四级作文怎么练习",
  "session_id": "default"
}
```

图片分析时：

```json
{
  "msg": "请分析这张图片",
  "image_base64": "data:image/png;base64,...",
  "session_id": "default"
}
```

#### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `msg` | string | 是 | 用户输入 |
| `image_base64` | string | 否 | 图片 Base64，存在时走 OCR 图片处理 |
| `session_id` | string | 否 | 会话 ID，默认 `default` |

#### 返回示例

```json
{
  "success": true,
  "data": {
    "response": "四级作文练习可以从模板积累、真题训练和批改复盘三个方面进行..."
  }
}
```

#### 错误返回示例

```json
{
  "success": false,
  "error": "缺少 msg 参数"
}
```

---

### 3.2 SSE 流式聊天

- URL：`/api/chat/stream`
- 方法：`POST`
- 说明：Python Agent 的 SSE 流式接口，Java 后端会读取该接口并转发给前端。

#### 请求体

```json
{
  "msg": "北京天气怎么样",
  "session_id": "default"
}
```

#### 请求参数

| 参数 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `msg` | string | 是 | 用户输入 |
| `image_base64` | string | 否 | 图片 Base64，一般图片走 `/api/chat` 非流式 |
| `session_id` | string | 否 | 会话 ID，默认 `default` |

#### SSE 返回示例

```text
data: {"content":"北京","done":false}

data: {"content":"当前","done":false}

data: {"content":"天气...","done":false}

data: {"content":"","done":true}
```

#### Python 内部处理流程

```text
/api/chat/stream
  ↓
get_agent()
  ↓
RouterAgent.process_stream
  ↓
判断是否需要工具调用
  ↓
普通回答 / 作文批改 / OCR / 天气工具
  ↓
按 SSE 格式逐段 yield
```

---

### 3.3 健康检查

- URL：`/health`
- 方法：`GET`
- 说明：检查 Python Agent 服务是否正常运行。

#### 请求示例

```http
GET http://localhost:5001/health
```

#### 返回示例

```json
{
  "status": "ok",
  "agent": "running"
}
```

## 4. Agent 工具调用说明

### 4.1 Router Agent

Router Agent 负责判断用户问题需要调用哪个工具。

常见分发规则：

| 用户意图 | 工具 / Agent |
|---|---|
| 普通学习问答 | 直接调用大模型回答 |
| 查知识库 | `search_knowledge` |
| 批改作文 | `grade_essay` |
| 批改翻译 | `grade_translation` |
| 查天气 | `get_weather` |
| 查新闻 | `get_news` |

### 4.2 天气查询链路

```text
用户：北京天气怎么样
  ↓
Router Agent 生成 get_weather tool_call
  ↓
get_weather 读取 city 参数
  ↓
call_api.py 拼接 OpenWeather URL
  ↓
ToolAgent 调用 MCP Bridge
  ↓
MCP http_tool 发起 HTTP 请求
  ↓
OpenWeather 返回 JSON
  ↓
DashScope/Qwen 总结结果
  ↓
返回前端
```

### 4.3 图片作文批改链路

```text
前端上传图片 Base64
  ↓
Java /chat/image
  ↓
Python /api/chat
  ↓
OCR 识别图片文字
  ↓
判断识别文本类型
  ↓
Writing Agent / Translation Agent 批改
  ↓
返回评分和建议
```

## 5. 数据持久化说明

Java 后端使用 MySQL 保存聊天记录，核心表为 `conversation`。

每次聊天会保存两条记录：

| role | content |
|---|---|
| `user` | 用户输入 |
| `assistant` | AI 回复 |

Redis 用于缓存历史记录和用户画像：

| Key 前缀 | 说明 |
|---|---|
| `profile:user1` | 用户画像缓存 |
| `history:user1` | 历史对话缓存 |

当新消息写入 MySQL 后，会删除对应的 `history:user1` 缓存，下次读取时重新从数据库加载。

## 6. 常见问题

### 6.1 为什么修改 `.env` 后不生效？

`.env` 在 Python Agent 启动时读取，修改后需要重启 Python 服务。

### 6.2 为什么天气工具查到数据后总结失败？

需要确认 `config_data.py` 中配置的 DashScope 模型名称是当前账号可用模型，例如：

```python
chat_model_name = "qwen3-max"
chat_tool_model_name = "qwen3-max"
```

如果模型名不存在，DashScope 会返回 `Model not exist`。

### 6.3 为什么图片批改提示 OCR 配置错误？

需要在 `.env` 中配置百度 OCR：

```env
BAIDU_OCR_API_KEY=
BAIDU_OCR_SECRET_KEY=
```

配置后重启 Python Agent。
