# 材料イベントの予想と結果ページ（自動更新）

> 2026年12月28日から非公開です。ページ・データ・トップのリンクを外し、Pages の公開時にも除くようにしました。以下は再開するときのための記録です。

`predictions/index.html` は `data/predictions.json` を表示します。この JSON は、非公開の予想シートの「候補」タブから、公開してよい項目だけを `scripts/build_predictions.py` が抜き出して作ります。

## 公開する項目・しない項目

- 公開する：銘柄、会社名、材料の種類、材料日、日付の確度、分野、成功時・失敗時の予想（株価または%）と幅、基準株価、成功の見込み、結果、実際の値動き、予想の幅に入ったか
- 公開しない：スコア、材料の要点、上下の条件、市場の織り込み、IV、SNS、出典、外れた理由、オプション案、予算・保有・判断ログ・振り返り、TEST 行
- 項目は許可した列だけを読み出す方式です。シートに列が増えても公開されません。`tests/test_predictions.py` が毎回これを確認し、失敗したら公開しません。

## 自動更新の流れ

1. GitHub Actions の「Update prediction board」が毎時 2 回（UTC の 17 分と 47 分）に動きます。GitHub は定期実行を数時間遅らせたり飛ばしたりすることがあります。
2. 読み取り専用のサービスアカウントで Google Sheets API から「候補」タブを読みます。
3. 公開内容が変わったときだけ `data/predictions.json` を main にコミットし、GitHub Pages の公開処理を起動します。
4. 下の 2 つの Secrets が未設定のときは、実行を失敗（赤）にして知らせます。以前は何もせずに成功扱いで終わっていたため、更新されていないことに気づけませんでした。

## 初回の設定（本人が行う）

1. Google Cloud コンソールでプロジェクトを選び（なければ作成）、「Google Sheets API」を有効にします。
2. 「IAM と管理」→「サービスアカウント」で新しいサービスアカウントを作り、「鍵」→「鍵を追加」→「JSON」で鍵ファイルをダウンロードします。役割（ロール）の付与は不要です。
3. 予想シートの「共有」で、サービスアカウントのメールアドレス（`…@….iam.gserviceaccount.com`）を「閲覧者」として追加します。
4. GitHub のリポジトリで Settings → Secrets and variables → Actions → New repository secret から次の 2 つを登録します。
   - `GOOGLE_SERVICE_ACCOUNT_JSON`：ダウンロードした JSON ファイルの中身すべて
   - `PREDICTION_SHEET_ID`：シートの URL の `/d/` と `/edit` の間の文字列
5. Actions タブ →「Update prediction board」→「Run workflow」で一度動かし、成功することを確認します。

鍵ファイルはリポジトリに入れないでください。不要になったら Google Cloud で鍵を削除し、シートの共有からも外します。

## 手動で更新するとき

シートを xlsx で書き出し、`python scripts/build_predictions.py <書き出したファイル.xlsx>` を実行します（`openpyxl` が必要）。
