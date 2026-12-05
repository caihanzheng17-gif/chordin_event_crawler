# 双语艺术家别名表维护规范（V1.7-B2 BRIDGE_ARTIST_ALIAS）

本文件约束 `pipeline/artist_aliases.py` 中 `BILLINGUAL_ARTIST_ALIASES` 的维护。
该表是只读桥接信号（`pipeline/bridge_candidate.py` 的 `BRIDGE_ARTIST_ALIAS` reason）
**唯一**接受的跨语言艺术家身份来源。

## 硬性规则

1. **每一条映射须经人工核对**：只登记经真实来源文本核实过的、同一艺术家的
   中文与英文/拉丁拼写。不经人工核对的拼写不得加入。
2. **每条目至少保存**：
   - 规范实体 id（ascii slug，如 `khatia-buniatishvili`）；
   - **原文拼写**——照抄来源 free-text 中的显示拼写，尽量忠实（分隔符 `・`/`·`/空格
     在匹配时归一化，不必去掉）；
   - **语言/文字类型**（中文 CJK / 英文 Latin / 两者兼有 bilingual）——由
     `validate_alias_table` 依据字符集自动判定，维护时只需保证并存与无冲突；
   - **可追溯依据**——在表内注释或维护记录中注明该拼写来自哪个真实来源/快照
     （如 `Wu news_1437 performers`、`Xinghai 22010 soloists`）。
3. **禁止**：
   - 拼音推断（如 `Kadiya Buniya` 不作 `卡蒂雅·布尼亚季什维莉` 的别名）；
   - 机器翻译猜测；
   - 临时/模糊同义扩展（无依据地把一个名字塞进别名集）。
4. **跨实体冲突必须拒绝**：同一别名拼写不得登记在两个不同实体下（歧义一律
   拒绝产候选，交由人工裁决）。由 `validate_alias_table` 检测。
5. **别名单条不得为空/纯分隔符**；每条实体必须同时含中文(CJK)与英文(Latin)
   拼写，否则永远无法满足桥接的双语门。

## 验证与 CI

- 每次修改表后运行：
  `python -m pytest tests/test_v17_bridge_candidate.py tests/test_v17_artist_aliases.py -q`
  其中 `test_v17_artist_aliases.py` 负责 `validate_alias_table`（包含现有表
  必须通过，以及重复/跨实体冲突/空值/格式错误的负例）。
- 也可直接导入校验：
  `from pipeline.artist_aliases import assert_table_usable; assert_table_usable(BILLINGUAL_ARTIST_ALIASES)`

## 范围与诚实性声明

- `Khatia Buniatishvili` 是当前**唯一已确认的真实桥接正例**（Wu `news_1437` ↔
  Xinghai `22010`，离线由真实 fixture + 既有 adapter 构造）。
- **不得把单一正例外推成整体准确率或召回率**：未对其它艺术家做大规模标注，
  因此本表不构成对整体的 recall/precision 主张。
- 扩大表是 owner 决策，须走上述人工核对流程，而不是在本旁路中猜测。

## 字段范围

桥接匹配只扫 `bridge_candidate.ARTIST_TEXT_FIELDS`（当前 = `performers`、
`soloists` 两个专门艺术家字段）。**不含** `event_name`/title（防把标题相近误当
艺术家证据），也**不含** `conductor`（当前无明确依据将其纳入匹配范围；如未来
需纳入，须先有证据并单独决策）。
