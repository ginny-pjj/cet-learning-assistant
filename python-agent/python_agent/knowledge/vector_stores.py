from langchain_chroma import Chroma
from langchain_community.embeddings import DashScopeEmbeddings
import config_data as config

class VectorStoreService:
    def __init__(self, embedding=None):
        if embedding is None:
            embedding = DashScopeEmbeddings(model=config.embedding_model_name)
        self.embedding = embedding
        self.vectorstore = Chroma(
            collection_name=config.collection_name,
            embedding_function=self.embedding,
            persist_directory=config.persist_directory
        )
    
    def get_retriever(self, search_kwargs=None):
        if search_kwargs is None:
            search_kwargs = {"k": config.similarity_threshold}
        return self.vectorstore.as_retriever(search_kwargs=search_kwargs)