package com.example.demo.pojo;

public class Conversation {
private int id;
private String user_id;
private String role;
private String content;
private String create_time;

public Conversation(int id, String user_id, String role, String content, String create_time) {
        this.id = id;
        this.user_id = user_id;
        this.role = role;
        this.content = content;
        this.create_time = create_time;
    }
    public Conversation() {
    }

    public int getId() {
        return id;
    }

    public void setId(int id) {
        this.id = id;
    }

    public String getUser_id() {
        return user_id;
    }

    public void setUser_id(String user_id) {
        this.user_id = user_id;
    }

    public String getRole() {
        return role;
    }

    public void setRole(String role) {
        this.role = role;
    }

    public String getContent() {
        return content;
    }

    public void setContent(String content) {
        this.content = content;
    }

    public String getCreate_time() {
        return create_time;
    }

    public void setCreate_time(String create_time) {
        this.create_time = create_time;
    }
    @Override
    public String toString() {
        return id + " " + user_id + " " + role + " " + content + " " + create_time;}
}
