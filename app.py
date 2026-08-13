import os
import re
import uuid
from datetime import datetime
from flask import Flask, request, jsonify, send_file, send_from_directory
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

app = Flask(__name__, static_folder="static")

# 日本語フォント登録（ReportLab内蔵CIDフォント）
pdfmetrics.registerFont(UnicodeCIDFont("HeiseiKakuGo-W5"))
JP = "HeiseiKakuGo-W5"

COMPANY = {
    "name": "株式会社 SUGIMOTOYA",
    "ceo": "杉本 直樹",
    "address": "〒192-0014 東京都八王子市みつい台2-2-8",
    "tel": "TEL 042-649-7565",
    "fax": "FAX 042-649-7566",
    "mobile": "携帯 090-4133-6276",
    "email1": "info@sugimotoya-co.jp",
    "email2": "n.sugimoto@sugimotoya-co.jp",
    "website": "sugimotoya-rehome.com",
    "license": "東京都知事 許可(般-3)第152475号 内外装リフォーム工事一式",
    "logo_path": os.path.join(os.path.dirname(__file__), "assets", "logo.jpg"),
}

# ============================================================
# SUGIMOTOYA 標準単価表 + 市場調査価格（相場）
# market_low / market_high : 市場調査による相場の下限・上限
# ============================================================
PRICE_ITEMS = {
    # ── キッチン工事
    "K-01": {"category": "キッチン", "desc": "システムキッチン I型 2400mm",        "unit": "式",  "unit_price": 380000, "market_low": 300000, "market_high": 500000},
    "K-02": {"category": "キッチン", "desc": "システムキッチン I型 2550mm",        "unit": "式",  "unit_price": 450000, "market_low": 350000, "market_high": 600000},
    "K-03": {"category": "キッチン", "desc": "システムキッチン L型",               "unit": "式",  "unit_price": 580000, "market_low": 450000, "market_high": 750000},
    "K-04": {"category": "キッチン", "desc": "給排水取替工事",                     "unit": "式",  "unit_price":  80000, "market_low":  60000, "market_high": 120000},
    "K-05": {"category": "キッチン", "desc": "食洗機取付工事",                     "unit": "式",  "unit_price":  45000, "market_low":  30000, "market_high":  70000},
    "K-06": {"category": "キッチン", "desc": "換気扇取替工事（レンジフード）",      "unit": "式",  "unit_price":  35000, "market_low":  25000, "market_high":  60000},
    # ── 浴室工事
    "B-01": {"category": "浴室",    "desc": "ユニットバス 1216サイズ",             "unit": "式",  "unit_price": 600000, "market_low": 500000, "market_high": 800000},
    "B-02": {"category": "浴室",    "desc": "ユニットバス 1317サイズ",             "unit": "式",  "unit_price": 720000, "market_low": 600000, "market_high": 950000},
    "B-03": {"category": "浴室",    "desc": "ユニットバス 1616サイズ（広め）",     "unit": "式",  "unit_price": 850000, "market_low": 700000, "market_high":1100000},
    "B-04": {"category": "浴室",    "desc": "浴室換気乾燥暖房機取付",             "unit": "式",  "unit_price":  85000, "market_low":  60000, "market_high": 120000},
    "B-05": {"category": "浴室",    "desc": "浴室タイル補修工事",                  "unit": "㎡",  "unit_price":  15000, "market_low":  10000, "market_high":  25000},
    # ── トイレ工事
    "T-01": {"category": "トイレ",  "desc": "便器交換（温水洗浄便座付）",          "unit": "式",  "unit_price": 120000, "market_low":  90000, "market_high": 180000},
    "T-02": {"category": "トイレ",  "desc": "節水型トイレ一体型取替",              "unit": "式",  "unit_price": 150000, "market_low": 120000, "market_high": 220000},
    "T-03": {"category": "トイレ",  "desc": "トイレ内装工事一式",                  "unit": "式",  "unit_price":  80000, "market_low":  50000, "market_high": 120000},
    "T-04": {"category": "トイレ",  "desc": "タンクレストイレ取替",                "unit": "式",  "unit_price": 200000, "market_low": 160000, "market_high": 280000},
    # ── 洗面工事
    "W-01": {"category": "洗面",    "desc": "洗面化粧台交換（W=750）",             "unit": "式",  "unit_price":  90000, "market_low":  70000, "market_high": 130000},
    "W-02": {"category": "洗面",    "desc": "洗面化粧台交換（W=900）",             "unit": "式",  "unit_price": 120000, "market_low":  90000, "market_high": 170000},
    "W-03": {"category": "洗面",    "desc": "洗面化粧台交換（W=1200）三面鏡",     "unit": "式",  "unit_price": 160000, "market_low": 120000, "market_high": 220000},
    # ── 内装工事
    "I-01": {"category": "内装",    "desc": "壁クロス張替工事",                    "unit": "㎡",  "unit_price":   1500, "market_low":   1000, "market_high":   2500},
    "I-02": {"category": "内装",    "desc": "天井クロス張替工事",                  "unit": "㎡",  "unit_price":   1800, "market_low":   1200, "market_high":   3000},
    "I-03": {"category": "内装",    "desc": "フローリング張替工事",                "unit": "㎡",  "unit_price":   8000, "market_low":   6000, "market_high":  15000},
    "I-04": {"category": "内装",    "desc": "フローリング重ね貼り工事",            "unit": "㎡",  "unit_price":   5500, "market_low":   4000, "market_high":   9000},
    "I-05": {"category": "内装",    "desc": "畳表替え",                            "unit": "帖",  "unit_price":   6000, "market_low":   4000, "market_high":  10000},
    "I-06": {"category": "内装",    "desc": "畳新規交換（新畳）",                  "unit": "帖",  "unit_price":  15000, "market_low":  12000, "market_high":  25000},
    "I-07": {"category": "内装",    "desc": "間仕切り解体工事",                    "unit": "㎡",  "unit_price":  12000, "market_low":   8000, "market_high":  20000},
    # ── 外装工事
    "E-01": {"category": "外装",    "desc": "外壁塗装工事（シリコン）",            "unit": "㎡",  "unit_price":   3500, "market_low":   2500, "market_high":   6000},
    "E-02": {"category": "外装",    "desc": "屋根塗装工事（シリコン）",            "unit": "㎡",  "unit_price":   4000, "market_low":   3000, "market_high":   7000},
    "E-03": {"category": "外装",    "desc": "外壁サイディング張替工事",            "unit": "㎡",  "unit_price":  12000, "market_low":   9000, "market_high":  20000},
    "E-04": {"category": "外装",    "desc": "雨樋取替工事",                        "unit": "m",   "unit_price":   5000, "market_low":   3500, "market_high":   8000},
    "E-05": {"category": "外装",    "desc": "ベランダ防水工事（ウレタン）",        "unit": "㎡",  "unit_price":   6500, "market_low":   4500, "market_high":  10000},
    # ── 電気工事
    "L-01": {"category": "電気",    "desc": "LED照明器具交換",                     "unit": "箇所","unit_price":  15000, "market_low":  10000, "market_high":  25000},
    "L-02": {"category": "電気",    "desc": "コンセント増設工事",                  "unit": "箇所","unit_price":  20000, "market_low":  15000, "market_high":  35000},
    "L-03": {"category": "電気",    "desc": "分電盤取替工事",                      "unit": "式",  "unit_price":  80000, "market_low":  60000, "market_high": 120000},
    "L-04": {"category": "電気",    "desc": "エアコン取付工事",                    "unit": "台",  "unit_price":  25000, "market_low":  15000, "market_high":  40000},
    # ── 諸経費
    "M-01": {"category": "諸経費",  "desc": "廃材処分費",                          "unit": "式",  "unit_price":  30000, "market_low":  20000, "market_high":  50000},
    "M-02": {"category": "諸経費",  "desc": "養生費",                              "unit": "式",  "unit_price":  20000, "market_low":  15000, "market_high":  35000},
    "M-03": {"category": "諸経費",  "desc": "諸経費（現場管理費）",                "unit": "式",  "unit_price":  50000, "market_low":  30000, "market_high":  80000},
    "M-04": {"category": "諸経費",  "desc": "仮設工事費（足場）",                  "unit": "式",  "unit_price": 150000, "market_low": 100000, "market_high": 250000},
}

# 音声キーワード → 品目コード（長い語を先に定義してより正確にマッチ）
VOICE_KEYWORDS = [
    ("L型キッチン",        "K-03"), ("システムキッチン2550", "K-02"), ("システムキッチン2400", "K-01"),
    ("システムキッチン",   "K-02"), ("レンジフード",         "K-06"), ("換気扇交換",           "K-06"),
    ("食洗機",             "K-05"), ("給排水",               "K-04"), ("キッチン交換",         "K-02"),
    ("キッチン",           "K-02"),
    ("ユニットバス1616",   "B-03"), ("ユニットバス1317",     "B-02"), ("ユニットバス1216",     "B-01"),
    ("ユニットバス",       "B-01"), ("浴室換気",             "B-04"), ("タイル補修",           "B-05"),
    ("浴室",               "B-01"), ("バスルーム",           "B-01"), ("お風呂",               "B-01"),
    ("タンクレストイレ",   "T-04"), ("節水トイレ",           "T-02"), ("温水洗浄便座",         "T-01"),
    ("便器交換",           "T-01"), ("トイレ内装",           "T-03"), ("トイレ",               "T-01"),
    ("洗面化粧台1200",     "W-03"), ("洗面化粧台900",        "W-02"), ("洗面化粧台750",        "W-01"),
    ("洗面化粧台",         "W-01"), ("洗面台",               "W-01"), ("洗面",                 "W-01"),
    ("天井クロス",         "I-02"), ("壁クロス",             "I-01"), ("クロス張替",           "I-01"),
    ("クロス",             "I-01"), ("壁紙",                 "I-01"),
    ("フローリング重ね貼り","I-04"),("フローリング張替",     "I-03"), ("フローリング",         "I-03"),
    ("床材",               "I-03"), ("新畳",                 "I-06"), ("畳表替",               "I-05"),
    ("畳",                 "I-05"), ("間仕切り",             "I-07"),
    ("外壁塗装",           "E-01"), ("屋根塗装",             "E-02"), ("サイディング",         "E-03"),
    ("雨樋",               "E-04"), ("ベランダ防水",         "E-05"), ("防水工事",             "E-05"),
    ("外壁",               "E-01"), ("屋根",                 "E-02"),
    ("LED照明",            "L-01"), ("照明交換",             "L-01"), ("照明",                 "L-01"),
    ("コンセント",         "L-02"), ("分電盤",               "L-03"), ("エアコン取付",         "L-04"),
    ("エアコン",           "L-04"),
    ("廃材",               "M-01"), ("養生",                 "M-02"), ("諸経費",               "M-03"),
    ("足場",               "M-04"), ("仮設",                 "M-04"), ("換気扇",               "K-06"),
]

# インメモリストレージ（デモ用）
customers: dict = {}
payments: dict = {}


# ── PDF ヘルパー ────────────────────────────────────────────────────

def _header_footer(c, title: str):
    W, H = A4
    c.setFillColorRGB(0.12, 0.32, 0.60)
    c.rect(0, H - 36, W, 36, stroke=0, fill=1)
    try:
        c.drawImage(COMPANY["logo_path"], 10, H - 32, width=50, height=18, mask="auto")
    except Exception:
        pass
    c.setFillColor(colors.white)
    c.setFont(JP, 13)
    c.drawString(68, H - 22, COMPANY["name"])
    c.setFont(JP, 9)
    c.drawRightString(W - 15, H - 22, title)
    c.setFillColor(colors.black)
    c.setFillColorRGB(0.93, 0.93, 0.93)
    c.rect(0, 0, W, 20, stroke=0, fill=1)
    c.setFillColor(colors.black)
    c.setFont(JP, 6.5)
    footer = (f"{COMPANY['address']}  {COMPANY['tel']}  {COMPANY['fax']}  "
              f"{COMPANY['mobile']}  {COMPANY['website']}")
    c.drawString(12, 6, footer)


def _section_title(c, y: float, text: str) -> float:
    W, _ = A4
    c.setFillColorRGB(0.12, 0.32, 0.60)
    c.setFont(JP, 15)
    c.drawString(28, y, text)
    c.setLineWidth(2)
    c.setStrokeColorRGB(0.12, 0.32, 0.60)
    c.line(28, y - 4, W - 28, y - 4)
    c.setLineWidth(0.5)
    c.setStrokeColor(colors.black)
    c.setFillColor(colors.black)
    return y - 24


# ── 音声パース ──────────────────────────────────────────────────────

def _extract_qty(transcript: str, keyword: str) -> int:
    """キーワード周辺のテキストから数量を抽出する。
    単位語（平米/帖/台/箇所 等）が付いた数字のみを対象とし、
    型番的な数字（1216 等）を誤って数量にしない。"""
    idx = transcript.find(keyword)
    if idx < 0:
        return 1
    after  = transcript[idx + len(keyword): idx + len(keyword) + 30]
    before = transcript[max(0, idx - 25): idx]
    # "after" は 単位語 が必須（素の数字だけは型番誤認を防ぐため拾わない）
    unit_req = r"(?:平米|㎡|帖|畳|個|台|式|箇所|か所|ヵ所|m|本|枚|か所)"
    m = re.search(rf"(\d+(?:\.\d+)?)\s*{unit_req}", after)
    if m:
        return max(1, int(float(m.group(1))))
    # "before" は 単位語省略可・数字のみでもOK
    unit_opt = r"(?:平米|㎡|帖|畳|個|台|式|箇所|か所|ヵ所|m|本|枚)?"
    m = re.search(rf"(\d+(?:\.\d+)?)\s*{unit_opt}\s*(?:の)?$", before)
    if m:
        return max(1, int(float(m.group(1))))
    return 1


# ── API ────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/api/price-items", methods=["GET"])
def get_price_items():
    return jsonify(PRICE_ITEMS)


@app.route("/api/voice/parse", methods=["POST"])
def voice_parse():
    """音声テキストから工事品目を抽出して返す"""
    data = request.json or {}
    transcript: str = data.get("transcript", "")
    found = []
    used_codes: set = set()
    for keyword, code in VOICE_KEYWORDS:
        if keyword in transcript and code not in used_codes:
            qty = _extract_qty(transcript, keyword)
            found.append({"code": code, "qty": qty})
            used_codes.add(code)
    return jsonify({"items": found, "transcript": transcript})


@app.route("/api/estimate/generate", methods=["POST"])
def estimate_generate():
    data = request.json or {}
    tax_rate = float(data.get("tax_rate", 0.10))
    lines, subtotal = [], 0
    for item in data.get("lines", []):
        code = item.get("code")
        if code not in PRICE_ITEMS:
            continue
        pi = PRICE_ITEMS[code]
        qty = float(item.get("qty", 1))
        unit_price = int(item.get("unit_price", pi["unit_price"]))
        line_total = int(unit_price * qty)
        subtotal += line_total
        lines.append({
            "code": code, "category": pi["category"], "desc": pi["desc"],
            "unit": pi["unit"], "qty": qty, "unit_price": unit_price,
            "line_total": line_total,
            "market_low": pi["market_low"], "market_high": pi["market_high"],
        })
    tax = int(subtotal * tax_rate)
    return jsonify({"lines": lines, "subtotal": subtotal,
                    "tax": tax, "total": subtotal + tax, "tax_rate": tax_rate})


@app.route("/api/estimate/pdf", methods=["POST"])
def estimate_pdf():
    data = request.json or {}
    customer_name    = data.get("customer_name", "お客様")
    customer_address = data.get("customer_address", "")
    estimate_date    = data.get("date", datetime.now().strftime("%Y年%m月%d日"))
    estimate_no      = data.get("estimate_no", f"EST-{datetime.now().strftime('%Y%m%d%H%M')}")
    valid_days       = int(data.get("valid_days", 30))
    lines            = data.get("lines", [])
    subtotal         = int(data.get("subtotal", 0))
    tax              = int(data.get("tax", 0))
    total            = int(data.get("total", 0))
    tax_rate         = float(data.get("tax_rate", 0.10))

    buf = BytesIO()
    c   = canvas.Canvas(buf, pagesize=A4)
    W, H = A4

    _header_footer(c, "見積書")
    y = H - 55

    # タイトル
    c.setFillColorRGB(0.12, 0.32, 0.60)
    c.setFont(JP, 22)
    c.drawCentredString(W / 2, y, "見　積　書")
    c.setFillColor(colors.black)
    y -= 32

    # 顧客情報（左）
    c.setFont(JP, 9)
    c.setFillColorRGB(0.45, 0.45, 0.45)
    c.drawString(28, y, "お客様名")
    c.setFillColor(colors.black)
    c.setFont(JP, 13)
    c.drawString(28, y - 16, f"{customer_name} 様")
    if customer_address:
        c.setFont(JP, 9)
        c.setFillColorRGB(0.45, 0.45, 0.45)
        c.drawString(28, y - 34, "ご住所")
        c.setFillColor(colors.black)
        c.setFont(JP, 9)
        c.drawString(68, y - 34, customer_address)

    # 見積情報（右）
    c.setFont(JP, 9)
    c.drawRightString(W - 28, y,      f"見積番号：{estimate_no}")
    c.drawRightString(W - 28, y - 14, f"作成日：{estimate_date}")
    c.drawRightString(W - 28, y - 28, f"有効期限：{valid_days}日間")
    c.drawRightString(W - 28, y - 42, COMPANY["name"])
    c.drawRightString(W - 28, y - 55, f"代表取締役 {COMPANY['ceo']}")
    c.drawRightString(W - 28, y - 68, COMPANY["tel"])
    y -= 82

    # 区切り線
    c.setStrokeColorRGB(0.12, 0.32, 0.60)
    c.setLineWidth(1.5)
    c.line(28, y, W - 28, y)
    c.setLineWidth(0.5)
    c.setStrokeColor(colors.black)
    y -= 14

    # テーブルヘッダー
    c.setFillColorRGB(0.12, 0.32, 0.60)
    c.rect(28, y - 2, W - 56, 18, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont(JP, 8)
    headers = [("コード", 33), ("工事内容", 93), ("単位", 314), ("数量", 350),
               ("単価(円)", 392), ("金額(円)", W - 33)]
    for label, x in headers[:-1]:
        c.drawString(x, y + 2, label)
    c.drawRightString(headers[-1][1], y + 2, headers[-1][0])
    c.setFillColor(colors.black)
    y -= 20

    row_h = 16
    alt = False
    for line in lines:
        if y < 100:
            c.showPage()
            _header_footer(c, "見積書（続き）")
            y = H - 55
        if alt:
            c.setFillColorRGB(0.95, 0.97, 1.0)
            c.rect(28, y - 4, W - 56, row_h, stroke=0, fill=1)
            c.setFillColor(colors.black)
        alt = not alt
        c.setFont(JP, 8)
        c.drawString(33, y, str(line.get("code", "")))
        c.setFont(JP, 9)
        c.drawString(93, y, str(line.get("desc", "")))
        c.setFont(JP, 8)
        c.drawString(317, y, str(line.get("unit", "")))
        c.drawString(353, y, f"{line.get('qty', 1):g}")
        c.drawRightString(W - 68, y, f"{int(line.get('unit_price', 0)):,}")
        c.drawRightString(W - 33, y, f"{int(line.get('line_total', 0)):,}")
        y -= row_h

    c.setStrokeColorRGB(0.6, 0.6, 0.6)
    c.line(28, y, W - 28, y)
    y -= 22

    # 合計ボックス
    bx = W - 232
    c.setStrokeColorRGB(0.12, 0.32, 0.60)
    c.rect(bx, y - 52, 198, 67, stroke=1, fill=0)
    c.setFont(JP, 10)
    c.setFillColor(colors.black)
    c.drawString(bx + 10, y + 6, "小計（税抜）")
    c.drawRightString(bx + 188, y + 6, f"¥{subtotal:,}")
    c.drawString(bx + 10, y - 10, f"消費税（{int(tax_rate * 100)}%）")
    c.drawRightString(bx + 188, y - 10, f"¥{tax:,}")
    c.setStrokeColor(colors.grey)
    c.line(bx + 6, y - 18, bx + 192, y - 18)
    c.setFont(JP, 12)
    c.setFillColorRGB(0.12, 0.32, 0.60)
    c.drawString(bx + 10, y - 36, "合計（税込）")
    c.drawRightString(bx + 188, y - 36, f"¥{total:,}")
    c.setFillColor(colors.black)
    y -= 72

    # 備考
    c.setFont(JP, 8)
    c.setFillColorRGB(0.45, 0.45, 0.45)
    for note in [
        "※ 本見積は上記有効期限内に限り有効です。",
        "※ 工事中に追加作業が発生した場合は別途ご相談いたします。",
        f"※ 許可番号：{COMPANY['license']}",
    ]:
        c.drawString(28, y, note)
        y -= 13
    c.setFillColor(colors.black)

    c.showPage()
    c.save()
    buf.seek(0)
    return send_file(buf, as_attachment=True,
                     download_name=f"{estimate_no}.pdf", mimetype="application/pdf")


@app.route("/api/presentation/pdf", methods=["POST"])
def presentation_pdf():
    info = request.json or {}
    customer = info.get("customer", {
        "name": "お客様", "address": "東京都",
        "date": datetime.now().strftime("%Y/%m/%d"),
    })
    lines    = info.get("lines", [])
    subtotal = int(info.get("subtotal", 0))
    tax      = int(info.get("tax", 0))
    total    = int(info.get("total", 0))

    buf = BytesIO()
    c   = canvas.Canvas(buf, pagesize=A4)
    W, H = A4

    # ── P1: 表紙
    _header_footer(c, "リフォーム提案書")
    c.setFillColorRGB(0.12, 0.32, 0.60)
    c.rect(0, H - 112, W, 76, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont(JP, 24)
    c.drawCentredString(W / 2, H - 82, "リフォーム提案書")
    c.setFont(JP, 11)
    c.drawCentredString(W / 2, H - 102, f"― {customer.get('name', '')} 様 専用プラン ―")
    c.setFillColor(colors.black)
    y = H - 138
    for label, key, x in [("お客様名", "name", 28), ("現場住所", "address", 215), ("日付", "date", 420)]:
        c.setFont(JP, 9)
        c.setFillColorRGB(0.45, 0.45, 0.45)
        c.drawString(x, y, label)
        c.setFillColor(colors.black)
        c.setFont(JP, 12)
        val = customer.get(key, "")
        c.drawString(x, y - 18, f"{val} 様" if key == "name" else val)
    c.setFillColorRGB(0.93, 0.93, 0.93)
    c.rect(28, H - 365, W - 56, 175, stroke=0, fill=1)
    c.setFillColorRGB(0.65, 0.65, 0.65)
    c.setFont(JP, 12)
    c.drawCentredString(W / 2, H - 275, "キービジュアル（完成イメージ・工事前後写真）")
    c.setFillColor(colors.black)
    c.showPage()

    # ── P2: プラン概要
    _header_footer(c, "プラン概要")
    y = H - 55
    y = _section_title(c, y, "提案プラン概要")
    bullets = info.get("bullets") or [l.get("desc", "") for l in lines]
    for b in bullets:
        c.setFillColorRGB(0.12, 0.32, 0.60)
        c.circle(33, y + 3, 2.5, stroke=0, fill=1)
        c.setFillColor(colors.black)
        c.setFont(JP, 10)
        c.drawString(42, y, str(b))
        y -= 20
    c.showPage()

    # ── P3: 価格まとめ
    _header_footer(c, "価格まとめ")
    y = H - 55
    y = _section_title(c, y, "価格まとめ（税抜）")
    c.setFillColorRGB(0.12, 0.32, 0.60)
    c.rect(28, y - 2, W - 56, 18, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont(JP, 9)
    c.drawString(33, y + 2, "工事内容")
    c.drawRightString(W - 33, y + 2, "金額（円）")
    c.setFillColor(colors.black)
    y -= 22
    alt = False
    for line in lines:
        if alt:
            c.setFillColorRGB(0.95, 0.97, 1.0)
            c.rect(28, y - 4, W - 56, 16, stroke=0, fill=1)
            c.setFillColor(colors.black)
        alt = not alt
        c.setFont(JP, 10)
        c.drawString(33, y, str(line.get("desc", "")))
        c.drawRightString(W - 33, y, f"¥{int(line.get('line_total', 0)):,}")
        y -= 18
    y -= 4
    c.setStrokeColorRGB(0.5, 0.5, 0.5)
    c.line(28, y, W - 28, y)
    y -= 16
    c.setFont(JP, 10)
    c.drawString(33, y, "小計（税抜）");           c.drawRightString(W - 33, y, f"¥{subtotal:,}")
    y -= 16
    c.drawString(33, y, "消費税（10%）");          c.drawRightString(W - 33, y, f"¥{tax:,}")
    y -= 4
    c.setStrokeColorRGB(0.12, 0.32, 0.60)
    c.setLineWidth(1.5)
    c.line(28, y, W - 28, y)
    c.setLineWidth(0.5)
    y -= 16
    c.setFont(JP, 13)
    c.setFillColorRGB(0.12, 0.32, 0.60)
    c.drawString(33, y, "合計（税込）")
    c.drawRightString(W - 33, y, f"¥{total:,}")
    c.setFillColor(colors.black)
    c.showPage()

    # ── P4: 会社情報
    _header_footer(c, "会社情報")
    y = H - 55
    y = _section_title(c, y, "会社情報")
    fields = [
        ("会社名",      COMPANY["name"]),
        ("代表取締役",  COMPANY["ceo"]),
        ("許可番号",    COMPANY["license"]),
        ("住所",        COMPANY["address"]),
        ("電話 / FAX",  f"{COMPANY['tel']}  /  {COMPANY['fax']}"),
        ("携帯",        COMPANY["mobile"]),
        ("メール",      f"{COMPANY['email1']}  /  {COMPANY['email2']}"),
        ("ウェブサイト",COMPANY["website"]),
    ]
    for label, value in fields:
        c.setFont(JP, 9)
        c.setFillColorRGB(0.45, 0.45, 0.45)
        c.drawString(28, y, label)
        c.setFillColor(colors.black)
        c.setFont(JP, 11)
        c.drawString(112, y, value)
        y -= 22
    c.showPage()

    c.save()
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="proposal.pdf", mimetype="application/pdf")


# ── 顧客管理 API ────────────────────────────────────────────────────

@app.route("/api/customers", methods=["GET"])
def get_customers():
    return jsonify(list(customers.values()))


@app.route("/api/customers", methods=["POST"])
def create_customer():
    data = request.json or {}
    cid = str(uuid.uuid4())[:8]
    obj = {
        "id": cid,
        "name":       data.get("name", ""),
        "address":    data.get("address", ""),
        "phone":      data.get("phone", ""),
        "email":      data.get("email", ""),
        "notes":      data.get("notes", ""),
        "created_at": datetime.now().strftime("%Y-%m-%d"),
    }
    customers[cid] = obj
    payments[cid]  = []
    return jsonify(obj), 201


@app.route("/api/customers/<cid>", methods=["GET"])
def get_customer(cid):
    if cid not in customers:
        return jsonify({"error": "Not found"}), 404
    return jsonify({**customers[cid], "payments": payments.get(cid, [])})


@app.route("/api/customers/<cid>/payments", methods=["GET"])
def get_payments(cid):
    if cid not in customers:
        return jsonify({"error": "Not found"}), 404
    return jsonify(payments.get(cid, []))


@app.route("/api/customers/<cid>/payments", methods=["POST"])
def add_payment(cid):
    if cid not in customers:
        return jsonify({"error": "Not found"}), 404
    data = request.json or {}
    rec = {
        "id":          str(uuid.uuid4())[:8],
        "date":        data.get("date", datetime.now().strftime("%Y-%m-%d")),
        "description": data.get("description", ""),
        "amount":      int(data.get("amount", 0)),
        "type":        data.get("type", "invoice"),   # invoice=請求 / receipt=入金
        "paid":        bool(data.get("paid", False)),
    }
    payments[cid].append(rec)
    return jsonify(rec), 201


@app.route("/api/customers/<cid>/payments/<pid>", methods=["PUT"])
def update_payment(cid, pid):
    if cid not in customers:
        return jsonify({"error": "Customer not found"}), 404
    for p in payments.get(cid, []):
        if p["id"] == pid:
            data = request.json or {}
            for k in ("date", "description", "amount", "type", "paid"):
                if k in data:
                    p[k] = data[k]
            return jsonify(p)
    return jsonify({"error": "Payment not found"}), 404


@app.route("/static/<path:filename>")
def static_files(filename):
    return send_from_directory(app.static_folder, filename)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
