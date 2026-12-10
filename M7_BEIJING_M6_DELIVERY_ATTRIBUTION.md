# M7 北京 M6 正式交付归因

交付：`C:\Users\98593\Documents\Chordins\chordin_event_crawler\m4_s5_s1_root_sIVxcE\M4_S3_RUNS\20261127-231338-240598`

## 方法和限制

CSV 使用 `utf-8-sig`；以 `latest_obs_id` 的文件 token 及冒号后的序号查找 observation/event 记录，并校验 event_id。run_id 字段不在正式 CSV schema 中。

## 北京 INCLUDED 逐条记录

### 1. 国家大剧院与法国波尔多国家歌剧院联合制作莫扎特歌剧《魔笛》 — 2026-11-27

- event_id `70367cdb3ff96280`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:3`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行5。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-11-27", "event_id": "70367cdb3ff96280", "event_name": "国家大剧院与法国波尔多国家歌剧院联合制作莫扎特歌剧《魔笛》", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878236+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "戏剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:3", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 3, "snapshot_hash": "sha256-d85e1d69b270c462cb13ffe134edfd2ea1f7dad6aac8c9a4cdfc7f2d50348218", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202611/t20261127_10002930.html", "type": "event"}

### 2. 国家大剧院与法国波尔多国家歌剧院联合制作莫扎特歌剧《魔笛》 — 2026-11-28

- event_id `f5ccb54a867288f2`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:4`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行6。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-11-28", "event_id": "f5ccb54a867288f2", "event_name": "国家大剧院与法国波尔多国家歌剧院联合制作莫扎特歌剧《魔笛》", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878262+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "戏剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:4", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 4, "snapshot_hash": "sha256-8068a359b66a5077061f4c8f3122aa5b70f885b3aa6b4667203e556e1f260016", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202611/t20261128_10002930.html", "type": "event"}

### 3. 打开音乐之门·“弦音漫游”马魏家小提琴音乐会 — 2026-11-28

- event_id `5afc121c5f5350fe`；source `北京音乐厅`；venue `北京音乐厅`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `(缺失)`；latest_obs_id `f8893688e4b8419f8efed614cb75a6cb:1`。
- 输入回溯：_____-f8893688e4b8419f8efed614cb75a6cb.ndjson:物理行3。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-11-28", "event_id": "5afc121c5f5350fe", "event_name": "打开音乐之门·“弦音漫游”马魏家小提琴音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-22T08:04:49.191992+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "北京音乐厅", "source_url": "", "start_time": "19:30", "ticket_price": "¥99–499", "ticket_status": "ON_SALE", "venue": "北京音乐厅", "venue_hall": null}, "obs_id": "f8893688e4b8419f8efed614cb75a6cb:1", "observed_at": "2026-11-22T16:04:51+08:00", "run_id": "f8893688e4b8419f8efed614cb75a6cb", "schema_version": 1, "seq": 1, "snapshot_hash": "sha256-60f0910b888ec0d5c436190f592e880464f104116281ee167544bba186727e25", "source": "北京音乐厅", "source_url": "", "type": "event"}

### 4. 国家大剧院与法国波尔多国家歌剧院联合制作莫扎特歌剧《魔笛》 — 2026-11-29

- event_id `12ff2ee89c6a7184`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:5`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行7。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-11-29", "event_id": "12ff2ee89c6a7184", "event_name": "国家大剧院与法国波尔多国家歌剧院联合制作莫扎特歌剧《魔笛》", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878287+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "戏剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:5", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 5, "snapshot_hash": "sha256-65139c7b7ecc81c1add505f7f8be7c6adf3086d0f25e377ac641421e490279fa", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202611/t20261129_10002930.html", "type": "event"}

### 5. 皮奥特·安德谢夫斯基钢琴独奏音乐会－2026国际钢琴系列 — 2026-11-29

- event_id `6ecfcc2d1b5aceae`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:6`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行8。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-11-29", "event_id": "6ecfcc2d1b5aceae", "event_name": "皮奥特·安德谢夫斯基钢琴独奏音乐会－2026国际钢琴系列", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878312+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:6", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 6, "snapshot_hash": "sha256-6e55c0071550c9b36ab3a09b3c9c3ea2b64d47326278c3a400229ff3f96e6a18", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202611/t20261129_10002941.html", "type": "event"}

### 6. 兰维薇琵琶室内乐音乐会 — 2026-12-03

- event_id `4e7442e7f6e8ec10`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:69`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行71。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-03", "event_id": "4e7442e7f6e8ec10", "event_name": "兰维薇琵琶室内乐音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.879862+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "小剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:69", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 69, "snapshot_hash": "sha256-519c464b706486d5bd27031834786830f7c278089804a6a709cdc9578d0c2dfd", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261203_10003094.html", "type": "event"}

### 7. 声鸣远扬：国家大剧院合唱团十七周年音乐会 — 2026-12-04

- event_id `3bbe6d1956d32116`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:25`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行27。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-04", "event_id": "3bbe6d1956d32116", "event_name": "声鸣远扬：国家大剧院合唱团十七周年音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878769+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:25", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 25, "snapshot_hash": "sha256-849b66b3aa19adf30798f7e277114255203c66c70afc67bf5ae6232152770f20", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261204_10002904.html", "type": "event"}

### 8. 阿列戈·瓦因施泰因钢琴独奏音乐会I/II/III/IV — 2026-12-04

- event_id `4b4d1044e8d23343`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:39`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行41。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-04", "event_id": "4b4d1044e8d23343", "event_name": "阿列戈·瓦因施泰因钢琴独奏音乐会I/II/III/IV", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.879080+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "小剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:39", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 39, "snapshot_hash": "sha256-2812c8926500c6ddfc6e51b14d0672846a678c5ae2809016113745276ff5fe33", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261204_10003005.html", "type": "event"}

### 9. “异声同鸣”黄屹、安天旭与国家大剧院管弦乐团演绎郭文景、谢德林与贝多芬音乐会 — 2026-12-05

- event_id `519b8fb9017adae5`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:31`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行33。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-05", "event_id": "519b8fb9017adae5", "event_name": "“异声同鸣”黄屹、安天旭与国家大剧院管弦乐团演绎郭文景、谢德林与贝多芬音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878904+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:31", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 31, "snapshot_hash": "sha256-983dcdaa3c35de7612e2cf15b3cc31b5911b6e7dc93080d377556bdab2b6e909", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261205_10002939.html", "type": "event"}

### 10. 阿列戈·瓦因施泰因钢琴独奏音乐会I/II/III/IV — 2026-12-05

- event_id `5486a119283d3482`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:41`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行42。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-05", "event_id": "5486a119283d3482", "event_name": "阿列戈·瓦因施泰因钢琴独奏音乐会I/II/III/IV", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.879101+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "小剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:40", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 40, "snapshot_hash": "sha256-cbd64737e586165d00cabddb1c1075e4b83a58ece70dc3a778c66d8a87d9433e", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261205_10003005.html", "type": "event"}

### 11. “异声同鸣”黄屹、安天旭与国家大剧院管弦乐团演绎郭文景、谢德林与贝多芬音乐会 — 2026-12-06

- event_id `797399f0b8ececdf`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:32`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行34。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-06", "event_id": "797399f0b8ececdf", "event_name": "“异声同鸣”黄屹、安天旭与国家大剧院管弦乐团演绎郭文景、谢德林与贝多芬音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878926+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:32", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 32, "snapshot_hash": "sha256-612a492c191d86778a63c031050ddbb1ccf836ed4483c3a62dfafd282b08fb8a", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261206_10002939.html", "type": "event"}

### 12. 声鸣远扬：国家大剧院合唱团十七周年音乐会 — 2026-12-06

- event_id `a9db2d01b0f7c5a7`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:26`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行28。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-06", "event_id": "a9db2d01b0f7c5a7", "event_name": "声鸣远扬：国家大剧院合唱团十七周年音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878791+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:26", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 26, "snapshot_hash": "sha256-5d129f0cb270b8890fc000512f99b831407f11c7685d70989f2e5022ba2d2951", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261206_10002904.html", "type": "event"}

### 13. 阿列戈·瓦因施泰因钢琴独奏音乐会I/II/III/IV — 2026-12-06

- event_id `e3338800b44cc264`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:42`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行44。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-06", "event_id": "e3338800b44cc264", "event_name": "阿列戈·瓦因施泰因钢琴独奏音乐会I/II/III/IV", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.879145+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "小剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:42", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 42, "snapshot_hash": "sha256-b371db5e297283ee6aa85396acd0db8f33b9ed4f68dea40e4deeb83d5a388db7", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261206_10003005.html", "type": "event"}

### 14. 阿莱克斯·西拉西钢琴独奏音乐会 — 2026-12-08

- event_id `27a8231e8ea49670`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:59`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行61。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-08", "event_id": "27a8231e8ea49670", "event_name": "阿莱克斯·西拉西钢琴独奏音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.879521+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:59", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 59, "snapshot_hash": "sha256-abd7b67953ad916e0efacfb3ecb35584a3772a4c12a8c7ebf12614e0487933d1", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261208_10003051.html", "type": "event"}

### 15. “演绎经典”北京民族乐团音乐会 — 2026-12-09

- event_id `27028cc315421d42`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:64`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行66。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-09", "event_id": "27028cc315421d42", "event_name": "“演绎经典”北京民族乐团音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.879635+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:64", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 64, "snapshot_hash": "sha256-392c0ac5002fbfc09605f0287f1d4efb658299015f4d9faeee64c2c4605a3d0d", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261209_10003070.html", "type": "event"}

### 16. “长乐未央”中央民族乐团音乐会 — 2026-12-11

- event_id `80ef6b39986cd10a`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:66`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行68。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-11", "event_id": "80ef6b39986cd10a", "event_name": "“长乐未央”中央民族乐团音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.879699+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:66", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 66, "snapshot_hash": "sha256-05c32976d53095e465ec46872437c9d62073ba9d2c229d26d5797da34a1a7f4c", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261211_10003077.html", "type": "event"}

### 17. “征途的变幻”张洁敏携手让-伊夫·蒂博戴演绎德彪西、圣-桑与拉威尔音乐会 — 2026-12-12

- event_id `b5a34b034fae42de`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:57`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行59。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-12", "event_id": "b5a34b034fae42de", "event_name": "“征途的变幻”张洁敏携手让-伊夫·蒂博戴演绎德彪西、圣-桑与拉威尔音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.879474+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:57", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 57, "snapshot_hash": "sha256-62c429ce4cb8360eeda7be5cbdf9c8584f3d779d8f89205092e6930686ba14d5", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261212_10003049.html", "type": "event"}

### 18. 国家大剧院原创歌剧《渡江1949》音乐会版 — 2026-12-15

- event_id `2f0b39ea9c1ca4f9`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:33`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行35。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-15", "event_id": "2f0b39ea9c1ca4f9", "event_name": "国家大剧院原创歌剧《渡江1949》音乐会版", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878948+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:33", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 33, "snapshot_hash": "sha256-8c912d1c1fd2d52f5a49242c28a9dc6deb880fb9b3eec3e6471e49070c9807d3", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261215_10002975.html", "type": "event"}

### 19. 赖嘉静、沈洋与国家大剧院管弦乐团室内乐团音乐会 — 2026-12-16

- event_id `c0cae7f78300d09b`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:29`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行31。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-16", "event_id": "c0cae7f78300d09b", "event_name": "赖嘉静、沈洋与国家大剧院管弦乐团室内乐团音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878859+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "小剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:29", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 29, "snapshot_hash": "sha256-492525d2fb03c49c555375c8ead23b55d74c35fadfac82b3ed846b4971ef041e", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261216_10002922.html", "type": "event"}

### 20. 国家大剧院原创歌剧《渡江1949》音乐会版 — 2026-12-16

- event_id `c4bb69cbf5edd5c5`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:34`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行36。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-16", "event_id": "c4bb69cbf5edd5c5", "event_name": "国家大剧院原创歌剧《渡江1949》音乐会版", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878969+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:34", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 34, "snapshot_hash": "sha256-cb80226277d51f9aa91d11e2056b0b38be286ccf71408631998f5906033352de", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261216_10002975.html", "type": "event"}

### 21. 赖嘉静、沈洋与国家大剧院管弦乐团室内乐团音乐会 — 2026-12-17

- event_id `43bdac48edeadc27`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:30`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行32。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-17", "event_id": "43bdac48edeadc27", "event_name": "赖嘉静、沈洋与国家大剧院管弦乐团室内乐团音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878880+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "小剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:30", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 30, "snapshot_hash": "sha256-52a6e2bd89087f375566fc7b591edae17cfbe229410b06c506432d2e40726600", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261217_10002922.html", "type": "event"}

### 22. “似水流年”国家大剧院合唱团音乐会 — 2026-12-18

- event_id `cd5d454d0ff54dc6`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:27`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行29。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-18", "event_id": "cd5d454d0ff54dc6", "event_name": "“似水流年”国家大剧院合唱团音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878814+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "小剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:27", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 27, "snapshot_hash": "sha256-be444cc5db7c6d96e8d0c7efd8c1c2edf4894897cacd5dd15f91536dc4a10e9f", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261218_10002909.html", "type": "event"}

### 23. “中华四季·冬韵京华”北京民族乐团2026乐季闭幕音乐会 — 2026-12-18

- event_id `ec0e35da89c6c1ae`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:65`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行67。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-18", "event_id": "ec0e35da89c6c1ae", "event_name": "“中华四季·冬韵京华”北京民族乐团2026乐季闭幕音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.879662+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:65", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 65, "snapshot_hash": "sha256-6acc6224ab264181c414ac7d6a7ed4eeb410455e2052099e0971065a698d1e5e", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261218_10003071.html", "type": "event"}

### 24. “似水流年”国家大剧院合唱团音乐会 — 2026-12-19

- event_id `0fdd184886c04707`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:28`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行30。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-19", "event_id": "0fdd184886c04707", "event_name": "“似水流年”国家大剧院合唱团音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.878838+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "小剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:28", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 28, "snapshot_hash": "sha256-42da07e05f3ed80e1abe0ca67f70514d9d60142054585be31ac4636acc7c13bc", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261219_10002909.html", "type": "event"}

### 25. 乐见古典·盛原演绎勃拉姆斯晚期钢琴作品独奏音乐会 — 2026-12-19

- event_id `ff6f2b1227e49a94`；source `北京音乐厅`；venue `北京音乐厅`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `(缺失)`；latest_obs_id `f8893688e4b8419f8efed614cb75a6cb:3`。
- 输入回溯：_____-f8893688e4b8419f8efed614cb75a6cb.ndjson:物理行5。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-19", "event_id": "ff6f2b1227e49a94", "event_name": "乐见古典·盛原演绎勃拉姆斯晚期钢琴作品独奏音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-22T08:04:51.034469+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "北京音乐厅", "source_url": "", "start_time": "19:30", "ticket_price": "¥99–499", "ticket_status": "ON_SALE", "venue": "北京音乐厅", "venue_hall": null}, "obs_id": "f8893688e4b8419f8efed614cb75a6cb:3", "observed_at": "2026-11-22T16:04:51+08:00", "run_id": "f8893688e4b8419f8efed614cb75a6cb", "schema_version": 1, "seq": 3, "snapshot_hash": "sha256-83c0daed11973bc697ae52cf192f8c253aef7d51711ba6776f44d4b92e2eae03", "source": "北京音乐厅", "source_url": "", "type": "event"}

### 26. 德奧经典三重奏音乐会 — 2026-12-20

- event_id `33a2125b1e0e0090`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:60`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行62。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-20", "event_id": "33a2125b1e0e0090", "event_name": "德奧经典三重奏音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.879544+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "小剧场"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:60", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 60, "snapshot_hash": "sha256-5dbd699e03e513181184422e7a14d6f763377b1f9ef309c100c3b28e508ceeb7", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261220_10003055.html", "type": "event"}

### 27. “双峰的协奏”俞峰携手吕思清演绎德沃夏克与肖斯塔科维奇音乐会 — 2026-12-20

- event_id `66152bbcc767067c`；source `NCPA`；venue `国家大剧院`；music_scope `CLASSICAL`；is_recommendable `1`；source_url `https://www.chncpa.org/ycgp_220/`；latest_obs_id `4825e694b8d54bed827e82fc448a9230:56`。
- 输入回溯：NCPA-4825e694b8d54bed827e82fc448a9230.ndjson:物理行58。
- 原始对象核验：{"event_json": {"city": "北京", "conductor": null, "data_status": "VERIFIED", "event_date": "2026-12-20", "event_id": "66152bbcc767067c", "event_name": "“双峰的协奏”俞峰携手吕思清演绎德沃夏克与肖斯塔科维奇音乐会", "event_status": "NORMAL", "id": null, "last_updated": "2026-11-23T13:25:44.879450+00:00", "music_scope": "CLASSICAL", "performers": null, "program": null, "soloists": null, "source": "NCPA", "source_url": "https://www.chncpa.org/ycgp_220/", "start_time": "19:30", "ticket_price": null, "ticket_status": "UNKNOWN", "venue": "国家大剧院", "venue_hall": "音乐厅"}, "obs_id": "4825e694b8d54bed827e82fc448a9230:56", "observed_at": "2026-11-23T21:25:44+08:00", "run_id": "4825e694b8d54bed827e82fc448a9230", "schema_version": 1, "seq": 56, "snapshot_hash": "sha256-2817216460c2ded8effbb0ddcfdce4f1a6860769783f57c7857f05e538828aa5", "source": "NCPA", "source_url": "https://www.chncpa.org/ycxm/202612/t20261220_10003045.html", "type": "event"}

## 29 条 QA 清洗结果

QA 报告所述 29 是 `beijing_tourism` 清洗逻辑 smoke 结果：输入周台账 1291 行，发射 29 个事件（27 CLASSICAL / 2 MIXED），不是 M6 交付清单。报告与适配器指出输入 fixture 为 `chordin_event_crawler/fixtures/beijing_tourism/week_20260921-27_article.html`，其中页面嵌有 XLSX 链接；要按该历史 fixture 复现需解析其附件字节。当前直接检查范围中未发现可与该 29 条一一比对的独立事件清单/落盘输出；未声称复现或匹配。

## 分布及字段

- event_date: 2026-11-27=1, 2026-11-28=2, 2026-11-29=2, 2026-12-03=1, 2026-12-04=2, 2026-12-05=2, 2026-12-06=3, 2026-12-08=1, 2026-12-09=1, 2026-12-11=1, 2026-12-12=1, 2026-12-15=1, 2026-12-16=2, 2026-12-17=1, 2026-12-18=2, 2026-12-19=2, 2026-12-20=2
- venue: 国家大剧院=25, 北京音乐厅=2
- source: NCPA=25, 北京音乐厅=2
- 缺失 source_url: 2 / 27
- 缺失 run_id: 27 / 27