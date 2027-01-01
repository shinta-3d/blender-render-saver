# Blender Render Saver

[English](README.md)

Blender（Cycles）の長い書き出しを、**速く、壊れにくく**するための Claude Code 用スキルです。Claude を使わず、コマンドだけでも動きます。

![左から、お手本・元の設定・おすすめの設定。下は差が一番大きい所の拡大](docs/compare.jpg)

*左：お手本（256サンプル）　中：元の設定 8.1秒　右：おすすめの設定 1.8秒。下の段は、差が一番大きい所の拡大*

## 作ったきっかけ
45秒の縦動画（1374コマ）を MacBook で描いたとき、2つの問題にぶつかりました。

1. 最初の設定では、**12〜14時間**かかる見込みだった
2. 設定を見直して一晩で描いたら、**241コマで壁や白線が真っ黒**になっていた。エラーは1つも出ていなかった

![上が乱れたコマ、中が描き直したコマ、下の赤が検査で見つけた所](docs/corruption.jpg)

*上：実際に乱れたコマ　中：描き直したコマ　下：検査が見つけた所（赤）。画面の2%だけの乱れも見つけます*

どちらも手作業で直しました。次から同じことをしなくて済むように、道具にしたものです。

## できること
| 道具 | すること |
|---|---|
| `bench.py` | 設定を1つずつ変えて、時間と絵の差を測る。画質を保てる範囲で一番速い設定と、全体の見積もり時間を出す |
| `render.py` | 続きから描ける。24コマごとにBlenderを起動し直し、乱れたコマを見つけたら自動で描き直す |
| `check.py` | 描き終わったコマの抜け・壊れ・急な黒つぶれを探す |

## 結果（Apple M4・メモリ16GB・Blender 5.3）
| 試したこと | 結果 |
|---|---|
| 付属の見本（128サンプル、540×960） | 1コマ 8.1秒 → 1.8秒（4.4倍） |
| 実際の動画の1コマ（1080×1920）で、サンプル数を24→12 | 32.5秒 → 18.8秒（1.7倍） |
| 実際に乱れた241コマを、描き直した正しいコマと比べる | 241コマすべてを「乱れ」と判定 |

速くなる割合は、場面と元の設定で大きく変わります。もともと軽い設定なら、ほとんど変わりません。

## 使い方
必要なのは Blender と Python 3.8以上だけです。

```bash
git clone https://github.com/shinta-3d/blender-render-saver.git ~/.claude/skills/blender-render-saver
cd ~/.claude/skills/blender-render-saver

# 1. 測る（40コマ目と180コマ目で試す）
python3 scripts/bench.py scene.blend --frames 40,180 --out bench

# 2. bench/compare.png を目で見て確かめる

# 3. 描く（止まったら同じ命令で続きから）
python3 scripts/render.py scene.blend --frames 1-240 --settings bench/settings.json --out out

# 4. 点検する
python3 scripts/check.py out 1-240
```

Claude Code では「書き出しを速くして」と頼むと、この順番で進めます。

見本で試すとき：
```bash
blender -b --factory-startup -P examples/make_demo.py -- demo.blend
```

## 工夫した所
**乱れの見つけ方。** 黒くなったコマは、エラーも出ず、ファイルも正常です。最初は「急に黒くなった所」を探しましたが、実際に乱れた4場面のうち2場面しか見つかりませんでした。動画には、もともと暗い場面や急に変わる場面があるためです。

そこで、起動し直したBlenderで**直前の最後の1コマをもう一度描き、見比べる**方法にしました。同じ設定なら同じ絵になるはずなので、違えば前のBlenderがおかしくなっています。その回のコマは消さずに別の場所へ移し、起動し直す間隔を半分にして描き直します。増える手間は、24コマにつき1コマです。

**画質の測り方。** 画面全体の平均では、すみの1か所が崩れても数字に出ません。絵を8×8の升目に分け、差が大きい上位1%の所で判定します。

**設定の組み合わせ方。** 1つずつ測った効果は、足し算になりません。一番良い組み合わせの上に次の設定を重ね、そのつど測り直します。

## できないこと
- Cycles専用です。EEVEEには使えません
- 試したのは Apple M4 の Mac だけです。NVIDIA・AMD・Intel のGPUと、Windows・Linux は未確認です
- 1回の起動の途中だけ乱れて、最後のコマまでに直った場合は見つけられません
- ちらつきは目安しか出せません。続けて10コマほど描いて、目で見てください
- 黒くなった根本の原因は、分かっていません。起動し直すと直ることだけを確かめています

## 試験
```bash
bash tests/run.sh
```
本物のBlenderで、中断と再開・二重起動・乱れの描き直しなど10項目を確かめます（M4で約35秒）。

## 作り方について
設計と実装は Claude Code と一緒に行いました。元になった失敗と計測は、実際の動画制作のものです。

## ライセンス
コードと見本の場面は MIT License です。`docs/corruption.jpg` に写っている車は、次の3Dモデルを改変したもので、MIT License の対象外です。

- ["1999 Honda S2000 AP1"](https://sketchfab.com/3d-models/1999-honda-s2000-ap1-737fd0a261fd4f32b431c838dcc57c0f) by mc010699 (Sketchfab) / [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)（改変：色・ホイール・羽・車高などを変更）
- "Toyota AE86 Sprinter Trueno Zenki" by Martin Trafas (Sketchfab) / [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)（改変：ロゴとナンバーを変更、ライトと足まわりに動きを追加）
