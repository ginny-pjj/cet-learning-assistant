package com.example.demo;

import com.example.demo.Mapper.ConversationMapper;
import com.example.demo.pojo.Conversation;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.List;

@SpringBootTest
class Demo3ApplicationTests {

    @Autowired
    private ConversationMapper conversationMapper;

    @Test
    void testInsertAndSelect() {
        // 插入一条测试数据
        Conversation conv = new Conversation();
        conv.setUser_id("testUser");
        conv.setRole("user");
        conv.setContent("Hello, this is a test.");
        conversationMapper.InsertConversation(conv);

        // 查询并打印
        List<Conversation> list = conversationMapper.SelectAllConversation("testUser");
        for (Conversation c : list) {
            System.out.println(c);
        }
    }
}