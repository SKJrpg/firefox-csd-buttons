# firefox-csd-buttons

把 Firefox 系浏览器自绘的标题栏按钮换成 NextKDE 风格的红绿灯；Thunderbird 和 Betterbird 作为可选插件支持。只改样式，按钮仍是程序自己的关闭、最小化、最大化。

## 外观

- 默认显示 14px 的彩色圆点，按钮命中区域 28px。
- 鼠标进入按钮组或组内获得键盘焦点时，圆点里出现符号。
- 窗口失焦时圆点变灰。
- 最大化后绿色按钮显示还原图形，普通窗口显示最大化图形。
- 按钮顺序和可见性沿用 `gtk-decoration-layout`，不新增或隐藏按钮。

## 安装

```sh
sudo python3 kos-caption-buttons install
```

install 会做三件事：

1. 把脚本复制到 `/usr/local/bin/kos-caption-buttons`。
2. 写入 `/etc/pacman.d/hooks/zz-kos-caption-buttons.hook`。
3. 立即给已安装的浏览器打补丁。

打补丁时只改一个样式表，不动其他条目：Firefox 系是 `browser/omni.ja` 里的 `chrome/browser/skin/classic/browser/browser.css`；启用可选插件后，Thunderbird 和 Betterbird 是应用目录下 `omni.ja` 里的 `chrome/classic/skin/classic/messenger/messenger.css`。样式结构对不上时保留原归档并报告原因。

Thunderbird 和 Betterbird 默认不处理。安装时启用：

```sh
sudo python3 kos-caption-buttons install --thunderbird
```

已经安装后也可以单独启用或关闭：

```sh
sudo kos-caption-buttons enable thunderbird
sudo kos-caption-buttons disable thunderbird
```

`install --without-thunderbird` 会在安装时关闭它。关闭不会还原已经打进归档的按钮，它们会在该程序下次升级后恢复原样，之后不再自动重打。

## 升级后重打

pacman 安装或升级带有 `browser/omni.ja` 的包时，hook 会按包里的目标路径重新运行脚本：

- `/usr/lib/<应用>/browser/omni.ja`
- `/opt/<应用>/browser/omni.ja`
- `/usr/lib/<应用>/Browser/browser/omni.ja`
- `/opt/<应用>/Browser/browser/omni.ja`
- `/usr/lib/thunderbird/omni.ja`、`/opt/thunderbird/omni.ja`，以及对应的 `-bin` 目录（启用 Thunderbird 可选插件后才打补丁）
- `/usr/lib/betterbird/omni.ja`、`/opt/betterbird/omni.ja`，以及对应的 `-bin` 目录（同上）

Wine 的 Gecko 不在范围内。Flatpak 和 Snap 也不在范围内，它们的更新不经过 pacman。SeaMonkey 的窗口按钮不是 Firefox 的 `.titlebar-button`，样式对不上时会跳过，不会改归档。

NextKde 只给官方 Firefox 写 `userChrome.css`，不改 `omni.ja`，其他浏览器继续走浮层。这些它不做的目标由插件声明。内置插件是 `plugins/beyond_firefox.py`，覆盖 Firefox、Firefox Developer Edition、Firefox ESR、LibreWolf、Floorp、Zen、Waterfox、Mullvad Browser、Tor Browser、GNU IceCat 和 FireDragon。Thunderbird 和 Betterbird 由可选插件 `plugins/optional/thunderbird.py` 负责，默认不加载，启用方式见上文。安装目录在 `/usr/lib` 或 `/opt` 时，hook 会在升级后重打。Tor Browser Launcher 解压到 `~/.local/share/torbrowser`，不经过 pacman；`install` 和无参数运行会找到这个目录并打补丁，但 Tor 自己更新替换 `omni.ja` 之后需要再跑一次。

再加一个目标时，把插件放到 `$XDG_DATA_HOME/kos/caption-buttons/plugins/`（未设置时是 `~/.local/share/kos/caption-buttons/plugins/`）。插件是一个带 `ID` 的 Python 文件，可以提供 `SHEETS`、`CACHE_DIRS`、`PORTABLE_HOMES`、`wants(path)` 和 `discover(roots, homes)`。同一个 `ID` 后面的文件会被忽略。`install` 会把仓库里的插件复制到 `/usr/local/lib/kos-caption-buttons/plugins/`，把可选插件复制到 `/usr/local/lib/kos-caption-buttons/optional/`（不加载），不会动用户目录里的插件。`enable` 会把 `/usr/local/lib/kos-caption-buttons/optional/` 里的插件复制到 `plugins/`，`disable` 再删掉这份副本。

## 旧补丁迁移

工具只迁移能精确识别的历史补丁，包括完整的 `kos-omni-trial` 和 `31665fc` 发布的 NextKDE 主题块。迁移只替换工具管理的规则，保留其余 CSS。手改过的主题、未知主题以及标记缺失、重复或倒置的情况会报告原因并保留原归档。同一批次的其他归档会继续检查。

结构有效、且主题块完整匹配当前版本的归档会直接跳过，文件保持逐字节不变。

Mozilla 优化归档的前四字节是从文件开头计算的预读长度，可以落在某个条目内部；官方 Firefox 和 Zen 的归档就是这样。修改预读区内的 CSS 时，工具会按大小差调整边界，并重新解析输出，确认预读区仍覆盖相同的条目。浏览器升级换入干净归档后，hook 可以重新应用主题。[Mozilla JarWriter 格式实现](https://raw.githubusercontent.com/mozilla-firefox/firefox/main/python/mozbuild/mozpack/mozjar.py)

## 卸载

```sh
sudo python3 kos-caption-buttons uninstall
```

会删除 `/usr/local/bin/kos-caption-buttons` 和 pacman hook。已经打进 `omni.ja` 的按钮会保留，直到该浏览器下次升级；升级后不再自动重打。

## 测试

### 仓库内自动化测试

在仓库根目录运行以下命令。测试只使用 Python 3 标准库和临时目录，可离线运行，无需 root 或已安装的浏览器。

```sh
python3 -B -m unittest discover -s tests -v
```

测试通过 CLI 覆盖普通 ZIP 和 Mozilla 优化归档的首次应用、逐字节幂等、历史补丁迁移、手改主题与异常标记的保护、批量失败后继续处理、Thunderbird 默认跳过和启用可选插件后的 `messenger.css`，以及通过 stdin 模拟 pacman 升级。优化归档样本覆盖 CSS 位于预读区中间、末尾和区外的情形，并检查重建后的中央目录、条目内容和 CRC。冻结的 CSS 样本来自 `db0470d`（`kos-omni-trial`）、`31665fc`（旧 NextKDE）和 `c84a64a`（当前外观的预期输出）。

### 真实浏览器归档验证记录

Firefox 161.0.1-1.1 和 Zen Browser 1.25.1b-1 使用 Mozilla 优化布局，Floorp 12.21.4-1 使用普通 ZIP。三种软件包的临时归档副本均通过首次应用、重复执行、有效布局下的旧主题迁移和 stdin 模拟升级，其他条目的原始 payload 保持一致。Firefox 和 Zen 的预读条目集合保持一致，旧脚本留下无效预读边界的副本也验证了拒绝写入。

CachyOS 的 LibreWolf 161.0.1、firefox-pure 160.0 和 firefox-esr-bin 153.8 尚未安装到系统；其软件包内的 `browser/omni.ja` 副本同样通过首次应用、重复执行、CRC 和结构校验。LibreWolf 位于 `/usr/lib/librewolf`，firefox-pure 与官方 firefox 共用 `/usr/lib/firefox`，firefox-esr-bin 位于 `/opt/firefox-esr`，安装后都由现有路径发现和 hook 覆盖。

Waterfox 6.7.10（`/opt/waterfox`）、Mullvad Browser 16.0.4（`/opt/mullvad-browser`）和 Firefox Developer Edition 163.0b3（`/usr/lib/firefox-developer-edition`）的包内 `browser/omni.ja` 均通过首次应用和重复执行。Mullvad 的启动脚本会把 `HOME` 改到 `~/.mullvad-browser`，工具会清那里的 startup cache，而不是 `~/.cache`。

本机 Tor Browser 153.7.0 使用标准 ZIP，`browser.css` 以 DEFLATE 压缩存放。工具会解压、重写并重新压缩该条目，首次应用和重复执行均通过。Tor Browser 自更新会替换 `omni.ja`，不经过 pacman。官方压缩包的 startup cache 在启动脚本所在目录的 `.cache` 里。Launcher 安装的归档会被自动找到；其他解压位置需要手动重跑：

```sh
python3 kos-caption-buttons ~/Applications/tor-browser/Browser/browser/omni.ja
```

本机 Thunderbird 161.0-1.1（`/usr/lib/thunderbird/omni.ja`）和 Betterbird 153.8.0esr-1（`/opt/betterbird/omni.ja`）都是普通 ZIP，标题按钮在 `messenger.css`，由可选的 `thunderbird` 插件处理。启用该插件后，两份临时副本均通过首次应用和重复执行，其他条目的原始 payload 保持一致。已安装的归档尚未改写。

### 桌面视觉验证

此前使用打过补丁的 Firefox 161 副本在隔离的 Xvfb 会话中观察到以下行为。

- 默认状态显示黄、绿、红三个圆点，位置和 28px 间距正确。
- 鼠标进入按钮组后，三个圆点都出现对应符号；移开后符号消失。
- 点击圆点外围 10px 处仍能触发关闭，28px 按钮命中区域有效。

仍待 KDE 桌面确认的行为包括窗口失焦变灰、最大化与还原图形切换，以及从标题栏空白处拖动窗口。LibreWolf、Firefox ESR、Waterfox、Mullvad Browser 和 Firefox Developer Edition 的包内归档已验证，但未在真实安装上运行。GNU IceCat 和 FireDragon 走同一条 `browser/omni.ja` 路径，本次没有拿到它们的当前安装包。SeaMonkey 2.53 的 `navigator.css` 用 `#window-controls` 和独立的最小化、还原、关闭按钮，没有 Firefox 的标题按钮规则，因此不打补丁。

## 上游与许可

按钮视觉来自 [NextKde/NextKde](https://github.com/NextKde/NextKde) 的 `shared/firefox/window-buttons.css` 和 `tools/integration/firefox_buttons.py`，采用提交 `324aabe0ce72e944955503a37b7c0b3297b84a97`。

NextKDE 与本项目均以 GPL-3.0-or-later 发布，完整文本见 [LICENSE](LICENSE)。
