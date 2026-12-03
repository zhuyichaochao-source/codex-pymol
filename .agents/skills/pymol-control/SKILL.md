---
name: pymol-control
description: 通过 pymol_beta MCP 操作用户当前打开的 PyMOL 窗口。适用于查看对象与链、载入本地结构、按选区改显示或配色、聚焦、测距，以及回读分子图像。
---

# 在 Codex 里控制 PyMOL

先用 `pymol_beta.inspect_scene` 读取当前窗口的对象和 state。连接被拒绝时，请用户在目标 PyMOL 窗口开启 Agentic PyMOL 插件的 **Start Listening**。场景选择以这个窗口为准。工具缺失时，检查项目配置与 README 的接入步骤。

- **选区**。对已有对象使用实际对象名限定范围，例如 `(demo and chain A)`。用 `inspect_selection` 查看链和原子数。若点名的链不存在，报告查到的链。遇到多个可能的对象时，根据上下文确定目标或请用户指定。
- **载入**。把用户指定的 PDB 或 mmCIF 解析为绝对路径，给 `load_structure` 一个空闲的对象名。以实际返回的名称、链、原子数和状态数继续操作。重复请求时先查看现有场景。
- **显示和配色**。用 `style_selection` 修改目标，按需要只传 `color` 或只传 `representation`。用户想“也显示”时保留已有表示；想“只用棒状显示”时设 `replace_representation=true`。将返回的颜色或表示命中数与目标原子数比较。可见外观还会受对象开关和表示专用颜色影响。
- **构图**。用户要聚焦时用 `focus_selection`。需要检查最后的颜色、遮挡或构图时调用 `preview_scene`，查看返回的 PNG，再描述画面。
- **测距**。用对象、链、残基号、原子名限定两端。多构象时按实际 alt 标识缩小选区。调用 `measure_distance` 并报告两个端点、返回的 state 和 Å 值。单原子条件不满足时按错误中的数量修正选区。

超时或中途断连后重新读取场景和目标选区，再决定是否续做。答复用户时注明实际测量或观察到的结果。
