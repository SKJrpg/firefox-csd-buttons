# firefox-csd-buttons

把 Firefox 系浏览器自绘的标题栏按钮换成 NextKDE 风格的红绿灯。只改样式，按钮仍是浏览器自己的关闭、最小化、最大化。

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

打补丁时只改 `browser/omni.ja` 里的 `chrome/browser/skin/classic/browser/browser.css`，不动其他条目。样式结构对不上时保留原归档并报告原因。

## 升级后重打

pacman 安装或升级带有 `browser/omni.ja` 的包时，hook 会按包里的目标路径重新运行脚本：

- `/usr/lib/<应用>/browser/omni.ja`
- `/opt/<应用>/browser/omni.ja`
- `/usr/lib/<应用>/Browser/browser/omni.ja`
- `/opt/<应用>/Browser/browser/omni.ja`

Thunderbird、Betterbird 和 Wine 的 Gecko 不在范围内。Flatpak 和 Snap 也不在范围内，它们的更新不经过 pacman。

## 旧补丁迁移

旧版脚本写入的 `kos-omni-trial` 补丁会在下一次运行时迁移到当前主题。旧补丁必须完整可识别；如果 HOVER 块或某个按钮规则被手改，工具会报告原因并跳过写入，不会覆盖用户修改。

已经采用当前主题的归档重复运行时直接跳过，文件保持逐字节不变。

## 卸载

```sh
sudo python3 kos-caption-buttons uninstall
```

会删除 `/usr/local/bin/kos-caption-buttons` 和 pacman hook。已经打进 `omni.ja` 的按钮会保留，直到该浏览器下次升级；升级后不再自动重打。

## 已验证范围

自动化测试在临时副本上完成，没有改动本机浏览器：

- Firefox 161.0.1-1.1（Mozilla 优化布局）：首次应用、重复执行、旧补丁迁移、模拟升级。
- Zen Browser 1.25.1b-1（Mozilla 优化布局）：同上。
- Floorp 12.21.4-1（普通 zip 布局）：同上。

测试覆盖：

- 首次应用后主题标记、颜色、尺寸、SVG 和悬停规则齐全，旧标记和原生符号图标消失。
- 重复执行返回跳过，归档逐字节相同。
- 旧补丁迁移后主题正确，旧标记为 0。
- 未知结构（缺少某条按钮规则）、手改旧补丁、只剩部分旧标记：拒绝写入，原归档字节不变。
- 除 `browser.css` 外的所有条目 payload 保持不变。
- 优化布局的前 4 字节前缀保留，中央目录偏移和条目连续性由重新解析归档验证。
- 用干净样本替换已打补丁归档，再以 stdin 传入路径（模拟 pacman hook），主题重新应用成功。

视觉验证在隔离的 Xvfb 会话中进行，使用打过补丁的 Firefox 161 副本：

- 默认状态显示黄、绿、红三个圆点，位置和 28px 间距正确。
- 鼠标进入按钮组后，三个圆点都出现对应符号；移开后符号消失。
- 点击圆点外围 10px 处仍能触发关闭，28px 按钮命中区域有效。

未实测：

- LibreWolf、Waterfox、FireDragon、Mullvad Browser、Tor Browser、IceCat 等分支没有在真实安装上运行过。它们使用同一套 `browser.css` 结构时应当可用，但未逐个验证。
- Flatpak 和 Snap 不支持。
- 失焦灰色、最大化/还原图形、标题栏空白处拖动没有实测。Xvfb 中没有窗口管理器，无法触发 `sizemode`、窗口失活状态和拖动。这些需要在 KDE 会话里用真实窗口确认。

## 上游与许可

按钮视觉来自 [NextKde/NextKde](https://github.com/NextKde/NextKde) 的 `shared/firefox/window-buttons.css` 和 `tools/integration/firefox_buttons.py`，采用提交 `324aabe0ce72e944955503a37b7c0b3297b84a97`。

NextKDE 与本项目均以 GPL-3.0-or-later 发布，完整文本见 [LICENSE](LICENSE)。
