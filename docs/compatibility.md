# 兼容性与验证记录

**简体中文** · [English](compatibility.en.md)

[返回使用说明](../README.md) · [插件机制](plugins.md) · [测试方法](../CONTRIBUTING.md)

## 目标路径

下表中的 `<根目录>` 代表 `/usr/lib`、`/usr/lib64` 或 `/opt`。

| 目标 | 匹配路径 | 归档内的样式表 |
| --- | --- | --- |
| Firefox 系浏览器 | `<根目录>/<应用>/browser/omni.ja` 或 `<根目录>/<应用>/Browser/browser/omni.ja` | `chrome/browser/skin/classic/browser/browser.css` |
| Thunderbird、Betterbird | `<根目录>/<应用>/omni.ja`，应用目录为 `thunderbird`、`betterbird` 或对应的 `-bin` 目录 | `chrome/classic/skin/classic/messenger/messenger.css`，需启用 `thunderbird` 插件 |

无参数运行和安装时还会检查 Tor Browser Launcher 的 `~/.local/share/torbrowser/tbb/*/tor-browser/Browser/browser/omni.ja`。Tor 自更新不触发软件包钩子。

Wine Gecko、Flatpak 和 Snap 不在支持范围内。SeaMonkey 2.53 使用 `navigator.css` 的 `#window-controls` 和独立的窗口按钮，缺少工具要求的 Firefox 标题栏样式。

## 软件包钩子

自动模式按 `os-release` 中的 `ID` 选择候选后端，再检查相应命令和插件。单独安装其他发行版的包管理器不会切换后端。DNF4 和 DNF5 共存时，优先跟随 `dnf` 指向的版本。安装记录 `/usr/local/lib/kos-caption-buttons/install.json` 分别保存用户选择和实际后端。自动回退后，下次安装仍会重新检测。

| 后端 | 配置文件 | 如何确定目标 |
| --- | --- | --- |
| pacman | `/etc/pacman.d/hooks/zz-kos-caption-buttons.hook` | `PostTransaction` 通过 `NeedsTargets` 传入安装或升级命中的路径 |
| APT | `/etc/apt/apt.conf.d/99-kos-caption-buttons` | `DPkg::Pre-Install-Pkgs` 使用版本 2 协议，仅把待解包的包名写到 `/run/kos-caption-buttons/apt-packages`。`DPkg::Post-Invoke` 取走列表并用 `dpkg-query -L` 查询路径。直接使用 `dpkg -i` 不触发此钩子 |
| DNF4 | `/etc/dnf/plugins/post-transaction-actions.d/kos-caption-buttons.action` | `post-transaction-actions` 按包名和文件路径筛选进入系统的软件包，再用 `rpm -ql` 查询 |
| DNF5 | `/etc/dnf/libdnf5-plugins/actions.d/kos-caption-buttons.actions` | `post_transaction` 只处理宿主系统的入站包，同样使用 `rpm -ql`。日志写入标准错误，避免干扰插件协议 |

钩子只处理本次事务中匹配系统插件的归档。没有匹配项时直接结束，不扫描个人目录中的浏览器。写入后仍会清理相关启动缓存。APT 的补丁失败会输出错误并让包管理器继续运行。手动排查时可用 `kos-cb doctor` 查看实际后端和配置文件状态。若本地修改过受管理的钩子，切换或卸载前请先备份并移走该配置。

已在 Arch Linux（pacman）、Debian 13（APT）、AlmaLinux 9（DNF4）和 Fedora 44（DNF5）的隔离环境中验证本地测试包升级。测试包携带合成的 `omni.ja`，升级后自动重打，样式表与仓库样本逐字节相同。下表另列真实浏览器归档的测试范围。

## 归档检查与迁移

工具支持普通 ZIP 和 Mozilla 优化布局，样式表可以不压缩或使用 DEFLATE。写入前会校验归档结构、目标样式表的长度与 CRC，并重新解析构建结果。找不到目标样式表时跳过。目标样式表重复、按钮规则不符或定位用的 CSS 片段缺失时，保留原文件并报告原因。

- **首次应用**会替换四个按钮图标规则并插入主题块，保留其余 CSS。
- **再次应用**时，若当前主题块完整匹配，文件逐字节不变。
- **旧主题迁移**只识别完整的 `kos-omni-trial` 和提交 `31665fc` 中的 NextKDE 主题。手改过的主题、未知主题，以及主题标记缺失、重复或倒置的情况都会被拒绝。

Mozilla 优化归档的前四字节记录从文件开头计算的预读长度。预读边界可以落在条目内部，Firefox 和 Zen 的归档均出现过这种情况。若样式表起始位置在预读区内，工具会按压缩后大小的差值调整边界，并验证预读覆盖的条目集合保持不变。格式参考 [Mozilla JarWriter](https://raw.githubusercontent.com/mozilla-firefox/firefox/main/python/mozbuild/mozpack/mozjar.py)。

## 已验证的归档

下表汇总本次和[原有验证记录](https://github.com/SKJrpg/firefox-csd-buttons/blob/cc4795a0f1a194eb26723c7b09deaa37496971ee/README.md)中的软件包和归档副本测试。结果仅对应列出的版本。归档测试检查文件能否正确改写，桌面交互另行验证。

| 应用及版本 | 布局或安装位置 | 验证结果 |
| --- | --- | --- |
| Debian 13 Firefox ESR 153.9.0esr-1~deb13u1 | `/usr/lib/firefox-esr` | 从 DEB 取出的归档副本首次写入成功，第二次运行跳过 |
| Fedora 44 Firefox 162.0.2-1.fc44 | `/usr/lib64/firefox` | 从 RPM 取出的归档副本首次写入成功，第二次运行跳过 |
| Firefox 161.0.1-1.1、Zen Browser 1.25.1b-1 | Mozilla 优化布局 | 首次应用、重复执行、旧主题迁移、模拟升级通过。预读条目集合与其他条目的原始数据保持一致，无效预读边界被拒绝 |
| Floorp 12.21.4-1 | 普通 ZIP | 首次应用、重复执行、旧主题迁移、模拟升级通过，其他条目的原始数据保持一致 |
| CachyOS LibreWolf 161.0.1、firefox-pure 160.0、firefox-esr-bin 153.8 | 依次为 `/usr/lib/librewolf`、`/usr/lib/firefox`、`/opt/firefox-esr` | 包内副本通过首次应用、重复执行、CRC 和结构检查 |
| Waterfox 6.7.10、Mullvad Browser 16.0.4、Firefox Developer Edition 163.0b3 | 依次为 `/opt/waterfox`、`/opt/mullvad-browser`、`/usr/lib/firefox-developer-edition` | 包内副本通过首次应用和重复执行 |
| Tor Browser 153.7.0 | 普通 ZIP，`browser.css` 使用 DEFLATE | 首次应用和重复执行通过，保留原压缩方式 |
| Thunderbird 161.0-1.1、Betterbird 153.8.0esr-1 | 普通 ZIP，位于 `/usr/lib/thunderbird`、`/opt/betterbird` | 启用插件后，两份临时副本通过首次应用和重复执行，其他条目的原始数据保持一致 |

Mullvad Browser 的启动脚本将 `HOME` 改为 `~/.mullvad-browser`。官方 Tor Browser 压缩包将启动缓存放在启动脚本所在目录的 `.cache` 中。工具会检查这些位置。

GNU IceCat 和 FireDragon 使用同类归档路径，尚无对应版本的软件包验证记录。

## 桌面交互

此前在隔离的 Xvfb 会话中使用 Firefox 161 副本观察到以下行为。

- 默认出现黄、绿、红三个圆点，位置与 28 px 间距符合预期。
- 指针进入按钮组时，三个圆点出现对应符号，移开后符号消失。
- 点击圆点外围 10 px 处仍能触发关闭。

仍需在 KDE 桌面验证窗口失焦变灰、最大化与还原图形切换，以及拖动标题栏空白处。其他浏览器的归档验证结果不能替代实际桌面测试。
