"""
向量数据库管理器
基于 Chroma 实现商品知识向量存储和检索
"""

import chromadb
from chromadb.config import Settings
from typing import List, Dict, Any, Optional
from loguru import logger
import os


class VectorDatabase:
    """向量数据库管理器"""
    
    def __init__(self, persist_directory: str = './data/chroma'):
        """
        初始化向量数据库
        
        Args:
            persist_directory: 持久化目录
        """
        # 确保目录存在
        os.makedirs(persist_directory, exist_ok=True)
        
        # 初始化 Chroma 客户端（新 API）
        self.client = chromadb.PersistentClient(path=persist_directory)
        
        # 创建集合
        self.product_knowledge = self._get_or_create_collection(
            "product_knowledge",
            metadata={"hnsw:space": "cosine", "description": "商品知识向量库"}
        )
        
        self.customer_profiles = self._get_or_create_collection(
            "customer_profiles",
            metadata={"hnsw:space": "cosine", "description": "客户画像向量库"}
        )
        
        self.marketing_templates = self._get_or_create_collection(
            "marketing_templates",
            metadata={"hnsw:space": "cosine", "description": "营销模板向量库"}
        )
        
        logger.success("✅ 向量数据库初始化完成")
    
    def _get_or_create_collection(self, name: str, metadata: Dict = None):
        """获取或创建集合"""
        try:
            return self.client.get_collection(name=name)
        except chromadb.exceptions.InvalidCollectionException:
            # 集合不存在，创建新集合
            return self.client.create_collection(
                name=name,
                metadata=metadata or {}
            )
    
    # ==================== 商品知识管理 ====================
    
    def add_product_knowledge(
        self,
        product_id: str,
        knowledge: str,
        metadata: Dict[str, Any] = None
    ) -> str:
        """
        添加商品知识
        
        Args:
            product_id: 商品ID
            knowledge: 知识内容
            metadata: 元数据
            
        Returns:
            向量ID
        """
        vector_id = f"product_{product_id}_{len(self.product_knowledge.get()['ids'])}"
        
        self.product_knowledge.add(
            documents=[knowledge],
            metadatas=[metadata or {"product_id": product_id}],
            ids=[vector_id]
        )
        
        logger.info(f"📚 商品知识已添加: {product_id}")
        return vector_id
    
    def query_product_knowledge(
        self,
        query: str,
        n_results: int = 3,
        where: Dict = None
    ) -> Dict[str, Any]:
        """
        查询商品知识
        
        Args:
            query: 查询文本
            n_results: 返回结果数量
            where: 过滤条件
            
        Returns:
            查询结果
        """
        results = self.product_knowledge.query(
            query_texts=[query],
            n_results=n_results,
            where=where
        )
        
        return {
            "documents": results.get("documents", [[]])[0],
            "metadatas": results.get("metadatas", [[]])[0],
            "distances": results.get("distances", [[]])[0]
        }
    
    def update_product_knowledge(
        self,
        vector_id: str,
        knowledge: str,
        metadata: Dict[str, Any] = None
    ):
        """更新商品知识"""
        self.product_knowledge.update(
            ids=[vector_id],
            documents=[knowledge],
            metadatas=[metadata]
        )
        
        logger.info(f"📝 商品知识已更新: {vector_id}")
    
    def delete_product_knowledge(self, vector_id: str):
        """删除商品知识"""
        self.product_knowledge.delete(ids=[vector_id])
        logger.info(f"🗑️ 商品知识已删除: {vector_id}")
    
    # ==================== 客户画像管理 ====================
    
    def add_customer_profile(
        self,
        customer_id: str,
        profile_summary: str,
        metadata: Dict[str, Any] = None
    ) -> str:
        """
        添加客户画像向量
        
        Args:
            customer_id: 客户ID
            profile_summary: 画像摘要
            metadata: 元数据
            
        Returns:
            向量ID
        """
        vector_id = f"customer_{customer_id}"
        
        self.customer_profiles.upsert(
            documents=[profile_summary],
            metadatas=[metadata or {"customer_id": customer_id}],
            ids=[vector_id]
        )
        
        logger.info(f"👤 客户画像已添加: {customer_id}")
        return vector_id
    
    def query_similar_customers(
        self,
        query: str,
        n_results: int = 5
    ) -> Dict[str, Any]:
        """
        查询相似客户
        
        Args:
            query: 查询文本
            n_results: 返回结果数量
            
        Returns:
            相似客户列表
        """
        results = self.customer_profiles.query(
            query_texts=[query],
            n_results=n_results
        )
        
        return {
            "documents": results.get("documents", [[]])[0],
            "metadatas": results.get("metadatas", [[]])[0],
            "distances": results.get("distances", [[]])[0]
        }
    
    # ==================== 营销模板管理 ====================
    
    def add_marketing_template(
        self,
        template_id: str,
        content: str,
        metadata: Dict[str, Any] = None
    ) -> str:
        """
        添加营销模板
        
        Args:
            template_id: 模板ID
            content: 模板内容
            metadata: 元数据（类型、效果等）
            
        Returns:
            向量ID
        """
        vector_id = f"template_{template_id}"
        
        self.marketing_templates.upsert(
            documents=[content],
            metadatas=[metadata or {"template_id": template_id}],
            ids=[vector_id]
        )
        
        logger.info(f"📢 营销模板已添加: {template_id}")
        return vector_id
    
    def query_marketing_template(
        self,
        query: str,
        n_results: int = 3,
        where: Dict = None
    ) -> Dict[str, Any]:
        """
        查询营销模板
        
        Args:
            query: 查询文本
            n_results: 返回结果数量
            where: 过滤条件
            
        Returns:
            模板列表
        """
        results = self.marketing_templates.query(
            query_texts=[query],
            n_results=n_results,
            where=where
        )
        
        return {
            "documents": results.get("documents", [[]])[0],
            "metadatas": results.get("metadatas", [[]])[0],
            "distances": results.get("distances", [[]])[0]
        }
    
    # ==================== 统计信息 ====================
    
    def get_stats(self) -> Dict[str, int]:
        """获取统计信息"""
        return {
            "product_knowledge_count": self.product_knowledge.count(),
            "customer_profiles_count": self.customer_profiles.count(),
            "marketing_templates_count": self.marketing_templates.count()
        }
    
    def clear_all(self):
        """清空所有数据"""
        self.client.delete_collection("product_knowledge")
        self.client.delete_collection("customer_profiles")
        self.client.delete_collection("marketing_templates")
        
        logger.warning("⚠️ 所有向量数据已清空")


# 全局向量数据库实例
_vector_db: Optional[VectorDatabase] = None


def get_vector_db() -> VectorDatabase:
    """获取全局向量数据库实例"""
    global _vector_db
    if _vector_db is None:
        _vector_db = VectorDatabase()
    return _vector_db
