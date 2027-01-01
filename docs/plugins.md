# 插件开发

**简体中文** · [English](plugins.en.md)

[返回使用说明](../README.md) · [目标路径与归档格式](compatibility.md) · [运行测试](../CONTRIBUTING.md)

上游 NextKDE 通过 `userChrome.css` 为官方 Firefox 设置样式。本项目通过插件声明要处理的 `omni.ja`、样式表和缓存位置。归档校验、主题迁移和写入由[补丁模块](../lib/core/patch.py)统一处理。

## 插件位置

| 用途 | 仓库路径 | 安装位置 |
| --- | --- | --- |
| 默认浏览器插件 | [plugins/beyond_firefox.py](../plugins/beyond_firefox.py) | `/usr/local/lib/kos-caption-buttons/plugins/` |
| 可选邮件客户端插件 | [plugins/optional/thunderbird.py](../plugins/optional/thunderbird.py) | `/usr/local/lib/kos-caption-buttons/optional/` |
| 个人插件 | 自行维护 | `$XDG_DATA_HOME/kos/caption-buttons/plugins/`，默认位于 `~/.local/share/kos/caption-buttons/plugins/` |

从仓库启动时先查找仓库的 `plugins/`，再查找系统的 `plugins/`。普通用户手动运行还会查找个人插件目录。每个目录按文件名排序，只加载顶层且文件名不以 `_` 开头的 `.py` 文件。同一个 `ID` 只采用第一个成功加载的插件。

> [!WARNING]
> 导入插件会执行其中的 Python 代码，重复的 `ID` 也要在导入后才能识别。只加载可信插件。root 不加载个人插件。包管理器的钩子只使用已安装的系统插件，并以 `wants(path)` 筛选本次事务中的归档。

`install` 会分别复制默认和可选插件。`enable thunderbird` 把可选插件复制到系统的 `plugins/` 目录并重新扫描。`disable thunderbird` 删除已启用的副本。卸载只删除安装记录中校验一致的插件，保留额外放入的 `.py` 文件和个人插件目录。

## 插件接口

每个插件需要非空的 `ID`，其余字段按需提供。路径参数为 `pathlib.Path`。

| 名称 | 用法 |
| --- | --- |
| `ID` | 唯一的插件标识，例如 `beyond-firefox` |
| `SHEETS` | 样式表描述的序列。每项含归档内路径 `name`（字节串）、窗口 URL `document`、根选择器 `root` 和唯一插入点 `anchor`。相同路径以先加载的定义为准 |
| `CACHE_DIRS` | 从应用安装目录名映射到相对 `.cache` 的目录序列，供脚本查找各配置的 `startupCache` |
| `PORTABLE_HOMES` | 应用重写 `HOME` 时，从安装目录名映射到用户主目录下的相对路径 |
| `wants(path)` | 判断按软件包名查询或通过钩子处理时是否接受该归档路径 |
| `discover(roots, homes)` | 返回自动扫描找到的归档路径。`roots` 包含 `/usr/lib`、`/usr/lib64` 和 `/opt`，`homes` 为脚本枚举的主目录 |
| `tor_bundles(home)` | 查找指定主目录中的 Tor Browser Launcher 副本，浏览器插件的 `discover` 也调用它 |

## 新增目标

1. 若应用沿用 `browser/omni.ja` 和相同的 `browser.css`，先检查默认插件能否自动发现它。缓存目录不同的应用可只补充 `CACHE_DIRS`。
2. 若应用有独立的样式表，参照邮件客户端插件声明 `SHEETS`，并分别验证 `wants` 与 `discover`。直接传入归档路径时脚本会检查所有已加载的样式表，不能仅依赖 `wants` 限制写入。
3. 如需自动重打，检查[钩子规则](../lib/hooks/__init__.py)中的 `PATTERNS` 和 `RPM_FILTERS`。APT 根据解包列表查询路径。插件不会自动增加钩子规则。
4. 用临时归档测试首次写入、重复执行和不匹配时的拒绝写入。可选插件还要验证默认关闭和启用两种状态。
