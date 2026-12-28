# Python4Data · 2026 年秋季

## 维护与教师发布

主仓库为 [QiuzhenCourse/python4data-26fall](https://github.com/QiuzhenCourse/python4data-26fall)，日常维护、网站改版和直接编辑讲义均在其 `main` 分支完成。[课程网站](https://qiuzhencourse.github.io/python4data-26fall/) 从这里发布。

- 教师在 JupyterLite 确认提交后，原有 GitHub App 仍仅写入 [QiuzhenPython/python4data-26fall](https://github.com/QiuzhenPython/python4data-26fall/commits/main/)。从主站点击教师登录会打开原站，请在新标签页登录并编辑。Colab 保存到 GitHub 时选择主仓库。
- 两站分别定时拉取对方的公开教学文件，每 15 分钟安排一次，GitHub 可能延迟。范围为已有的 lecture Notebook（含分篇）。不合并分支，不同步工作流、构建程序、首页或教师服务，不传递浏览器草稿。各站只用本仓库的临时令牌写入。
- 每次同步比较当前文件与 `.github/publication-versions.json` 中最近一次两边一致的版本。首次运行只记录已相同的文件。单边更新由另一边接收，原稿按字节复制。有内容更新时同一次运行会构建并发布。两边修改同一文件或单边删除时暂停，请核对两个版本，将确认的文件保存为两边相同的内容后重新运行。不要手工改版本记录。
- 需要立即取回教师提交时，打开[主站 Actions](https://github.com/QiuzhenCourse/python4data-26fall/actions/workflows/pages.yml)，选择 **Run workflow** 和 **main**。主仓库直接更新后如需立即在教师窗口继续编辑，可在[教师端 Actions](https://github.com/QiuzhenPython/python4data-26fall/actions/workflows/pages.yml) 做同样操作。取消勾选 **Rebuild Pages** 可在无文件更新时跳过构建。

Jupyter Book 2 提供课程首页、Lecture 02–04 和 Lecture 06–31 的阅读页。Lecture 24 分为两篇。左侧课程导航列出两级讲义标题。点击标题可跳到对应章节，讲义开头提供运行和放映入口。第 28–31 讲使用 Colab 运行，其余讲义可在 JupyterLite 中运行。

## 本地预览

在本目录运行 `bash preview.sh`，然后打开 [课程首页](http://127.0.0.1:8765/)。如果端口被占用，可以用 `bash preview.sh 8766`。

## 重新构建

首次构建使用 Python 3.11 或更新版本，以及 Node.js 22 或更新版本。从本目录运行：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/install_rise_lite.py
bash build.sh
bash preview.sh
```

`build.sh` 为每讲生成阅读版和运行版 Notebook，并将附件图片导出到副本旁的 `assets/`。本地预览和 GitHub Pages 均从 `source/` 的公开副本构建，包括 Lecture 24 的两篇。配套 Python 模块和示例数据与相应的浏览器 Notebook 放在同一目录。

## 在浏览器运行示例

打开 [在线 Notebook](http://127.0.0.1:8765/lite/lab/index.html?path=lecture-24-part-1.ipynb)，等待 Python (Pyodide) 内核启动。点击 Iris 数据加载或 `StandardScaler` 代码单元，按 `Shift+Enter` 运行。

打开 [幻灯片放映](http://127.0.0.1:8765/lite/lab/index.html?path=lecture-24-part-1.ipynb&presentation=1)，或在在线 Notebook 工具栏点击 RISE Lite 的放映按钮。用左右方向键翻页，较长的页面可以页内滚动。点击代码单元后按 `Shift+Enter` 运行，按 `Esc` 返回 Notebook。

当前示例的 `static/pyodide/` 包含这份讲义运行所需的 Pyodide 和软件包。JupyterLite 会随站点提供这些文件。如果在另一份没有这个缓存的项目中重新构建，`jupyter-lite.json` 会从 Pyodide CDN 加载内核。

## GitHub Pages

GitHub Actions 从 `source/` 下的公开 Notebook 构建课程网站，并为在线运行打包 Pyodide 及相关依赖。更新公开讲义时，将准备发布的副本保存到 `source/` 下相应的位置，再提交到 `main`。部署日志在仓库的 Actions 中查看。

## Colab 编辑和放映保护

构建前运行 `python -m unittest discover -s scripts -p 'test_*.py'`。在线构建会检出完整 Git 历史，本地重建也请使用完整克隆。

- 在 JupyterLite 里给单元格选择 RISE 类型后，先保存，再开始放映。同一浏览器、同一讲义版本的个人副本优先使用这些设置。要向全班发布，先在课程首页登录教师账号，再使用保存快捷键预览并提交。
- 源文件只要有明确的分页设置，就沿用整份讲义的手动编排，未标记单元格延续当前页。若整份讲义丢失标记，先按单元格 ID 和类型从最近一次有分页的版本恢复。无法匹配的 Markdown 单独成页，紧随 Markdown 的首个代码单元为 Fragment，连续的后续代码单元各自另起一页。
- 对仍被引用但缺失的图片，从同一讲义的历史版本按单元格 ID 和附件名恢复。Colab 更换单元格 ID 时，仅在附件名唯一时按名称恢复。新附件优先，已删除的图片引用不会补回。无法确认的图片会阻止发布，请按构建日志补回原图。
- 自动修复仅作用于发布的副本，不会改写 GitHub 源文件或 Colab 页面。

## 目录与返回链接

首个 Markdown 单元格依次写斜体模块名（`## *Module …*`）、讲次标题（`# Lecture 02: …`）、分隔线、`## Contents` 和 `<a id="lecture-contents"></a>`。主目录项用 `#### §1. [标题](#sec1)`，已有子目录保留为列表。阅读页的面包屑和页标题已显示模块与讲次，因此正文从 Contents 开始。

在目录末尾和讲义最后的返回链接下方使用相同标记，与上文空一行。

```markdown
<br>

*✧ ─────────────────── Python Programming for Data and Computation ─────────────────── ✧*
```

- GitHub 上 `source/` 中的讲义供 Colab 直接打开。目录和返回链接使用 `#scrollTo=单元格ID`，同一单元格的多个章节共用一个 Colab 落点。请保留 Markdown 中的 `<a id="…"></a>` 和链接标题中的 `anchor:…`，以便网站区分这些小节。
- 从 Colab 修改已有讲义，照常保存至原路径。网站构建时会自动把链接转换成 JupyterLite 和阅读页所需的锚点，补齐缺失的返回链接。放映页按当前分页定位到目标章节，右上角的 Back to contents 随时可返回目录。
- 从 JupyterLite 下载后重新提交、导入新讲义或新建目录时，可以在章节标题前写 `<a id="sec2"></a>`，在目录中写 `[章节名称](#sec2)`。提交前在仓库根目录运行 `python scripts/notebook_navigation.py source/lecture-28.ipynb`（文件名换成相应讲义），即可把源文件转为 Colab 链接。不传文件名会处理全部已发布讲义，重复运行不会重复添加链接。
- Lecture 24 两篇的目录还分别链接到另一篇。更换章节起始单元格时，请一并更新另一篇目录中 Colab 网址末尾的单元格 ID。

## Colab 图片兼容

Colab 直接读取 GitHub 上的讲义。讲义插图使用课程网站的完整 HTTPS 地址，例如 `https://qiuzhenpython.github.io/python4data-26fall/lite/files/assets/lecture-28-4-1.png`。源文件在同一个 Markdown 单元格中保留同名原图附件。发布时从附件生成站内图片，不需要从远程下载。移动章节时请保留已有文件名。

如果 Colab 保存后丢失附件，构建会按图片名从该讲义的 Git 历史中找回原图。新插入的 Jupyter 附件需要同时使用已发布的图片网址，单独的 `attachment:` 引用在 Colab 中无法显示。

## 第 28、29 讲的运行与放映

从讲义标题进入阅读页，用 Colab 或安装了相应依赖的本地 Jupyter Notebook 运行深度学习代码。第 28、29 讲的旧「在线运行」链接会回到讲义。放映仍由 RISE Lite 提供，退出时回到讲义，执行练习产生的输出仅保存在当前浏览器副本中。

源文件直接使用普通 Python 代码。构建脚本只在放映副本中标记需要 Colab 的代码。框架示例保留已保存的输出，尝试运行时会提示切换环境。新增代码默认受保护，需要在放映时运行的独立 NumPy 练习可将其单元格 ID 加入 `scripts/lecture_runtime.py` 中的 `NUMPY_CELLS`。


## 教师发布与版本检查

从主站点击教师姓名进入原站，再点击教师姓名，通过独立的 Python4Data Teacher GitHub App 登录。授权后显示教师指南，姓名旁出现下拉箭头。再次点击姓名可核对账号并退出教师模式。课程站点仅保存界面状态，Worker 独立验证会话、安装范围、仓库编号、写入权限和源文件版本。教师指南在静态仓库中可见，不应包含秘密。

- JupyterLite 通过保存快捷键预览提交，工具栏和自动保存仅更新本地。发布限已有课程讲义。第 24 讲跨篇链接、目录、附件和内核设置在提交前转换为源文件格式。
- 构建后由 scripts/install_course_tools.py 向各自的版本清单添加原稿标识，不改动原有版本化文件。预览清单不合并进公开目录。讲义更新后各版仍独立存储。
- 课程网站的 Colab 入口只比较当前浏览器上次打开的原稿版本，不接触 Drive 或接管 Colab 的保存。Colab 授权和课程教师授权相互独立。
- 部署服务前在仓库根目录执行 node --test teacher/worker.test.mjs。构建网站后执行 node tests/course-roundtrip.mjs 检查所有已生成的讲义与附件。维护独立 Worker 时仅使用 teacher/wrangler.jsonc。已有服务无需重复注册，不要将授权码、密钥或登录凭据写入仓库。
