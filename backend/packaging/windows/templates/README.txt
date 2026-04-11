咸鱼 AI 客服 Windows 服务版

1. 右键以管理员身份运行 install-service.cmd
2. 安装完成后，后台会作为 Windows 服务常驻运行
3. 管理后台地址：http://127.0.0.1:13000/
4. 如需卸载，右键以管理员身份运行 uninstall-service.cmd

说明：
- 首次安装时会自动生成 .env、Bridge Secret 和加密密钥
- 已存在的 .env 不会被覆盖，便于后续升级
- 数据目录默认位于 app\data
