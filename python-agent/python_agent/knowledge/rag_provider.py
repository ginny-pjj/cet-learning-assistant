# knowledge/rag_provider.py
"""
RAG 知识层 - 知识库检索和上传功能
"""
import sys
import os

# 添加父目录到路径，方便导入
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from knowledge.knowledge_base import KnowledgeBaseService
from knowledge.rag import RagService
import config_data as config


class RAGSkill:
    """RAG 技能：知识库上传和检索"""
    
    def __init__(self):
        print("初始化 RAG Skill...")
        self.kb_service = KnowledgeBaseService()  # 上传用
        self.rag_service = RagService()            # 检索用
        print("RAG Skill 初始化完成")
    
    def upload_document(self, content: str, filename: str) -> str:
        """
        上传文档到知识库
        
        参数:
            content: 文档内容
            filename: 文件名
            
        返回:
            处理结果消息
        """
        print(f"上传文档: {filename}, 内容长度: {len(content)}")
        result = self.kb_service.upload_by_str(content, filename)
        return result
    
    def search_knowledge(self, question: str, session_id: str = "default") -> str:
        print(f"检索知识: {question}  session_id={session_id}")
        result = self.rag_service.chain.invoke(
            {"input": question},
            config.get_session_config(session_id)
        )
        return result
    
    def search_documents(self, question: str, k: int = 4) -> list:
        """
        检索相关文档片段（返回原始文档，不调用大模型）
        
        参数:
            question: 查询问题
            k: 返回文档数量
            
        返回:
            文档片段列表
        """
        retriever = self.rag_service.vector_service.get_retriever(
            search_kwargs={"k": k}
        )
        docs = retriever.invoke(question)
        return [doc.page_content for doc in docs]

