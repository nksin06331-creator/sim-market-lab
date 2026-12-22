# プラネット・ラボ（PL）レポート作成記録

分析基準日 2026-12-22。最新決算はFY2027 3Q（2026年8〜10月、12月10日発表）。基準株価は2026-12-21終値。次の4Q決算は2027年3月ごろの見込み（未確定）。

S1 FY2027 3Q決算発表（2026年10月期、財務諸表付き）
https://s29.q4cdn.com/903184914/files/doc_earnings/2027/q3/earnings-result/PL-Q3-27-Press-Release.pdf

S2 FY2027 2Q Form 10-Q（7月期）
https://www.sec.gov/Archives/edgar/data/1836833/000119312526382016/pl-20260731.htm

S3 FY2026 4Q・通期決算発表
https://s29.q4cdn.com/903184914/files/doc_earnings/2026/q4/earnings-result/PL-Q4-26-Press-Release.pdf

S4 2030年満期0.50%転換社債とキャップドコール（Form 8-K）
https://www.sec.gov/Archives/edgar/data/1836833/000114036125034840/ef20055521_8k.htm

S6 ベルリン衛星工場の開所と最初のPelican打上げ予定（Euronews）
https://www.euronews.com/2026/12/02/planet-labs-opens-berlin-satellite-factory-first-pelican-to-launch-in-early-2027

S7 3Q決算の見通しと株価の反応（StockStory）
https://stockstory.org/us/stocks/nyse/pl/news/earnings-call/planet-labs-q3-cy2026-deep-dive-large-european-defense-contract-boosts-backlog-guidance-disappoints

S8 スウェーデン初の主権衛星を含むPelicanの初撮影
https://www.businesswire.com/news/home/20260514665846/en/Planet-Releases-First-Light-from-Latest-Pelican-Launch-Including-Imagery-from-Swedens-First-Sovereign-Satellite

S5 市場価格（日足・終値）
https://query1.finance.yahoo.com/v8/finance/chart/PL?range=3mo&interval=1d

再生成: `python scripts/generate_planet_labs_reports.py --materials <report-generation-materials>`

前提は `data/report-inputs/planet-labs-20261222.json`（前回は20261209）。会計年度は1月末締めで、2027年末の評価にはFY2028（2027年2月〜2028年1月）の売上を使う。株式数は3Qの加重平均、株式報酬の潜在株は約2,500万株の概算。2030年転換社債はキャップドコールで希薄化が相殺されるため元本4.6億ドルを負債扱い。SECのサイトは自動取得を拒否したため、10-Q・8-Kの数値は検索ツールの抜粋で確認した。財務諸表は会社の決算発表PDFで確認。将来の売上・倍率・確率・資金・株式数は当方仮定。
