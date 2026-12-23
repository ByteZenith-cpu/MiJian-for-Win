**Windows 10 / 11 · 64 位 · 公开测试版**

第一次使用请在下方 **Assets** 点 **MiJian-Setup.exe**。双击安装向导里的「安装并打开」，可选创建桌面快捷方式。已有运行中的版本请先从托盘退出。无需安装 Python 或 Git。

| 文件 | 用途 |
| --- | --- |
| **MiJian-Setup.exe** | 推荐下载，含桌面入口和卸载程序 |
| MiJian.exe | 免安装主程序，与安装包使用同一版本 |
| SHA256SUMS.txt | 两个 EXE 的文件校验值 |
| version.json、version.sig | 在线更新清单与 Ed25519 签名 |

**快速开始**

1. 打开「单机体验」，试一下加密和读信。双方互换「我的名片」，用微信顶部备注添加联系人，通过电话或当面核对安全码。
2. 在微信按 **Ctrl + Alt + T** 框选顶部姓名。按 **Ctrl + Alt + B** 写信，核对收件人后用 **Ctrl + Enter** 加密。
3. 复制密文，按 **Ctrl + Alt + C** 查看，15 秒后收起。可在设置开启复制自动解密。

标题识别可能出错，发送前请检查微信窗口和姓名。尚未完成真实微信场景验收或独立安全审计，请使用非敏感例句测试。安装程序未使用 Windows Authenticode 发布者证书，密笺的更新签名用于验证更新包。

[完整使用指南](https://github.com/ByteZenith-cpu/MiJian-for-Win/blob/main/GUIDE.md) · [反馈问题](https://github.com/ByteZenith-cpu/MiJian-for-Win/issues) · [MIT 许可证](https://github.com/ByteZenith-cpu/MiJian-for-Win/blob/main/LICENSE)
