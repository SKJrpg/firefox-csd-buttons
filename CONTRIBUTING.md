# 参与贡献

**简体中文** · [English](CONTRIBUTING.en.md)

[返回使用说明](README.md) · [插件开发](docs/plugins.md) · [兼容性与验证记录](docs/compatibility.md)

仓库保留单个命令行入口，运行模块和应用插件分别维护。Linux 上的单元测试使用 Python 3.9 及以上版本的标准库。如有 `apt-config` 则另外检查钩子语法。开发时可以直接从仓库根目录执行脚本，无需安装系统钩子。

## 从哪里改起

| 路径 | 职责 |
| --- | --- |
| [kos-caption-buttons](kos-caption-buttons) | `kos-cb` 指向的命令行入口，按子命令加载模块 |
| [lib/core/](lib/core/) | 目标选择、样式渲染、归档校验与重建、启动缓存 |
| [lib/hooks/](lib/hooks/) | 根据系统和工具选择后端，生成钩子配置，处理事务。没有目标的事务直接结束 |
| [lib/packages/](lib/packages/) | 通过 pacman、dpkg 或 RPM 查询本地文件列表 |
| [lib/deployment/](lib/deployment/) | 部署、切换后端、安装失败回滚和卸载 |
| [lib/diagnostics/](lib/diagnostics/) | `doctor` 只读检查，不加载安装器和应用插件 |
| [lib/plugins.py](lib/plugins.py) | 应用插件的加载顺序和接口 |
| [plugins/](plugins/) | 内置浏览器目标，按需启用的插件放在 `optional/`。详见[插件开发](docs/plugins.md) |
| [tests/test_hooks.py](tests/test_hooks.py) | 模拟不同发行版、事务输入、安装记录和后端切换 |
| [tests/test_patch.py](tests/test_patch.py) | 通过命令行验证普通 ZIP、Mozilla 优化归档、压缩、迁移、异常保护和模拟升级 |
| [tests/test_plugins.py](tests/test_plugins.py) | 插件发现、启动缓存和临时目录中的安装、启用、禁用、卸载 |
| [tests/fixtures/](tests/fixtures/) | 用于逐字节比对的 CSS 样本 |
| [docs/compatibility.md](docs/compatibility.md) | 目标路径、支持范围、真实归档和桌面验证记录 |

## 本地检查

在仓库根目录以普通用户身份运行以下命令。测试在临时目录构造归档，可离线执行，无需已安装的浏览器。

```sh
./kos-cb --help
./kos-cb doctor
python3 -B -m unittest discover -s tests -v
git diff --check
```

[GitHub Actions](.github/workflows/tests.yml) 在拉取请求和 `main` 分支更新时使用 Python 3.12、3.13、3.14 检查入口和测试套件。测试会模拟安装需要的权限操作，不会调用包管理器安装软件。

## 在归档副本上试用

以系统安装的 Firefox 为例，下面的命令将归档复制到临时目录，应用两次补丁并逐字节比较两次结果。其他浏览器可调整源路径。请在仓库根目录执行，无需 `sudo`。

```sh
(
    set -eu
    workdir=$(mktemp -d)
    echo "$workdir"
    mkdir "$workdir/browser"
    jar="$workdir/browser/omni.ja"
    cp /usr/lib/firefox/browser/omni.ja "$jar"
    python3 -B kos-cb "$jar"
    cp "$jar" "$workdir/first.ja"
    python3 -B kos-cb "$jar"
    cmp "$workdir/first.ja" "$jar"
)
```

干净且兼容的归档应先输出 `patched`，再输出 `skip`，最后 `cmp` 无输出。如果两次都提示找不到样式表，请检查归档与插件是否匹配。测试副本保留在命令打印的临时目录中。

## 提交改动

- 使用 UTF-8 和 LF，Python 代码缩进 4 个空格，工作流缩进 2 个空格，详见 [.editorconfig](.editorconfig)。保留脚本的可执行权限。
- 修改文档时同步更新对应的英文版（`*.en.md`），并检查语言切换链接、命令示例和章节锚点。
- 修复补丁逻辑时增加回归测试，覆盖成功写入、重复执行和异常输入。出现校验失败时应验证原归档未被修改。
- 历史 CSS 样本分别来自 `db0470d`（早期主题）、`31665fc`（旧 NextKDE）和 `c84a64a`（当前预期外观）。请勿自动格式化样本或用当前渲染器覆盖历史输出。更新主题时保留旧样本，注明新样本来源并验证迁移。
- 提交说明沿用仓库现有的简短英文动词开头风格。拉取请求中写明改动原因、验证命令和结果。涉及兼容性时，分别注明归档副本测试和真实桌面测试的范围。
- 反馈问题时请提供应用版本、安装渠道、复现步骤和相关输出。隐去用户名与私人路径，无需上传完整 `omni.ja` 或浏览器配置。
