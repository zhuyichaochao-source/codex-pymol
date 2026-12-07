[English](README.md)

## Linux 安装

在 Ubuntu 24.04 中运行：

```bash
sudo apt update
sudo apt install git python3-venv
conda create -y -n codex-pymol-desktop -c conda-forge python=3.11 pymol-open-source=3.1
git clone https://github.com/zhuyichaochao-source/codex-pymol.git
cd codex-pymol
bash install-linux.sh
```

使用已安装的 Conda 运行 `conda run -n codex-pymol-desktop pymol` 打开窗口，将安装程序最后输出的 `run` 命令粘贴到 PyMOL 命令栏。然后在 Codex 中信任并打开本仓库，新建聊天，即可调用下面的示例。Linux 复测命令见英文首页。

# Codex 控制 PyMOL · v0.1.0-beta.1

在 Codex 里用中文操作当前 PyMOL 窗口。这个仓库提供一个项目级 [skill](.agents/skills/pymol-control/SKILL.md)、一个含 7 个工具的 [MCP 服务](server.py)，以及可以离线运行的双链示例。Codex 负责理解请求，MCP 服务通过本机回环连接调用 PyMOL。窗口端和认证使用 [Agentic PyMOL](https://github.com/Arcadia-Science/agentic-pymol/tree/aa6a3b5bf5602d8327129740f0a2cd6e6463fed7)。

## 试一句中文指令

在 Codex 中打开并信任本仓库，按下文接入 MCP，在目标窗口开启监听。然后输入：

> 用 $pymol-control 加载仓库里的 examples/two_chains.pdb，命名为 demo。A 链只显示为海蓝色棒状，B 链只显示为橙色球状。聚焦 demo，测量两条链各自 1 号残基的 Cα 间距，给我看图。

示例是为检验操作而构造的三个甘氨酸。A 链有 8 个原子，B 链有 4 个原子。两个指定 Cα 的坐标分别为 (0, 0, 0) 和 (0, 5, 0)，所以 state 1 中的距离应为 **5.00 Å**。下图由同一套 MCP 工具从 PyMOL 回读。

![示例中海蓝色棒状的 A 链和橙色球状的 B 链](examples/preview.png)

## 接入本机

### 1. 配置 Codex 端

需要 Python 3.10 或更高版本，以及 Git。在仓库根目录的 PowerShell 运行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe configure.py
```

如果已有安装了兼容 MCP SDK 和该版本 Agentic PyMOL 的 Python，可以直接用那个解释器运行 `configure.py`。脚本把解释器和 `server.py` 的绝对路径写进本仓库的 `.codex/config.toml`。该文件由 Git 忽略。移动仓库后需要更新这两个路径。若发现已有不同配置，脚本会打印可手动合并的配置段。

在该仓库里新开 Codex 聊天即可发现 `$pymol-control` 和名为 `pymol_beta` 的 MCP 服务。配置和 skill 都在项目范围内。模型调用沿用当前 Codex 会话，本服务无需模型 API key。参见 [Codex 项目配置](https://developers.openai.com/codex/config-basic/) 和 [Codex skills](https://developers.openai.com/codex/skills/)。

### 2. 连接 PyMOL 窗口

已有 Agentic PyMOL 插件时，在你要控制的窗口里点 **Plugin → agentic-pymol plugin → Start Listening**。默认端口为 `127.0.0.1:9877`。初次使用时可在任意单独目录获取与本项目匹配的窗口端源码：

```powershell
git clone https://github.com/Arcadia-Science/agentic-pymol.git
git -C agentic-pymol checkout --detach aa6a3b5bf5602d8327129740f0a2cd6e6463fed7
```

在 PyMOL 的 **Plugin Manager → Install New Plugin → Choose file** 选择该源码中的 `pymol_plugin/__init__.py`，然后开启监听。插件和 MCP 服务使用同一用户的本地认证。每次重新打开 PyMOL，都需在目标窗口开启监听。若使用自定义端口，在项目配置中加入以下段落，将端口改为插件实际使用的值。参见 [上游插件说明](https://github.com/Arcadia-Science/agentic-pymol/blob/aa6a3b5bf5602d8327129740f0a2cd6e6463fed7/README.md)。

```toml
[mcp_servers.pymol_beta.env]
PYMOL_MCP_PORT = "9878"
```

先问“当前窗口里有哪些对象和链？”。空窗口应返回空对象列表；连接被拒绝时，检查目标窗口是否已开启监听，以及两端端口是否一致。

## MCP 工具

| 工具 | 操作或回读 |
| --- | --- |
| `inspect_scene` | 列出当前窗口中的对象、类型、命名选区和 state |
| `inspect_selection` | 返回选区涉及的对象、链和拓扑原子数，允许空选区 |
| `load_structure` | 加载本地 PDB、CIF 或 mmCIF，回传实际原子数、链和状态数。同名对象会报错 |
| `style_selection` | 按选区着色、增加或替换表示，返回实际匹配该颜色或表示的原子数 |
| `focus_selection` | 将非空选区放入视野，返回 18 项 PyMOL 相机参数 |
| `measure_distance` | 用指定 state 或当前 state 测量两个单原子的距离，单位为 Å |
| `preview_scene` | 从当前相机做光线追踪渲染，以 MCP 图像内容返回 PNG 像素 |

## 复测

从仓库根目录运行下面的命令。第一个解释器需要 MCP 依赖，`--pymol-python` 指向能 `import pymol` 的解释器，`--plugin-root` 指向上游源码根目录。测试自行启动一个临时 PyMOL，分配独立端口和临时认证，结束时关闭该进程。

```powershell
.\.venv\Scripts\python.exe tests/smoke.py --pymol-python "C:\path\to\PyMOL\env\python.exe" --plugin-root "C:\path\to\agentic-pymol"
```

默认使用无窗口 PyMOL。加 `--gui` 可复测桌面窗口，加 `--preview sample.png` 可将 MCP 回传的图片写入一个新文件。测试通过标准 MCP 客户端握手、发现和调用全部工具，检查重复对象名、空选区、多原子测距、颜色依赖选区、PNG 图像块、mmCIF 载入和双状态 PDB。双状态样例的同一对原子在第二个 state 应相距 **9.00 Å**。
