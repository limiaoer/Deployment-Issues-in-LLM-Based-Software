# GitHub 与 Stack Overflow 数据抓取代码

本目录从正式实验项目中抽取并整理了两套抓取器，只包含数据收集所需代码、正式配置和测试，不包含原始数据、日志、缓存、标注代码或任何 API key。

- GitHub：覆盖 8 个正式研究仓库；按创建月份调用 Search API，遇到 1,000 条上限会继续拆分时间窗口；排除 pull request，但不按标签、状态或维护者响应过滤 issue；支持评论全量分页、断点文件、原子压缩输出和不可变结果复用。全量模式中的 timeline 明确延迟到筛选后补全。
- Stack Overflow：采用正式 terms-v2 检索框架；按季度分别检索标题、正文中的 LLM 实体和审核通过的标签，保存每页原始 API 响应及 SHA-256 清单，去重后补全全部答案、问题评论和答案评论。

## 安装

需要 Python 3.11 或更新版本。

```powershell
cd "D:\APP\codex\workspace\Deployment Issues in LLM-Based Software\collection"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

在 `.env` 中填写 `GITHUB_TOKEN`。`STACKEXCHANGE_KEY` 对公开数据抓取不是强制项，但没有 key 时配额较低。不要把真实 key 写进命令、源码、YAML、截图或提交记录。

## 使用

```powershell
# 只报告 present/missing/valid/invalid，不输出密钥或密钥片段
python collect.py doctor

# 小规模连通性测试：每个 GitHub 仓库最多 20 条，SO 最终输出最多 20 条
python collect.py github --max-items 20
python collect.py stackoverflow --max-items 20

# 正式窗口全量抓取
python collect.py all

# 只抓一个仓库
python collect.py github --repo vllm-project/vllm

# 复用已缓存的 SO API 原始响应，不访问网络
python collect.py stackoverflow --cache-only
```

默认研究窗口、快照日期、仓库和 SO 检索词位于 `config/`。输出写入 `data/raw/`，运行清单写入 `state/manifests/`。文件名包含快照日期、上限和评论模式，已完成的压缩 shard 被视为不可变文件，不会被后续运行覆盖。

`--max-items` 对 GitHub 是每个仓库的上限；对 Stack Overflow 是在完整检索框架去重后的最终证据补全上限。SO 的查询响应仍会完整缓存，以保持检索审计性。

## 验证

```powershell
python -m pytest -q
python -m compileall collect.py src
```
