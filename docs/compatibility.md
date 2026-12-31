# 兼容性与验证记录

**简体中文** · [English](compatibility.en.md)

[返回使用说明](../README.md) · [插件机制](plugins.md) · [测试方法](../CONTRIBUTING.md)

## 目标路径

pacman 钩子在软件包安装或升级完成后，把命中的路径通过标准输入传给脚本。下表中的 `<根目录>` 代表 `/usr/lib` 或 `/opt`。

| 目标 | 匹配路径 | 归档内的样式表 |
| --- | --- | --- |
| Firefox 系浏览器 | `<根目录>/<应用>/browser/omni.ja` 或 `<根目录>/<应用>/Browser/browser/omni.ja` | `chrome/browser/skin/classic/browser/browser.css` |
| Thunderbird、Betterbird | `<根目录>/<应用>/omni.ja`，应用目录为 `thunderbird`、`betterbird` 或对应的 `-bin` 目录 | `chrome/classic/skin/classic/messenger/messenger.css`，需启用 `thunderbird` 插件 |

无参数运行和安装时还会检查 Tor Browser Launcher 的 `~/.local/share/torbrowser/tbb/*/tor-browser/Browser/browser/omni.ja`。Tor 自更新不触发 pacman 钩子。

Wine Gecko、Flatpak 和 Snap 不在支持范围内。SeaMonkey 2.53 使用 `navigator.css` 的 `#window-controls` 和独立的窗口按钮，缺少工具要求的 Firefox 标题栏样式。

## 归档检查与迁移

工具支持普通 ZIP 和 Mozilla 优化布局，样式表可以不压缩或使用 DEFLATE。写入前会校验归档结构、目标样式表的长度与 CRC，并重新解析构建结果。找不到目标样式表时跳过。目标样式表重复、按钮规则不符或定位用的 CSS 片段缺失时，保留原文件并报告原因。

- **首次应用**会替换四个按钮图标规则并插入主题块，保留其余 CSS。
- **再次应用**时，若当前主题块完整匹配，文件逐字节不变。
- **旧主题迁移**只识别完整的 `kos-omni-trial` 和提交 `31665fc` 中的 NextKDE 主题。手改过的主题、未知主题，以及主题标记缺失、重复或倒置的情况都会被拒绝。

Mozilla 优化归档的前四字节记录从文件开头计算的预读长度。预读边界可以落在条目内部，Firefox 和 Zen 的归档均出现过这种情况。若样式表起始位置在预读区内，工具会按压缩后大小的差值调整边界，并验证预读覆盖的条目集合保持不变。格式参考 [Mozilla JarWriter](https://raw.githubusercontent.com/mozilla-firefox/firefox/main/python/mozbuild/mozpack/mozjar.py)。

## 已验证的归档

下表汇总[原有验证记录](https://github.com/SKJrpg/firefox-csd-buttons/blob/cc4795a0f1a194eb26723c7b09deaa37496971ee/README.md)中的软件包和归档副本测试。结果仅对应列出的版本。归档测试检查文件能否正确改写，桌面交互另行验证。

| 应用及版本 | 布局或安装位置 | 验证结果 |
| --- | --- | --- |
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
