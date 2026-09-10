# 使用 VNC 登录

生产环境会常驻一个服务器端 Chrome 浏览器。阅读程序通过 CDP 连接它，并复用它的 profile。

当 Linux.do 登录失效时：

1. 启动或使用登录助手/noVNC 服务。
2. 在本地电脑上建立 SSH 隧道：

```bash
ssh -N -L 6080:127.0.0.1:6080 -p your-ssh-port root@your-server-ip
```

3. 在本地打开这个地址：

```text
http://127.0.0.1:6080/vnc.html?autoconnect=true&resize=scale
```

4. 在服务器浏览器里登录 Linux.do。
5. 确认页面显示的是你的账号。
6. 只关闭本地 VNC 标签页。

不要关闭服务器上的 Chrome 服务。登录状态会保存在浏览器 profile 里。
