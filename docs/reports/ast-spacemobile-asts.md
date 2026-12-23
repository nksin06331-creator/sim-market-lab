# ASTスペースモバイル（ASTS）レポート作成記録

分析基準日 2026-12-22。最新決算は2026年3Q（11月9日発表）。基準株価は2026-12-21終値。

S1 2026年3Q Form 10-Q（9月期）
https://www.sec.gov/Archives/edgar/data/1780312/000119312526453759/asts-20260930.htm

S2 2026年3Q決算発表・事業アップデート（8-K Exhibit 99.1）
https://www.sec.gov/Archives/edgar/data/0001780312/000119312526453758/asts-ex99_1.htm

S3 2034年満期転換社債11.5億ドルの発行完了
https://www.businesswire.com/news/home/20260721294685/en/AST-SpaceMobile-Announces-Completion-of-Private-Offering-of-%241.15-Billion-of-Convertible-Senior-Notes-Due-2034

S4 自社ロケットBlacklift開発の発表
https://www.nasdaq.com/press-release/ast-spacemobile-build-own-20-ton-rocket-deploy-bluebird-satellites-low-earth-orbit

S6 楽天との合弁会社Rakuten AST設立（楽天グループ発表）
https://global.rakuten.com/corp/news/press/2026/1109_01.html

S7 BlueBird 11〜13の打上げ成功
https://www.businesswire.com/news/home/20260805761351/en/AST-SpaceMobile-Announces-Successful-Orbital-Launch-of-BlueBirds-11-12-and-13

S8 New Glenn打上げ後のBlueBird 7喪失（NASASpaceFlight）
https://www.nasaspaceflight.com/2026/04/ast-bluebird-7-lost-new-glenn-launch/

S9 2025年Form 10-K
https://www.sec.gov/Archives/edgar/data/1780312/000178031226000006/asts-20251231.htm

S10 FirstNetとの音声・データのハンドオフ統合（会社発表の転載）
https://finviz.com/news/434386/ast-spacemobile-and-firstnet-built-with-att-advance-public-safety-service-readiness-with-seamless-voice-and-data-handoff-integration

S11 AT&T網との音声・データのハンドオフ統合（会社発表の転載）
https://finviz.com/news/432815/ast-spacemobile-and-att-advance-us-service-readiness-with-seamless-voice-and-data-handoff-integration

S5 市場価格（日足・終値）
https://query1.finance.yahoo.com/v8/finance/chart/ASTS?range=3mo&interval=1d

再生成: `python scripts/generate_ast_spacemobile_reports.py --materials <report-generation-materials>`

前提は `data/report-inputs/ast-spacemobile-20261222.json`。Up-C構造のためClass A＋AST LLCユニット（Class B・C相当）を経済株式とし、非支配持分を別途控除しない。転換社債は基準株価が全シリーズの転換価格を下回るため負債扱い。UBS借入4.2億は同額程度の制限現金で担保されるため両方を除外。将来の増資価格・株数、売上・倍率・確率は当方仮定。日本の補助金は合弁会社向けで本体現金に加えない。
