# 项目现状与交接

更新：2026-12-27。写给接手新增期刊的同学，也适用于其他要跑采集的人。

团队审核流程看 [README](README.md)，各数据源的细节看 [CRAWLER.md](CRAWLER.md)，本文只讲现状、怎么加期刊，以及容易踩的坑。

**本仓库是公开的。** 服务器地址、账号、密钥、监控链接都不要写进来，需要时向项目负责人要。

## 1. 数据现状

| 年份 | 来源 | 论文 | 有摘要 | AI4S 候选 | 状态 |
|---|---|---|---|---|---|
| 2026 | 553 | 385,730 | 271,378 | 37,584 | 已发布 |
| 2025 | 483 | 313,000 | 205,865 | 17,863 | 已发布 |
| 2024 | 545 | 329,965 | 181,668 | 15,381 | 已发布 |
| 2023 | 481 | 238,263 | 145,025 | 10,701 | 已发布 |
| 2022 | 481 | 224,106 | 136,072 | 8,319 | 已发布 |
| 2021 | 481 | 211,504 | 159,935 | 8,161 | 已发布 |
| 2020 | 481 | 195,098 | 159,466 | 6,650 | 已发布 |
| 2019 | 481 | 183,940 | 148,604 | 5,307 | 已发布 |
| 2018 | 481 | 172,596 | 136,516 | 3,771 | 已发布 |

- 数字来自各年 `metadata/<年份>/snapshot.json`，以仓库里的文件为准。
- 2018 到 2023 年用同一份清单：老师确认的 481 个来源。原 `teacher-approved` 组保留 541 个来源。另有 [447 本增补期刊](ai4s-447.json) 在独立组 `ai4s-447` 中启用，两组合计 988 个来源（105 个会议、883 本期刊）。增补组未并入上表，运行方式见 [采集说明](CRAWLER.md)。
- 2018 到 2023 年还没有分工表（`reviews/source-assignments-<年份>.json`），负责人待老师确认。

### 已知缺口

- **Nature 和 Springer 官网**从 2026-12-26 晚起一直返回 503。2020 年及以前的 Nature 系列是从 Crossref 采的，还没有从官网补文章类型和剩余摘要。恢复后何时补，由项目负责人决定。
- **摘要补不齐**：Elsevier 的缺口最大，它没有公开的批量接口。
- **AAMAS、NDSS、ICAPS、ICWSM、MLSys** 等会议各年基本没有摘要，2018 年的 BIBM、SC、KR 也是。它们大多没有 DOI，没法按 DOI 补，初筛只能看标题，候选可能偏少。BIBM 和 AI4S 关系较大，建议优先补。
- **2024 到 2026 年的期刊**没有逐个和 Crossref 对过总数。当时的翻页代码有漏采的问题，已在 #437 修复，建议找时间对一次账。

## 2. 新增期刊

### 2.1 先查是否已经登记

`approved_sources.py` 里有 312 个来源是注释状态（“补充候选”“暂缓”等），其中 85 个期刊已经在采集注册表里。要加的期刊如果在这里面，复用已有编号和采集配置，按下方步骤同步启用状态。

### 2.2 登记

每种期刊改三处，来源编号必须一致。

1. `additional_journals.json`，在 `journals` 里加一条：

   ```json
   {
     "slug": "j-db72c3c601",
     "title": "Environmental Chemistry Letters",
     "series": "teacher-approved",
     "provider": "crossref",
     "issns": ["1610-3653", "1610-3661"],
     "homepage": "https://link.springer.com/journal/10311"
   }
   ```

   - 编号是 `j-` 加刊名 SHA-1 的前 10 位。定下后不要改，改刊名写法会变成另一个来源：

     ```bash
     python -c "import hashlib,sys; print('j-'+hashlib.sha1(sys.argv[1].encode()).hexdigest()[:10])" "Environmental Chemistry Letters"
     ```

   - `issns` 把印刷版和电子版都写上。**期刊改过名的，旧 ISSN 也要写**，否则早年会是 0 篇。例：Humanities and Social Sciences Communications 在 2020 年以前叫 Palgrave Communications，漏写旧 ISSN 时 2018、2019 年都是 0 篇。
2. 将编号加入对应的来源组，在 `approved_sources.py` 中确保它属于 `APPROVED_SOURCES`。单独的增补批次使用独立清单，保留原教师表组的范围。
3. 在 `teacher_sources.json` 的 `sources` 新增或更新记录，`recommendation` 填“建议纳入”，`enabled` 设为 `true`，并同步 `approved_count`。

然后更新 `tests/test_teacher_catalog.py` 里的总数（当前 988 个来源、883 本期刊），再运行：

```bash
python -m unittest tests.test_teacher_catalog
```

### 2.3 采集

新期刊先采到单独的目录，不要直接写进 `metadata/`。写一份只含新来源的清单，例如 `new.json`：

```json
{"sources": ["j-xxxxxxxxxx"], "source_titles": {"j-xxxxxxxxxx": "期刊名"}}
```

每个年份跑两步：

```bash
# 1. 只采书目，很快。Crossref 每次取 1,000 条
python academic.py -v j-xxxxxxxxxx,j-yyyyyyyyyy -y 2023 --metadata-only --bibliography-only --workers 16 --skip-completed --metadata-dir new-metadata

# 2. 补摘要，并按摘要重新初筛
python fast_abstracts.py new-metadata --year 2023 --manifest new.json
```

- 两步都能断点续跑，中断后重跑同一条命令即可。
- 第 2 步不能和同一年的采集同时跑，两边会互相覆盖。
- 建议在环境变量里设 `CROSSREF_MAILTO`（自己的邮箱）和 `OPENALEX_API_KEY`，限额会宽松一些。

### 2.4 核对

发布前逐项检查。前几年每一项都真的出过问题：

- **0 篇的期刊**：是当年还没创刊，还是 ISSN 写错、改过名。
- **数量**：和相邻年份比，相差很多的要查。再和 Crossref 该 ISSN 当年的 `total-results` 对总数，差额应在 0.5% 以内。
- **状态**：`new-metadata/<年份>/run-status.json` 里不应有 `failed` 或 `retryable`。

### 2.5 并入已发布的年份

把 `new-metadata/<来源>/<年份>/` 复制到 `metadata/<来源>/<年份>/`，再运行：

```bash
python refresh_annual_sources.py --year 2023 --add j-xxxxxxxxxx,j-yyyyyyyyyy --tag 20270105
```

它会更新该年的快照和候选总表。`captured_at` 保持不变，已有的审核和反馈继续有效。**不要手改 `captured_at`，也不要对已发布的年份重跑 `publish_annual.py`。**

同时要请老师定负责人，更新该年的 `reviews/source-assignments-<年份>.json`。这个文件存在时，监控页只显示表里有的来源，漏加的新期刊不会出现。

最后开 PR。合并后[审核监控页](https://bupt-ai4s.github.io/review-monitor.html)会自动更新。

## 3. 补摘要怎么做得快

`fast_abstracts.py` 把一年里缺摘要的论文合在一起，几个来源同时查：

| 来源 | 每次最多 | 适合 |
|---|---|---|
| OpenAIRE | 10 个 DOI | 主力，Elsevier 主要靠它。实测限额为每小时 7,199 次，约 7 万篇 |
| Europe PMC | 200 个 DOI | 生物医学，很快 |
| OpenAlex | 按批 | 计算机类命中高，Elsevier 很少 |
| Semantic Scholar | 500 个 DOI | 命中高，但没有密钥时很快被限流 |

论文很多时可以分到别的机器：`fast_abstracts.py --list-missing` 导出 DOI，在另一台运行 `abstract_worker.py`（只用标准库，不需要账号），再用 `fast_abstracts.py --import-hits` 导回来。

## 4. 容易踩的坑

- **LFS 额度已用完。** 年度总表 `metadata/<年份>/papers.json` 在 2023 年及以前都没有提交，留在服务器上。单个文件不能超过 100 MB。
- **换行符。** JSON 一律用 LF。提交前看 `git diff --stat`，出现整份文件的差异就是换行符被改了。
- **不要在生产目录跑测试。** 有的测试会写 `metadata/`，曾经改坏过 2025 年的数据。
- **OpenReview。** 2023 年及以前，公开的被拒稿和录用稿的会议编号相同，要靠状态文字区分，代码已处理。新增会议时要确认只收录用论文。
- **会议年份按出版年算。** ECML-PKDD 2022、IEEE VIS 2022 的长文在 2023 年数据里，FOCS 2021 在 2022 年数据里。
- **初筛词表。** `publish_annual.py --vocabulary-commit` 要填实际使用的 `tag-vocabulary.json` 对应的提交。
- **测试。** `test_ccf_conferences` 有 2 个、`test_high_throughput` 有 1 个长期失败，与采集无关，其他测试都应通过。

## 5. 代码入口

| 文件 | 用途 |
|---|---|
| `academic.py` | 采集入口 |
| `journal_meta.py`、`nature_meta.py` | 期刊书目 |
| `conference_meta.py`、`crossref_proceedings.json` | 会议书目；DBLP 查不到的届次登记在后者 |
| `fast_abstracts.py`、`abstract_worker.py` | 补摘要 |
| `ai4s_filter.py` | AI4S 初筛 |
| `publish_annual.py` | 新的一年首次发布 |
| `refresh_annual_sources.py` | 已发布年份补采、新增来源 |
| `monitor/` | 服务器上的采集进度页 |
