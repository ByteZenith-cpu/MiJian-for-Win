<div align="center">

<img src="logo.png" width="108" alt="密笺的密字标志，上方为锁，下方为键帽">

# 密笺 for Win

在独立窗口写信，在微信里发送密文。

**Windows 10 / 11 x64**　·　**1.0.0 测试版**　·　**MIT**

[下载 Windows 安装程序](https://github.com/zhaomengliu666-debug/MiJian-for-Win/blob/windows-beta/MiJian-Setup.exe?raw=true)　 · 　[使用指南](GUIDE.md)　 · 　[更新通道](https://github.com/zhaomengliu666-debug/MiJian-for-Win/tree/windows-beta)

</div>

---

## 第一次使用

1. 下载 **MiJian-Setup.exe**，双击「安装并打开」。程序安装到当前用户目录，无需安装 Python。启动后点「单机体验」即可试读。
2. 和好友互发「我的名片」，在「通讯录」添加对方。备注要和微信顶部标题一致。请当面或通过可信电话逐组核对安全码。
3. 打开微信单聊，按 **Ctrl + Alt + T**，拖框选中姓名所在的一行。只在本机保存坐标。

| 操作 | 快捷键 | 结果 |
|---|---|---|
| 设置微信姓名区域 | Ctrl + Alt + T | 用 Windows 本地 OCR 识别，确认后保存位置 |
| 写信 | Ctrl + Alt + B | 用当前微信标题匹配联系人和公钥，打开独立输入框 |
| 加密 | Ctrl + Enter 或再次按 Ctrl + Alt + B | 复核当前会话，符合条件时粘贴密文，发送仍由你确认 |
| 读信 | 复制密文后按 Ctrl + Alt + C | 本机解密，15 秒后收起，按 Esc 可提前关闭 |

也可以在「设置与更新」开启复制自动读信。开启后，微信在前台时会检查变化的文本剪贴板。默认关闭。

## 这版的边界

- 识别可见标题，不读取微信账号 ID、数据库或聊天记录。OCR 可能误读，同名、截断、群聊、窗口布局变化都可能导致选错人。**写信前检查收件人，发送前检查微信窗口。**
- 已核对的联系人才可尝试自动粘贴。未核对时只复制密文。识别失败可从通讯录手动写信。别把明文先打进微信。
- 收发使用本机 HPKE，消息无需经过密笺服务器。启动时默认检查更新，可关闭。更新使用有权访问本仓库的 Git 登录。私钥和联系人由 Windows 当前用户的 DPAPI 保护。
- 已做跨平台测试向量、模拟中文标题、快捷键注册、程序打包和更新签名测试。尚未验证真实微信会话切换与回填，未完成独立安全审计。请先用普通测试消息。

## 开发与许可

[发布新版与验签](PUBLISH.md) · [MIT 正文](LICENSE) · [GPL 和第三方许可说明](LICENSES.md) · [随包声明](NOTICE.txt)

自有代码采用 MIT。当前仓库为私有测试仓库。安卓和 iOS 工程仍保留在[原仓库](https://github.com/zhaomengliu666-debug/MiJian-iOS)。
