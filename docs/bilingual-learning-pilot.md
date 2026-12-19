# Sansan bilingual learning pilot / 三三双语学习试点

**Status as of 2026-12-19: short bilingual audio pilot verified; full-lesson narration in progress.**  
**截至 2026 年 12 月 19 日：中英文短音频试听已验证；整课朗读仍在制作。**

## What we built / 做了什么

Sansan studies a short passage, saves its interpretation, and sends it for review against the original. A mistaken interpretation can be returned for another attempt without erasing the first answer. Material can then be turned into a learning card. The pilot uses one locally generated synthetic voice for separate Mandarin and English clips.

三三分段读古文、保存理解，再对照原文复核。误读可以退回复学，保留首答。核对后的内容可以整理成学习卡。试听用同一个本地合成声音分别生成中文和英文。

## Public example / 可公开的例子

Source / 原文：[《易傳·說卦》](https://zh.wikisource.org/wiki/易傳/說卦)。这段先说「兌為澤」，后面又列出「為羊」。

- **Correction / 纠错：** 这里的「為羊」沿用前文的主语「兑」，是列举一种取象，不是「我想变成羊」。
- **English explanation:** “Dui represents a lake. The later phrase ‘represents sheep’ still refers to Dui. It does not mean ‘I want to become a sheep.’”
- **Check / 小问题：** 哪个词是「為羊」省略的主语？What is the implied subject of “represents sheep”? **兑 / Dui.**

## What has been verified / 验证到哪一步

| Step / 环节 | Evidence / 证据 |
| --- | --- |
| Study and save / 学习并保存 | A local study run fetched material and saved reading notes. 本地学习已取课并保存笔记。 |
| Correction / 纠错 | The subject error above was identified against the original, and a new attempt was queued without deleting the original. 首答保留，已退回复学；这不等于复答或考试通过。 |
| Bilingual audio / 双语音频 | Two short clips (about six seconds each) were generated. A listener played the clips and confirmed the voice. 两段短试听已生成，使用者已试听并确认声音。 |
| Not yet verified / 尚未验收 | Full-length narration, unattended audio publishing, and formal mastery testing. 整课音频、无人值守发布、正式掌握度考试。 |

This is a field note, not a released feature of the public Python/SQLite reference. The public record contains no private study records, recordings, voice reference samples, or links to the private workspace.

## Next evaluation / 下一步验证

Check each completed recording for full coverage and intelligibility in both languages. Keep the original and corrected explanations separate, and measure comprehension on new reading questions rather than on corrections the learner has already seen.

验收整课朗读是否完整、中英文是否清楚。首答和修正分开记录；用没见过的问题验证是否读懂，不用见过的纠错答案代替考试。
