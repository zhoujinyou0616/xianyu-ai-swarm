"""
记忆层 - 商品知识 Agent
负责商品知识管理和 RAG 检索
"""

from base_agent import BaseAgent
from typing import Dict, Any, List
from loguru import logger
from database import SessionLocal, Product, ProductKnowledge
from vector_db import VectorDatabase


class ProductKnowledgeAgent(BaseAgent):
    """商品知识 Agent - 记忆层"""
    
    def __init__(self, message_bus):
        """初始化商品知识 Agent"""
        super().__init__("product_knowledge", message_bus)
        self.db = SessionLocal()
        self.vdb = VectorDatabase("./data/chroma_product")
        self.query_count = 0
        logger.info(f"📦 {self.name} 初始化完成")
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理消息
        
        Args:
            message: 消息内容
            
        Returns:
            处理结果
        """
        action = message.get("action")
        
        if action == "add_product":
            return await self.add_product(message["payload"])
        elif action == "add_knowledge":
            return await self.add_knowledge(message["payload"])
        elif action == "query_product":
            return await self.query_product(message["payload"])
        elif action == "update_product":
            return await self.update_product(message["payload"])
        else:
            return {"error": f"未知动作: {action}"}
    
    async def add_product(self, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        添加商品
        
        Args:
            product_data: 商品数据
            
        Returns:
            商品信息
        """
        product_id = product_data.get("id")
        
        # 创建商品记录
        product = Product(
            id=product_id,
            xianyu_id=product_data.get("xianyu_id"),
            title=product_data.get("title"),
            description=product_data.get("description"),
            category=product_data.get("category"),
            price=product_data.get("price"),
            cost=product_data.get("cost", 0),
            stock=product_data.get("stock", 1)
        )
        
        self.db.add(product)
        self.db.commit()
        
        # 自动生成知识
        await self._auto_generate_knowledge(product)
        
        logger.info(f"✨ 商品已添加: {product.title}")
        
        return {
            "id": product.id,
            "title": product.title,
            "price": product.price
        }
    
    async def add_knowledge(self, knowledge_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        添加商品知识
        
        Args:
            knowledge_data: 知识数据
            
        Returns:
            知识ID
        """
        product_id = knowledge_data.get("product_id")
        knowledge_type = knowledge_data.get("type", "general")
        content = knowledge_data.get("content")
        
        # 创建知识记录
        knowledge = ProductKnowledge(
            id=f"knowledge_{product_id}_{len(content)}",
            product_id=product_id,
            knowledge_type=knowledge_type,
            content=content
        )
        
        self.db.add(knowledge)
        self.db.commit()
        
        # 添加到向量库
        embedding_id = self.vdb.add_product_knowledge(
            product_id,
            content,
            metadata={
                "type": knowledge_type,
                "product_id": product_id
            }
        )
        
        # 更新嵌入ID
        knowledge.embedding_id = embedding_id
        self.db.commit()
        
        logger.info(f"📚 知识已添加: {product_id} | {knowledge_type}")
        
        return {
            "knowledge_id": knowledge.id,
            "embedding_id": embedding_id
        }
    
    async def query_product(self, query_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        查询商品知识（RAG 检索）
        
        Args:
            query_data: 查询数据
            
        Returns:
            检索结果
        """
        product_id = query_data.get("product_id")
        question = query_data.get("question")
        n_results = query_data.get("n_results", 3)
        
        # 1. 查询数据库基础信息
        product = self.db.query(Product).filter_by(id=product_id).first()
        
        if not product:
            return {"error": "商品不存在"}
        
        # 2. 向量检索相关知识
        vector_results = self.vdb.query_product_knowledge(
            question,
            n_results=n_results,
            where={"product_id": product_id}
        )
        
        # 3. 组合知识
        knowledge_context = "\n".join(vector_results["documents"]) if vector_results["documents"] else ""
        
        self.query_count += 1
        
        result = {
            "product_id": product_id,
            "product_title": product.title,
            "product_price": product.price,
            "product_category": product.category,
            "knowledge": knowledge_context,
            "confidence": 1 - min(vector_results["distances"][0], 1) if vector_results["distances"] else 0
        }
        
        logger.info(f"🔍 知识查询: {product_id} | 置信度: {result['confidence']:.2f}")
        
        return result
    
    async def update_product(self, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """更新商品信息"""
        product_id = product_data.get("id")
        updates = product_data.get("updates", {})
        
        product = self.db.query(Product).filter_by(id=product_id).first()
        
        if product:
            for key, value in updates.items():
                if hasattr(product, key):
                    setattr(product, key, value)
            
            self.db.commit()
            logger.info(f"📝 商品已更新: {product_id}")
        
        return {"product_id": product_id, "updated": True}
    
    async def _auto_generate_knowledge(self, product: Product):
        """自动生成商品知识"""
        # 基于商品信息自动生成知识
        knowledge_items = []
        
        # 商品描述
        if product.description:
            knowledge_items.append({
                "type": "description",
                "content": f"{product.title}: {product.description}"
            })
        
        # 价格信息
        knowledge_items.append({
            "type": "price",
            "content": f"{product.title} 售价 {product.price} 元"
        })
        
        # 分类信息
        if product.category:
            knowledge_items.append({
                "type": "category",
                "content": f"{product.title} 属于 {product.category} 类别"
            })
        
        # 批量添加知识
        for item in knowledge_items:
            await self.add_knowledge({
                "product_id": product.id,
                "type": item["type"],
                "content": item["content"]
            })
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "query_count": self.query_count,
            "total_products": self.db.query(Product).count(),
            "total_knowledge": self.db.query(ProductKnowledge).count(),
            "vector_stats": self.vdb.get_stats(),
            "status": self.status
        }
    
    def cleanup(self):
        """清理资源"""
        self.db.close()
