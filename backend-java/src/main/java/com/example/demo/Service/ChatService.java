package com.example.demo.Service;

import com.example.demo.Mapper.ConversationMapper;
import com.example.demo.pojo.Conversation;
import com.example.demo.pojo.UserProfile;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@Service
public class ChatService {

    // ==================== Python AI 服务地址 ====================
    @Value("${python.ai.url:http://localhost:5001}")
    private String pythonAiUrl;

    @Value("${dashscope.api.key:}")
    private String dashscopeApiKey;

    @Autowired
    private RestTemplate restTemplate;

    @Autowired
    private ConversationMapper conversationMapper;

    @Autowired
    private RedisTemplate<String, Object> redisTemplate;

    private final ExecutorService streamingExecutor = Executors.newCachedThreadPool();

    @Autowired
    private ObjectMapper objectMapper;

    // 辅助方法：生成用于 Redis/Python 的 finalUserId
    private String toFinalUserId(String userId) {
        return (userId == null || userId.trim().isEmpty()) ? "default" : userId.trim();
    }

    // ==================== 非流式 ====================
    public String processMessage(String msg, String userId) {
        String finalUserId = toFinalUserId(userId);   // 用于 Redis 和 Python
        String dbUserId = finalUserId;                    // 用于数据库，保持原样（可能 null 或空）

        // 1. 用户画像（使用 finalUserId）
        String profileKey = "profile:" + finalUserId;
        UserProfile profile;
        try {
            profile = (UserProfile) redisTemplate.opsForValue().get(profileKey);
        } catch (Exception e) {
            profile = null;
        }
        if (profile == null) {
            profile = new UserProfile();
        }
        profile.setMessageCount(profile.getMessageCount() + 1);

        // 画像分析逻辑（不变）
        if (msg.contains("四级") || msg.contains("CET-4")) profile.setExamType("四级");
        if (msg.contains("六级") || msg.contains("CET-6")) profile.setExamType("六级");
        if (msg.contains("高分") || msg.contains("过600分") || msg.contains("过650分")) profile.setExamGoal("high");
        if (msg.contains("通过就行") || msg.contains("求过") || msg.contains("只要过") || msg.contains("425分")) profile.setExamGoal("pass");
        if (msg.contains("基础差") || msg.contains("英语不好") || msg.contains("很弱")) profile.setLevel("poor");
        if (msg.contains("基础一般") || msg.contains("中等")) profile.setLevel("average");
        if (msg.contains("基础不错") || msg.contains("英语还行") || msg.contains("底子好")) profile.setLevel("good");
        if (msg.contains("考了多次") || msg.contains("几次没过") || msg.contains("屡次")) profile.setLevel("struggling");
        if (msg.contains("单词") || msg.contains("词汇") || msg.contains("背不下来")) profile.setWeakPoints("vocabulary");
        if (msg.contains("语法") || msg.contains("句型") || msg.contains("句子结构")) profile.setWeakPoints("grammar");
        if (msg.contains("听力") || msg.contains("听不懂") || msg.contains("听不清")) profile.setWeakPoints("listening");
        if (msg.contains("阅读") || msg.contains("看不懂") || msg.contains("长篇")) profile.setWeakPoints("reading");
        if (msg.contains("写作") || msg.contains("作文") || msg.contains("写不出")) profile.setWeakPoints("writing");
        if (msg.contains("翻译") || msg.contains("译文") || msg.contains("写不出")) profile.setWeakPoints("translation");

        if (profile.getMessageCount() > 100 && "struggling".equals(profile.getLevel())) profile.setLevel("poor");
        if (profile.getMessageCount() > 200 && "poor".equals(profile.getLevel())) profile.setLevel("average");
        if (profile.getMessageCount() > 500 && "average".equals(profile.getLevel())) profile.setLevel("good");

        try {
            redisTemplate.opsForValue().set(profileKey, profile, 7, TimeUnit.DAYS);
        } catch (Exception e) { /* ignore */ }

        // 2. 历史对话（使用 finalUserId）
        String historyKey = "history:" + finalUserId;
        List<Map<String, String>> history = null;
        try {
            history = (List<Map<String, String>>) redisTemplate.opsForValue().get(historyKey);
        } catch (Exception e) { /* ignore */ }

        if (history == null) {
            // 注意：数据库查询仍然用原始的 dbUserId（但你可能希望用 finalUserId，这里保持原逻辑：用传入的 userId）
            // 但数据库中存储的 user_id 应该与传入的原始值一致，所以这里仍用 userId（可能为 null，需处理）
            List<Conversation> convList = conversationMapper.SelectAllConversation(dbUserId);
            history = new ArrayList<>();
            for (Conversation c : convList) {
                Map<String, String> m = new HashMap<>();
                m.put("role", c.getRole());
                m.put("content", c.getContent());
                history.add(m);
            }
            try {
                redisTemplate.opsForValue().set(historyKey, history, 1, TimeUnit.HOURS);
            } catch (Exception e) { /* ignore */ }
        }

        // 3. 调用 Python（传递 finalUserId 作为 session_id）
        String aiReply = callPythonAI(msg, profile, finalUserId, history);
        String finalReply = aiReply;

        // 4. 保存对话到数据库（使用原始 userId，若为 null 则存 "default"）

        Conversation userConv = new Conversation();
        userConv.setUser_id(dbUserId);
        userConv.setRole("user");
        userConv.setContent(msg);
        conversationMapper.InsertConversation(userConv);

        Conversation aiConv = new Conversation();
        aiConv.setUser_id(dbUserId);
        aiConv.setRole("assistant");
        aiConv.setContent(finalReply);
        conversationMapper.InsertConversation(aiConv);

        try {
            redisTemplate.delete("history:" + finalUserId);
        } catch (Exception e) { /* ignore */ }

        return finalReply;
    }

    // 带图片消息
    public String processMessageWithImage(String msg, String imageBase64, String userId) {
        String finalUserId = toFinalUserId(userId);
        String dbUserId = finalUserId;

        Conversation userConv = new Conversation();
        userConv.setUser_id(dbUserId);
        userConv.setRole("user");
        userConv.setContent(msg + " [图片分析]");
        conversationMapper.InsertConversation(userConv);

        String url = pythonAiUrl + "/api/chat";
        Map<String, Object> requestBody = new HashMap<>();
        requestBody.put("msg", msg);
        requestBody.put("image_base64", imageBase64);
        requestBody.put("user_id", finalUserId);
        requestBody.put("session_id", finalUserId);
         // 传 finalUserId

        String aiReply;
        try {
            Map<String, Object> response = restTemplate.postForObject(url, requestBody, Map.class);
            if (response != null && Boolean.TRUE.equals(response.get("success"))) {
                Map<String, Object> data = (Map<String, Object>) response.get("data");
                aiReply = data != null && data.containsKey("response") ? (String) data.get("response") : "处理失败";
            } else {
                aiReply = "图片处理失败，请重试。";
            }
        } catch (Exception e) {
            System.out.println("=== 图片处理调用 Python 失败: " + e.getMessage());
            aiReply = "图片分析服务暂时不可用，请稍后重试。";
        }

        Conversation aiConv = new Conversation();
        aiConv.setUser_id(dbUserId);
        aiConv.setRole("assistant");
        aiConv.setContent(aiReply);
        conversationMapper.InsertConversation(aiConv);

        return aiReply;
    }

    // 调用 Python AI（非流式）
    private String callPythonAI(String msg, UserProfile profile, String finalUserId, List<Map<String, String>> history) {
        String url = pythonAiUrl + "/api/chat";
        try {
            Map<String, Object> requestBody = new HashMap<>();
            requestBody.put("msg", msg);
            requestBody.put("user_id", finalUserId);
            requestBody.put("session_id", finalUserId);
            requestBody.put("history", history);

            Map<String, Object> profileMap = new HashMap<>();
            profileMap.put("exam_type", profile.getExamType());
            profileMap.put("exam_goal", profile.getExamGoal());
            profileMap.put("level", profile.getLevel());
            profileMap.put("weak_points", profile.getWeakPoints());
            profileMap.put("message_count", profile.getMessageCount());
            requestBody.put("user_profile", profileMap);
            requestBody.put("profile", profileMap);

            System.out.println("=== 调用Python AI服务: " + url);
            Map<String, Object> response = restTemplate.postForObject(url, requestBody, Map.class);
            if (response != null && Boolean.TRUE.equals(response.get("success"))) {
                Map<String, Object> data = (Map<String, Object>) response.get("data");
                if (data != null && data.containsKey("response")) {
                    return (String) data.get("response");
                }
            }
            System.out.println("=== Python服务返回异常，切换到备用方案（直接调阿里云）===");
            return callAliyunAPIFallback(msg, profile);
        } catch (Exception e) {
            System.out.println("=== 调用Python服务失败: " + e.getMessage());
            e.printStackTrace();
            return callAliyunAPIFallback(msg, profile);
        }
    }

    // 阿里云备用（不变）
    private String callAliyunAPIFallback(String msg, UserProfile profile) {
        List<Map<String, String>> messages = new ArrayList<>();
        String profileText = String.format(
                "用户画像\n四级/六级：%s\n目标：%s\n水平：%s\n弱点：%s\n对话次数：%d",
                profile.getExamType(), profile.getExamGoal(), profile.getLevel(),
                profile.getWeakPoints(), profile.getMessageCount()
        );
        Map<String, String> systemMsg = new HashMap<>();
        systemMsg.put("role", "system");
        systemMsg.put("content",
                "【身份与职责】\n你是个人四六级英语助教，名字叫 NaNa。\n\n【用户画像】\n" + profileText + "\n\n【语言规则】\n1. 默认用中文回答。\n2. 除非用户要求翻译成英文，否则不要输出英文。\n3. 纯中文句子直接回复，不要纠错。");
        messages.add(systemMsg);
        Map<String, String> userMsgMap = new HashMap<>();
        userMsgMap.put("role", "user");
        userMsgMap.put("content", msg);
        messages.add(userMsgMap);

        if (dashscopeApiKey == null || dashscopeApiKey.isBlank()) {
            return "AI 服务未配置 API Key，请检查 dashscope.api.key 或 DASHSCOPE_API_KEY。";
        }

        String url = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions";
        org.springframework.http.HttpHeaders headers = new org.springframework.http.HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Authorization", "Bearer " + dashscopeApiKey);
        Map<String, Object> requestBody = new HashMap<>();
        requestBody.put("model", "qwen3.6-plus");
        requestBody.put("stream", false);
        requestBody.put("messages", messages);
        org.springframework.http.HttpEntity<Map<String, Object>> entity = new org.springframework.http.HttpEntity<>(requestBody, headers);
        try {
            Map<String, Object> response = restTemplate.postForObject(url, entity, Map.class);
            if (response != null && response.containsKey("choices")) {
                List<?> choices = (List<?>) response.get("choices");
                if (!choices.isEmpty()) {
                    Map<String, Object> firstChoice = (Map<String, Object>) choices.get(0);
                    Map<String, Object> message = (Map<String, Object>) firstChoice.get("message");
                    return (String) message.get("content");
                }
            }
            return "AI 回答失败，请稍后重试。";
        } catch (Exception e) {
            e.printStackTrace();
            return "AI 服务异常：" + e.getMessage();
        }
    }

    // ==================== 流式输出 ====================
    public SseEmitter processMessageStream(String msg, String userId) {
        String finalUserId = toFinalUserId(userId);
        String dbUserId = finalUserId;

        // 1. 用户画像（finalUserId）
        String profileKey = "profile:" + finalUserId;
        UserProfile loadedProfile;
        try {
            loadedProfile = (UserProfile) redisTemplate.opsForValue().get(profileKey);
        } catch (Exception e) {
            loadedProfile = null;
        }
        if (loadedProfile == null) loadedProfile = new UserProfile();
        final UserProfile profile = loadedProfile;
        profile.setMessageCount(profile.getMessageCount() + 1);

        // 画像分析（同上，省略重复代码，保持原逻辑）
        if (msg.contains("四级") || msg.contains("CET-4")) profile.setExamType("四级");
        if (msg.contains("六级") || msg.contains("CET-6")) profile.setExamType("六级");
        if (msg.contains("高分") || msg.contains("过600分") || msg.contains("过650分")) profile.setExamGoal("high");
        if (msg.contains("想过") || msg.contains("过四级") || msg.contains("过六级") || msg.contains("想过四级") || msg.contains("想过六级")) {
            profile.setExamGoal("pass");
        }
        if (msg.contains("基础差") || msg.contains("英语不好") || msg.contains("很弱")) profile.setLevel("poor");
        if (msg.contains("基础一般") || msg.contains("中等")) profile.setLevel("average");
        if (msg.contains("基础不错") || msg.contains("英语还行") || msg.contains("底子好")) profile.setLevel("good");
        if (msg.contains("考了多次") || msg.contains("几次没过") || msg.contains("屡次")) profile.setLevel("struggling");
        if (msg.contains("单词") || msg.contains("词汇") || msg.contains("背不下来")) profile.setWeakPoints("vocabulary");
        if (msg.contains("语法") || msg.contains("句型") || msg.contains("句子结构")) profile.setWeakPoints("grammar");
        if (msg.contains("听力") || msg.contains("听不懂") || msg.contains("听不清")) profile.setWeakPoints("listening");
        if (msg.contains("阅读") || msg.contains("看不懂") || msg.contains("长篇")) profile.setWeakPoints("reading");
        if (msg.contains("写作") || msg.contains("作文") || msg.contains("写不出")) profile.setWeakPoints("writing");
        if (msg.contains("翻译") || msg.contains("译文") || msg.contains("写不出")) profile.setWeakPoints("translation");
        if (profile.getMessageCount() > 100 && "struggling".equals(profile.getLevel())) profile.setLevel("poor");
        if (profile.getMessageCount() > 200 && "poor".equals(profile.getLevel())) profile.setLevel("average");
        if (profile.getMessageCount() > 500 && "average".equals(profile.getLevel())) profile.setLevel("good");

        try {
            redisTemplate.opsForValue().set(profileKey, profile, 7, TimeUnit.DAYS);
        } catch (Exception e) { /* ignore */ }

        String historyKey = "history:" + finalUserId;
        List<Map<String, String>> history = null;
        try {
            history = (List<Map<String, String>>) redisTemplate.opsForValue().get(historyKey);
        } catch (Exception e) { /* ignore */ }

        if (history == null) {
            List<Conversation> convList = conversationMapper.SelectAllConversation(dbUserId);
            history = new ArrayList<>();
            for (Conversation c : convList) {
                Map<String, String> m = new HashMap<>();
                m.put("role", c.getRole());
                m.put("content", c.getContent());
                history.add(m);
            }
            try {
                redisTemplate.opsForValue().set(historyKey, history, 1, TimeUnit.HOURS);
            } catch (Exception e) { /* ignore */ }
        }

        // 2. 保存用户消息（数据库用 dbUserId）
        Conversation userConv = new Conversation();
        userConv.setUser_id(dbUserId);
        userConv.setRole("user");
        userConv.setContent(msg);
        conversationMapper.InsertConversation(userConv);
        try {
            redisTemplate.delete(historyKey);
        } catch (Exception e) { /* ignore */ }

        // 3. 创建 SseEmitter
        SseEmitter emitter = new SseEmitter(0L);
        final List<Map<String, String>> finalHistory = history;
        streamingExecutor.submit(() -> {
            try {
                String fullReply = callPythonAIStream(msg, profile, emitter, finalUserId, finalHistory);
                Conversation aiConv = new Conversation();
                aiConv.setUser_id(dbUserId);
                aiConv.setRole("assistant");
                aiConv.setContent(fullReply);
                conversationMapper.InsertConversation(aiConv);
                emitter.complete();
            } catch (Exception e) {
                System.out.println("=== Python streaming failed: " + e.getMessage());
                e.printStackTrace();
                fallbackStream(msg, profile, emitter, finalUserId, dbUserId);
            }
        });
        return emitter;
    }

    // 流式调用 Python
    private String callPythonAIStream(String msg, UserProfile profile, SseEmitter emitter, String finalUserId, List<Map<String, String>> history) throws IOException {
        String url = pythonAiUrl + "/api/chat/stream";
        Map<String, Object> requestBody = new HashMap<>();
        requestBody.put("msg", msg);
        requestBody.put("user_id", finalUserId);
        requestBody.put("session_id", finalUserId);
        requestBody.put("history", history);  // 关键

        Map<String, Object> profileMap = new HashMap<>();
        profileMap.put("exam_type", profile.getExamType());
        profileMap.put("exam_goal", profile.getExamGoal());
        profileMap.put("level", profile.getLevel());
        profileMap.put("weak_points", profile.getWeakPoints());
        profileMap.put("message_count", profile.getMessageCount());
        requestBody.put("profile", profileMap);
        requestBody.put("user_profile", profileMap);

        return restTemplate.execute(url, HttpMethod.POST,
                request -> {
                    request.getHeaders().setContentType(MediaType.APPLICATION_JSON);
                    objectMapper.writeValue(request.getBody(), requestBody);
                },
                response -> {
                    StringBuilder fullReply = new StringBuilder();
                    try (BufferedReader reader = new BufferedReader(
                            new InputStreamReader(response.getBody(), StandardCharsets.UTF_8))) {
                        String line;
                        while ((line = reader.readLine()) != null) {
                            if (line.startsWith("data: ")) {
                                String jsonStr = line.substring(6);
                                Map<String, Object> data = objectMapper.readValue(jsonStr, Map.class);
                                String content = data.get("content") != null ? data.get("content").toString() : "";
                                fullReply.append(content);
                                emitter.send(data);
                                if (Boolean.TRUE.equals(data.get("done"))) break;
                            }
                        }
                    }
                    return fullReply.toString();
                }
        );
    }

    // 降级处理（增加 dbUserId 参数）
    private void fallbackStream(String msg, UserProfile profile, SseEmitter emitter, String finalUserId, String dbUserId) {
        try {
            String reply = callAliyunAPIFallback(msg, profile);
            Map<String, Object> data = new HashMap<>();
            data.put("content", reply);
            data.put("done", false);
            emitter.send(data);
            Map<String, Object> done = new HashMap<>();
            done.put("content", "");
            done.put("done", true);
            emitter.send(done);

            Conversation aiConv = new Conversation();
            aiConv.setUser_id(dbUserId);
            aiConv.setRole("assistant");
            aiConv.setContent(reply);
            conversationMapper.InsertConversation(aiConv);
            emitter.complete();
        } catch (Exception e) {
            System.out.println("=== Fallback also failed: " + e.getMessage());
            emitter.completeWithError(e);
        }
    }
}