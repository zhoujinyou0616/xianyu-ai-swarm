import React from 'react';
import { NavigationContainer } from '@react-navigation/native';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { MaterialCommunityIcons } from '@expo/vector-icons';
import MessageListScreen from '../screens/Message/MessageListScreen';
import MessageDetailScreen from '../screens/Message/MessageDetailScreen';
import ProductListScreen from '../screens/Product/ProductListScreen';
import ProductDetailScreen from '../screens/Product/ProductDetailScreen';
import CustomerListScreen from '../screens/Customer/CustomerListScreen';
import CustomerDetailScreen from '../screens/Customer/CustomerDetailScreen';
import SettingsScreen from '../screens/Settings/SettingsScreen';
import AIConfigScreen from '../screens/Settings/AIConfigScreen';
import NotificationConfigScreen from '../screens/Settings/NotificationConfigScreen';
import MessageTemplateScreen from '../screens/Settings/MessageTemplateScreen';
import NegotiationStrategyScreen from '../screens/Settings/NegotiationStrategyScreen';
import AccountScreen from '../screens/Settings/AccountScreen';
import BrowserAgentScreen from '../screens/Settings/BrowserAgentScreen';
import HelpScreen from '../screens/Settings/HelpScreen';
import AboutScreen from '../screens/Settings/AboutScreen';
import StatsScreen from '../screens/Stats/StatsScreen';
import CopilotScreen from '../screens/Copilot/CopilotScreen';
import { MarketingScreen } from '../screens/MarketingScreen';
import { ProcurementScreen } from '../screens/ProcurementScreen';
import { ShippingScreen } from '../screens/ShippingScreen';
import { xianyuColors, xianyuNavigationTheme } from '../theme/xianyuTheme';

const Tab = createBottomTabNavigator();
const MessageStack = createNativeStackNavigator();
const ProductStack = createNativeStackNavigator();
const CustomerStack = createNativeStackNavigator();
const MyStack = createNativeStackNavigator();

const stackScreenOptions = {
  headerStyle: {
    backgroundColor: xianyuColors.surface,
  },
  headerTintColor: xianyuColors.text,
  headerTitleStyle: {
    fontWeight: '800' as const,
    color: xianyuColors.text,
  },
  headerShadowVisible: false,
  contentStyle: {
    backgroundColor: xianyuColors.background,
  },
};

const MessageStackNavigator = () => (
  <MessageStack.Navigator screenOptions={stackScreenOptions}>
    <MessageStack.Screen name="MessageList" component={MessageListScreen} options={{ title: '消息中心' }} />
    <MessageStack.Screen name="MessageDetail" component={MessageDetailScreen} options={{ title: '消息详情' }} />
  </MessageStack.Navigator>
);

const ProductStackNavigator = () => (
  <ProductStack.Navigator screenOptions={stackScreenOptions}>
    <ProductStack.Screen name="ProductList" component={ProductListScreen} options={{ title: '商品管理' }} />
    <ProductStack.Screen name="ProductDetail" component={ProductDetailScreen} options={{ title: '商品详情' }} />
  </ProductStack.Navigator>
);

const CustomerStackNavigator = () => (
  <CustomerStack.Navigator screenOptions={stackScreenOptions}>
    <CustomerStack.Screen name="CustomerList" component={CustomerListScreen} options={{ title: '客户管理' }} />
    <CustomerStack.Screen name="CustomerDetail" component={CustomerDetailScreen} options={{ title: '客户详情' }} />
  </CustomerStack.Navigator>
);

const MyStackNavigator = () => (
  <MyStack.Navigator screenOptions={stackScreenOptions}>
    <MyStack.Screen name="MyHome" component={SettingsScreen} options={{ title: '我的' }} />
    <MyStack.Screen name="AIConfig" component={AIConfigScreen} options={{ title: 'AI 配置' }} />
    <MyStack.Screen name="Copilot" component={CopilotScreen} options={{ title: '商家指挥台' }} />
    <MyStack.Screen name="NotificationConfig" component={NotificationConfigScreen} options={{ title: '通知设置' }} />
    <MyStack.Screen name="MessageTemplates" component={MessageTemplateScreen} options={{ title: '消息模板' }} />
    <MyStack.Screen name="NegotiationStrategy" component={NegotiationStrategyScreen} options={{ title: '议价策略' }} />
    <MyStack.Screen name="Stats" component={StatsScreen} options={{ title: '数据统计' }} />
    <MyStack.Screen name="Marketing" component={MarketingScreen} options={{ title: '营销中心' }} />
    <MyStack.Screen name="Procurement" component={ProcurementScreen} options={{ title: '采购管理' }} />
    <MyStack.Screen name="Shipping" component={ShippingScreen} options={{ title: '发货管理' }} />
    <MyStack.Screen name="Account" component={AccountScreen} options={{ title: '账号管理' }} />
    <MyStack.Screen name="BrowserAgent" component={BrowserAgentScreen} options={{ title: '浏览器执行器' }} />
    <MyStack.Screen name="Help" component={HelpScreen} options={{ title: '使用帮助' }} />
    <MyStack.Screen name="About" component={AboutScreen} options={{ title: '关于我们' }} />
  </MyStack.Navigator>
);

const tabIconMap: Record<string, keyof typeof MaterialCommunityIcons.glyphMap> = {
  消息: 'message-text-outline',
  商品: 'package-variant-closed',
  客户: 'account-group-outline',
  我的: 'account-circle-outline',
};

export const AppNavigator = () => {
  return (
    <NavigationContainer theme={xianyuNavigationTheme}>
      <Tab.Navigator
        screenOptions={({ route }) => ({
          headerShown: false,
          tabBarActiveTintColor: xianyuColors.primaryDeep,
          tabBarInactiveTintColor: '#A39073',
          tabBarLabelStyle: {
            fontSize: 12,
            fontWeight: '700',
            marginBottom: 4,
          },
          tabBarStyle: {
            height: 68,
            paddingTop: 6,
            paddingBottom: 8,
            backgroundColor: xianyuColors.surface,
            borderTopColor: xianyuColors.line,
            borderTopWidth: 1,
          },
          tabBarIcon: ({ color, size, focused }) => (
            <MaterialCommunityIcons
              name={tabIconMap[route.name]}
              color={color}
              size={focused ? size + 2 : size}
            />
          ),
        })}
      >
        <Tab.Screen name="消息" component={MessageStackNavigator} />
        <Tab.Screen name="商品" component={ProductStackNavigator} />
        <Tab.Screen name="客户" component={CustomerStackNavigator} />
        <Tab.Screen name="我的" component={MyStackNavigator} />
      </Tab.Navigator>
    </NavigationContainer>
  );
};

export default AppNavigator;
