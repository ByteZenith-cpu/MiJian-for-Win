**Windows 10 / 11 · 64 位 · 公开测试版**

第一次使用请在下方 **Assets** 点 **MiJian-Setup.exe**。双击安装向导里的「安装并打开」，可选创建桌面快捷方式。已有运行中的版本请先从托盘退出。无需安装 Python 或 Git。

| 文件 | 用途 |
| --- | --- |
| **MiJian-Setup.exe** | 推荐下载，含桌面入口和卸载程序 |
| MiJian.exe | 免安装主程序，与安装包使用同一版本 |
| SHA256SUMS.txt | 两个 EXE 的文件校验值 |
| version.json、version.sig | 在线更新清单与 Ed25519 签名 |

**1.1 新功能**

- 微信前台显示可拖动的密笺状态栏。点击「写信」或按 Ctrl + Alt + B，等密笺输入栏出现后再用搜狗或微软拼音打字。密笺不会加入系统输入法列表。直接在微信中输入的明文不受保护。
- 点「••• → 添加联系人」，自己填微信备注和好友的 X25519 公钥。支持 Base64、64 位十六进制和 MJC1. 名片。双方在「我的名片」复制公钥交换，通过电话或当面核对安全码。
- 微信首次按 Ctrl + Alt + T 框选姓名。写完后按 Ctrl + Enter 加密。仅自动识别且已核对的联系人会尝试填回密文，发送由你确认。复制收到的密文后点「读信」或按 Ctrl + Alt + C。
- 「我的名片 → 重置密钥」可生成新身份。默认移除旧私钥，原密文将无法解密。可主动选择保留旧钥读旧信。换钥后请让好友在通讯录里更新名片并重新核对。

**升级会保留身份和通讯录。** 已有联系人时默认在托盘运行，点密笺图标打开管理页。1.0.1 用户也可在「设置与更新」检查更新。

标题识别可能出错，发送前请检查微信窗口和姓名。尚未完成真实微信场景验收或独立安全审计，请使用非敏感例句测试。安装程序未使用 Windows Authenticode 发布者证书，密笺的更新签名用于验证更新包。

[完整使用指南](https://github.com/ByteZenith-cpu/MiJian-for-Win/blob/main/GUIDE.md) · [反馈问题](https://github.com/ByteZenith-cpu/MiJian-for-Win/issues) · [MIT 许可证](https://github.com/ByteZenith-cpu/MiJian-for-Win/blob/main/LICENSE)
