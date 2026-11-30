# comfyui-hervinai-none

**中文** | [English](README_EN.md)

让 ComfyUI 的 **Load Image / Load Audio / Load Video** 支持**空输入**。

文件下拉框不选任何文件时，节点不再抛异常，而是把所有输出置为 `None`。
这样可以把加载节点安全地接在条件工作流里：没有素材的支路直接断开，
而不会中断整条流水线。

**核心节点完全不受影响**——本包不覆盖、不修改 `LoadImage` / `LoadAudio` /
`LoadVideo`，只是新增了五个独立节点。删掉本目录就等于卸载。

![三个节点拖到画布上，文件下拉框默认都是空的 none](docs/nodes-empty-by-default.png)

> 上图：三个节点刚拖到画布上时的样子。文件下拉框默认显示 `none`（空），
> 不会自动填上 input 目录里的第一个文件。

![ComfyUI](https://img.shields.io/badge/ComfyUI-Custom%20Node-3b82f6)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

---

## 特点

- **空输入不报错**：不选文件时输出 `None`，而不是抛异常中断整条流水线
- **默认就是空**：节点拖到画布上不会自动填入第一个文件
- **不碰核心节点**：只新增 `*Hervinai` 五个节点，核心的 `LoadImage` /
  `LoadAudio` / `LoadVideo` 行为完全不变
- **预览不丢**：图片、视频、音频三种预览都保留
- **零新依赖**：只用 ComfyUI 核心已有的 numpy / torch / Pillow / av
- **视频节点额外输出**：`IMAGE`（抽出的帧）+ `AUDIO`（音轨），
  并带一组 VHS 风格的帧处理参数
- **多图汇聚节点**：`BatchImagesEmptyHervinai` 把多路图片 / 视频 / 音频
  汇到一起，imageN 插槽自动增长，最多 3 路视频 + 3 路音频，
  图片**补边合并成单一批次、不缩放**，下游一次收全部图，
  视频帧用计数口区分，空输入照样不出错
- **视频拆分节点**：`GetVideoComponentHervinai` 把 VIDEO 拆成
  VIDEO + IMAGE + AUDIO + FPS，可配 `max_frames`（最多多少帧）、
  `fps`（目标帧率）、`select_every_nth`（隔几帧取一帧）、
  `skip_first_frames`（跳过开头多少帧）、
  `custom_width` / `custom_height`（输出尺寸，只填一个时另一个按比例算）、
  `custom_length`（**长边**，短边按比例算；填了它宽高就听它的），
  帧是**单一批次**下游一次收全，VIDEO 按同一配置重建、**不带音轨**；
  还能额外接**一张图片**，跟视频帧一起进 `images` 口（图片排在前面）

---

## 节点一览

| 节点名（搜索用） | 显示名 | 分类 | 输出 |
|---|---|---|---|
| `LoadImageHervinai` | Load Image Hervinai 空输入安全图像 | `hervinai-none` | `IMAGE`, `MASK` |
| `LoadAudioHervinai` | Load Audio Hervinai 空输入安全音频 | `hervinai-none` | `AUDIO` |
| `LoadVideoHervinai` | Load Video Hervinai 空输入安全视频 | `hervinai-none` | `VIDEO`, `IMAGE`, `AUDIO` |
| `BatchImagesEmptyHervinai` | Batch Images Empty Hervinai 空输入安全多图汇聚 | `hervinai-none` | `IMAGE`（批次）, `AUDIO`×3, `VIDEO`×3, `INT`×4 |
| `GetVideoComponentHervinai` | Get Video Component Hervinai 空输入安全视频拆分 | `hervinai-none` | `VIDEO`, `IMAGE`（批次）, `AUDIO`, `FLOAT` |

在节点搜索框输入 `Hervinai` 即可找到。

> `LoadVideoHervinai` 除了 `VIDEO`，还额外输出 `IMAGE`（视频抽出的帧）
> 和 `AUDIO`（视频的音轨），并带一组 VHS 风格的帧处理参数（帧率 / 尺寸 / 抽帧），
> 详见下面「视频抽帧输出 IMAGE」「音轨输出 AUDIO」与「帧处理参数」三节。
>
> `BatchImagesEmptyHervinai` 是**多图汇聚**节点：把多路 `IMAGE`、最多 3 路 `VIDEO`、
> 最多 3 路 `AUDIO` 汇到一起输出。图片**补边对齐后拼成单一批次**（不缩放、不变形），
> 下游一次收全部图；视频帧用计数口区分；imageN 输入插槽连满会自动增长。
> 详见下面「多图汇聚节点」一节。
>
> `GetVideoComponentHervinai` 是**视频拆分**节点：输入一个 `VIDEO`，
> 输出 `VIDEO`（按同一配置重建，**不带音轨**）+ `IMAGE`（按配置抽的帧）+
> `AUDIO`（音轨）+ `FLOAT`（内容帧率）。核心的 `Get Video Components` 只能一次解出全部帧，
> 这个节点多了帧数上限、目标帧率、隔帧取和跳过开头四个控制。
> 详见下面「视频拆分节点」一节。

---

## 安装

### 方式一：ComfyUI Manager（推荐）

在 ComfyUI Manager 里搜 `comfyui-hervinai-none`，点 Install。

### 方式二：git clone

```bash
cd ComfyUI/custom_nodes/
git clone https://github.com/henry19801109/comfyui-hervinai-none.git
```

### 方式三：手动下载

从 [Releases](https://github.com/henry19801109/comfyui-hervinai-none/releases) 下载
源码包，解压到 `ComfyUI/custom_nodes/comfyui-hervinai-none/`：

```
ComfyUI/
└── custom_nodes/
    └── comfyui-hervinai-none/
        ├── __init__.py
        ├── hervinai_none_nodes.py
        ├── hervinai_batch_images.py
        ├── hervinai_video_components.py
        ├── requirements.txt
        ├── web/
        │   └── hervinai_none.js
        ├── README.md
        └── README_EN.md
```

装好后**完全重启** ComfyUI（前端扩展需要重新加载，刷新浏览器页面不够）。
控制台出现 `[hervinai-none]` 相关日志即表示加载成功。

本包**不引入任何新依赖**，只用 ComfyUI 核心已有的 numpy / torch / Pillow / av。

---

## 行为说明

### 什么算"空输入"

以下取值一律视为空输入，直接输出 `None`，不报错：

- `None`
- 空字符串 `""`
- 纯空白 `"   "`
- 占位项 `"none"` / `"NONE"`（不分大小写）

### 默认就是空的

三个节点拖到画布上时，文件下拉框**默认是空的**，不会自动挂上 input
目录里的某个文件。

实现上这个"空"必须同时满足两个条件，缺一不可：

1. 下拉框的**选项列表第一位是 `none`**（后端插进去的），并且 `default` 指向它；
2. **选中值就是 `none`**（前端设的）。

原因是前端 `WidgetSelect` 组件的显示规则：选中值能在 `options.values`
里匹配到就显示该项的 label，匹配不到就显示原值。如果只设选中值而
不把 `none` 放进选项列表，前端会认为这是个"文件已丢失"的选项，
反而回退显示第一个真实文件。

> 核心 `LoadVideo` / `LoadAudio` 的选项列表里**本来就没有** `none` 占位项，
> 所以本包必须自己补上。

### 正常选文件时

行为与核心节点**完全一致**，包括文件存在性校验。
选了文件但文件已从磁盘删除、或文件损坏导致解析失败时，
会降级为输出 `None` 并在日志里打一条 warning，而不是让整个任务崩掉。

### 行为确认

不选上传文件时，三个节点的输出**确实都是 `None`**：

| 输入 | 输出 |
|---|---|
| `none`（占位项） | `(None, None)` / `(None,)` / `(None, None)` |
| `None` | 同上 |
| `""`（空串） | 同上 |
| 选了真实文件 | 返回真实数据 |

### 视频抽帧输出 IMAGE

`LoadVideoHervinai` 除 `VIDEO` 外还多一路 `IMAGE` 输出，
可以直接接到 `VAE Encode`、`Save Image` 等节点上。

**取帧路径与官方 `Get Video Components` 完全一致。**
核心把 `VIDEO` 拆成 `IMAGE` / `AUDIO` 的官方节点是 `GetVideoComponents`，
它走的是 `video.get_components().images`。本包沿用**同一条**路径，
所以像素格式、旋转角（rotation metadata）、10bit / HDR 的处理
都与核心一致，不会出现"颜色对不上"或"方向歪了"。

抽出来的张量形状是 `[帧数, 高, 宽, 通道]`，`float32`，取值 `0~1`——
与 ComfyUI 通用的 `IMAGE` 类型一致。

视频里一帧都解不出来时（空文件 / 损坏），核心会返回 `torch.zeros(0,0,0,3)`
这样的空张量；本包会把它统一转成 `None`，语义上与"抽不出帧"保持一致，
不会让下游拿到一个 0 帧的怪 IMAGE。

**`max_frames` 控制抽帧上限。**
节点上多了一个可选输入 `max_frames`，默认 `16`：

| 值 | 含义 |
|---|---|
| `16`（默认） | 最多抽 16 帧 |
| `0` | **不限**——解出视频的全部帧 |
| 其它数值 | 最多抽这么多帧 |

> **为什么默认是 16 而不是全部。**
> 一帧 1080p 的 RGB float32 是 `1920 × 1080 × 3 × 4 ≈ 24 MB`。
> 一个 10 秒 30fps 的视频就是 300 帧 ≈ **7.4 GB**——
> 直接解全部帧几乎必然爆内存。
> 16 帧约 380 MB，是绝大多数机器都扛得住的量。

实现上，限制帧数时会先用 `as_trimmed()` 把时间窗口裁短，
让核心的解码器**只解这么多帧就停**，而不是解完再截断。
连续窗口对视频编码最友好（顺序解码），比逐帧随机 seek 快得多。

> 抽帧是**额外**的开销：即使你只接 `VIDEO` 输出，节点也仍然会抽帧。
> 这是因为 V3 节点不支持"输出级惰性求值"，
> 一个节点的所有输出是在同一次执行里一起算出来的。
> 如果视频很长又不需要 `IMAGE`，可以把它上面的 `max_frames` 调小
> （比如 `1`），或者干脆用核心的 `Load Video` 节点。

**改了 `max_frames` 会重新执行。**
核心的指纹只看文件修改时间，所以本包把 `max_frames` 的值也并进了指纹，
否则改了抽帧数 ComfyUI 会认为"没变化"而跳过执行。

### 音轨输出 AUDIO

`LoadVideoHervinai` 的第三路输出是 `AUDIO`——视频里的声音，
可以直接接到 `Save Audio`、`Preview Audio` 等节点上。

**音轨跟随抽帧窗口截取。**

也就是说，音轨不是整条，而是和抽出来的画面**同一个时间窗口**：

| 节点参数 | 对音轨的影响 |
|---|---|
| `skip_first_frames` | 音轨从这一帧对应的时刻开始 |
| `max_frames` | 音轨长度 = 抽帧窗口时长 |
| `force_rate` | 不影响音轨（只改变画面的时间轴密度） |
| `select_every_nth` | 不影响音轨（只改变抽帧的疏密） |

举例：30fps 的视频，`max_frames=16`、`skip_first_frames=0`，
音轨就是开头 `16/30 ≈ 0.533` 秒。
`max_frames=60` 则音轨变成开头 2 秒。

**实现上为什么天然就对齐。**
核心的 `get_components()` **一次解码**就同时给出画面和声音，
而且声音在核心内部就已经按这个窗口裁好了
（`get_components_internal` 里先按 `to_skip` 跳过开头，
再按 `int(duration * sample_rate)` 截断尾部）。

所以本包**不为音轨单独再解一遍**——画面和声音来自同一次解码，
既省一半时间，又保证两者严格对齐、绝不会错位。
这与 VHS 的做法一致（VHS 也是
`lazy_get_audio(video, start_time, frame_load_cap * 帧时长)`）。

**音轨的格式**与核心 `Load Audio` 输出一致：

```
{
    "waveform": torch.Tensor,   # 形状 [B, 通道数, 采样数]，float32，取值 -1~1
    "sample_rate": int          # 采样率
}
```

**视频没有音轨时，这一路输出 `None`**（不是空张量，也不会报错）。
无音轨的视频在核心里 `components.audio` 本来就是 `None`，
本包原样透传。

> **降级**：万一你用的核心版本没有 `io.Audio`（AUDIO 输出是后加的），
> 节点会自动只保留 `VIDEO` + `IMAGE` 两路输出，**不会**导致整个包加载失败。

### 帧处理参数（VHS 风格）

除了 `max_frames`，节点上还有一组 VideoHelperSuite 风格的帧处理参数：

| 参数 | 默认 | 含义 |
|---|---|---|
| `force_rate` | `0` | 强制帧率。`0` = 保持原帧率；其它值 = 把帧序列重采样到这个帧率 |
| `custom_width` | `0` | 目标宽度。`0` = 保持原始宽度 |
| `custom_height` | `0` | 目标高度。`0` = 保持原始高度 |
| `skip_first_frames` | `0` | 跳过开头的帧数 |
| `select_every_nth` | `1` | 隔几帧取一帧。`1` = 全取 |

**这些参数作用于 IMAGE 与 AUDIO 两路输出，VIDEO 输出保持原视频不变。**
这样画布上的视频预览还在——重建视频会丢原始音轨、
预览还得重新编码，代价太大。

> 所以 `VIDEO` 和 `IMAGE` 描述的是同一个视频，但**帧可能不是一一对应**：
> VIDEO 是原视频，IMAGE 是按上面参数处理过的帧序列。
> 需要"两者完全一致"时，用核心的 `Get Video Components` 节点拆 VIDEO。
>
> `AUDIO` 是按抽帧窗口截取的音轨（见上面「音轨输出 AUDIO」），
> 与 IMAGE 那一路的时间窗口一致。

**语义与 VHS 的两处差异：**

1. **结果宽高对齐到 2（偶数），不对齐到 8。**
   yuv420p 编码器要求宽高都是 2 的倍数（chroma 采样按 2×2 的块算），
   奇数尺寸**存不下来**。核心自己也是按 2 算的
   （`comfy_api/latest/_input_impl/video_types.py`：
   `width_alignment = 2 if pix_fmt.startswith(("yuv420p","yuv422p")) else 1`）。
   本包把结果**向内**取整到偶数——填 260 就是 260，不会变成 262。
   不对齐到 8：8 是 VAE 的下采样倍数要求，**视频编码用不上**，
   而且对齐到 8 会让「填 1000 → 1000、填 260 → 264」这种有的变、有的不变。
2. **只填一个维度时保持宽高比**（这点与 VHS 一致）：
   只填 `custom_width` → 高度按原比例算；只填 `custom_height` → 宽度按原比例算；
   两个都填 → 强制拉伸到指定尺寸。
   只填一个时，**先把这个维度对齐到偶数，再按比例算另一个**，
   这样宽高比才是精确的（反过来先按未对齐的值算比例，比例会偏一点）。

**实现上的三个细节：**

- **处理顺序与 VHS 一致：跳过开头 → 重采样帧率 → 隔帧取 → 帧数封顶。**
  帧率重采样放在隔帧取**之前**，跟 VHS 里 `fps=` 滤镜的位置相同。
- `skip_first_frames` 和 `select_every_nth` 在**抽帧阶段**就处理掉了，
  不是解完再丢。这样解码器只会解需要的帧——比如要 10 帧、隔帧取 3，
  就只解码 30 帧的窗口，而不是解完整个视频再丢掉 95%。
- `force_rate` 用的是"按时间戳就近取帧"：降帧率时丢帧，
  升帧率时重复已有帧（源视频里本来就没有那么多帧）。
  重采样**按目标帧数精确产出**，所以解码窗口解多解少都不影响最终帧数；
  `max_frames` 也仍然能压住重采样后的帧数。

**改任何一个参数都会重新执行。**
这些参数的值都并进了指纹。

### 多图汇聚节点 BatchImagesEmptyHervinai

第四个节点 `BatchImagesEmptyHervinai` 把多路素材汇到一起，
适合「把若干图片 + 几段视频 + 几段音频喂给同一个下游」的场景。

**输入**

| 输入 | 类型 | 说明 |
|---|---|---|
| `image0` / `image1` / `image2` … | `IMAGE` | 多路图片，插槽**自动增长** |
| `video0` / `video1` / `video2` | `VIDEO` | 最多 3 路视频（可选） |
| `audio0` / `audio1` / `audio2` | `AUDIO` | 最多 3 路音频（可选） |
| `max_frames` | `INT` | 每路视频的抽帧上限，默认 `16`，`0` = 不限 |

起步只有 `image0` / `image1` 两个图片插槽。把**最后一个** imageN 连上，
节点会自动追加下一个空槽（image2、image3…）；断开后尾部多余的空槽会回收，
但至少保留两个。动态插槽按**数字序**排列（image2 在 image10 前面），
并且总是插在**图片区末尾**（video / audio 插槽之前），界面上一目了然。

**输出**

| 输出 | 类型 | 说明 |
|---|---|---|
| `images` | `IMAGE`（**单一批次**） | 所有图片 + 视频帧补边对齐后拼成 `[N,H,W,C]`，**不缩放** |
| `audio` | `AUDIO` | `audio0` **原样透传** |
| `video` | `VIDEO` | `video0` **原样透传** |
| `audio1` / `audio2` | `AUDIO` | 第 2/3 路音频**原样透传** |
| `video1` / `video2` | `VIDEO` | 第 2/3 路视频**原样透传** |
| `image_count` | `INT` | 批次里**图片占的行数**（不含视频帧） |
| `video0_count` | `INT` | `video0` 贡献了多少帧 |
| `video1_count` | `INT` | `video1` 贡献了多少帧 |
| `video2_count` | `INT` | `video2` 贡献了多少帧 |

**补边合并、不缩放。** `images` 是**单个批次张量** `[N,H,W,C]`：
所有输入图（含视频抽出的帧）按序拼进同一个批次，下游节点**一次收全部图**。
不同尺寸的图要拼进一个批次必须对齐宽高，这里用**补边（pad）而非缩放**——
每张图保持原始像素与比例，只在右 / 下补零边到全局最大宽高。
输入本身是批次（比如 `[5,H,W,C]`）就整批并入，不拆帧；
视频抽出的帧序列排在所有 imageN 之后，video0 的帧在前、video1 次之、video2 最后。

> 这与核心的 `Batch Images` 节点**不同**——那个会把图片**缩放**到同一尺寸再
> 拼批次。本节点只补边、不缩放，每张图不变形。
>
> 也**不用列表输出**：列表输出（`OUTPUT_IS_LIST`）会让 ComfyUI 对下游做
> 「按项映射」，下游每张图单独执行一次（接 LLM 就变成一次理解一张）。
> 单一批次才能让下游一次看到全部图。**本节点所有输出口都是单值输出。**

**视频帧能分辨出来。** 批次是一个张量，行内没法打标记，所以布局靠
**计数口**暴露出来。下标是可算的：

```
[图片 × image_count]
[video0 帧 × video0_count]
[video1 帧 × video1_count]
[video2 帧 × video2_count]
```

比如 `image_count=2`、`video0_count=5`，那批次里第 0~1 张是图片、
第 2~6 张是 video0 的帧。

> **计数按「行数」算，不是按「输入源个数」算。**
> 一个 image 输入本身可能就是一个批次（比如 `LoadVideoHervinai` 的 IMAGE
> 输出、核心 `Batch Images` 的输出），它占的是**多行**。
> 所以 `image_count` 是所有图片输入的行数**总和**，
> `image_count + video0_count + video1_count + video2_count` 正好等于
> `images` 批次的总行数。

> 计数口**刻意是 4 个独立的 INT，而不是 1 个 INT 列表**——
> INT 列表本身就是列表输出，下游照样会被逐项执行，
> 那正是这个节点 v1.0.4 刚修掉的问题。

**音频、视频纯透传。** `audio` / `video` / `audio1` / `audio2` / `video1` /
`video2` 就是把对应的输入原样传出去，不做任何处理，
**接了的东西不会被悄悄丢掉**。
**音频输入为空时输出 `None`，不会自动去借用视频的音轨。**

> 为什么 VIDEO / AUDIO 口是单值而不是一个列表：
> ComfyUI 的列表输出要求值本身是 list，而 AUDIO 是字典、VIDEO 是对象，
> 都**没法走列表输出**——所以每个输出口保持单值，各对应一路。

**空输入不出错。** 任何一路输入空着都不会报错：

- 图片全空 → `images` 输出 `None`（与本包其它加载节点的空输入语义一致）。
- 音频空 → 对应的音频口输出 `None`。
- 视频空 → 对应的视频口输出 `None`，也不抽帧。

**实现上**这个节点用 V1 写法、**不继承核心类**，所以完全绕开了
前面「V3 classproperty 缓存」那个坑。动态的 image2..imageN 输入
不需要在后端逐个声明——ComfyUI 对**已连线**的输入，即使节点没声明，
也照样从上游取值透传，后端用 `**kwargs` 接收即可。

### 视频拆分节点 GetVideoComponentHervinai

第五个节点 `GetVideoComponentHervinai` 把一个 `VIDEO` 拆成
`VIDEO` + `IMAGE` + `AUDIO` + `FLOAT`；也可以额外接**一张图片**，
让它跟视频帧一起进 `images` 口。

**它和核心的 `Get Video Components` 有什么区别？**

核心那个节点只能一次性解出**全部**帧——10 秒 30fps 的 1080p 视频
就是 300 帧 × 24MB ≈ **7.4 GB**，几乎必爆内存，而且没有帧率控制、
也没有隔帧取、也不能跳过开头。

本节点补上这七个控制：

| 参数 | 默认 | 含义 |
|---|---|---|
| `max_frames` | `30` | 最多抽多少帧。`0` = 不限 |
| `fps` | `24` | 目标帧率。`0` = 保持源帧率；其它值 = 重采样到这个帧率 |
| `select_every_nth` | `1` | 隔几帧取一帧。`1` = 全取 |
| `skip_first_frames` | `0` | **跳过开头的帧数**（从第 N 帧开始取） |
| `custom_width` | `0` | 目标宽度。`0` = 保持原始宽度 |
| `custom_height` | `0` | 目标高度。`0` = 保持原始高度 |
| `custom_length` | `0` | 目标**长边**。`0` = 不启用长边模式 |

> ⚠️ **后加的参数一律放在最后**（`skip_first_frames` → `custom_width` →
> `custom_height` → `custom_length`）。
> ComfyUI 的 `widgets_values` 是按**位置**读的数组，把新参数插在中间会让
> **老工作流**里存的 `select_every_nth` 被误读成 `skip_first_frames`，
> 而隔帧取悄悄变回默认值 1——行为直接变了。放最后则老工作流读不到它，
> 保持默认值，行为跟升级前完全一样。

> ⚠️ `skip_first_frames` 是**跳开头**，不是跳结尾。
> 设成 100 就是**丢掉最前面的 100 帧**，从第 101 帧开始取。
> 跳过的帧数超过视频长度 → 抽不出帧 → 四路全输出 `None`。

**缩放（`custom_width` / `custom_height` / `custom_length`）**

跟 `Load Video Hervinai` 上的同名参数是**同一套实现**
（同一个 `hervinai_frame_utils` 模块），语义与 VHS 对齐：

| 填法 | 结果 |
|---|---|
| 三个都不填（都是 0） | **不缩放**，保持原始尺寸 |
| 只填 `custom_width` | 高度按**原比例**算（如 1920×1080 → 480×**270**） |
| 只填 `custom_height` | 宽度按**原比例**算 |
| 两个都填 | **强制拉伸**到指定尺寸 |
| 填 `custom_length`（长边） | **长边**设成这个值，**短边按原比例**算 |

**长边模式怎么算**

- 横屏（宽 ≥ 高）→ 长边是**宽度**；
- 竖屏（高 > 宽）→ 长边是**高度**；
- 短边按**原比例**算，再向内对齐到偶数。

例：源 1080×1872（竖屏），`custom_length=960` → **554×960**；
源 1920×1080（横屏），`custom_length=1280` → **1280×720**。

> ⚠️ **长边优先**：`custom_length > 0` 时**忽略** `custom_width` /
> `custom_height`。长边是"最粗"的约束（它同时决定了两个维度），
> 宽高是"最细"的（只管一个维度）——两者冲突时**长边说了算**。
> 否则用户填了长边却看到宽高生效，会以为长边参数坏了。

其它共性：

- **帧数不变**，只改空间尺寸；
- 缩放**在抽帧之后**做，所以 `images` 口和 `video` 口的尺寸**完全一致**；
- 音轨与分辨率无关，**不受影响**；
- **结果宽高一定对齐到偶数（2 的倍数）**。yuv420p 编码器要求宽高都是偶数，
  而核心的 `VideoFromComponents.save_to()` **不做任何对齐**——
  直接把张量尺寸塞给编码器，奇数尺寸必然存不下来。
  本包**向内**取整（填 260 就是 260，不会变成 262）。
  例：源 1080×1872，填 `custom_width=260` → **260×450**（不是 260×451）。
  > v1.0.12 及更早版本算出来可能是奇数，喂给 `Save Video` 会报错；
  > **v1.0.13 起自动对齐到偶数**，不用再手动把两个维度都填上。

**图片输入（`image`）**

除了 `video`，本节点还接受**一张图片**（`image` 口，同样可选）：

| 接法 | `images` 口 | `video` / `audio` / `fps` 口 |
|---|---|---|
| **只接图片** | 这张图当**单帧素材**输出（经过缩放） | 全部 `None` |
| **只接视频** | 抽出来的帧 | 正常输出 |
| **两个都接** | 批次 = **`[图片][视频帧]`**，图片排在**前面**（第 0 行） | 正常输出（视频口只含视频帧） |

- 图片按**同一套缩放规则**处理（长边 / 宽高对它自己的原始尺寸生效）；
- 图片与视频帧**尺寸不同时补边合并**（不拉伸、不变形），
  与本包 `Batch Images Empty Hervinai` 的补边语义一致；
- ⚠️ **`video` 口只用视频帧重建**——图片**不会**变成视频里的额外一帧，
  视频的帧数 / 时长不受图片影响；
- ⚠️ 接了图片时，`images` 批次里视频帧的行数会**整体偏移 1 行**
  （第 0 行是图片）。

**输入**

| 输入 | 类型 | 说明 |
|---|---|---|
| `video` | `VIDEO` | 要拆的视频（可选，没接也合法） |
| `image` | `IMAGE` | 一张图片（可选），可与 `video` 同时接 |

**输出**

| 输出 | 类型 | 说明 |
|---|---|---|
| `video` | `VIDEO` | **按配置重建**的视频，帧数 / 帧率 / 尺寸与 `images` 里那批视频帧一致，**不带音轨** |
| `images` | `IMAGE`（**单一批次**） | `[图片][视频帧]` 补边对齐后的 `[N,H,W,C]`，下游一次收全部帧 |
| `audio` | `AUDIO` | 抽取窗口内的音轨；视频没音轨时是 `None` |
| `fps` | `FLOAT` | 抽出的帧的**内容帧率**，供下游保持原速 |

**最终每秒多少帧 = `fps / select_every_nth`。**
比如 `fps=24`、`select_every_nth=2` → 内容帧率 12，即每秒 12 帧。
`fps` 输出口给的就是这个值——把它接到下游 `Create Video` 的 fps 上，
重建出来的视频速度和原片一致。

> 注意 `fps=0` 时（保持源帧率），`fps` 口给的是**源帧率**，
> 不是 0。这样下游拿到的永远是一个真实可用的帧率。

**处理顺序是「跳过开头 → 重采样帧率 → 隔帧取 → 帧数封顶 → 缩放」。**
帧率重采样放在隔帧取**之前**，跟 VHS 的 `fps=` 滤镜位置一样——
两者的顺序换了结果就不一样（先隔帧再重采样，丢帧的模式会变）。
`skip_first_frames` 在最前面：先跳过开头，再按剩余时长重采样。
缩放放在**最后**：缩的是已经抽好的那批帧，帧数已经定了。

**取帧路径与核心 `Get Video Components` 完全一致。**
核心那个节点走的是 `video.get_components().images`，本节点走**同一条**，
所以像素格式、旋转角（rotation metadata）、10bit / HDR 的处理
都与核心一致，不会出现"颜色对不上"或"方向歪了"。

区别在于核心会解出**全部**帧，而本节点先用 `as_trimmed()` 把时间窗口
裁短，让核心的解码器**只解需要的帧就停**，而不是解完再丢。
连续窗口对视频编码最友好（顺序解码），比逐帧随机 seek 快得多。

> 比如 30fps 的视频、`max_frames=10`、`select_every_nth=3`，
> 解码窗口是 `10 × 3 / 30 = 1` 秒——只解 30 帧，而不是解完整个视频再丢掉 95%。

> **跳过开头也是靠这个解码窗口实现的**（窗口起点 =
> `skip_first_frames ÷ 源帧率`），所以跳过的那部分**根本不会被解码**，
> 也不会进到音轨里——音轨从跳过的那个时刻开始，画面和声音严格对齐。
> ⚠️ v1.0.10 及更早版本有个 bug：当"想解的帧数 ≥ 跳过后剩下的帧数"时
> 会**跳过裁剪**，导致 `skip_first_frames` 静默失效（取到的反而是开头的帧）。
> **v1.0.11 已修复**——现在无论什么组合，skip 都会真正生效。

**`video` 口是按配置重建的，不是原样透传。**
下游拿到的视频就是"按 `max_frames` / `fps` / `skip_first_frames` /
`select_every_nth` / `custom_width` / `custom_height` / `custom_length`
配置后的视频"——
它的帧数、帧率、**尺寸**与 `images` 里那批视频帧**完全一致**。

重建用的是核心的 `InputImpl.VideoFromComponents`（核心 `Create Video`
节点用的就是同一个类）。

> **重建的视频不带音轨，这是故意的。**
> 原音轨是**完整长度**的。核心 `save_to()` 会把它编码进输出容器
> （AAC；WEBM 容器下是 Opus 并重采样到 48kHz），而**容器时长是由音轨
> 长度决定的**——带音轨的话，输出视频的时长会被拉回**原始时长**，
> 而不是"抽帧后"的时长，那 `video` 口就跟配置对不上了。
>
> 所以 `video` 口只带画面，时长 = 帧数 ÷ 内容帧率，严格等于抽帧后的时长。
> 要声音请走单独的 `audio` 口（那一路是按抽帧窗口截取的）。

> **重建是懒的。** `VideoFromComponents.__init__` 只存张量，真正编码发生在
> 下游调用 `save_to()` 时（比如 `Save Video` 节点）。本节点自己不编码，
> 所以不占额外时间、也不产生临时文件。

重建后保留源视频的位深与色彩空间（`bit_depth` / `color_space` /
`chroma_subsampling`），避免 HDR 被当成 sRGB 处理。

**空输入不出错。** `video` 没接、或者上游输出是 `None` 时，
`video` / `images` / `audio` / `fps` **全部输出 `None`**。
抽帧失败（视频损坏等）也是降级：`images` 输出 `None`，
`video` 也输出 `None`（没有帧就没法重建）。

**`images` 是单个批次，不是列表。**
和 `BatchImagesEmptyHervinai` 一样，本节点所有输出口都是单值输出。
列表输出会让 ComfyUI 对下游做「按项映射」，下游**每帧单独执行一次**
（接 LLM 就变成一次理解一帧）。单一批次才能让下游一次看到全部帧。

### 关于下游

节点自身输出 `None` 后，**下游节点是否报错取决于下游**。
大多数下游节点收到 `None` 会抛出类型错误，这是 ComfyUI 通用行为，
本包不做额外拦截。常见做法是：

- 用 `If` / `Impact Switch` 之类的节点做分支，让 `None` 走另一条路；
- 或者在链路中放一个接受任意类型输入的透传节点做占位。

---

## 实现要点

### 双路径：核心的 V1 与 V3 两套节点写法

新版 ComfyUI 已把 `LoadVideo` / `LoadAudio` 迁移到 V3 schema
（`io.ComfyNode`），而 `LoadImage` 仍是 V1。两套写法的关键差异：

| | V1 | V3 |
|---|---|---|
| 输入描述 | `INPUT_TYPES()` 类方法 | `define_schema()` 返回 `io.Schema` |
| `INPUT_TYPES` | 可覆盖 | **`@final`，不能覆盖** |
| 执行入口 | `FUNCTION` 指向实例方法 | `FUNCTION` 是 classmethod `EXECUTE_NORMALIZED` |
| 校验钩子 | `VALIDATE_INPUTS` | `validate_inputs`（小写） |
| 指纹计算 | `IS_CHANGED` | `fingerprint_inputs` |

所以本包按核心节点的实际风格走两条路：

- **V1 路径**：继承核心类，覆写 `INPUT_TYPES` 把 `none` 插到选项首位、
  覆写 `VALIDATE_INPUTS` 在空输入时放行、覆写 `IS_CHANGED` 在空输入时
  跳过哈希，再包一层 runner 把空输入转成 `None` 输出。
- **V3 路径**：继承核心类，覆写 `define_schema` 注入占位项、
  覆写 `execute`（classmethod）把空输入转成 `io.NodeOutput(None, ...)`、
  覆写 `validate_inputs` 与 `fingerprint_inputs`。

### 几个容易踩的坑

- **`INPUT_TYPES` 在 V3 上是 `@final`**：不能按 V1 的方式覆写它，
  否则要么启动报错，要么改不动。想加占位项只能从 `define_schema` 入手。
- **V3 的 `FUNCTION` 是 `EXECUTE_NORMALIZED`**：它内部调用
  `cls.execute(**kwargs)`，注意是 **classmethod**，不是 `core_func(self, ...)`。
  空输入判断必须写在 `execute` 的覆写里。
- **V3 的 `CATEGORY` / `display_name` / `node_id` 都是 `@final` 的
  classproperty**，值只能从 `schema` 里来。不改的话节点会显示成
  "Load Video"、挂在核心的 `video` 分类下，前端补丁按分类名识别
  本包节点就会失效。本包在 `define_schema` 里显式改写这三项。
- **`Combo.Input` 不重建，只原地改**：重建需要照抄构造函数的参数名，
  而不同版本的 ComfyUI 参数并不一样（新版多了 `raw_link` / `advanced`），
  照抄某一个版本的签名换到另一个版本上就会抛 `TypeError`，
  进而让整个节点注册失败。原地修改 `options` 和 `default` 两个属性
  则与版本无关。
- **指纹计算要先短路**：`fingerprint_inputs`（V3）/ `IS_CHANGED`（V1）
  在 `execute` **之前**被调用，会对文件做哈希或取修改时间。空输入时
  文件根本不存在，直接调用会抛异常并在日志里刷一片警告。本包在
  空输入时返回常量。
- **V3 基类上的 classproperty 缓存不能被继承**（这个坑很隐蔽，
  表现是 `list index out of range`）：
  核心的 `_ComfyNodeBaseInternal` 有一批带缓存的属性：

  ```python
  _RETURN_TYPES = None
  @final
  @classproperty
  def RETURN_TYPES(cls):
      if cls._RETURN_TYPES is None:
          cls.GET_SCHEMA()      # 首次访问时算出来并缓存
      return cls._RETURN_TYPES
  ```

  核心的 `comfy_extras` 先于 `custom_nodes` 加载，所以核心 `LoadVideo`
  的 `_RETURN_TYPES` 已经被填成 `["VIDEO"]`。我们继承核心类建的子类
  **没有自己的** `_RETURN_TYPES`，属性查找沿 MRO 向上走 → 读到核心那份。

  于是前后端看到的东西不一致：

  | | 数据来源 | 看到的输出 |
  |---|---|---|
  | 前端（`object_info`） | `GET_NODE_INFO_V1()` → `schema.outputs` | VIDEO + IMAGE + AUDIO ✅ |
  | 后端校验 | `RETURN_TYPES`（继承来的缓存） | 只有 VIDEO ❌ |

  ComfyUI 的校验代码按 slot 索引取上游节点的输出类型：

  ```python
  r = nodes.NODE_CLASS_MAPPINGS[o_class_type].RETURN_TYPES
  received_type = r[val[1]]        # 前端连的是 slot 1 → IndexError
  ```

  前端按两个输出连线、后端以为只有一个 → 越界，
  报 `Exception when validating node: list index out of range`。

  **修法**：建子类时把这些缓存属性在自己的 `__dict__` 里重置为 `None`，
  让它按自己的 `define_schema` 重算。重置的是子类自己的属性，
  **核心的缓存完全不受影响**（不会污染核心自己的 `LoadVideo`）。
  本包在 `_reset_v3_caches()` 里统一处理，覆盖
  `_RETURN_TYPES` / `_RETURN_NAMES` / `_OUTPUT_IS_LIST` /
  `_OUTPUT_TOOLTIPS` / `_CATEGORY` / `_DESCRIPTION` 等 16 个属性。

### 其它

- **文件字段名自动探测**：三个核心节点的文件字段名并不一致——
  Load Image 叫 `image`，Load Audio 叫 `audio`，
  而 **Load Video 叫 `file`**。本包在加载时从核心类的输入定义里
  识别带 `*_upload` 标记的字段来定位真实字段名，不写死任何名字，
  核心改名也不会失效。
- **V3 的上传标记不是属性，是动态生成的**：
  核心的 `Combo.Input` 并不把 `audio_upload` 存成属性，
  而是在 `as_dict()` 里**现算**：

  ```python
  def as_dict(self):
      return super().as_dict() | prune_dict({
          ...
          **({self.upload.value: True} if self.upload is not None else {}),
      })
  ```

  所以想摘掉 `audio_upload`，光 `setattr(item, "audio_upload", False)`
  是**没用的**——真正的开关是 `self.upload`。
  本包把它置空，标记就不会生成。
- **新增输入必须从 kwargs 里剔掉再传给核心**：
  核心的 `execute` / `validate_inputs` / `fingerprint_inputs`
  都只认 `file` 这一个参数。多传 `max_frames` 会直接 `TypeError`。
  本包在构建节点时记下所有附加输入的 id，调用核心前统一过滤掉。
- **附加输入的值必须并进指纹**：
  核心的指纹只看文件修改时间。改了 `max_frames` 却不改指纹的话，
  ComfyUI 会认为"没变化"而跳过执行，改了参数没反应。
- 核心类缺失时（裁剪版安装）自动回退到内置最小实现，
  保证本包不会因为"找不到核心类"而整体加载失败。
- 通过 `NODE_CLASS_MAPPINGS` / `NODE_DISPLAY_NAME_MAPPINGS` 两个模块级变量注册，
  这是 ComfyUI 加载自定义节点包的约定入口。

### 前端补丁（web/hervinai_none.js）

核心前端为视频 / 音频节点提供了预览播放器和上传框，但有两处需要补。

**1. 默认值**

视频 / 音频的文件控件在节点创建时会**异步**拉取 input 目录的文件列表，
然后自行把选中值设成列表里的第一个文件，把我们的设置覆盖掉。

补丁用**「用户交互探测 + 轮询回正」**接管这一步：

- 挂钩控件的 `setValue` 与 `callback`，一旦发现写进来的是**非空值**，
  就认定这是用户主动选的（在下拉框里挑文件、或点了上传），
  立刻结束保护窗口，从此以用户的选择为准；
- 保护窗口内每 100ms 扫一次：若控件值非空、但用户还没主动操作过，
  说明是前端异步自动填的，就拉回 `none`。

**为什么不直接拦截 `value` 写入。**
前端 `ComboWidget.setValue` 的执行顺序是

```js
this.value = a;              // 先写值
this.callback?.(a, ...);     // 再回调
```

如果用 `defineProperty` 拦截赋值，用户在保护窗口内刚点完下拉框选好文件，
写入就会**当场被吞掉**——等 callback 里再补救已经晚了，用户看到的就是
"选了文件但没反应"。同理，点上传按钮时写入的文件名也会被吞掉。
所以补丁只观察、不拦截。

另外补丁会确保 `none` 确实在 `options.values` 里且排在第一位——
后端已经做了一遍，这里再补一次是为了覆盖"后端是旧版本 /
前端先于后端拿到数据"的情况，也能顺带修掉核心把占位项排在中间的情况。

**2. 音频播放器 + 上传按钮**

核心前端有**两个**音频扩展，各管一头：

```js
// Comfy.AudioWidget —— 按**节点名**硬编码注入播放器
if (['LoadAudio','SaveAudio','PreviewAudio','SaveAudioMP3',
     'SaveAudioOpus','SaveAudioAdvanced'].includes(comfyClass))
    input.required.audioUI = ['AUDIO_UI', {}]

// Comfy.UploadAudio —— 按**输入标记**注入上传按钮
if (input.required.audio[1].audio_upload === true)
    input.required.upload = ['AUDIOUPLOAD', {}]
```

两个条件**各管一头**，改名后的节点就掉进了夹缝：

- 节点名 `LoadAudioHervinai` 不在白名单里 → 核心不给它注入 `audioUI` 输入
  → 画布上**没有** `audioUI` 控件；
- 但后端继承了核心 `LoadAudio` 的 `audio_upload` 标记 → 核心给它注入了
  `upload` 输入 → 画布上**有** `AUDIOUPLOAD` 控件。

而 `AUDIOUPLOAD` 控件的构造函数**第一件事**就是找那个不存在的 `audioUI`：

```js
AUDIOUPLOAD(node) {
  const audioUI = node.widgets?.find(w => w.name === 'audioUI');  // undefined
  const update = () => updateUIWidget(audioUI, url);  // audioUI.element → 崩
  update();   // 立刻执行
}
```

`updateUIWidget` 第一行就是 `widget.element.src = url`，于是抛

```
TypeError: Cannot read properties of undefined (reading 'element')
    at updateUIWidget (core-*.js)
    at onAudioWidgetUpdate (core-*.js)
    at AUDIOUPLOAD (core-*.js)
    at addInputWidget (app-*.js)
    at addInputs (app-*.js)
    at new ComfyNode (app-*.js)
```

节点**直接加载不上画布**（搜索框里找得到，拖上去就报错）。

**修法**：不让核心注入 `AUDIOUPLOAD`，播放器和上传按钮改由本补丁自建。
前端 `disableCoreAudioUpload()` 与后端摘标记**双管齐下**，
对两种扩展执行顺序都成立：

| 执行顺序 | 谁负责处理 |
|---|---|
| 核心扩展先跑 | 前端删掉已被注入的 `upload` / `audioUI` 输入 |
| 本扩展先跑 | 后端 + 前端摘掉 `audio_upload` 标记，核心就不会注入 |

补丁在 `onNodeCreated` 里直接建控件：

- 播放器：`node.addDOMWidget("audioUI", "audioUI", <audio controls>)`，
  播放地址由 `audio` 组合框的值实时推导（`/view?filename=...`）；
- 上传按钮：`node.addWidget("button", "upload", ...)`，
  走 `POST /upload/image`（ComfyUI 统一上传接口），成功后把新文件塞进下拉列表。

**播放器控件名必须叫 `audioUI`，而且 name 和 type 都是。**

这一点很关键，因为核心在**执行完之后**还会按名字找这个控件来刷新播放器：

```js
// Comfy.AudioWidget.onNodeOutputsUpdated
for (const [id, out] of Object.entries(outputs)) {
  if (!out.audio?.length) continue;
  const node = findNode(id);
  const widget = node.widgets?.find(w => w.name === 'audioUI');  // 找不到 → 崩
  updateUIWidget(widget, url);
}
```

本节点输出 AUDIO，所以这段每次执行都会跑。控件名对不上就会抛
`TypeError`（虽然被 `invokeExtensions` 的 try/catch 吞掉，但会刷一片控制台错误）。

核心自己的 `AUDIO_UI` 控件也是这么建的：

```js
const widget = e.addDOMWidget(name, 'audioUI', element);   // name 和 type 都是 audioUI
```

所以 `audioUI` **不是**「保留标识」，而是核心约定的名字——照着用即可。

> 反过来说，核心的 `AUDIOUPLOAD` 控件是在**节点构造函数**里创建的
> （`addInputs` → `addInputWidget`），那时本补丁建的控件还不存在，
> 所以 `upload` 输入**必须**删掉，绝不能让核心来建这个控件。
> 这两件事是配套的：控件用 `audioUI` 命名（让核心执行后能找到它），
> 但 `upload` 输入要删掉（让核心别在构造函数里建那个会崩的控件）。

**为什么不设置 `node.previewMediaType = "audio"`。**

`previewMediaType` 是前端判断「这个节点要渲染哪种预览」的标记，
音频节点被识别后会走 `isAudioNode()` 那条专门的渲染分支，
而那条分支是按核心节点名硬编码匹配的（`useMoreOptionsMenu` 里写死了
`LoadAudio` / `LoadImage` / `LoadVideo`），改名后的节点匹配不上。
参考实现的 `LoadAudioUI` 同样没有设这个值——它的播放器完全是自己
`addDOMWidget` 建的 DOM 控件，不依赖前端的预览通道。

**为什么不用「往定义里注入 `AUDIO_UI` 输入」那种写法。**

前端渲染节点时，先跑 `addInputSocket` 给每个输入建插槽，
再跑 `addInputWidget` 找对应控件。只有**已注册的控件类型**才会被
`addInputWidget` 认领；而 `addInputSocket` 对**未知类型**照样会建一个插槽
（只是没有控件绑定）。也就是说，往定义里塞一个没注册过的类型名
（比如 `["AUDIO_UI", {}]`），就会留下一个悬空插槽，节点渲染时报错，
**直接加载不上画布**。在 `onNodeCreated` 里建控件则完全不碰定义，
天然没有这个问题。

> 两个新增控件都显式设了 `serialize = false`，不写进 `widgets_values`，
> 也就不会把后面控件的下标顶掉一位。
> 注意：只写在 `addWidget` 的 options 里是不够的——前端判断「要不要序列化」
> 看的是**顶层** `widget.serialize` 属性，不会从 `options.serialize` 提升。

视频播放器不受影响：它是按**输出类型 `VIDEO`** 渲染的，与节点名无关。

**只有 `audio_upload` 被摘掉，`image_upload` / `video_upload` 保留。**

核心的上传按钮（`useImageUploadWidget()`）是靠 `image_upload` /
`video_upload` 标记才会创建的，而且它还要求 `imageInputName` 存在：

```js
function isImageUploadInput(e) {
  let t = e[1];
  return t !== void 0 && typeof t === 'object'
      && 'imageInputName' in t && typeof t.imageInputName === 'string';
}
// 构造时：
if (!isImageUploadInput(n)) throw Error('Image upload widget requires imageInputName augmentation');
```

所以这三个标记里**只有 `audio_upload` 是有问题的**，
摘掉它会让图片 / 视频节点退化成只有下拉框、没有上传按钮。

**3. 加载已有工作流**

补丁通过 `onConfigure` 读取 `widgets_values` 识别真实文件名，
识别到就解除保护并还原，不会把你工作流里已选的文件清空。

`widgets_values` 只收录 `serialize !== false` 的控件，
而 `node.widgets` 收录全部控件，所以取下标时要按"可序列化控件序列"算，
不能用 `node.widgets` 的原始下标。

### 排查

启动后控制台会打印本包实际使用的字段名与节点风格，例如：

```
[hervinai-none] LoadVideoHervinai 使用文件字段：file（V3 schema）
[hervinai-none] LoadImageHervinai 使用文件字段：image（V1）
```

如果这里显示的字段名与预期不符，说明核心节点结构变了，
把这一行日志贴出来即可定位。

前端补丁是否加载成功，看控制台有没有这行：

```
[hervinai-none] 前端补丁已加载： LoadVideoHervinai
```

---

## 文件说明

| 文件 | 作用 |
|---|---|
| `__init__.py` | 包入口，导出 `NODE_CLASS_MAPPINGS` / `NODE_DISPLAY_NAME_MAPPINGS`，并通过 `WEB_DIRECTORY` 注册前端目录 |
| `hervinai_none_nodes.py` | 后端节点实现（前三个加载节点，V1 / V3 双路径） |
| `hervinai_batch_images.py` | 第四个节点 `BatchImagesEmptyHervinai`（多图汇聚，V1，独立文件） |
| `hervinai_video_components.py` | 第五个节点 `GetVideoComponentHervinai`（视频拆分，V1，独立文件） |
| `hervinai_frame_utils.py` | 帧缩放工具（`LoadVideoHervinai` 与 `GetVideoComponentHervinai` **共用同一份**实现，零重依赖） |
| `web/hervinai_none.js` | 前端补丁：默认空值 + 音频播放器补齐 + 多图插槽自动增长 |
| `requirements.txt` | 无额外依赖，留空 |
| `README.md` | 本文档（中文） |
| `README_EN.md` | 英文文档 |
| `docs/` | 文档用到的截图 |
