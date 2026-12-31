# Everything 提速技巧（实测记录）

整理整台电脑时，最大瓶颈不是「怎么判断」，而是**找得到、算得快**。这次真正把速度拉起来的不是分类算法，而是 Everything 的命令行 `es.exe`，加上「一次批量对照表」替代「一库一库手工取样」。

## 1. es.exe 怎么装才不折腾

- 本机已运行 Everything 1.4 服务与桌面进程，但没有自带 CLI；下载官方 `ES-1.1.1.40.x64.zip`。
- 写 `C:\Program Files\Everything\` 需要管理员权限被拒 → **解压到 `%LOCALAPPDATA%\Everything\es.exe`** 即可（266408 字节）。
- 它通过 IPC 直连正在运行的 Everything 1.4，**不需要重启服务、不需要改任何配置**。
- 验证：`es.exe -version` = 1.1.1.40；`es.exe -get-everything-version` = 1.4.1.1022。

## 2. 三个真实踩过的坑

| 坑 | 现象 | 正确做法 |
|---|---|---|
| Git Bash 用 `/a-d` | MSYS2 把 `/a-d` 当路径转换吞掉，结果**恒为空**（实测同一查询 `-a-d` 返回 15 条、`/a-d` 返回 0 条） | 一律用 `-a-d`；`-path` / `-parent` / `-csv` 等短横线参数正常 |
| Python 用 utf-8 解码输出 | GBK 代码页中文路径直接炸 | `subprocess.check_output(..., encoding="mbcs", errors="replace")` |
| 把归档压成 zip | 2220 份笔记压 zip 后 Everything 搜不到任何文件名，等于封死可找回性 | **归档保持散文件、可搜可编辑**；必要时另配一份文件名清单 |

还有一条和 Everything 直接相关的判据：**回收站不是缓冲**。文件送进回收站后，名字从 Everything 索引里消失，一个月后无从回查「谁真的被用过」。所以「删前能不能找回来」要看云端权威副本与索引，不看回收站。

## 3. 真实跑通的查询

```bash
ES="$LOCALAPPDATA/Everything/es.exe"
"$ES" -path 'C:\<桌面>\提示词' -a-d -sort dm -full-path
"$ES" -parent 'C:\<自建盘>' -a-d -csv
```

- `-a-d`：只列文件（排除目录）
- `-sort dm`：按修改时间倒序，优先看近期动过的
- `-full-path`：输出完整路径，便于直接喂给后续脚本
- `-path` / `-parent`：限定范围，避免全盘噪声

## 4. 提速的真正来源：一次批量对照表

最初是「一库一库取样 → 决策 → 执行」，慢且反复。后来改成**一次脚本同时扫完所有云端文件树（`gh api .../git/trees?recursive=1`）与本机候选目录（Everything 秒级定位 + 按体积/路径筛选）**，一次输出「文件数、本机独有 / 云端独有、体积」对照表，人一次拍板，再批量执行确定性动作。

配合 `scripts/cloud_verify.py` 的逐 git blob SHA 核验（含 CRLF→LF 归一），整轮归档从「逐条肉眼比对」变成「一次出表 + 一次核验」，这是两天内完成十几个根目录、数千文件的实际原因。

## 5. 和工具箱的关系

| 工具 | 负责什么 |
|---|---|
| `sweep.py rank` | ActivityWatch SQLite 排使用频率，决定「先盘哪块」 |
| `es.exe` | 秒级定位本机文件落点、同名目录、独有文件 |
| `scripts/cloud_verify.py` | 逐 blob SHA 核验云端权威是否成立 |
| `scripts/git_push_stage.py` | 覆盖上云（避开 API 二次 base64 编码坑） |
| `scripts/cleanup.py` | 人工闸门通过后，分批送系统回收站 |

顺序始终是：**AW / Everything 取样 → 批量对照表 → 人裁决 → 上云核验 → 才清本机**。
