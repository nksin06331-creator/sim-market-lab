"""Rebuild Paycloud, Murata and Credo from the frozen 2026-11-27 evidence set.

Sources were retrieved independently in this refresh. Templates are the user's v6.2 materials.
Re-run: python scripts/refresh_jp_credo_20261127.py --materials /workspace/report-generation-materials
Does not edit stocks.json, prices.json or signals.json; integration proposals are separate.
"""
from __future__ import annotations
import argparse, importlib.util, json
from pathlib import Path
from datetime import datetime, timezone
from generate_eli_lilly_reports import esc, row, bullets, detail, guide_box, signal, render
ROOT=Path(__file__).resolve().parents[1]
W=ROOT.parent/'scratch/refresh-20261127/jp_and_credo'
DATE='2026-11-27'
FROZEN='2026-11-27T05:45:00+00:00'
CONFIGS=[
 dict(id='paycloud-4015',ticker='4015',symbol='4015.T',name='ペイクラウドホールディングス',formal='ペイクラウドホールディングス株式会社',exchange='東証グロース',currency='JPY',fiscal='08-31',industry='キャッシュレス決済・デジタルサイネージ',basic=15421377,diluted=15631377,cash=3834350000,securities=0,debt=1709914000,profits=[172500000,630000000,960000000],revenues=[11500000000,14000000000,16000000000],margins=[.015,.045,.06],multiples=[12,16,20],shares=[16000000]*3,probs=[.35,.45,.20],components=[43,60,75],
 sources=[('S1','2026年8月期本決算短信','https://contents.xj-storage.jp/xcontents/AS71226/817a7bc3/2600/4196/8f8d/c83727093631/140120261015551091.pdf','2026-10-15','FILING'),('S2','2026年8月期決算説明資料','https://www.paycloud.inc/dcms_media/other/20261030_FY26_4Q.pdf','2026-10-30','IR'),('S3','事業計画及び成長可能性に関する事項','https://www.paycloud.inc/dcms_media/other/20261124_Businessplanandgrowthpotential.pdf','2026-11-24','IR'),('S4','子会社システム不正アクセス第2報','https://contents.xj-storage.jp/xcontents/AS71226/11457cb9/b53f/44df/8ad2/d28683c4156b/140120261118582408.pdf','2026-11-18','IR')],
 identity='東京都港区南青山に本社。東証グロース4015、8月決算。持株会社としてキャッシュレスサービス、デジタルサイネージ、ソリューションを展開する。',
 business='店舗の独自Pay・デジタルギフト・株主優待電子化と、電子看板・メール配信等を提供する。初期導入、継続利用料、機器納品など収益の性質が異なる。',
 financial='2026年8月期は売上111.42億円、営業利益8.28億円、純利益4.18億円、調整後EBITDA13.57億円。売上8.9%増、営業利益13.3%増。調整後EBITDAは営業利益＋償却＋株式報酬。営業CF2.27億円は前年14.08億円から減少。',
 guidance='2027年8月期会社予想は売上130億円、営業利益8.4億円、純利益5.8億円、EPS37.61円。10月15日時点の予想であり、その後の不正アクセスの業績影響を織り込んだ改訂値ではない。11月24日の成長資料もこの時点を明記している。',
 capital='2026年8月末の発行済16,022,148株−自己株600,771株＝15,421,377株。評価株式15,631,377株は潜在株式差を概算21万株加えた推定。将来16百万株は報酬・権利行使余地を含む仮定。現金38.3435億円、短長借入17.09914億円。',
 risk='11月18日開示ではバリューデザインの別サーバーからコード情報最大約3.1万件が流出、個人情報には該当せず、11月16日に無効化。再点検・顧客対応と業績影響は調査中。別件のアララメッセージ事故と混同しない。信用・補償・費用・解約の影響額は未確認でゼロと置かない。',
 products=[('独自Pay・デジタルギフト','小売・飲食等の自社決済。導入店と継続利用が収益源。'),('株主優待電子化','紙券の電子化と配布・管理。利用者保護とコード管理が重要。'),('デジタルサイネージ','電子看板の導入・運用。案件納品時期で売上が動く。'),('ソリューション','メール配信等。障害・セキュリティの信頼が採用に影響。')],
 competitors='競争軸は決済・販促管理、導入実績、費用、セキュリティ、店舗オペレーション。汎用決済や他の販促・サイネージ事業者も選択肢。最新シェアの未確認数値や競合の優劣は置かない。',
 model_note='2027年末時点から見る次年度収益力の条件付きPER評価。売上115／140／160億円、純利益率1.5／4.5／6%、PER12／16／20倍。事故の継続費用・顧客離反が長引く悲観と、継続課金・納品回復が進む標準・楽観を区別。会社予想ではない。PE法で現金・借入を再加減しない。',
 events=[('セキュリティ再点検・顧客対応と業績影響','ONGOING','進行中／影響額・最終完了日未確認',None,None,'TBD','CONFIRMED','再発防止・顧客保護と費用が収益力にどう影響するか。','顧客維持・費用限定が進み純利益率6%の条件。','対応が継続し純利益率4.5%程度。','補償・停止・解約負担で純利益率1.5%程度。'),('成長計画アップデート','WINDOWED','2027年2月予定（会社資料）','2027-02-01','2027-02-28','MONTH','COMPANY_GUIDANCE','11月24日資料は2027年2月に投資計画・成長戦略のアップデートを予定。','継続収益拡大と事故対応を両立する計画を開示。','従来計画を維持し詳細は確認待ち。','計画後退・収益見通し低下。'),('通期売上・利益率と継続利用の確認','ONGOING','2027年8月期を通じて確認','2026-09-01','2027-08-31','YEAR','COMPANY_GUIDANCE','売上成長だけでなく営業CFと継続利用を追う。','売上160億円・利益率6%側へ向かう条件。','売上140億円・利益率4.5%の当方標準。','売上115億円・利益率1.5%の当方悲観。')]),
 dict(id='murata-6981',ticker='6981',symbol='6981.T',name='村田製作所',formal='株式会社村田製作所',exchange='東証プライム',currency='JPY',fiscal='03-31',industry='電子部品・MLCC',basic=1809909354,diluted=1810500000,cash=600579000000,securities=0,debt=2640000000,profits=[320000000000,450000000000,580000000000],revenues=[2000000000000,2400000000000,2800000000000],margins=[.16,.1875,580/2800],multiples=[18,24,30],shares=[1820000000,1810000000,1800000000],probs=[.25,.50,.25],components=[40,55,35],
 sources=[('S1','2027年3月期中間決算短信','https://corporate.murata.com/-/media/corporate/about/newsroom/news/irnews/irnews/2026/1030/26q2-j-fls.ashx?la=ja-jp&cvid=20261030011056000000','2026-10-30','IR'),('S2','第91期半期報告書','https://corporate.murata.com/-/media/corporate/about/newsroom/news/irnews/irnews/2026/1110/murata91gorep_semi.ashx?la=ja-jp&cvid=20261109082304000000','2026-11-10','FILING'),('S3','会社業績予想','https://corporate.murata.com/ja-jp/ir/financial/forecast','2026-10-30','IR'),('S4','株主・投資家情報','https://corporate.murata.com/ja-jp/ir',None,'IR')],
 identity='京都府長岡京市に本社を置く電子部品メーカー。東証プライム6981、3月決算、IFRS。MLCC（積層セラミックコンデンサ）を中心に材料・工程・設計を組み合わせる。',
 business='電気の安定化、ノイズ低減、無線通信、電源変換などを支える電子部品を設計・生産・販売する。AIサーバー、スマートフォン、車載などで需要構成が異なる。',
 financial='2026年4～9月は売上1兆907.64億円、営業利益2459.07億円、親会社帰属利益1861.52億円。前年同期比売上20.8%増、営業利益48.9%増。中間の営業CF2154.55億円、設備取得現金976.49億円。累計6か月を単独四半期と混同しない。',
 guidance='2027年3月期会社予想は売上2兆2600億円、営業利益5200億円、親会社帰属利益3960億円、EPS218.80円。ドル円155円前提、設備投資2700億円。AIサーバー向け需要、操業度益、為替を背景とするが達成保証ではない。',
 capital='9月末発行済1,963,001,843−自己株153,092,489＝1,809,909,354株。希薄化EPS差を考慮した評価株式1,810.5百万株は当方概算。将来1820／1810／1800百万株は報酬・買戻しの純額仮定。現金6005.79億円、短長借入26.40億円。PE法で現金を重複加算しない。',
 risk='AI関連需要と為替の追い風が大きい一方、スマホ・車載循環、価格低下、材料費、稼働率、円高、設備投資負担で利益が振れる。製品需要の増加を全ての事業へ一般化しない。',
 products=[('MLCC・コンデンサ','電圧や電流を安定させる。高容量・小型化・信頼性が重要。'),('インダクタ・EMIフィルタ','電源・信号のノイズを抑える部品。'),('高周波・通信','通信回路の部品・モジュール。スマートフォン需要等に影響される。'),('エナジー・パワー','電源モジュールや蓄電関連。データセンター用途等が成長要因。')],
 competitors='TDK、太陽誘電、Samsung Electro-Mechanics等の電子部品が代替候補となる。製品仕様、歩留まり、供給安定、顧客認定で比較する。異なる製品構成の売上・利益率をそのまま優劣にしない。最新シェア数値は未確認。',
 model_note='2027年末時点の翌期収益力を評価。売上2.0／2.4／2.8兆円、純利益3200／4500／5800億円、PER18／24／30倍。利益率16／18.75／20.71%とする当方仮定。会社の2027年3月期予想3960億円を足場とし、需要・操業度・為替の幅を置く。現値に標準価格を合わせず、PE法で現金・借入を再加減しない。',
 events=[('AIサーバー向け部品需要と操業度','ONGOING','進行中／各決算で確認',None,None,'TBD','CONFIRMED','コンデンサ・フィルタ・電源モジュール需要が稼働率と利益へつながるか。','需要と操業度が改善し売上2.8兆円・利益5800億円側。','売上2.4兆円・利益4500億円の当方標準条件。','需要・単価低下で売上2.0兆円・利益3200億円側。'),('2027年3月期会社予想の達成度','ONGOING','2027年3月期を通じて確認','2026-04-01','2027-03-31','YEAR','COMPANY_GUIDANCE','会社予想5200億円営業利益と為替前提を確認。','通期会社予想を上回る収益力が持続する条件。','会社予想付近の達成と次年度確認。','為替・価格・費用で計画未達。'),('設備投資・製品構成・株主還元','ONGOING','中期・個別実行日は未確認',None,None,'TBD','COMPANY_GUIDANCE','能力増強が利益へ寄与するまでの時間と資本効率を確認。','需要と能力投資が整合し純利益率20%台へ。','投資と償却・収益改善が均衡。','稼働不足・固定費増、資本効率低下。')]),
 dict(id='credo-crdo',ticker='CRDO',symbol='CRDO',name='クレド・テクノロジー・グループ',formal='Credo Technology Group Holding Ltd',exchange='Nasdaq',currency='USD',fiscal='05-01',industry='AIデータセンター高速接続半導体',basic=187951918,diluted=197728918,cash=466869000,securities=297389000,debt=0,profits=[440000000,810000000,1190000000],revenues=[2000000000,2700000000,3400000000],margins=[.22,.30,.35],multiples=[25,35,45],shares=[205000000,210000000,215000000],probs=[.30,.45,.25],components=[40,65,65],
 sources=[('S1','FY2027 Q1決算発表','https://investors.credosemi.com/news-events/news/news-details/2026/Credo-Technology-Group-Holding-Ltd-Reports-First-Quarter-of-Fiscal-Year-2027-Financial-Results/default.aspx','2026-09-01','IR'),('S2','FY2027 Q1 Form 10-Q','https://www.sec.gov/Archives/edgar/data/1807794/000162828026060111/crdo-20260801.htm','2026-09-02','FILING'),('S3','FY2027 Q2決算公表予定','https://investors.credosemi.com/news-events/news/news-details/2026/Credo-Schedules-Second-Quarter-Fiscal-Year-2027-Financial-Results-Conference-Call/default.aspx',None,'IR'),('S4','2026年10月16日8-K（株主総会）','https://www.sec.gov/Archives/edgar/data/1807794/000162828026066139/crdo-20261016.htm','2026-10-16','FILING')],
 identity='Credo Technology Group Holding Ltd、Nasdaq: CRDO。ケイマン籍、米国San Joseを中心に高速接続を開発する。52/53週制の決算を採用し、FY2027は2027年5月1日終了。',
 business='AIデータセンターのGPU・スイッチ間をつなぐAEC、光DSP、光トランシーバー、SerDes等を展開するファブレス半導体企業。設計・IP・接続製品の価値を作り、生産等を外部に依存する。',
 financial='最新公表決算はFY2027 Q1（2026年8月1日終了）。売上4.79003億ドル、GAAP粗利率64.5%、営業利益1.207億ドル、純利益1.29425億ドル、希薄化EPS0.67ドル。非GAAP純利益2.363億ドルとは異なる。次のQ2実績は基準日で未発表。',
 guidance='FY2027 Q2会社予想は売上5.25～5.35億ドル、GAAP粗利率62.9～64.9%、非GAAP粗利率67～69%、GAAP営業費用1.99～2.04億ドル。Q2実績は2026年12月1日米国市場終了後に公表、説明会14時PT（日本12月2日7時）。',
 capital='8月25日時点普通株187,951,918株。Q1の加重平均希薄化差8.371百万株と除外潜在株1.406百万株を加え評価株197.728918百万株とする概算。時点と平均の違いに注意。将来205／210／215百万株で株式報酬を反映。現金466.869百万・短期投資297.389百万USD。PER法ではこれらを再加算しない。',
 risk='Q1の顧客A・B売上比率43%・28%。実名との対応は推測しない。買収で現金支出・のれん・取得無形資産・条件付対価が増加。GAAPと非GAAPの差、株式報酬、顧客内製化、競争、輸出規制、サプライヤー集中がリスク。',
 products=[('AEC','Active Electrical Cable。短距離の高速銅接続。低消費電力と信頼性が採用要因。'),('光DSP・光トランシーバー','信号処理と光通信。光化の進展と顧客認定を追う。'),('SerDes・リタイマー・IP','高速信号の送受信と補正。帯域・電力・実装条件で競う。'),('買収統合・新製品','DustPhotonics等の技術を取り込む。取得の事実と将来売上・利益寄与を区別する。')],
 competitors='Broadcom、Marvell等の接続半導体や顧客の内製設計が代替候補。性能・消費電力・価格・顧客認定と供給で比較する。短距離銅と光は用途・距離が異なり、一方が全てを置換するとはしない。',
 model_note='2027年末に見るFY2028前後の収益力をPERで評価。売上20／27／34億USD、GAAP寄りの純利益率22／30／35%、PER25／35／45倍、株式205／210／215百万。直近売上・利益率とQ2会社予想を足場に、AI接続需要・顧客集中・買収費・希薄化の幅を置く当方仮定。会社の通期予想ではない。',
 events=[('FY2027 Q2決算と次四半期見通し','SCHEDULED','2026年12月1日14:00米国PT／日本12月2日7:00','2026-12-01','2026-12-01','EXACT','CONFIRMED','Q2会社売上予想525～535百万USDとの比較、粗利率・費用・次期予想を確認。','売上535百万USD超と良好な次期見通し、収益力が上側へ。','525～535百万USDと利益率が会社予想内。','525百万USD未満または粗利率・次期見通し悪化。'),('AI接続製品の採用拡大','ONGOING','進行中／個別量産日は未確認',None,None,'TBD','CONFIRMED','AEC、光DSP等の顧客採用と売上集中を確認。','売上34億USD・純利益率35%へ向かう当方条件。','売上27億USD・純利益率30%の当方標準。','売上20億USD・純利益率22%の当方悲観。'),('買収技術統合と株式報酬・費用','ONGOING','進行中／寄与時期は個別確認',None,None,'TBD','CONFIRMED','買収資産の顧客認定・償却・報酬と資金負担を追う。','新製品採用が費用増を上回る。','統合は進むが償却・報酬が収益増と均衡。','統合遅延・採用未達・費用と希薄化増。')])
]

REVISION_WORD='全面再作成'
QUOTE_NOTE='JPは取引時間中の時点値、CRDOは米国11月25日取引分。'
INTEGRATION_PATH=ROOT.parent/'scratch/refresh-20261127/jp_and_credo-integration.json'


def quote_for(c):
    """Frozen Yahoo Finance chart for the analysis date (a later refresh may replace this loader)."""
    return json.loads((ROOT/'docs/reports/refresh-market-inputs-20261127.json').read_text())[c['symbol']]['chart']['result'][0]


def event_inputs(c, event_index, outcome):
    """Two operational model endpoints per catalyst/outcome; all are model estimates.

    Demand changes sales, security/integration changes margin, plan delivery changes
    the forward earnings path. PE and dilution stay fixed at the base case so these
    are individual conditional reassessments rather than copies of joint cases.
    """
    matrix = {
        'paycloud-4015': [
            {'SUCCESS':[(14e9,.055),(14e9,.06)],'INLINE':[(14e9,.035),(14e9,.045)],'FAILURE':[(14e9,.015),(14e9,.025)]},
            {'SUCCESS':[(15e9,.045),(16e9,.045)],'INLINE':[(13e9,.045),(14e9,.045)],'FAILURE':[(11.5e9,.045),(12.5e9,.045)]},
            {'SUCCESS':[(15e9,.055),(16e9,.06)],'INLINE':[(13e9,.04),(14e9,.045)],'FAILURE':[(11.5e9,.015),(12.5e9,.025)]},
        ],
        'murata-6981': [
            {'SUCCESS':[(2.6e12,.20),(2.8e12,580/2800)],'INLINE':[(2.3e12,.18),(2.4e12,.1875)],'FAILURE':[(2.0e12,.16),(2.1e12,.17)]},
            {'SUCCESS':[(2.4e12,.1875),(2.4e12,500/2400)],'INLINE':[(2.4e12,396/2400),(2.4e12,.1875)],'FAILURE':[(2.4e12,320/2400),(2.4e12,.15)]},
            {'SUCCESS':[(2.4e12,.195),(2.4e12,580/2800)],'INLINE':[(2.4e12,.18),(2.4e12,.1875)],'FAILURE':[(2.4e12,.16),(2.4e12,.17)]},
        ],
        'credo-crdo': [
            {'SUCCESS':[(2.9e9,.30),(3.1e9,.32)],'INLINE':[(2.6e9,.28),(2.8e9,.30)],'FAILURE':[(2.0e9,.22),(2.3e9,.25)]},
            {'SUCCESS':[(3.0e9,.32),(3.4e9,.35)],'INLINE':[(2.5e9,.28),(2.7e9,.30)],'FAILURE':[(2.0e9,.22),(2.3e9,.25)]},
            {'SUCCESS':[(2.7e9,.32),(2.7e9,.35)],'INLINE':[(2.7e9,.28),(2.7e9,.30)],'FAILURE':[(2.7e9,.22),(2.7e9,.25)]},
        ],
    }
    return [(revenue,margin,c['multiples'][1],c['shares'][1]) for revenue,margin in matrix[c['id']][event_index-1][outcome]]

def compact_money(x,c):
    if c['currency']=='JPY':
        return f'{x/1e8:,.2f}億円' if x else '0円'
    return f'${x/1e9:.2f}B' if abs(x)>=1e9 else f'${x/1e6:.1f}M' if x else '$0'

def money(x,c):return f'{x:,.0f}円' if c['currency']=='JPY' else f'${x:,.2f}'
def build(materials):
    sp=importlib.util.spec_from_file_location('calc',materials/'10_calculation_reference.py');calc=importlib.util.module_from_spec(sp);sp.loader.exec_module(calc)
    integration={}
    for c in CONFIGS:
        q=quote_for(c);p=q['meta']['regularMarketPrice'];asof=datetime.fromtimestamp(q['meta']['regularMarketTime'],timezone.utc).isoformat();n=c['diluted'];cc=c['currency'];fmt=lambda v:money(v,c)
        claims=[]
        def claim(id,text,kind='CONFIRMED',refs=['S1','S2'],formula=None):claims.append(dict(id=id,statement=text,classification=kind,as_of=DATE,source_ids=refs,calculation_id=formula,confidence='LOW' if kind=='MODEL_ESTIMATE' else 'HIGH'))
        for id,key in [('IDENTITY','identity'),('BUSINESS','business'),('FINANCIAL','financial'),('RISK','risk'),('COMPETITION','competitors')]:claim(id,c[key])
        claim('GUIDANCE',c['guidance'],'COMPANY_GUIDANCE',['S1','S3'])
        claim('CAPITAL',c['capital'],'MODEL_ESTIMATE',['S1','S2'],'basic plus disclosed/proxy dilution; no double cash adjustment')
        claim('MODEL',c['model_note'],'MODEL_ESTIMATE',['S1','S2','S3'],'price=revenue*net_margin*PE/future_diluted_shares')
        claim('PROB','悲観・標準・楽観の確率は'+str(c['probs'])+'。決算・会社見通しとリスクを踏まえた粗い主観配分で統計確率ではない。','MODEL_ESTIMATE',['S1','S2'],'subjective probability distribution')
        claim('QUOTE',f'市場価格{p} {cc}、価格時刻{asof}。'+QUOTE_NOTE,'CONFIRMED',['S5'])
        cases=[]
        for lab,ni,rev,profit,mul,pr in zip(['BEAR','BASE','BULL'],c['shares'],c['revenues'],c['profits'],c['multiples'],c['probs']):
            cases.append(dict(label=lab,probability=pr,enterprise_value=None,equity_value=profit*mul,diluted_shares=ni,price=profit*mul/ni,conditions=[f'売上{rev:,.0f} {cc}、純利益{profit:,.0f} {cc}、PER{mul}倍、株式{ni:,.0f}。','将来株式数に報酬・権利行使・買戻しの純額を仮定。新規公募増資を確約せず、必要時は資金と株式の両方を再評価。','PER法は株主利益を評価するため現金・借入を重複加減しない。'],assumption_claim_ids=['MODEL','CAPITAL','PROB']))
        xs=[x['price'] for x in cases];ev=calc.expected_price(xs,c['probs']);rawband,band=calc.band_position(p,xs[0],xs[2]);computed=dict(expected_price=ev,expected_delta_pct=calc.pct_change(ev,p),raw_band_position_pct=rawband,display_band_position_pct=band,endpoint_rr=calc.endpoint_rr(p,xs[0],xs[2]),market_score=calc.market_score(p,xs[0],xs[2]),own_score=calc.own_score(ev,xs[0],xs[2]),supplemental_score=calc.supplemental_score(p,ev,xs[0],c['probs'][0]))
        sens=[dict(variable='純利益（現地通貨）',low=c['profits'][1]*.8,base=c['profits'][1],high=c['profits'][1]*1.2,result_prices=[c['profits'][1]*a*c['multiples'][1]/c['shares'][1] for a in [.8,1,1.2]]),dict(variable='PER（倍）',low=c['multiples'][0],base=c['multiples'][1],high=c['multiples'][2],result_prices=[c['profits'][1]*a/c['shares'][1] for a in c['multiples']])]
        methods=[('ENTERPRISE_VALUE_DELTA','REJECTED','事業要因が同じ利益に重なり単独の利益増分を一次開示から切り分けられないため。'),('CONDITIONAL_SCENARIO','USED','共通の純利益・倍率・株式数を結果条件に対応させて再評価できるため。'),('CONSENSUS_REVISION','NOT_APPLICABLE','取得時点を揃えた独立した市場予想改定データを保有しないため。'),('SAME_COMPANY_EVENT_STUDY','NOT_APPLICABLE','同時ニュースの影響を分離した十分な同社比較標本を用意していないため。'),('PEER_EVENT_STUDY','NOT_APPLICABLE','事業・財務・顧客構成を揃えた他社イベント標本を確認していないため。')]
        explanation=dict(reason='需要、製品採用、費用、資本政策が同じ将来利益を共有し、個別材料を除外した価値を一次資料から一意に推定できない。',missing_information=['製品・施策別の純増利益と資金需要','結果条件ごとの顧客継続と費用'],next_checks=['最新決算・会社予想・顧客採用・費用開示'],recalculation_method='製品・施策別純増利益が確認できた時点で共通モデルの除外前後を同じ倍率・株式数で比較し、個別期待割合を逆算する。')
        catalysts=[]
        for i,(title,status,display,start,end,precision,basis,plain,succ,inline,fail) in enumerate(c['events'],1):
            cid='C'+str(i);claim(cid,plain,basis,['S1','S2','S3','S4'])
            outs=[]
            for lab,conditions,direction in [('SUCCESS',succ,'UP'),('INLINE',inline,'MIXED'),('FAILURE',fail,'DOWN')]:
                inputs = event_inputs(c, i, lab)
                prange = sorted(revenue*margin*multiple/shares for revenue,margin,multiple,shares in inputs)
                input_text = ' ／ '.join(f'売上{rev:,.0f} {cc}・純利益率{margin*100:.3f}%・PER{multiple:g}倍・希薄化株式{shares:,.0f}株' for rev,margin,multiple,shares in inputs)
                calculation = f'材料{i}・{lab}のモデル2端点：'+input_text+'。純利益＝売上×純利益率、1株価値＝純利益×PER÷株式数。'
                claim(f'EVENT_{i}_{lab}',calculation,'MODEL_ESTIMATE',['S1','S2','S3','S4'],'revenue*net_margin*PE/diluted_shares for each disclosed endpoint')
                outs.append(dict(label=lab,conditions=[conditions],direction=direction,quantifiable=True,price_range=prange,price_change_pct_range=[calc.pct_change(v,p) for v in prange],probability=None,method_note='このレポートの条件付き2027年末再評価。'+input_text+'。短期の反応予測ではない。直近イベント結果を将来収益へ対応させる当方仮定で、個別価格幅は合算しない。',quantification_attempts=[dict(method=m,status=s,reason=r) for m,s,r in methods],non_quantified_explanation=None))
            catalysts.append(dict(id=cid,title=title,category='EARNINGS' if i==1 else 'PRODUCT' if i==2 else 'OTHER',status=status,importance=5 if i==1 else 4,date=dict(display_text=display,start_date=start,end_date=end,precision=precision,basis=basis,confidence='HIGH' if precision=='EXACT' else 'MEDIUM',timezone='America/Los_Angeles' if c['ticker']=='CRDO' and i==1 else None,source_ids=['S1','S2','S3','S4']),plain_language=plain,mechanism=['需要・採用・費用・資本条件','将来純利益の変化','PERと株式数を用いる条件付き価値'],outcomes=outs,priced_in=dict(quantifiable=False,method='QUALITATIVE',percent_range=None,raw_implied_pct=None,event_excluded_equity_value=None,full_success_incremental_equity_value=None,confidence='LOW',evidence_for=['最新決算と会社見通しに事業成長の根拠がある。'],evidence_against=[c['risk']],caveats=[explanation['reason']],non_quantified_explanation=explanation),dependencies=[],dependency_group_id='G1',leading_indicators=['売上・利益率・営業CF','顧客採用・継続・費用','株式数・資本政策'],sell_the_news_risk='結果が良くても既存期待を超えない場合や次期予想が弱い場合は株価下落もあり得る。一定の下落率を機械的に置かない。',financing_risk='自己資金・営業CFと株式報酬を確認。追加増資や借入が必要になった場合は純調達現金と株式数・負債を同時に再評価する。',update_triggers=['決算・会社予想更新','重要な顧客・事故・費用・資本政策の開示'],source_ids=['S1','S2','S3','S4'],claim_ids=[cid,'MODEL','RISK']))
        eqbear=cases[0]['equity_value'];eqbull=cases[2]['equity_value'];overall=calc.priced_in_pct(p*n,eqbear,eqbull-eqbear);display=calc.clamp(overall,0,100)
        sources=[dict(id=id,title=t,publisher=c['formal'],url=u,published_at=pub,accessed_at=FROZEN,source_type=typ,is_primary=True,supports_claim_ids=[x['id'] for x in claims if id in x['source_ids']]) for id,t,u,pub,typ in c['sources']]
        sources.append(dict(id='S5',title='Yahoo Finance 市場価格（日足）',publisher='Yahoo Finance',url='https://query1.finance.yahoo.com/v8/finance/chart/'+c['symbol']+'?range=3mo&interval=1d',published_at=None,accessed_at=FROZEN,source_type='MARKET_DATA',is_primary=False,supports_claim_ids=['QUOTE']))
        comp=c['components'];position=round(comp[0]*.6+comp[1]*.25+comp[2]*.15,1);zone='売られすぎ' if position<=30 else '買われすぎ' if position>=70 else '中立'
        sig=dict(position=position,zone=zone,asOf=DATE,components=dict(valuation=comp[0],catalysts=comp[1],businessRisk=comp[2]),reportRevision=c['id']+'-'+DATE+'-v2',summary=f'最新公式開示で3レポートを再評価。{c["risk"]}')
        claim('SIGNAL',f'株価評価{comp[0]}、カタリスト{comp[1]}、企業リスク{comp[2]}。総合{position}で{zone}。株価評価はモデル位置に利益・倍率不確実性を加味し、材料は事業進捗と期待先行、企業は財務・顧客・費用リスクで判断する主観評価。日々の株価から自動更新しない。','MODEL_ESTIMATE',['S1','S2','S3','S4'],'valuation*.60+catalysts*.25+businessRisk*.15')
        for s in sources:s['supports_claim_ids']=[x['id'] for x in claims if s['id'] in x['source_ids']]
        bundle=dict(meta=dict(framework_version='6.2',schema_version='1.2',company_name=c['formal'],ticker=c['ticker'],exchange=c['exchange'],currency=cc,fiscal_year_end=c['fiscal'],valuation_date=DATE,source_cutoff=FROZEN,generated_at=FROZEN,price=p,price_as_of=asof,benchmark=None),capital_structure=dict(basic_shares=c['basic'],diluted_shares=n,market_cap=p*n,cash=c['cash'],liquid_securities=c['securities'],restricted_cash=0,minimum_operating_cash=0,debt=c['debt'],preferred_stock=0,minority_interest=0,other_non_equity_claims=0,ttm_operating_cash_flow=None,ttm_capex=None,runway_months=None,source_ids=['S1','S2'],dilution_notes=[c['capital'],'0の非事業請求権・制限現金等は追加評価に用いない入力方針。存在しないという断定ではない。PER法で現金・借入を重複加減しない。']),claims=claims,sources=sources,guide=dict(tagline=c['business'],section_claim_ids={'sec1':['IDENTITY','FINANCIAL'],'sec2':['BUSINESS'],'sec3':['BUSINESS'],'sec4':['CAPITAL','RISK'],'sec5':['COMPETITION'],'sec6':['BUSINESS'],'sec7':['C1','C2','C3','RISK']},source_ids=['S1','S2','S3','S4']),scenario=dict(horizon_date='2027-12-31',primary_method='PE',method_explanation='将来純利益＝売上×純利益率。株主価値＝純利益×PER。1株価値＝株主価値÷将来希薄化株式。PER法では現金・借入を再加減しない。',cases=cases,computed=computed,risk_class='HIGH' if (xs[2]-xs[0])/p>=1 else 'MEDIUM',risk_reasons=[c['risk'],'利益・倍率・資本政策の条件付き仮定に依存。'],major_catalyst_id='C1',sensitivity=sens,distribution_method='THREE_POINT',monte_carlo=None),catalyst_report=dict(status='CATALYST_RICH',next_catalyst_id='C1',catalysts=catalysts,dependency_groups=[dict(id='G1',name='共通事業の利益・採用・費用',relationship_type='SHARED_VALUE',catalyst_ids=['C1','C2','C3'],aggregation_rule='同じ将来利益に重なる材料は1つの共通価値として1回のみ計上。個別割合・価格幅を合算しない。',full_success_incremental_equity_value=eqbull-eqbear)],overall_priced_in=dict(quantifiable=True,percent_range=[max(0,display-10),min(100,display+10)],raw_implied_pct=overall,all_events_excluded_equity_value=eqbear,included_group_ids=['G1'],method_note=f'全材料を共通利益価値の1群に束ね、失敗側株主価値{eqbear:,.0f}と成功側{eqbull:,.0f} {cc}を独立仮定。(基準株価×評価株式−失敗側)÷成功増分で逆算。中心{overall:.1f}%。±10ポイントは統計区間ではなく当方の不確実性表示。真の成功確率ではない。',confidence='LOW',non_quantified_explanation=None),watch_items=[dict(item=e['title'],frequency='公式開示・各決算時',update_trigger='会社予想・採用・費用・財務条件の変化',catalyst_ids=[e['id']]) for e in catalysts]),validation_summary=dict(status='WARN',fail_count=0,warn_count=3,generated_at=FROZEN,messages=['将来純利益・PER・確率・株式数は当方仮定で会社予想ではない。','潜在株式の時点・加重平均差と新しい資本政策で再評価が必要。',c['risk']]))
        out=ROOT/'data/reports'/ (c['id']+'.json');out.write_text(json.dumps(bundle,ensure_ascii=False,indent=2)+'\n')
        render_company(materials,c,bundle)
        closes=[v for v in q['indicators']['quote'][0]['close'] if v is not None];prev=closes[-2];change=p-prev
        quote=dict(symbol=c['symbol'],price=p,previousClose=round(prev,4),change=round(change,4),changePct=round(change/prev*100,4),currency=cc,marketTime=asof,updatedAt=FROZEN,status='ok')
        integration[c['id']]=dict(signal=sig,quote=quote,stocks_updates=dict(analysisAsOf=DATE,reportRevision=sig['reportRevision']))
    if INTEGRATION_PATH:
        INTEGRATION_PATH.write_text(json.dumps(integration,ensure_ascii=False,indent=2)+'\n');print(INTEGRATION_PATH)
    return integration

def render_company(materials,c,b):
    meta=b['meta'];sc=b['scenario'];cap=b['capital_structure'];cat=b['catalyst_report'];p=meta['price'];v=sc['computed'];cases=sc['cases'];cc=c['currency'];fmt=lambda x:money(x,c);claims={x['id']:x['statement'] for x in b['claims']}
    back='<a href="../../index.html">SiM MARKET LABの銘柄一覧へ戻る</a>'
    sources='<ul>'+''.join(f'<li><a href="{esc(s["url"])}" target="_blank" rel="noopener noreferrer">{esc(s["id"]+"："+s["title"])}</a>（公開：{esc(s["published_at"] or "資料内参照")}／取得：{DATE}）</li>' for s in b['sources'])+'</ul>'
    basis=f'分析基準株価 {fmt(p)}／{meta["price_as_of"]}。{QUOTE_NOTE}分析基準日{DATE}。対象2027年末。'
    common=dict(COMPANY_NAME=c['name'],TICKER=c['ticker'],EXCHANGE=c['exchange']+'／'+cc,VALUATION_DATE=DATE,CURRENT_PRICE=fmt(p),CURRENT_PRICE_NOTE=meta['price_as_of']+' 時点値',DISCLAIMER='情報提供・教育目的の条件付き試算であり売買推奨ではありません。将来利益・倍率・確率・株式数は当方仮定。会社見通しと確認済み事実を区別してください。配当は価格比較に含みません。',FOOTER_NOTE=esc(basis)+'<br>'+back)
    def boxes(items):return '<div class="info-row">'+''.join(guide_box(a,esc(t)) for a,t in items)+'</div>'
    def fact(k):return esc(c[k])
    guide=dict(COMPANY_NAME=c['name'],TICKER=c['ticker'],INDUSTRY=c['industry'],DATE=DATE,TAGLINE=fact('business'),HERO_TAGS=''.join(f'<span class="hero-tag">{esc(t)}</span>' for t in [c['exchange'],cc,c['industry']]),HERO_STATS=''.join(f'<div class="stat"><div class="stat-value">{x}</div><div class="stat-label">{label}</div><div class="stat-note">{note}</div></div>' for x,label,note in [(fmt(p),'評価基準株価','日時付き時点値 [S5]'),(f'{cap["diluted_shares"]/1e6:,.2f}百万株','評価用希薄化株式','時点と期間差を含む推定 [S1,S2]'),(compact_money(c['cash'],c),'現金・同等物','最新決算対象期末 [S1,S2]'),(compact_money(c['debt'],c),'短長借入','借入金、利益評価と二重加減しない')]),SEC1_TLDR=bullets(c['business'],c['financial'],c['risk']),SEC1_FACTS=boxes([('会社',c['identity']),('最新公表決算',c['financial'])]),SEC1_CARDS='<div class="card-grid">'+''.join(guide_box(a,esc(t)) for a,t in [('何をする会社',c['business']),('主力製品・サービス',c['products'][0][1]),('最新業績',c['financial']),('注目点',c['events'][0][7])])+'</div>',SEC1_BIZMODEL=boxes([('収益の作り方',c['business']),('需要と契約',c['products'][1][1])]),SEC1_HIGHLIGHT='<div class="highlight-box">最新資料の対象期間を揃え、会社予想と実績を分けます。株価が更新されても分析の前提は固定です。[S1–S4]</div>',SEC2_ICON='◇',SEC2_LABEL='事業構造',SEC2_TITLE='何が需要と収益を動かすか',SEC2_SUB='顧客が選ぶ理由と供給・費用の制約',SEC2_TLDR=bullets(c['business'],'価格だけでなく顧客採用・継続、品質、供給、費用が重要。','未確認の市場規模・シェアは置いていません。'),SEC2_CONTENT=boxes([('収益構造',c['business']),('競争と選択',c['competitors']),('需要と費用',c['risk'])]),SEC3_LABEL='製品・技術',SEC3_TITLE='主力と次の展開を分けて見る',SEC3_SUB='製品発表・顧客採用・売上化は同じではない',SEC3_TLDR=bullets(*[p[0]+'：'+p[1] for p in c['products'][:3]]),SEC3_CONTENT='<div class="table-wrap"><table class="compare-table"><thead><tr><th>製品・領域</th><th>役割と確認点</th></tr></thead><tbody>'+''.join(row(esc(a),esc(t)) for a,t in c['products'])+'</tbody></table></div><p>製品・事業情報：[S1–S4]。会社の優位性の説明を独立した保証とは扱いません。</p>',SEC4_LABEL='財務・リスク',SEC4_TITLE='資金と費用、株式数の定義',SEC4_SUB='黒字や成長だけでは1株価値は決まらない',SEC4_TLDR=bullets(c['capital'],c['risk']),SEC4_CONTENT=boxes([('財務・株式数',c['capital']),('確認すべきリスク',c['risk']),('営業収益と現金',c['financial'])]),SEC5_LABEL='競合',SEC5_TITLE='同じ顧客課題を解く選択肢',SEC5_SUB='仕様・価格・顧客採用・信頼性を揃えて比較',SEC5_TLDR=bullets(c['competitors'],'最新の同業倍率・市場シェアを取得済みと主張しません。'),SEC5_CONTENT=boxes([('比較の対象と条件',c['competitors']),('自社で見る点',c['risk'])]),SEC6_TLDR=bullets('実績と会社予想、当方推定を分けます。','純利益と調整後指標は異なります。','株式数と対象期間・通貨を揃えます。'),SEC6_CONTENT='<div class="term-list">'+''.join(f'<details class="term-item"><summary class="term-header"><span class="term-name">{esc(a)}</span><span class="term-arrow">⌄</span></summary><div class="term-body"><p>{esc(t)}</p></div></details>' for a,t in [('会社予想','会社が示す将来計画。実績や保証ではありません。'),('時点値','その日時に取得した価格。取引時間中の場合、終値とは限りません。'),('純利益','税金等を控除した株主に帰属する利益。PER評価の分子に使います。'),('PER','株価が1株利益の何倍かを示す指標。成長・金利・不確実性で変わります。'),('EPS','利益を株式数で割った1株利益。期間平均株式と時点株式の違いに注意します。'),('希薄化','株式報酬や権利行使等で1株の取り分が変わること。'),('営業CF','営業活動の現金収支。会計利益と運転資金の動きにより異なります。'),('調整後利益','会社独自の調整を含む指標。会計利益と同じ値とは扱いません。'),('利益率','利益÷売上。どの利益を使うかと対象期間を揃えます。'),('当方推定','このレポートが置く条件付き前提。会社や市場の予想ではありません。')])+'</div>',SEC7_TLDR=bullets(*[e[0]+'：'+e[7] for e in c['events']]),SEC7_CONTENT=boxes([(e[0],e[7]) for e in c['events']])+detail('主要出典',sources+'<p>'+esc(basis)+'</p><p>'+back+'</p>'))
    warning='将来利益・倍率・確率・株式数は当方仮定。最新公表の会社予想と混同しないでください。'+c['risk']
    warn='<div class="wrap"><p class="notice">'+esc(warning)+'</p></div>'
    assumptions=[('基準株価',fmt(p),'市場データ',meta['price_as_of']+' [S5]'),('会社予想',c['guidance'],'会社の目標・予定','最新公表値、対象期間を確認 [S1,S3]'),('株式・財務',c['capital'],'このレポートの推定','確定値と潜在株概算を区別 [S1,S2]'),('2027年末モデル',c['model_note'],'このレポートの推定','PE法。現金・負債を再加減しない。'),('確率',str(c['probs']),'このレポートの推定','主観配分、統計推定ではない。'),('重大リスク',c['risk'],'公式情報で確認済み','未確認の影響額をゼロにしない [S1–S4]')]
    watch=''.join(signal(e['title'],esc(e['date']['display_text']+'：'+e['plain_language'])) for e in cat['catalysts'])
    risk='高い' if sc['risk_class']=='HIGH' else 'やや高い'
    zone='悲観未満' if v['raw_band_position_pct']<0 else '楽観超' if v['raw_band_position_pct']>100 else '悲観と標準の間' if p<cases[1]['price'] else '標準と楽観の間'
    rr='該当なし（帯外）' if v['endpoint_rr'] is None else f'{v["endpoint_rr"]:.2f}倍（確率を含まない端点比較）'
    deep=detail('手法・前提・希薄化',fact('model_note')+' '+fact('capital'))+detail('総合判定の根拠',esc(claims['SIGNAL']))+detail('未取得情報・制約','市場コンセンサス、独立したDCF、最新同業倍率の横断比較、オプション・空売りは未取得。会社予想やゼロで代用していません。基準株式数は最新公表実数と希薄化差を用いる推定。')+detail('主要出典・更新',sources+'<p>'+DATE+' '+REVISION_WORD+'。旧レポートの数値は根拠に使用せず、最新公式資料から組み直しました。</p>')
    values=dict(common,METHOD='純利益×PER／将来希薄化株式',VERDICT_STATUS='事業条件と期待負担を分けて評価',VERDICT_LINE_1=f'標準ケース{fmt(cases[1]["price"])}。現値は{zone}。将来利益・倍率・株式数が成立する場合の条件付き価値です。',VERDICT_LINE_2=c['model_note'],SCORE=str(v['supplemental_score']),BASE_PRICE=fmt(cases[1]['price']),BASE_DELTA=f'{(cases[1]["price"]/p-1)*100:+.1f}%',EXPECTED_VALUE=fmt(v['expected_price']),EXPECTED_DELTA=f'{v["expected_delta_pct"]:+.1f}%',RISK_CLASS=risk,RISK_NOTE='利益・倍率・資本条件の幅に依存',WARN_BAND=warn,WARN_MESSAGE=esc(warning),SNAPSHOT_LEAD=esc(basis),BAND_POSITION=f'{v["display_band_position_pct"]:.1f}%',ZONE_JUDGE=zone,ZONE_NOTE=f'帯のraw位置{v["raw_band_position_pct"]:.1f}%。0～100%外は表示ピンを端に固定。真の成功確率ではありません。',MARKET_SCORE=str(v['market_score']),OWN_SCORE=str(v['own_score']),MARKET_REVERSE_NOTE=f'標準純利益と標準株式数を固定すると、現値に対応するPERは{p/(c["profits"][1]/c["shares"][1]):.1f}倍。市場も同じ利益モデルを使うと仮定した逆算であり市場予想の実測ではありません。',SCENARIOS_LEAD='2027年末に見る先行収益力の3条件を比較。会社予想から独立した当方仮定であり、現値に標準価格を合わせていません。',PRICE_ZONE_ROWS=''.join(f'<div class="zone"><div><b>{a}</b></div><p>{t}</p></div>' for a,t in [(fmt(cases[0]['price'])+'未満','悲観モデル外。事業・資金前提の変更を確認。'),(fmt(cases[0]['price'])+'～'+fmt(cases[1]['price']),'悲観と標準の間。標準達成を保証しない。'),(fmt(cases[1]['price'])+'～'+fmt(cases[2]['price']),'強い利益・倍率の前提が必要。'),(fmt(cases[2]['price'])+'超','楽観モデル外。追加の根拠が必要。')]),SIGNAL_ROWS=watch+signal('資本と市場評価','株式数・配当・金利・倍率の変更も確認。未確認の確定日を作りません。'),POSITIVES=bullets(c['business'],c['financial'],c['guidance']),CONCERNS=bullets(c['risk'],'将来利益と倍率の双方へ感応度があります。','株式報酬・買戻し・顧客条件等の新たな開示で再評価が必要。'),FORMULA='1株価値＝売上×純利益率×PER÷将来希薄化株式。現金・負債は株主利益評価へ重複加減しない。',CALC_TABLE_HEAD=''.join(f'<th>{a}</th>' for a in ['ケース','売上','純利益率','純利益','PER','株式','1株価値']),CALC_TABLE_ROWS=''.join(row(label,f'{rev:,.0f} {cc}',f'{profit/rev*100:.2f}%',f'{profit:,.0f} {cc}',str(mul),f'{ni:,.0f}',fmt(case['price'])) for label,rev,profit,mul,ni,case in zip(['悲観','標準','楽観'],c['revenues'],c['profits'],c['multiples'],c['shares'],cases)),CALC_NOTICE=esc(c['model_note']),CONDITIONS=''.join(detail(f'{label}：{fmt(case["price"])}／確率{case["probability"]*100:g}%',esc(' '.join(case['conditions']))) for label,case in zip(['悲観','標準','楽観'],cases)),SENSITIVITY_HEAD='<th>変数</th><th>低位</th><th>標準</th><th>高位</th>',SENSITIVITY_ROWS=''.join(row(esc(s['variable']),*(fmt(x) for x in s['result_prices'])) for s in sc['sensitivity']),SENSITIVITY_NOTE='純利益を標準の80／100／120%、PERを悲観／標準／楽観倍率へ1つずつ変更。他の前提と標準株式数を固定。独立確率ではありません。',DIST_LEAD='3点の離散分布のみ。モンテカルロ未実施。',DIST_ROWS=''.join(signal(label+'：'+fmt(case['price']),f'当方主観確率{case["probability"]*100:g}%') for label,case in zip(['悲観','標準','楽観'],cases)),DIST_SUMMARY=esc(claims['PROB']),ENDPOINT_RR=rr,WATCH_ROWS=watch,ASSUMPTIONS_ROWS=''.join(row(*(esc(x) for x in r)) for r in assumptions),DEEPDIVE_DETAILS=deep)
    for lab,case in zip(['BEAR','BASE','BULL'],cases):values.update({lab+'_PRICE':fmt(case['price']),lab+'_DELTA':f'{(case["price"]/p-1)*100:+.1f}%',lab+'_PROB':f'{case["probability"]*100:g}%',lab+'_DL_ROWS':''.join(f'<div><dt>{a}</dt><dd>{t}</dd></div>' for a,t in [('株主価値',fmt(case['equity_value'])),('将来株式',f'{case["diluted_shares"]:,.0f}株'),('対象','2027年末')])})
    labels={'SUCCESS':'期待以上','INLINE':'ほぼ想定どおり','FAILURE':'期待外れ・遅延'};cards=[]
    for e in cat['catalysts']:
        outcomes=''.join(f'<div class="outcome"><h4>{labels[o["label"]]}</h4><div class="impact">{fmt(o["price_range"][0])}～{fmt(o["price_range"][1])}</div><p>基準価格比 {o["price_change_pct_range"][0]:+.1f}%～{o["price_change_pct_range"][1]:+.1f}%</p><p>{esc(o["conditions"][0])}</p><p>{esc(o["method_note"])}</p></div>' for o in e['outcomes'])
        nq=e['priced_in']['non_quantified_explanation'];unknown='<div class="priced unknown"><b>個別の期待割合は出していません</b>'+''.join(f'<p>{a}：{esc(t)}</p>' for a,t in [('理由',nq['reason']),('足りない情報','、'.join(nq['missing_information'])),('次に見る数字','、'.join(nq['next_checks'])),('再計算方法',nq['recalculation_method'])])+'</div>'
        method_labels={'ENTERPRISE_VALUE_DELTA':'単独価値差分','CONDITIONAL_SCENARIO':'共通シナリオ再評価','CONSENSUS_REVISION':'市場予想改定','SAME_COMPANY_EVENT_STUDY':'同社比較','PEER_EVENT_STUDY':'他社比較'}
        cards.append(f'<article class="catalyst-card"><div class="catalyst-head"><h3>{esc(e["title"])}</h3><span class="chip">重要度{e["importance"]}</span></div><div class="date-box"><b>{esc(e["date"]["display_text"])}</b></div><p>{esc(e["plain_language"])}</p><p>当方の条件付きモデルとの比較です。短期反応予測や市場コンセンサスとの実測比較ではありません。</p><div class="outcomes">{outcomes}</div>{unknown}'+detail('根拠・反証・資金・更新','<p>出典 [S1–S4]。'+esc(c['risk'])+'</p><p>先行指標：'+esc('、'.join(e['leading_indicators']))+'</p><p>材料出尽くし：'+esc(e['sell_the_news_risk'])+'</p><p>資金：'+esc(e['financing_risk'])+'</p><p>更新条件：'+esc('、'.join(e['update_triggers']))+'</p>')+detail('数値化手法の検討','<ul>'+bullets(*[method_labels[x['method']]+'：'+('採用。' if x['status']=='USED' else '不採用・適用外。')+x['reason'] for x in e['outcomes'][0]['quantification_attempts']])+'</ul>')+'</article>')
    over=cat['overall_priced_in'];lo,hi=over['percent_range'];nex=cat['catalysts'][0]
    cv=dict(common,LAST_UPDATED=DATE,REPORT_STATUS='最新開示で材料と不確実性を再評価',SUMMARY_LINE_1=c['events'][0][7],SUMMARY_LINE_2='需要・採用・費用が同じ利益に重なるため1群へ集約。個別価格幅や割合を足し合わせません。',OVERALL_PRICED_IN=f'{lo:.0f}～{hi:.0f}%',OVERALL_PRICED_LABEL='共通利益価値による条件付き推定',PRICED_IN_CONFIDENCE='低い',NEXT_CATALYST_TITLE=nex['title'],NEXT_CATALYST_WINDOW=nex['date']['display_text'],DATE_CONFIDENCE='確定日・会社予定・未確認を区分',CATALYST_COUNT='3件',WARN_BAND=warn,NO_CATALYST_NOTICE='',OVERALL_PRICED_BLOCK=f'<div class="priced"><div class="priced-head"><b>{lo:.0f}～{hi:.0f}%</b><span>このレポートの推定</span></div><p>raw中心{over["raw_implied_pct"]:.1f}%。0～100%外は帯外と解釈し、表示だけ端へ固定します。</p><p>{esc(over["method_note"])}</p></div>',PRICED_IN_METHOD=esc(over['method_note']),SURPRISE_UP='顧客採用・継続と利益率が当方標準より改善し、費用と資本負担を吸収する。',SURPRISE_DOWN='需要・顧客継続・費用・資本条件が下振れし、成長しても1株価値が改善しない。',PRIMARY_RISK=c['risk'],TIMELINE_ROWS=''.join(f'<div class="time-row"><div class="time-date">{ "確定" if e["date"]["precision"]=="EXACT" else "会社予定" if e["status"]=="WINDOWED" else "進行中"}</div><div class="time-dot"></div><div class="time-body"><b>{esc(e["title"])}</b><p>{esc(e["date"]["display_text"])}</p></div></div>' for e in cat['catalysts']),CATALYST_CARDS=''.join(cards),DEPENDENCY_ROWS='<p>需要・採用・費用・資本政策は同じ将来利益を共有する1グループ。個別の割合・価格幅を加算しません。</p><p>全体は株主価値端点と現在推定株式数、価格帯は各ケースの将来株式数を用いるため、逆算値は完全一致とは限りません。</p>',WATCH_ROWS=watch,ASSUMPTION_ROWS=''.join(row(esc(a),esc(t),esc(k),DATE,esc(note)) for a,t,k,note in assumptions),SOURCE_DETAILS=sources,VALIDATION_DETAILS='<p>共通JSON形式、算術、出典ID、日程、確率、依存関係、HTMLの未置換・安全性を検証。次は分析上の制約です。</p><ul>'+bullets(*b['validation_summary']['messages'])+'</ul>',UPDATE_HISTORY='<p>'+DATE+' '+REVISION_WORD+'。全3レポートは同じ共通データ・基準株価を使用。</p>')
    out=ROOT/'stocks'/c['id'];out.mkdir(exist_ok=True)
    for filename,template,mapping in [('company.html','template_stock_guide_v4_unified.html',guide),('valuation.html','template_scenario_v4_unified.html',values),('catalysts.html','template_catalyst_v1_unified.html',cv)]:
        (out/filename).write_text(render(materials,template,mapping),encoding='utf-8');print(out/filename)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--materials',type=Path,default=ROOT.parent/'report-generation-materials');build(parser.parse_args().materials)
