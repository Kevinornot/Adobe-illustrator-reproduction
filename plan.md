# 绘图计划格式

在本次工作目录写 UTF-8 JSON。按原图自行测量并设计对象。构建器不负责语义识别。坐标原点为画板左上角，x 向右、y 向下，单位为 pt。按比例统一换算，1 mm 等于 72/25.4 pt。

```json
{
  "name": "Interface",
  "width": 360,
  "height": 200,
  "layers": [
    {"name":"水与沉积物","items":[
      {"kind":"rect","box":[10,10,340,105],"fill":"#E3F1FF"},
      {"kind":"rect","box":[10,115,340,75],"fill":"#CE9969"}
    ]},
    {"name":"位点与迁移","items":[
      {"kind":"path","points":[[10,115,10,115,124,108],[350,115,243,122,350,115]],"stroke":"#966537","width":1},
      {"kind":"group","name":"材料颗粒","probe":true,"items":[
        {"kind":"ellipse","box":[157,102,46,24],"fill":["#FFFFFF","#EACD9F"],"stroke":"#AB8C61"},
        {"kind":"ellipse","box":[177,99,6,6],"fill":"#F89918"}
      ]},
      {"kind":"arrow","start":[180,48],"end":[180,95],"stroke":"#852D91","width":2,"head":7,"dash":[4,3]}
    ]},
    {"name":"文字","items":[
      {"kind":"text","at":[180,35],"value":"磷酸盐","font":"MicrosoftYaHei-Bold","size":14,"align":"center"}
    ]}
  ]
}
```

- 根对象包含文件名主干 name、画板 width 和 height、从底到顶排列的 layers。每层提供唯一 name 和非空 items，后画的对象叠在上面。name 不含扩展名及 Windows 文件名禁用符号。
- 每个对象可带 name、opacity（百分数）。将一个可以小幅右移的图形或组标记为 probe 供副本测试。省略时自动选取。图形使用 fill 和／或 stroke，颜色为 #RRGGBB。fill 可用 2–8 色数组表示径向渐变。描边可设 width 和 dash 数组。
- rect 与 ellipse 使用 box 数组，依次为左、上、宽、高。group 的 items 可嵌套。path 使用锚点 points 和可选的布尔 closed。直线锚点写 [x,y]，曲线锚点写 [x,y,入柄x,入柄y,出柄x,出柄y]，均为绝对坐标。闭合时省略重复终点。过长路径按形状合理拆分。
- arrow 使用 start、end、stroke、width 和箭头长度 head，三角形尖端落在 end。弯箭头另画曲线与按终点切线定向的三角形，并组合。
- text 的 at 表示文字基线锚点，value 保留真实字串，size 为字号，align 为 left、center 或 right。font 为可选 PostScript 字体名称，缺失时按文字回退。需核对最终字体与字形。精细上下标可分成多个独立文本框并分组。
- 用 JSON 编码器安全写入文本。大量重复元素可由项目中的短程序计算位置后写入计划。每幅图据实生成；不要沿用样例的层数、尺寸、标题或颜色。
- 在输出目录中用未占用的文件名。构建成功只表示 JSX 已生成。目标程序加载完成后，以实际产生的原件、测试副本、两张预览及 Check.txt 为依据。
