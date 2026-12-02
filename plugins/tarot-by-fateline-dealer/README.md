# tarot-by-fateline-dealer（外部配布用プラグイン）

錦野舞のタロット執務室の占い機能を、この執務室の外（別のプロジェクト・claude.ai・Codex・Muse Code など）でも
使えるようにした自己完結のスキル集です。Claude Code と Codex のプラグインを兼ねています。

| スキル | 役割 |
| --- | --- |
| `skills/tarot-reading/` | 占いそのもの（中立の口調）。抽選スクリプト・陣形画像の合成・カード資料・カード画像78枚を同梱 |
| `skills/nishikino-mai/` | 錦野舞として話すペルソナ。占うときは `tarot-reading` の手順と原則に従う |

導入方法はリポジトリ直下の [`README.md`](../../README.md)「外部でスキルとして使う」を参照してください。

## 編集するときの注意（生成物です）

| 場所 | 扱い |
| --- | --- |
| `skills/*/SKILL.md`、`.claude-plugin/plugin.json`、`.codex-plugin/plugin.json`、この README | **手書き**。ここで編集する |
| `skills/tarot-reading/scripts/`・`references/`・`assets/` | **生成物**。占いの原則（`AGENTS.md` §4）と `procedures/`・`data/`・`assets/` の占い用資料 |
| `skills/nishikino-mai/references/persona.md` | **生成物**。`roleplay.instructions.md` の本文 |

生成物は手で直さず、正本を直してからリポジトリのルートで次を実行してください。

```bash
python3 procedures/build_skills.py          # 写しを正本に合わせる
python3 procedures/build_skills.py --check  # 食い違いの確認だけ（test_build_skills.py も同じ確認をする）
```

プラグインの中身を変えたら、2つの `plugin.json` の `version` を揃えて上げてください。

## 権利表記

- このプラグイン（スキルの文面・資料・キャラクター設定）：CC BY-NC 4.0（リポジトリの [`LICENCE`](../../LICENCE)）。
  錦野舞および運命線探偵78の権利は百花繚乱研究所に帰属します。
- カード画像：Rider–Waite–Smith Tarot (1909)、画 Pamela Colman Smith・監修 A. E. Waite、パブリックドメイン。
  画像データの取得元は <https://github.com/metabismuth/tarot-json>（MIT License）。
  詳細は `skills/tarot-reading/assets/cards-rws/README.md`。
