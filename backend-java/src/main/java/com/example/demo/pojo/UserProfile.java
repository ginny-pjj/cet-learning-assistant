package com.example.demo.pojo;

public class UserProfile {
    private String examType;
    private String examGoal;
    private String Level;
    private int messageCount;
    private String weakPoints;

    public UserProfile(String examType, String examGoal, String level, int messageCount, String weakPoints) {
        this.examType = examType;
        this.examGoal = examGoal;
        this.Level = level;
        this.messageCount = messageCount;
        this.weakPoints = weakPoints;
    }
    public UserProfile() {
    }

    public String getExamType() {
        return examType;
    }

    public void setExamType(String examType) {
        this.examType = examType;
    }

    public String getExamGoal() {
        return examGoal;
    }

    public void setExamGoal(String examGoal) {
        this.examGoal = examGoal;
    }

    public String getLevel() {
        return Level;
    }

    public void setLevel(String level) {
        Level = level;
    }

    public int getMessageCount() {
        return messageCount;
    }

    public void setMessageCount(int messageCount) {
        this.messageCount = messageCount;
    }

    public String getWeakPoints() {
        return weakPoints;
    }

    public void setWeakPoints(String weakPoints) {
        this.weakPoints = weakPoints;
    }
}
