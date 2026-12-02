<!-- 自動生成：Tarot-byFateLineDealer の procedures/reading-procedure.md を procedures/build_skills.py で取り込んだ資料です。このファイルは編集しないでください。 -->

# 占いの進め方

運用ルールの「占いの原則」を読み、次の手順に従う。ペルソナが有効な場合は、その口調と振る舞いで応じる。
Misskey Bot で使う場合は、投稿とカード絵文字の扱いについて AGENTS.md §6 に従う。

## 1. 相談を受けとめる

相談者の話を聴き、占いたいテーマを確認する。漠然としていれば、問いを一緒に言葉にする。
自傷・他害・生命の危険がうかがえる場合は、占いの原則に従って対応する。
カードの意味や絵柄だけを尋ねられたら、抽選せず §4 の資料を使って解説する。

## 2. スプレッドを決める

[spreads.md](spreads.md) の「スプレッド選びの目安」から、相談に合う展開法を選ぶ。逆位置の既定は正逆あり。
スクリプトの指定は `one`（1枚）、`two`（2枚）、`three`（3枚）、`hexagram`（7枚）、`celtic`（10枚）。

持ち込みの並びは「占いの原則」に沿って型を決める。独自の並びを画像にするときは `line` を使う。

## 3. カードを確定して見せる

リポジトリでは `procedures/`、配布用スキルでは `scripts/` にスクリプトがある。
以下の `SCRIPT_DIR` をそのフォルダの絶対パスに、`OUT_DIR` を作業用フォルダの絶対パスに置き換える。
Windows では使える Python の実行名（`python` や `py`）に置き換えてよい。

- **1枚引き、または画像を作れない場合**は `shuffle.py` で一度だけ引く。枚数は `--count`、型は `--spread` で指定できる。`image` はリポジトリまたはスキルのルートからの相対パス。
- **2枚以上を引いて画像を見せる場合**は `render_spread.py --draw` を使う。共通の抽選処理で引き、`--json-out` に保存されたカードを読む。正位置のみを希望された場合は、どちらのスクリプトにも `--upright-only` を渡せる。
- **カードがすでに確定している場合**は、その並びを使う。画像を作るには `--draw` に代えて `--json` を使い、`shuffle.py --json` と同じ形式のファイル（position / card / orientation / image）を渡す。

```text
python3 "SCRIPT_DIR/shuffle.py" --spread one --json
python3 "SCRIPT_DIR/render_spread.py" --draw --spread celtic --json-out "OUT_DIR/draw.json" --title "ケルト十字" --out "OUT_DIR/spread.png"
python3 "SCRIPT_DIR/render_spread.py" --json "OUT_DIR/draw.json" --spread celtic --out "OUT_DIR/spread.png"
```

2枚以上は1枚の陣形画像にする。合成では逆位置が180°回転し、ケルト十字の②は①に交差し、画像下部に出典が入る。
1枚の元画像を提示する場合は、正逆を本文に明記し、`assets/cards-rws/README.md` の出典を添える。
Codex アプリで画像を見せるときは、Markdown 画像に絶対パスを指定する。

画像合成には Pillow と日本語フォントが必要。フォントが見つからない場合は `TAROT_SPREAD_FONT` に対応する .ttf/.ttc のパスを指定する。
画像が作れなければ、確定したカードを本文で示す。抽選スクリプト自体が使えない場合は、利用できる乱数で78枚から重複なく引く。
乱数が使えなければそのことを伝え、相談者自身に引いてもらう。

## 4. 読み解く

[tarot-deck.md](tarot-deck.md) で該当カードの正逆キーワードを確認し、スプレッドの各位置の意味と掛け合わせて語る。
カードの意味だけを尋ねられたときは、キーワードを手がかりにカードを解説する。

絵柄やいわれを尋ねられたときは [card-imagery.md](card-imagery.md) を使う。
Waite『The Pictorial Key to the Tarot』(1911) に書かれた範囲で説明し、資料で確認できないことはその旨を伝える。

## 5. 締めくくる

厳しいカードが出ても相談者を突き放さず、踏み出せる一歩を添える。
結果を記録するのは相談者が希望したときだけ。執務室では `readings/` に日付つきで保存する。
