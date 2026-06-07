package com.example.demo.Controller;

import com.example.demo.Service.ChatService;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.util.Map;

@RestController
public class ChatController {

    @Autowired
    private ChatService chatService;

    @GetMapping("/chat")
    public String chat(
            @RequestParam("msg") String msg,
            @RequestParam(value = "userId", defaultValue = "default") String userId) {
        return chatService.processMessage(msg,userId);
    }

    @GetMapping("/chat/stream")
    public SseEmitter chatStream(
            @RequestParam("msg") String msg,
            @RequestParam(value = "userId", defaultValue = "default") String userId,
            HttpServletResponse response
            ) {
        response.setBufferSize(0);  // 关闭响应缓冲，确保 SSE 立即刷新
        return chatService.processMessageStream(msg,userId);
    }

    @PostMapping("/chat/image")
    public String chatWithImage(@RequestBody Map<String, String> body) {
        String msg = body.getOrDefault("msg", "请分析这张图片");
        String image = body.get("image");
        String userId = body.getOrDefault("userId", "default");
        return chatService.processMessageWithImage(msg, image,userId);
    }
}