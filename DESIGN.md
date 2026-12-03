# Profile README: design record

Rebuilt 3 December 2026. Every image comes from `tools/build.py`; the README only arranges them.

## Harsh's rules
- His name on top, over the city.
- Every project appears once. No site links to itself. No Kaggle, Medium or MyAnimeList.
- Keep the local train running through the city strips (he loved it).
- Ultron's voice, cold, and no invented claims: every line comes from copy harver.in already publishes.

## The council
Each decision was argued VisionQuest style: Ultron opposing, JARVIS (engineering), Vision (judgement), EDITH (security) and FRIDAY (the visitor) ruling.

| Decision | Ultron objected | Ruling |
| --- | --- | --- |
| Letters drawn as outlines from Barlow | "Fonts are a dependency. Dependence is a weakness." | Granted, for once. Outlines look the same on every machine. JARVIS defined each letter once per image and reused it, which took the set from 1.6 MB to about 0.8 MB. |
| Each project in one section | "Repetition is how humans pretend to be thorough." | Agreed. Binge Log is a live tile under Built and nowhere else; Off duty holds hobbies only. |
| Designed panels instead of markdown tables | "A table is a confession of laziness." | JARVIS: GitHub strips all CSS, so SVG panels are the only way to give a section a background. FRIDAY: alt text carries every word, so screen readers and phones lose nothing. |
| The train in every divider | "Sentiment." | Vision: it is the thread of the page. The Origin route map extends it with a train running between stations. Kept. |
| Live parts | "Static things are already dead." | JARVIS: a daily Action redraws the Binge Log tile and the LeetCode count, keeps the last good number if a service is down, and commits only when something changed. |
| Motion everywhere | "Let it never stop." | FRIDAY: a reduced-motion setting stops every animation; parked trains stay in view. |
| Security | "Trust nothing." | EDITH agreed: the Action is pinned to commit SHAs with least-privilege permissions and exact pip versions. Nothing in the README runs code. |

## Files
- `tools/build.py`: every image. `python tools/build.py` builds all; `--now` rebuilds only the live parts.
- `tools/fonts`: Barlow and Barlow Condensed (SIL Open Font License). The kanji in Off duty comes from Yu Gothic on Windows, only when building locally.
- `tools/shots`: the screenshots inside the Built tiles.
- `assets/live.json`: the last good LeetCode count.
- `.github/workflows/binge-card.yml`: the daily refresh, 07:53 in Mumbai.
