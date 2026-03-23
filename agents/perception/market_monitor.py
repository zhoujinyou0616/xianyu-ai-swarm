"""
感知层 - 市场监控 Agent
负责监控市场动态、热门商品、价格趋势
"""

from base_agent import BaseAgent
from typing import Dict, Any, List
from loguru import logger
import asyncio
from datetime import datetime


class MarketMonitorAgent(BaseAgent):
    """市场监控 Agent - 感知层"""
    
    # 热门品类
    HOT_CATEGORIES = ["手机", "电脑", "服饰", "美妆", "家居"]
    
    def __init__(self, message_bus):
        """初始化市场监控 Agent"""
        super().__init__("market_monitor", message_bus)
        self.scan_count = 0
        self.price_history = {}
        logger.info(f"📊 {self.name} 初始化完成")
    
    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理消息
        
        Args:
            message: 消息内容
            
        Returns:
            处理结果
        """
        action = message.get("action")
        
        if action == "scan_market":
            return await self.scan_market(message["payload"])
        elif action == "track_price":
            return await self.track_price(message["payload"])
        elif action == "analyze_trends":
            return await self.analyze_trends(message["payload"])
        else:
            return {"error": f"未知动作: {action}"}
    
    async def scan_market(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        扫描市场热门商品
        
        Args:
            params: 扫描参数
            
        Returns:
            热门商品列表
        """
        category = params.get("category", "全部")
        
        logger.info(f"🔍 扫描市场: {category}")
        
        # TODO: 实现真实的市场扫描（使用 Playwright）
        # 这里返回模拟数据
        hot_items = await self._mock_scan(category)
        
        # 发布到记忆层
        await self.publish("memory", "market_data", {
            "category": category,
            "hot_items": hot_items,
            "timestamp": datetime.now().isoformat()
        })
        
        self.scan_count += 1
        
        return {
            "category": category,
            "hot_items": hot_items,
            "scan_time": datetime.now().isoformat()
        }
    
    async def track_price(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        追踪价格趋势
        
        Args:
            params: 追踪参数
            
        Returns:
            价格趋势数据
        """
        product_id = params.get("product_id")
        
        # 记录价格历史
        if product_id not in self.price_history:
            self.price_history[product_id] = []
        
        # TODO: 实现真实的价格追踪
        current_price = params.get("price", 0)
        self.price_history[product_id].append({
            "price": current_price,
            "timestamp": datetime.now().isoformat()
        })
        
        # 计算趋势
        trend = self._calculate_trend(product_id)
        
        return {
            "product_id": product_id,
            "current_price": current_price,
            "trend": trend,
            "history_count": len(self.price_history[product_id])
        }
    
    async def analyze_trends(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """分析市场趋势"""
        category = params.get("category")
        
        # TODO: 实现趋势分析
        trends = {
            "hot_categories": self.HOT_CATEGORIES[:3],
            "price_changes": [],
            "demand_forecast": "稳定"
        }
        
        return trends
    
    async def _mock_scan(self, category: str) -> List[Dict[str, Any]]:
        """模拟市场扫描（待实现真实扫描）"""
        # 模拟热门商品数据
        mock_items = [
            {
                "title": f"热门{category}商品1",
                "price": 299,
                "views": 1500,
                "likes": 120
            },
            {
                "title": f"热门{category}商品2",
                "price": 199,
                "views": 980,
                "likes": 85
            }
        ]
        
        return mock_items
    
    def _calculate_trend(self, product_id: str) -> str:
        """计算价格趋势"""
        history = self.price_history.get(product_id, [])
        
        if len(history) < 2:
            return "数据不足"
        
        recent = history[-2:]
        if recent[1]["price"] > recent[0]["price"]:
            return "上涨"
        elif recent[1]["price"] < recent[0]["price"]:
            return "下跌"
        else:
            return "稳定"
    
    async def start_periodic_scan(self, interval: int = 3600):
        """
        启动定时扫描
        
        Args:
            interval: 扫描间隔（秒）
        """
        logger.info(f"⏰ 启动定时扫描，间隔: {interval}秒")
        
        while self.status == "running":
            try:
                # 扫描所有热门品类
                for category in self.HOT_CATEGORIES:
                    await self.scan_market({"category": category})
                    await asyncio.sleep(10)  # 品类间间隔
                
                # 等待下一轮
                await asyncio.sleep(interval)
                
            except Exception as e:
                logger.error(f"❌ 定时扫描错误: {e}")
                await asyncio.sleep(60)
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "scan_count": self.scan_count,
            "tracked_products": len(self.price_history),
            "status": self.status
        }
