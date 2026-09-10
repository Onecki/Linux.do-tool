# Python 迁移计划

1. 保持 `data/`、`.env`、日志、VNC 文件和浏览器登录态不变。
2. 先落地 Python 配置、存储和服务骨架。
3. 将浏览器自动化迁移到 `CloakBrowser + Playwright`。
4. 继续复用当前 SQLite 数据库文件，只增加迁移。
5. 先做冒烟测试，再切换 systemd 到 Python 入口。
