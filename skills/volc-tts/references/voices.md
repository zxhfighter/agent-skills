# 火山引擎豆包语音合成音色参考

这个文件只在“需要选音色”时读取。默认先使用 `scripts/tts_unified_client.py`，不要先手动挑脚本。

## 选择规则

- 音色以 `bv` 或 `common` 开头时，统一客户端优先走 V1
- 音色名包含 `saturn`、`uranus`、`seed`、`vv_`、`tiancaitongzhuo` 时，统一客户端优先走 `seed-tts-2.0`
- 其他情况默认走 `volc.service_type.10029`
- 一旦设置 `VOLC_RESOURCE_ID`，自动路由失效，以显式资源 ID 为准

## 常见音色示例

| 音色族 | 音色 ID | 默认路由 | 适用场景 |
| :--- | :--- | :--- | :--- |
| 豆包精选 | `bv001_streaming` | V1 | 通用播报、默认女声 |
| 豆包精品 | `bv700_streaming` | V1 | 商务、专业旁白 |
| 温柔女声 | `bv002_streaming` | V1 | 咨询、关怀 |
| 睿智男声 | `bv005_streaming` | V1 | 研报播报、分析总结 |
| 激情男声 | `bv007_streaming` | V1 | 实时快讯、紧急播报 |
| 北京小爷 | `zh_male_beijingxiaoye_emo_v2_mars_bigtts` | `volc.service_type.10029` | 更强表现力的普通中文播报 |
| 天才同桌 | `saturn_zh_male_tiancaitongzhuo_tob` | `seed-tts-2.0` | 默认主路径示例音色 |
| Uranus 女声 | `zh_female_vv_uranus_bigtts` | `seed-tts-2.0` | V3 / Seed-TTS 2.0 示例 |

## 排错提示

- 排错时同时记录 `voice` 和 `VOLC_RESOURCE_ID`
- 如果换了音色仍然报同样错误，先检查是否遗留了 `VOLC_RESOURCE_ID`
- 大模型音色列表可能变更，新增音色以火山引擎官方文档为准
