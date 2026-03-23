#!/bin/bash

# Android 环境变量配置脚本
# 添加到 ~/.zshrc 或 ~/.bash_profile

# Android SDK 路径（根据实际安装位置调整）
export ANDROID_HOME=$HOME/Library/Android/sdk
export ANDROID_SDK_ROOT=$HOME/Library/Android/sdk

# 添加到 PATH
export PATH=$PATH:$ANDROID_HOME/emulator
export PATH=$PATH:$ANDROID_HOME/platform-tools
export PATH=$PATH:$ANDROID_HOME/cmdline-tools/latest/bin
export PATH=$PATH:$ANDROID_HOME/tools
export PATH=$PATH:$ANDROID_HOME/tools/bin

# 验证安装
echo "Android 环境变量已设置："
echo "ANDROID_HOME=$ANDROID_HOME"
echo ""
echo "请运行以下命令使配置生效："
echo "source ~/.zshrc"
echo ""
echo "然后验证安装："
echo "adb version"
