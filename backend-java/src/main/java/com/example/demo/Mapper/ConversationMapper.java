package com.example.demo.Mapper;


import com.example.demo.pojo.Conversation;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Select;

import java.util.List;

@Mapper
public interface ConversationMapper {
    //插入一条信息
    @Insert("insert into conversation(user_id,role,content) values (#{user_id},#{role},#{content})")
    void InsertConversation(Conversation conversation);
    //查询某个用户的所以对话历史按时间升序
    @Select("select * from conversation where user_id=#{user_id} order by create_time")
    List<Conversation> SelectAllConversation(String user_id);


}

