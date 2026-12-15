# Adobe Illustrator Reproduction

**开源适配版** · 根据参考图制作可编辑、分图层的 Illustrator 插图。适用于论文机制图、实验装置图和流程图。

本仓库沿用原 Skill 的读图流程、绘图计划格式和调用名 `$adobe-illustrator`。原始脚本包未能完整取得，仓库中的 Python 构建器、Windows 启动器和 JSX 模板均按原规范重新实现。项目采用 [MIT 许可证](LICENSE)，不包含 Illustrator 软件、字体或私人稿件。

## Illustrator 2020 实机示例

| 原稿 | 编辑测试副本 |
| --- | --- |
| ![界面颗粒与磷酸盐标注](Original.png) | ![文字增加 edit 标记，颗粒右移 6 pt](Edited.png) |

两张图均由 Illustrator 导出。测试脚本修改副本中的文字，将材料颗粒组向右移动 6 pt，再从磁盘重开两份 AI 文件，核对修改是否保留、原稿是否保持不变。

## 工作流程

1. **读图与拆分**。由能读图的助手或使用者确定画板比例、图层、对象、标注和箭头关系，按[绘图计划格式](references/plan.md)写出 JSON。Python 构建器只读取计划文件，无法直接识别位图。
2. **生成独立脚本**。构建器检查对象属性，嵌入图形和文字，生成一份可单独运行的 JSX。支持矩形、椭圆、贝塞尔路径、箭头、可编辑文字和嵌套分组。
3. **绘制与复核**。Illustrator 执行 JSX，保存 PDF 兼容的原生 AI 文件。脚本重新打开原稿，在独立副本中尝试修改文字和移动图形，再重开副本和原稿核对变化。最终仍需对照参考图检查字体、遮挡和标注。

## 作为 Skill 使用

将仓库放入客户端的技能目录并保留子目录结构。例如，在默认 Codex 个人技能目录中安装，可在 PowerShell 中运行以下命令。已有同名技能时，请先另选目录进行比较。

```powershell
git clone https://github.com/Kevinornot/Adobe-illustrator-reproduction.git "$HOME/.codex/skills/adobe-illustrator"
```

重新加载技能后，附上参考图并输入以下请求。

> 请用 $adobe-illustrator 复刻这张机制图。先生成 JSX，再用 Illustrator 绘制。保留可编辑中文标注，将箭头与对应线段编组，保存原稿并用副本验证编辑结果。

完整操作规则见 [SKILL.md](SKILL.md)。

## 直接运行示例

构建需要 Python 3.9 或更高版本，仅使用标准库。若已安装 Node.js，构建器会额外检查脚本语法。绘制需要支持 ExtendScript 的桌面版 Adobe Illustrator，中文标注需要可用的中文字体。

在仓库根目录打开 PowerShell。以下示例在临时目录新建一个工作文件夹，使用[水与沉积物界面示例](example.json)生成 JSX。

```powershell
$work = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString()))
$jsx = Join-Path $work.FullName 'Draw.jsx'
py -3 scripts/build.py example.json $jsx
py -3 scripts/launch.py $jsx
```

- **选择版本**。自动查找失败或需要指定版本时，在启动命令末尾加 `--exe "Illustrator.exe 的完整路径"`，也可设置环境变量 `ILLUSTRATOR_EXE`。
- **手动加载**。若软件仅启动，请先检查工作文件夹中是否已有运行结果。确认脚本未运行后，在 Illustrator 中选择「文件 → 脚本 → 其他脚本」，加载生成的 `Draw.jsx`。仓库里的 [drawing.jsx](assets/drawing.jsx) 是待填入计划的模板。
- **在另一台 Windows 电脑上运行**。执行 `py -3 scripts/launch.py $jsx --one-click` 生成独立的 `Draw.cmd`。此命令只打包。目标电脑需安装 Illustrator 和 Windows PowerShell，可单独复制 CMD 到可写文件夹，核对脚本后双击。CMD 在旁边解出唯一命名的 JSX 并尝试启动程序，无需 Python。
- **更换图稿**。复制示例 JSON 后修改图层与坐标，重新构建时使用新文件名。构建器与打包器会拒绝覆盖已有文件。仅运行来源可信且经过检查的脚本。

## 如何判断是否成功

每次运行 JSX 时，脚本会尝试在其所在目录中新建 `AI_` 开头的文件夹。示例正常执行完毕时应包含以下文件。

| 文件 | 检查内容 |
| --- | --- |
| `Interface.ai` | 分层原稿，最后重新打开核对 |
| `Interface_Edited.ai` | 测试副本，抽查一处文字和一个图形的修改是否保存 |
| `Original.png`、`Edited.png` | 分别查看原稿与测试副本的视觉效果 |
| `Check.txt` | 程序版本、保存和重开记录，成功时末行为 `PASS` |

若日志缺失、中断或显示 `FAIL`，先检查程序窗口、脚本权限、输出目录和日志末行。没有文字或图形时仅测试适用项。即使得到 `PASS`，也需人工核对图中信息和实际字形。

## 测试范围

```powershell
py -3 -m unittest -v test_skill
```

本版通过 7 项离线测试，覆盖示例构建、非法参数、重复字段与图层、中文与特殊字符、文件防覆盖、CMD 内容和启动参数。

Windows 上使用 **Illustrator 2020（24.0.1）** 从「文件 → 脚本 → 其它脚本」加载示例 JSX，生成 3 个图层和 10 个对象。原稿保存、重开、编辑副本、导出两张预览、重新核对副本和原稿均通过，日志末行为 `PASS`。

已核对 CMD 解出的 JSX 与打包前字节一致。本次命令行启动未自动完成绘制，实机通过的是菜单加载路径。其他 Illustrator 版本、字体环境和复杂图稿需要单独验证。
