# GitHub SSH 密钥配置指南

## 🔑 你的SSH公钥

请复制以下公钥并添加到GitHub：

```
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAILG904DpuhIYLruJbwx9C318QTZZBscvrrII+70vtaqx xianyu-ai-dev@LAPTOP-LREL6DRR
```

## 📝 添加步骤

### 方法1：通过GitHub网页（推荐）

1. **打开GitHub SSH设置页面**
   - 访问：https://github.com/settings/keys
   - 或：GitHub → Settings → SSH and GPG keys

2. **添加新的SSH密钥**
   - 点击 "New SSH key" 按钮
   - Title: `xianyu-ai-dev`
   - Key type: `Authentication Key`
   - 粘贴上面的公钥
   - 点击 "Add SSH key"

3. **验证配置**
   - 添加完成后，运行以下命令验证：
   ```bash
   ssh -T git@github.com
   ```
   - 成功会显示：`Hi username! You've successfully authenticated...`

### 方法2：通过GitHub CLI（如果已安装）

```bash
# 如果已安装gh命令
gh auth login
# 选择SSH
# 粘贴公钥
```

## ✅ 完成后

配置完成后，在Claude Code中发送：
```
SSH密钥已配置完成
```

我将立即推送代码到GitHub。
