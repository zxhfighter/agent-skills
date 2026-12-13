# 语音别名与推荐场景

默认优先使用脚本支持的短别名，不必每次都写完整 voice id。

## 语音别名

| 别名 | 完整 voice id | 地区 | 性别 | 推荐场景 |
| --- | --- | --- | --- | --- |
| `xiaoxiao` | `zh-CN-XiaoxiaoNeural` | 中国大陆 | 女 | 默认选择；新闻、说明、通用播报 |
| `xiaoyi` | `zh-CN-XiaoyiNeural` | 中国大陆 | 女 | 更柔和的叙述、故事感内容 |
| `yunjian` | `zh-CN-YunjianNeural` | 中国大陆 | 男 | 男声旁白、简洁讲解 |
| `yunxi` | `zh-CN-YunxiNeural` | 中国大陆 | 男 | 更自然的内容朗读 |
| `yunxia` | `zh-CN-YunxiaNeural` | 中国大陆 | 男 | 男声备选 |
| `yunyang` | `zh-CN-YunyangNeural` | 中国大陆 | 男 | 男声备选 |
| `hiumaan` | `zh-HK-HiuMaanNeural` | 中国香港 | 女 | 粤语/港区风格内容 |
| `hiugaai` | `zh-HK-HiuGaaiNeural` | 中国香港 | 女 | 粤语/港区风格内容 |
| `wanlung` | `zh-HK-WanLungNeural` | 中国香港 | 男 | 粤语/港区男声 |
| `hsiaochen` | `zh-TW-HsiaoChenNeural` | 中国台湾 | 女 | 台湾地区口音内容 |
| `hsiaoyu` | `zh-TW-HsiaoYuNeural` | 中国台湾 | 女 | 台湾地区口音内容 |
| `yunjhe` | `zh-TW-YunJheNeural` | 中国台湾 | 男 | 台湾地区男声 |

## 选择规则

- 没有特别要求时，默认用 `xiaoxiao`
- 用户明确要男声时，默认用 `yunjian`
- 长文播客优先使用更稳的语速，如 `-10%` 或 `-20%`
- Telegram 短语音优先保持简洁，不要同时调太多参数

## 使用示例

```bash
uv run python scripts/edge-tts-cn.py "你好" --voice xiaoxiao --output hello.mp3
uv run python scripts/markdown_to_podcast.py article.md --voice yunjian --rate -10%
uv run python scripts/telegram_voice.py --text "您好" --voice zh-CN-XiaoxiaoNeural --format ogg
```
