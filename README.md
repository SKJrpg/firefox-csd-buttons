# firefox-csd-buttons

**简体中文** · [English](README.en.md)

`kos-cb` 把 Linux 上 Firefox 系浏览器自绘的标题栏按钮改为 NextKDE 风格的彩色圆点。可在 pacman、APT、DNF4 或 DNF5 升级应用后自动重新应用样式。Thunderbird 和 Betterbird 可通过同一个可选插件启用。

[![Firefox 新标签页右上角的黄、绿、红三个窗口按钮](docs/images/firefox-csd-buttons.png)](docs/images/firefox-csd-buttons.png)

图中右上角的三个按钮从左到右依次为最小化（黄）、最大化或还原（绿）、关闭（红）。按钮沿用应用原有的操作，顺序和可见性由 `gtk-decoration-layout` 决定。

圆点直径 14 px，点击区域为 28 × 28 px。鼠标悬停或键盘焦点进入按钮组时显示符号，窗口失焦时圆点变灰。

[兼容性与验证记录](docs/compatibility.md) · [插件开发](docs/plugins.md) · [参与贡献](CONTRIBUTING.md)

## 安装

需要 Python 3.9 或更新版本，只使用标准库。请保留完整仓库，入口脚本依赖 `lib/` 和 `plugins/`。请先关闭目标应用，并确认使用的是应用自绘标题栏（CSD）。

> [!IMPORTANT]
> 工具会直接改写应用的 `omni.ja`，并在写入后清理对应的启动缓存。系统安装的补丁会影响所有用户。卸载工具后，已写入的样式会保留到软件包下次升级或重装。建议先在[归档副本上试用](CONTRIBUTING.md#在归档副本上试用)。

```sh
git clone https://github.com/SKJrpg/firefox-csd-buttons.git
cd firefox-csd-buttons
./kos-cb doctor
sudo ./kos-cb install
```

安装后，`kos-cb` 和原命令 `kos-caption-buttons` 指向同一份脚本。旧版用户更新源码后，重新运行 `sudo ./kos-cb install` 即可添加短命令。如果 `/usr/local/bin/kos-cb` 已被其他程序占用，安装器会保留它并提示你使用原命令。

安装器会部署模块和[插件](docs/plugins.md)，按检测结果注册至多一个钩子，然后扫描已安装的目标。重新启动应用即可查看效果。

### 自动重打补丁

`doctor` 只读检查系统、可用后端和已安装的钩子。首次安装默认使用 `--hook=auto`。系统未识别、工具缺失或 DNF 插件未启用时，自动模式会说明原因并退回 `manual`。手动模式保留安装时的扫描，以后可运行 `sudo kos-cb` 重新应用补丁。

| 包管理器 | 选择参数 | 需要的工具或插件 |
| --- | --- | --- |
| Arch Linux 及部分衍生版的 pacman | `--hook=pacman` | `pacman` |
| Debian、Ubuntu 的 APT | `--hook=apt` | `apt-get`、`dpkg-query`，只处理原生 DEB |
| DNF4 | `--hook=dnf4` | `rpm`、`python3-dnf-plugin-post-transaction-actions` |
| DNF5 | `--hook=dnf5` | `rpm`、`libdnf5-plugin-actions` |

要切换后端，可在仓库中运行 `sudo ./kos-cb install --hook=apt`。明确指定的后端不可用时，安装会在写入前停止。用 `--hook=manual` 或 `--no-hook` 可关闭自动重打。重装时保留上次选择，使用 `--hook=auto` 可恢复自动检测。详见[钩子行为和测试记录](docs/compatibility.md#软件包钩子)。

Ubuntu 默认的 Firefox Snap 无法通过 APT 钩子修改。使用原生 DEB 时可用 `sudo kos-cb firefox-esr` 等命令按实际包名处理。

### 应用支持

| 目标 | 默认行为 |
| --- | --- |
| Firefox、Developer Edition、ESR、LibreWolf、Floorp、Zen、Waterfox、Mullvad Browser、GNU IceCat、FireDragon | 自动查找匹配的 `browser/omni.ja` |
| Tor Browser | 可发现 Launcher 安装的副本，自更新后需手动重跑 |
| Thunderbird、Betterbird | 首次安装时默认关闭，按需启用 |
| Flatpak、Snap、Wine Gecko、SeaMonkey | 不支持 |

具体版本的归档测试和桌面验证范围见[兼容性记录](docs/compatibility.md)。

## 日常使用

安装时要同时处理 Thunderbird 和 Betterbird，可把上面的安装命令换成下面这条。

```sh
sudo ./kos-cb install --thunderbird
```

已安装后可以直接运行以下命令。

| 操作 | 命令 |
| --- | --- |
| 查看帮助 | `kos-cb --help` |
| 查看后端和安装状态 | `kos-cb doctor` |
| 重新扫描所有已启用的目标 | `sudo kos-cb` |
| 仅处理指定软件包 | `sudo kos-cb firefox` |
| 启用邮件客户端插件并重新扫描 | `sudo kos-cb enable thunderbird` |
| 停止为邮件客户端应用补丁 | `sudo kos-cb disable thunderbird` |
| 卸载命令、钩子及受管理的模块和插件 | `sudo kos-cb uninstall` |

重新安装时可用 `install --without-thunderbird` 关闭邮件客户端插件。禁用插件不会撤销已写入的样式。如需立即恢复，请先禁用相应插件或卸载工具，再通过原安装渠道重装目标应用。也可以在仓库中运行 `sudo ./kos-cb uninstall` 卸载工具。

### Tor Browser 自更新

Tor Browser 的自更新会替换归档。Launcher 用户可重新运行扫描命令。手动解压的版本可直接指定自己有写权限的归档路径。

```sh
kos-cb ~/Applications/tor-browser/Browser/browser/omni.ja
```

### 如何看运行结果

- `patched` 表示已写入。再次运行时，当前主题完整匹配的归档会显示 `skip` 并保持逐字节不变。
- `skip …: no caption stylesheet` 表示未找到已启用插件对应的样式表。处理邮件客户端时，请先确认插件状态。
- `no Firefox browser archives found` 表示没有找到目标归档。若安装时已输出 `installed`，已安装的命令和所选钩子仍会保留。可检查应用安装路径和插件状态后重新扫描。
- `failed` 表示处理失败。若归档结构、样式规则或历史主题校验不通过，工具会保留原归档并继续检查其他目标。详见[归档检查与迁移](docs/compatibility.md#归档检查与迁移)。

## 上游与许可

按钮外观来自 [NextKde/NextKde](https://github.com/NextKde/NextKde/tree/324aabe0ce72e944955503a37b7c0b3297b84a97) 的 `shared/firefox/window-buttons.css` 和 `tools/integration/firefox_buttons.py`，对应提交 `324aabe0ce72e944955503a37b7c0b3297b84a97`。

NextKDE 与本项目均以 [GPL-3.0-or-later](LICENSE) 发布。
