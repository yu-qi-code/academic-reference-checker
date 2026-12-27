# 参考文献离线检查工具

[English](README.md)

合并两份参考文献列表前，可以先找出重复的 DOI、规范化后相同的题名，以及格式可疑的 DOI。报告会标出原文件行号，并提示同一 DOI 对应不同题名、同一题名对应不同 DOI 的情况。工具只在本地读取文件，不修改原文，也不访问网络。

## 快速上手

在项目目录中使用 Python 3.10 或更新版本运行以下命令，仅依赖标准库。示例文献与标识符均为虚构。

```sh
python -B -m refcheck examples/references.txt
python -B -m refcheck examples/references.csv
```

第一条命令正常退出。CSV 示例特意保留了三处待复核的问题，第二条命令的退出码为 1。

```text
6 records | 3 distinct DOI keys | 1 missing | 1 unsupported
  [7] unsupported doi "10.0000/"
  [2, 3] repeated doi "10.0000/fiction.tide" (conflicting titles)
  [4, 5] repeated title "paper moons, glass rivers" (conflicting DOIs)
3 findings (offline checks only)
```

建议先查第 7 行缺失的 DOI 后缀，再对照原始来源核实第 2、3 行的题名。第 4、5 行可能是两篇同名作品。工具不会自动合并或删除记录。

## 准备输入

- **CSV** 首行至少包含 `title` 和 `doi` 中的一列。列名忽略大小写和首尾空白，不能为空或重复。其他列不参与检查。每条记录至少填写题名或 DOI 中的一项。含逗号或换行符的字段请用双引号括起。报告从 1 开始计数，跨行记录标注起始行号。
- **纯文本** 每个非空行放一条文献。支持直接写 `10.<数字>/...`、添加 `doi:` 前缀或使用 DOI 网址。请用空白将标识符与正文隔开。一行出现多个候选标识符时会停止检查。后缀允许含分号，像 `10.0000/a;10.0000/b` 这样紧连的标识符会被当成一个，请分行填写。纯文本模式不推断题名。需要比对题名或避免标识符边界歧义时，请使用 CSV。
- 文件使用 UTF-8 编码，允许开头包含 BOM。扩展名为 `.csv` 时按 CSV 读取，其余默认按纯文本读取。可以用 `--format csv` 或 `--format text` 指定格式。用 `-` 从标准输入读取。

```sh
python -B -m refcheck --json --require-doi examples/references.csv
python -B -m refcheck --format csv - < examples/references.csv
```

## 理解结果

| 退出码 | 含义 |
| --- | --- |
| 0 | 在当前检查范围内未发现问题 |
| 1 | 标准输出中有待复核的问题 |
| 2 | 参数、读取或格式错误，详情见标准错误输出 |

`--json` 返回记录总数、缺少 DOI 的数量、不支持的 DOI 数量、规范化后不同 DOI 的数量，以及 `issues` 数组。每项问题都有类型 `code` 和行号 `lines`。缺少 DOI 默认只计数，启用 `--require-doi` 后才会列为问题。格式不支持的 DOI 始终列为问题。报告可能包含题名和标识符。

每组重复值只报告一次，`value` 为规范化后的值。同一 DOI 对应多个不同的非空题名，或同一题名对应多个不同且格式受支持的 DOI 时，报告会标记 `conflict: true`。一对记录可能同时出现在两组中。

### 检查边界

- DOI 比对忽略大小写，可去除 `doi:`、`http(s)://doi.org/` 或 `http(s)://dx.doi.org/` 前缀。支持的格式以 `10.` 开头，后接 4 至 9 位 ASCII 数字和斜杠。后缀不能为空，仅接受 ASCII 字母、数字和 `._;()/+:-`。末尾标点会参与判断，请勿在 DOI 后紧接引用格式中的标点。暂不支持网址转义和查询参数。
- 题名经过 Unicode NFC 规范化、转小写和空白合并后进行精确比对。标点和重音符号保留。部分专业题名区分字母大小写，请人工复核。
- 格式匹配无法证明 DOI 已注册、可解析，或文献与作者信息真实。某些真实标识符也可能超出支持范围。纯文本提取可能漏掉格式错误或缺少标记的标识符。

## Python 接口

```python
from refcheck import check, read_references

with open("examples/references.csv", encoding="utf-8", newline="") as source:
    report = check(read_references(source, "csv"), require_doi=True)
for issue in report["issues"]:
    print(issue["code"], issue["lines"])
```

`read_references` 逐条返回 `Reference(line, title, doi)`。输入为空或格式错误时，迭代过程中会抛出 `ValueError`。若数据已在内存中，可直接将这些记录组成的可迭代对象传给 `check`。

## 开发检查

```sh
python -B -m unittest discover -s tests -v
python -B -m refcheck --help
```

[MIT 许可证](LICENSE)
