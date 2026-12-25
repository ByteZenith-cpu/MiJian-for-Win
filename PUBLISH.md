# 如何发布下一版

## 两个分支的用途

- main 保存源码、图标、文档和验签公钥。仅推送源码不会触发用户端更新。
- windows-beta 保存 MiJian-Setup.exe（安装程序）、MiJian.exe（更新程序）、version.json 和 version.sig。四个文件在同一次提交中发布。
- 客户端读取公开更新分支的版本清单，按内置 Ed25519 公钥验签，检查应用标识和版本，并核对程序长度、SHA-256。只有更高版本会提示安装。清单也记录安装程序和离线阅读页的 SHA-256。发行任务从对应源码标签提取 MiJian-Reader.html，以 LF 换行校验。此签名与 Windows 发布者证书是两套机制。

## 准备环境

发布需要 Windows x64、Python 3.12（含 Tk）、Windows 简体中文 OCR、Git 及可用的 GitHub 登录、系统 .NET Framework 4.x 的 C# 编译器。只使用程序的人不需要安装 Python。

在 Windows 项目根目录打开 PowerShell。建议用独立虚拟环境，在已安装依赖的环境里可跳过第一组命令。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

**本机的签名身份已生成。不要重新运行初始化。** 从本项目根目录到现有签名文件的相对位置为 `..\..\work\windows-signing\publisher.dpapi`。它受原 Windows 用户 DPAPI 保护。请保管好该账户及工作目录，丢失后旧客户端无法信任新签名，需要手动分发带新公钥的版本。不要将它移入仓库或与用户共享。

## 示例：发布 1.3.1

1. 修改程序后将 version.py 的 VERSION 设为 1.3.1。保持三段数字，每次递增。检查 GUIDE.md 与版本说明。
2. 在仓库根目录构建。单测使用临时身份，不需要读取微信。

```powershell
python checks.py
# Node.js 20 或以上，验证 Windows 备忘录和离线阅读页互通
node reader-check.mjs
.\build.ps1
.\package.ps1
```

3. 测试 build/out/MiJian-Setup.exe，核对收发、键盘快捷键、窗口切换、系统托盘及卸载。更新到正式通道前至少在一台测试机实测，避免用敏感内容。
4. 提交并推送 main。使用 git status 检查文件清单，绝不提交账户和发布密钥。再从项目根目录执行以下命令，最后一条会把更新推送给用户。

```powershell
$env:MJ_SIGNING_KEY=(Resolve-Path '..\..\work\windows-signing\publisher.dpapi').Path
.\publish.ps1 -Notes '改进会话识别与写信体验'
```

5. 旧版打开「设置与更新 → 检查更新」。可先在源码目录运行下面的命令模拟旧版本，仅下载、核对，不安装。

```powershell
python -c "import upgrade; print(upgrade.check(base='0.0.0',force=True)[0])"
```

若发现问题，请修复后发布更高版本。勿覆盖旧版签名或强行回退。网络故障、清单签名无效时，原程序继续可用。下载的安装程序也可手动核验摘要：

```powershell
Get-FileHash .\MiJian-Setup.exe -Algorithm SHA256
```

若要建立自己的独立分发渠道，请先在分叉项目中修改 upgrade.py 的仓库地址，再单独建立新的发布身份并向自己的测试者重新分发。不要复用他人的签名私钥。

## 给新用户发布 GitHub Release

先更新 RELEASE.md 里的发行说明，推送 main，按前述步骤发布同一版本的 windows-beta。核对版本号后，在项目根目录单独推送标签。下面以 1.3.1 为例。

~~~powershell
git tag v1.3.1
git push origin refs/tags/v1.3.1
~~~

GitHub Actions 的 Windows Release 会核对标签、清单签名和两个 EXE 和离线阅读页的 SHA-256，再把安装版、免安装版、离线阅读页、摘要与签名发布到 Releases。若 Actions 无运行记录，手动点 Run workflow，切换到 Tags 并选择对应版本标签，勿选 main 分支。首页的下载链接会自动指向 Latest。不要对已发布的同一标签重复运行；修复后递增版本。
