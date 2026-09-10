# 飞书配置

## 应用能力

先创建一个飞书应用并启用机器人能力，然后把机器人加到目标群里。

## 权限

打开发送群消息和交互卡片所需的权限。修改权限后，要去飞书开发者后台重新发布应用版本。

## 事件与回调

建议直接使用长连接：

1. 打开飞书开发者后台。
2. 进入事件与回调。
3. 选择长连接作为事件/回调投递方式。
4. 添加卡片回调交互：`card.action.trigger`。
5. 保存并发布应用版本。
6. Python 版服务会自动拉起飞书长连接客户端，不需要你再额外开一个独立的回调进程。

## 环境变量

把下面这些值写入 `.env`：

```env
FEISHU_APP_ID=
FEISHU_APP_SECRET=
FEISHU_VERIFICATION_TOKEN=
FEISHU_ENCRYPT_KEY=
FEISHU_CHAT_ID=
FEISHU_USE_WEBSOCKET=true
```

## 测试

```bash
bash scripts/test-feishu.sh
```
