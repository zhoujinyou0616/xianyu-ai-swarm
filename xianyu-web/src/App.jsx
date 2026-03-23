import React, { useState } from 'react'
import './App.css'

const App = () => {
  const [activeTab, setActiveTab] = useState('message')

  const tabs = [
    { id: 'message', label: '消息', icon: '💬' },
    { id: 'product', label: '商品', icon: '📦' },
    { id: 'customer', label: '客户', icon: '👥' },
    { id: 'marketing', label: '营销', icon: '📢' },
    { id: 'procurement', label: '采购', icon: '📦' },
    { id: 'shipping', label: '发货', icon: '🚚' }
  ]

  return (
    <div style={styles.container}>
      {/* 头部 */}
      <header style={styles.header}>
        <h1 style={styles.title}>🐟 闲鱼 AI 客服系统</h1>
        <p style={styles.subtitle}>智能客服助手 · 提升销售转化率</p>
      </header>

      {/* 主要内容 */}
      <main style={styles.main}>
        {activeTab === 'message' && <MessageScreen />}
        {activeTab === 'product' && <ProductScreen />}
        {activeTab === 'customer' && <CustomerScreen />}
        {activeTab === 'marketing' && <MarketingScreen />}
        {activeTab === 'procurement' && <ProcurementScreen />}
        {activeTab === 'shipping' && <ShippingScreen />}
      </main>

      {/* 底部导航 */}
      <nav style={styles.nav}>
        {tabs.map(tab => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            style={{
              ...styles.navButton,
              backgroundColor: activeTab === tab.id ? '#FF6B35' : 'transparent',
              color: activeTab === tab.id ? 'white' : '#666'
            }}
          >
            <span style={styles.navIcon}>{tab.icon}</span>
            <span style={styles.navLabel}>{tab.label}</span>
          </button>
        ))}
      </nav>
    </div>
  )
}

// 简单的页面组件
const MessageScreen = () => (
  <div style={styles.screen}>
    <h2>消息中心</h2>
    <p>管理客户消息和 AI 自动回复</p>
    <div style={styles.card}>
      <h3>最新消息</h3>
      <p>客户 A: 询问价格</p>
      <p>客户 B: 咨询库存</p>
    </div>
  </div>
)

const ProductScreen = () => (
  <div style={styles.screen}>
    <h2>商品管理</h2>
    <p>管理您的闲鱼商品</p>
    <div style={styles.card}>
      <h3>商品列表</h3>
      <p>商品 1: iPhone 15 Pro - ¥7999</p>
      <p>商品 2: MacBook Pro - ¥12999</p>
    </div>
  </div>
)

const CustomerScreen = () => (
  <div style={styles.screen}>
    <h2>客户管理</h2>
    <p>查看客户信息和购买历史</p>
    <div style={styles.card}>
      <h3>客户画像</h3>
      <p>VIP 客户: 12 位</p>
      <p>活跃客户: 45 位</p>
    </div>
  </div>
)

const MarketingScreen = () => (
  <div style={styles.screen}>
    <h2>📢 营销中心</h2>
    <p>朋友圈文案生成、商品优化、促销活动</p>
    <div style={styles.card}>
      <h3>功能列表</h3>
      <p>✨ 朋友圈文案生成</p>
      <p>✨ 商品标题优化</p>
      <p>✨ 创建促销活动</p>
    </div>
  </div>
)

const ProcurementScreen = () => (
  <div style={styles.screen}>
    <h2>📦 采购管理</h2>
    <p>库存监控、需求预测、采购清单</p>
    <div style={styles.card}>
      <h3>库存状态</h3>
      <p>总商品: 10 件</p>
      <p>低库存: 3 件</p>
      <p>建议补货: 立即</p>
    </div>
  </div>
)

const ShippingScreen = () => (
  <div style={styles.screen}>
    <h2>🚚 发货管理</h2>
    <p>智能快递选择、发货标签、物流跟踪</p>
    <div style={styles.card}>
      <h3>推荐快递</h3>
      <p>顺丰速运 - ¥18</p>
      <p>预计时效: 1 天</p>
    </div>
  </div>
)

const styles = {
  container: {
    minHeight: '100vh',
    display: 'flex',
    flexDirection: 'column',
    fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
  },
  header: {
    padding: '20px',
    textAlign: 'center',
    backgroundColor: '#FF6B35',
    color: 'white'
  },
  title: {
    margin: 0,
    fontSize: '24px'
  },
  subtitle: {
    margin: '5px 0 0 0',
    fontSize: '14px',
    opacity: 0.9
  },
  main: {
    flex: 1,
    padding: '20px',
    backgroundColor: '#f5f5f5'
  },
  screen: {
    maxWidth: '800px',
    margin: '0 auto'
  },
  card: {
    backgroundColor: 'white',
    padding: '20px',
    borderRadius: '8px',
    marginTop: '20px',
    boxShadow: '0 2px 4px rgba(0,0,0,0.1)'
  },
  nav: {
    display: 'flex',
    justifyContent: 'space-around',
    padding: '10px',
    backgroundColor: 'white',
    borderTop: '1px solid #e0e0e0'
  },
  navButton: {
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    padding: '10px 15px',
    border: 'none',
    borderRadius: '8px',
    cursor: 'pointer',
    transition: 'all 0.3s'
  },
  navIcon: {
    fontSize: '20px',
    marginBottom: '5px'
  },
  navLabel: {
    fontSize: '12px'
  }
}

export default App
