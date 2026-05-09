"""
LINE Bot Webhook Server
執行方式：python app.py
"""

import os
import sys
import re
import random
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, request, abort, send_file
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    Configuration, ApiClient, MessagingApi,
    ReplyMessageRequest, TextMessage
)
from linebot.v3.webhooks import MessageEvent, TextMessageContent

load_dotenv()

app = Flask(__name__)

configuration = Configuration(access_token=os.environ["LINE_CHANNEL_ACCESS_TOKEN"])
handler       = WebhookHandler(os.environ["LINE_CHANNEL_SECRET"])

# 暫存「等待回饋」的使用者狀態
# key = user_id, value = 等待回饋的事件名稱
waiting_feedback: dict[str, str] = {}


# ── 50 句鼓勵話（記錄成功時隨機挑一句）────────────────────────────────────────
ENCOURAGEMENTS = [
    "你正在把行動變成資料，資料會變成洞見 👏",
    "又累積一筆，離看見自己更近一步！",
    "堅持記錄的人，不是有紀律，是清楚自己在往哪走。",
    "每一筆紀錄都是未來的自己留給現在的線索。",
    "厲害喔，願意反思的人已經贏了 80% 的人。",
    "慢慢來，但一直來。你做得很好。",
    "今天這一筆，是明天判斷的依據。",
    "敢面對數據的人最強。",
    "你剛剛做的事，未來的你會感謝你。",
    "持續就是超能力，你正在長出它。",
    "誠實的紀錄勝過完美的計畫。",
    "多數人連『知道自己在做什麼』都做不到，你做到了。",
    "記下來的那一刻，改變就已經開始了。",
    "不用每天都亮眼，穩定就是最大的亮點。",
    "Good job，今天的數據你來定義。",
    "你正在建造自己的使用說明書 📘",
    "別小看這一筆，累積起來就是趨勢線。",
    "真誠的自我觀察，比任何教練都有用。",
    "沒關係，不完美的資料也比沒資料好 10 倍。",
    "你專注的事會回報你——哪怕是一分鐘。",
    "繼續前進，每一步都算數。",
    "你不是在記錄過去，你在設計未來。",
    "別怕分數低，那代表你誠實。",
    "今天的你又多知道自己一點點。",
    "能量用在對的地方就會回本，你正在找那個對的地方。",
    "厲害，記錄本身就是一種自律的表現。",
    "看見自己重複做什麼，就能看見自己會成為什麼。",
    "穩穩地走，別和別人比速度。",
    "你敢給分數的那一刻就贏了——很多人連面對都不敢。",
    "這一筆將來會成為某個重要決定的根據。",
    "持續到第 30 筆，你會開始看見模式。",
    "紀錄是最便宜的自我投資。",
    "你不是在證明什麼，是在了解什麼。",
    "別忘了，小小的一致性比大大的爆發更重要。",
    "能量有限，把它花在讓你發光的事上。",
    "繼續這樣記下去，未來會很清楚方向。",
    "幫自己拍張快照 📸 ——這就是你今天的狀態。",
    "這份誠實的紀錄本身就是成長。",
    "不用一次就全懂，多一筆就多一分清晰。",
    "你已經比昨天的自己多一筆自我認識了。",
    "Keep going! 你在做的事很有意義。",
    "別急著下結論，繼續觀察就好。",
    "你正在把模糊的感覺變成可分析的資料。",
    "記錄 = 對自己負責。你做到了。",
    "天才是每天多記一筆的那種人（不，我亂說的）😄",
    "不管今天分數如何，願意面對就是進步。",
    "這一筆是種子，時間會讓它長出樹。",
    "好好記，數據不會騙你。",
    "繼續觀察，模式正在浮現。",
    "你值得被自己好好看見。",
]


def _random_encouragement() -> str:
    return random.choice(ENCOURAGEMENTS)


# ── Webhook 入口 ──────────────────────────────────────────────────────────────

@app.route("/webhook", methods=["POST"])
def webhook():
    signature = request.headers.get("X-Line-Signature", "")
    body      = request.get_data(as_text=True)

    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)

    return "OK"


# ── 訊息處理 ──────────────────────────────────────────────────────────────────

@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event: MessageEvent):
    user_id = event.source.user_id
    text    = event.message.text.strip()

    # 明確指令集合（優先於等待狀態）
    CMD_RECORD = {"記錄", "紀錄", "log", "記"}
    CMD_REPORT = {"報告", "分析", "我的潛能", "report"}
    CMD_DASH   = {"圖表", "儀表板", "網頁", "dashboard", "圖"}
    CMD_LIST   = {"列表", "清單", "list", "我的紀錄"}
    CMD_DELETE_MENU = {"刪除", "delete", "修改", "edit"}
    CMD_UNDO   = {"刪除最後", "刪除上一筆", "撤銷", "undo"}
    CMD_RESET  = {"全部刪除", "清空", "重置", "reset"}
    CMD_HELP   = {"說明", "help", "?", "？", "選單"}
    CMD_CANCEL = {"取消", "cancel", "算了"}
    ALL_CMDS   = (CMD_RECORD | CMD_REPORT | CMD_DASH | CMD_LIST |
                  CMD_DELETE_MENU | CMD_UNDO | CMD_RESET |
                  CMD_HELP | CMD_CANCEL)
    # 「刪除 N」、「確認清空」屬於動態指令
    is_delete_n = bool(re.match(r"^(刪除|delete)\s*(\d+)$", text))
    is_confirm_reset = text == "確認清空"

    # 若使用者正在等待輸入但打了其他指令 → 自動跳出等待狀態
    if text in ALL_CMDS or is_delete_n or is_confirm_reset:
        waiting_feedback.pop(user_id, None)

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)

        # 使用者主動記錄 → 進入引導流程
        if text in CMD_RECORD:
            waiting_feedback[user_id] = "__manual__"
            reply = (
                "好！請告訴我你剛做了什麼事？\n\n"
                "空格格式（推薦）：\n"
                "事件 [日期] 時長 表現 熱情 學到什麼\n\n"
                "範例：\n"
                "• 產品會議 90分 4 3 學到如何用數據說服老闆\n"
                "• 讀英文 昨天 45分 4 5 學了10個新單字\n"
                "• 健身 4/20 下午2點到4點 5 4 很充實\n\n"
                "日期可寫：今天、昨天、前天、4/20、4月20日\n"
                "時長可寫：45分、1h、1.5小時、下午2點到5點\n\n"
                "（輸入「取消」可離開記錄模式）"
            )

        # 查看報告 → 產生 Excel 並回傳下載連結
        elif text in CMD_REPORT:
            try:
                reply = _build_excel_report(user_id)
            except Exception as e:
                import traceback
                traceback.print_exc()
                reply = f"產生報告時發生錯誤：\n{type(e).__name__}: {str(e)[:200]}"

        # 網頁 Dashboard
        elif text in CMD_DASH:
            base_url = os.environ.get("PUBLIC_URL", "http://localhost:5000").rstrip("/")
            dash_url = f"{base_url}/dashboard/{user_id}"
            reply = (
                "你的互動式圖表 Dashboard：\n"
                f"{dash_url}\n\n"
                "包含：\n"
                "• 四象限分布 / 時間投入圓餅\n"
                "• 能力vs熱情長條、活動熱力圖\n"
                "• 時長直方圖 / 箱型圖\n"
                "• 累積時序趨勢\n"
                "• 能力×熱情散點矩陣\n"
                "• 完整活動紀錄表"
            )

        # 列出最近紀錄
        elif text in CMD_LIST:
            reply = _list_recent_activities(user_id)

        # 刪除選單
        elif text in CMD_DELETE_MENU:
            reply = (
                "🗑 刪除紀錄\n\n"
                "可用指令：\n"
                "  列表          → 看編號\n"
                "  刪除最後       → 刪掉最新一筆\n"
                "  刪除 3        → 刪掉第 3 筆（用列表編號）\n"
                "  全部刪除       → 清空所有紀錄\n\n"
                "建議先輸入「列表」查看編號再刪除。"
            )

        # 刪除最後一筆
        elif text in CMD_UNDO:
            reply = _delete_last_activity(user_id)

        # 刪除第 N 筆（從最新算起）
        elif is_delete_n:
            m = re.match(r"^(刪除|delete)\s*(\d+)$", text)
            reply = _delete_activity_by_index(user_id, int(m.group(2)))

        # 全部刪除 → 要求確認
        elif text in CMD_RESET:
            reply = (
                "警告：這會刪除你所有的紀錄！\n"
                "如果確定，請輸入：確認清空\n"
                "或輸入「取消」放棄。"
            )

        elif is_confirm_reset:
            reply = _reset_all_activities(user_id)

        # 說明
        elif text in CMD_HELP:
            reply = (
                "你好！我是你的潛能追蹤助理\n\n"
                "新增 / 查看：\n"
                "  記錄 → 新增一筆活動\n"
                "  列表 → 顯示最近 10 筆\n"
                "  報告 → Excel 分析報告\n"
                "  圖表 → 網頁 Dashboard\n\n"
                "修改 / 刪除：\n"
                "  刪除最後 → 刪掉上一筆\n"
                "  刪除 3 → 刪掉第 3 筆（以列表編號為準）\n"
                "  全部刪除 → 重置所有紀錄\n\n"
                "其他：\n"
                "  取消 → 離開記錄模式\n"
                "  說明 → 顯示這個選單"
            )

        # 取消記錄
        elif text in CMD_CANCEL:
            reply = "已離開記錄模式。輸入「記錄」重新開始，或「報告」查看分析。"

        # 解析回饋格式
        elif user_id in waiting_feedback or _looks_like_feedback(text):
            result, error = _parse_feedback(text)
            if result:
                _save_activity(user_id, result)
                waiting_feedback.pop(user_id, None)
                duration_str = f"{result['duration_minutes']} 分鐘" if result['duration_minutes'] else "未記錄"
                stars_p = result['performance_score']
                stars_e = result['enjoyment_score']

                ed = result.get("event_date")
                tr = result.get("time_range")
                if ed and tr:
                    s, e = tr
                    date_str = f"{ed.strftime('%m/%d')} {s//60:02d}:{s%60:02d}–{e//60:02d}:{e%60:02d}"
                elif ed:
                    date_str = ed.strftime("%Y/%m/%d")
                elif tr:
                    s, e = tr
                    date_str = f"今天 {s//60:02d}:{s%60:02d}–{e//60:02d}:{e%60:02d}"
                else:
                    date_str = "剛剛"

                reply = (
                    f"已記錄！\n"
                    f"事件：{result['title']}\n"
                    f"時間：{date_str}\n"
                    f"時長：{duration_str}\n"
                    f"表現：{'★' * stars_p}{'☆' * (5 - stars_p)}\n"
                    f"熱情：{'★' * stars_e}{'☆' * (5 - stars_e)}\n"
                    f"反思：{result['reflection']}\n\n"
                    f"累積紀錄數：{_get_count(user_id)} 筆\n\n"
                    f"💬 {_random_encouragement()}"
                )
            else:
                reply = (
                    f"❌ 無法記錄：\n\n{error}\n\n"
                    f"（輸入「取消」離開記錄模式）"
                )

        else:
            reply = (
                "輸入「記錄」來新增活動\n"
                "輸入「報告」查看你的潛能分析\n"
                "輸入「說明」查看所有指令"
            )

        line_bot_api.reply_message(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=reply)]
            )
        )


# ── 工具函數 ──────────────────────────────────────────────────────────────────

def _looks_like_feedback(text: str) -> bool:
    """判斷是否為回饋格式（斜線或空格分隔，含兩個 0-5 數字）"""
    if re.search(r"[/,]\s*[0-5]\s*[/,]\s*[0-5]", text):
        return True
    # 空格格式：有非數字文字 + 兩個獨立 0-5 分數
    return bool(re.search(r'\S.+?(?<!\d)[0-5](?!\d)\s+(?<!\d)[0-5](?!\d)', text))


def _parse_duration(s: str) -> int | None:
    """
    把各種時長寫法轉成分鐘數。
    支援：45分、45min、1小時、1h、1.5h、1小時30分、90（純數字當分鐘）
    也支援時間範圍：下午2點到5點、下午2點到五點、14:00-17:00
    """
    s = s.strip()
    if not s:
        return None

    _CN = {'十二': 12, '十一': 11, '十': 10, '九': 9, '八': 8,
           '七': 7, '六': 6, '五': 5, '四': 4, '三': 3, '二': 2, '一': 1}

    def _parse_hour(num_s: str, ampm: str) -> float | None:
        num_s = num_s.strip()
        for cn, val in _CN.items():
            if num_s == cn:
                h = float(val)
                break
        else:
            try:
                h = float(num_s)
            except ValueError:
                return None
        if ampm == "下午" and h < 12:
            h += 12
        elif ampm == "上午" and h == 12:
            h = 0.0
        return h

    # 時間範圍：下午2點到五點 / 上午10點到下午1點 / 14:00-17:00
    cn_num = r"(?:十[一二]|[一二三四五六七八九十]|\d+(?:\.\d+)?)"
    range_re = re.search(
        rf"(上午|下午)?\s*({cn_num})\s*[點時:：]\s*(\d*)\s*"
        rf"[到~－\-]\s*(上午|下午)?\s*({cn_num})\s*[點時:：]?\s*(\d*)",
        s
    )
    if range_re:
        ap1, h1s, m1s, ap2, h2s, m2s = range_re.groups()
        h1 = _parse_hour(h1s, ap1 or "")
        h2 = _parse_hour(h2s, ap2 or ap1 or "")
        if h1 is not None and h2 is not None:
            t1 = h1 * 60 + (int(m1s) if m1s else 0)
            t2 = h2 * 60 + (int(m2s) if m2s else 0)
            if t2 <= t1:
                t2 += 12 * 60
            diff = int(t2 - t1)
            if 0 < diff <= 600:
                return diff

    # 1小時30分 / 1hr30min
    m = re.match(r"(\d+(?:\.\d+)?)\s*[小時hH]+\s*(\d+)?\s*[分mM]?", s)
    if m:
        hours = float(m.group(1))
        mins  = int(m.group(2)) if m.group(2) else 0
        return int(hours * 60 + mins)

    # 純小時：1.5h、1小時
    m = re.match(r"(\d+(?:\.\d+)?)\s*[小時hH]+", s)
    if m:
        return int(float(m.group(1)) * 60)

    # 純分鐘：45分、45min、45
    m = re.match(r"(\d+(?:\.\d+)?)\s*[分mM]?", s)
    if m:
        val = float(m.group(1))
        if val > 600:
            return None
        return int(val)

    return None


def _smart_duration(token: str) -> int | None:
    """空格解析器用：只有明確單位或數字>5時才當時長（避免把分數誤判為分鐘）。"""
    if re.search(r'[分小時hHmM點到]|上午|下午', token):
        return _parse_duration(token)
    m = re.match(r'^(\d+)$', token)
    if m:
        val = int(m.group(1))
        if 5 < val <= 600:
            return val
    return None


def _parse_date(token: str):
    """解析日期 token（今天/昨天/4/20/2026-4-20/4月20日 等）→ date 物件或 None。"""
    from datetime import date, timedelta
    today = date.today()

    t = token.strip()
    if t in ("今天", "今", "today"):
        return today
    if t in ("昨天", "昨", "yesterday"):
        return today - timedelta(days=1)
    if t == "前天":
        return today - timedelta(days=2)
    m = re.match(r"^(\d+)天前$", t)
    if m:
        return today - timedelta(days=int(m.group(1)))

    # 2026/4/20 或 2026-4-20
    m = re.match(r"^(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})$", t)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None

    # 4/20 或 4-20
    m = re.match(r"^(\d{1,2})[/\-](\d{1,2})$", t)
    if m:
        mm, dd = int(m.group(1)), int(m.group(2))
        if 1 <= mm <= 12 and 1 <= dd <= 31:
            try:
                return date(today.year, mm, dd)
            except ValueError:
                return None

    # 4月20日 / 4月20號
    m = re.match(r"^(\d{1,2})月(\d{1,2})[日號]?$", t)
    if m:
        try:
            return date(today.year, int(m.group(1)), int(m.group(2)))
        except ValueError:
            return None

    return None


def _extract_time_range(token: str):
    """從 token 抽出 (起始分鐘, 結束分鐘)，從午夜 0 分起算；無法解析回傳 None。"""
    _CN = {'十二': 12, '十一': 11, '十': 10, '九': 9, '八': 8,
           '七': 7, '六': 6, '五': 5, '四': 4, '三': 3, '二': 2, '一': 1}

    def _hour_val(s: str, ampm: str):
        s = s.strip()
        for cn, v in _CN.items():
            if s == cn:
                h = float(v)
                break
        else:
            try:
                h = float(s)
            except ValueError:
                return None
        if ampm == "下午" and h < 12:
            h += 12
        elif ampm == "上午" and h == 12:
            h = 0.0
        return h

    cn_num = r"(?:十[一二]|[一二三四五六七八九十]|\d+(?:\.\d+)?)"
    m = re.search(
        rf"(上午|下午)?\s*({cn_num})\s*[點時:：]\s*(\d*)\s*"
        rf"[到~－\-]\s*(上午|下午)?\s*({cn_num})\s*[點時:：]?\s*(\d*)",
        token
    )
    if not m:
        return None
    ap1, h1s, m1s, ap2, h2s, m2s = m.groups()
    h1 = _hour_val(h1s, ap1 or "")
    h2 = _hour_val(h2s, ap2 or ap1 or "")
    if h1 is None or h2 is None:
        return None
    start = int(h1 * 60 + (int(m1s) if m1s else 0))
    end   = int(h2 * 60 + (int(m2s) if m2s else 0))
    if end <= start:
        end += 12 * 60
    return (start, end)


def _parse_feedback_space(text: str) -> tuple[dict | None, str | None]:
    """
    空格分隔的智慧解析，支援：
    事件 [日期] [時長/時間範圍] 表現(0-5) 熱情(0-5) [反思]
    回傳 (結果, 錯誤訊息)。成功時錯誤為 None。
    """
    tokens = text.split()
    if len(tokens) < 3:
        return None, (
            f"欄位不夠。最少要有 3 個：事件、能力、熱情\n"
            f"你輸入的被拆成 {len(tokens)} 個：{tokens}\n"
            f"範例：讀英文書 45分 4 5"
        )

    title_parts, reflection_parts = [], []
    duration   = None
    scores     = []
    event_date = None
    time_range = None
    # 收集「看起來像數字但超出 0-5」的 token，方便診斷
    bad_score_tokens: list[str] = []

    for token in tokens:
        if len(scores) == 2:
            reflection_parts.append(token)
            continue

        if len(scores) == 1:
            if re.match(r'^[0-5]$', token):
                scores.append(int(token))
            else:
                # 偵測：是否為 >5 的單獨數字？
                if re.match(r'^\d+$', token):
                    bad_score_tokens.append(token)
                reflection_parts.append(token)
            continue

        # 等待第一個分數
        if re.match(r'^[0-5]$', token):
            scores.append(int(token))
            continue

        # 日期 token
        if event_date is None:
            d = _parse_date(token)
            if d:
                event_date = d
                continue

        # 時長或時間範圍
        if duration is None:
            dur = _smart_duration(token)
            if dur is not None:
                duration = dur
                tr = _extract_time_range(token)
                if tr:
                    time_range = tr
                continue

        # 剩下的都當標題（但先檢查是否為超出範圍的分數）
        if re.match(r'^\d+$', token):
            bad_score_tokens.append(token)

        title_parts.append(token)

    # ── 錯誤診斷 ──
    if len(scores) < 2:
        # 先告知目前解析狀態
        parts_got = []
        if title_parts:
            parts_got.append(f"  事件：{' '.join(title_parts)}")
        if event_date:
            parts_got.append(f"  日期：{event_date.strftime('%m/%d')}")
        if duration:
            parts_got.append(f"  時長：{duration} 分")
        if scores:
            parts_got.append(f"  已填分數：{scores[0]}（還需要第二個）")

        msg = [f"找不到兩個 0-5 的分數（目前只抓到 {len(scores)} 個）。"]
        if parts_got:
            msg.append("我已解析出：")
            msg.extend(parts_got)
        if bad_score_tokens:
            msg.append(f"\n注意：{bad_score_tokens} 超過 5，分數只能是 0-5")
        msg.append("\n正確範例：")
        msg.append("  讀英文書 45分 4 5 學到10個新單字")
        msg.append("  （事件 時長 能力 熱情 反思）")
        return None, "\n".join(msg)

    title      = " ".join(title_parts).strip() or "手動記錄"
    reflection = " ".join(reflection_parts).strip() or "（未填寫）"

    return {
        "title":             title,
        "duration_minutes":  duration,
        "performance_score": scores[0],
        "enjoyment_score":   scores[1],
        "reflection":        reflection,
        "event_date":        event_date,
        "time_range":        time_range,
    }, None


def _parse_feedback(text: str) -> tuple[dict | None, str | None]:
    """
    解析回饋，回傳 (資料, 錯誤訊息)。
    ① 斜線格式：事件 / 時長 / 表現(0-5) / 熱情(0-5) / 反思
    ② 空格格式：事件 時長 表現 熱情 反思
    """
    if re.search(r'\s/\s|\s,|,\s', text):
        # ── 斜線/逗號分隔格式 ──
        parts = [p.strip() for p in re.split(r"[/,]", text, maxsplit=4)]

        if len(parts) == 5:
            title, dur_str, perf_str, enjoy_str, reflection = parts
            duration = _parse_duration(dur_str)
            if duration is None and dur_str:
                return None, (
                    f"時長格式看不懂：「{dur_str}」\n"
                    f"支援：45分、1h、1.5小時、下午2點到5點\n"
                    f"或直接寫數字代表分鐘，例如：90"
                )

        elif len(parts) == 4:
            title, second, third, fourth = parts
            duration = _parse_duration(second)
            if duration is not None:
                perf_str, enjoy_str, reflection = third, fourth, ""
            else:
                perf_str, enjoy_str, reflection = second, third, fourth

        elif len(parts) == 3:
            title, perf_str, enjoy_str = parts
            duration, reflection = None, ""

        else:
            return None, (
                f"斜線格式欄位數不對（拆成 {len(parts)} 格）。\n"
                f"標準格式（3-5 格）：\n"
                f"事件 / 時長 / 能力 / 熱情 / 反思"
            )

        perf_digits  = re.findall(r"[0-5]", perf_str)
        enjoy_digits = re.findall(r"[0-5]", enjoy_str)
        if not perf_digits:
            return None, f"「能力分」看不到 0-5 的數字：{perf_str}"
        if not enjoy_digits:
            return None, f"「熱情分」看不到 0-5 的數字：{enjoy_str}"

        return {
            "title":             title if not title.isdigit() else "手動記錄",
            "duration_minutes":  duration,
            "performance_score": int(perf_digits[0]),
            "enjoyment_score":   int(enjoy_digits[0]),
            "reflection":        reflection or "（未填寫）",
            "event_date":        None,
            "time_range":        None,
        }, None

    # ── 空格格式（智慧解析）──
    return _parse_feedback_space(text)


# ── 資料庫操作 ────────────────────────────────────────────────────────────────

def _save_activity(user_id: str, result: dict):
    """把回饋存入資料庫。"""
    from datetime import datetime
    from models.database import init_db, get_session, User, Activity

    engine  = init_db()
    session = get_session(engine)

    # 確保使用者存在
    user = session.get(User, user_id)
    if not user:
        user = User(user_id=user_id, display_name="LINE User")
        session.add(user)
        session.flush()

    from datetime import timedelta, time
    now        = datetime.now()
    duration   = result.get("duration_minutes")
    event_date = result.get("event_date")
    time_range = result.get("time_range")

    if time_range:
        # 有時間範圍：起訖時間精準可知
        target_date = event_date or now.date()
        start_min, end_min = time_range
        started = datetime.combine(target_date, time(start_min // 60, start_min % 60))
        ended   = datetime.combine(target_date, time(end_min   // 60, end_min   % 60))
        duration = end_min - start_min
    elif event_date:
        # 有日期但無具體時間：以中午 12:00 為結束時間回推
        ended   = datetime.combine(event_date, time(12, 0))
        started = ended - timedelta(minutes=duration) if duration else ended
    else:
        # 沒日期也沒時間範圍：以現在為結束時間
        ended   = now
        started = now - timedelta(minutes=duration) if duration else now

    iso = started.isocalendar()

    activity = Activity(
        user_id           = user_id,
        title             = result["title"],
        started_at        = started,
        ended_at          = ended,
        duration_minutes  = duration,
        performance_score = result["performance_score"],
        enjoyment_score   = result["enjoyment_score"],
        reflection_text   = result["reflection"],
        week_number       = iso[1],
        year              = iso[0],
        event_source      = "manual",
    )
    session.add(activity)
    session.commit()
    session.close()


def _get_count(user_id: str) -> int:
    from models.database import init_db, get_session, Activity
    engine  = init_db()
    session = get_session(engine)
    count   = session.query(Activity).filter_by(user_id=user_id).count()
    session.close()
    return count


def _list_recent_activities(user_id: str, limit: int = 10) -> str:
    """列出最近 N 筆紀錄（以最新為編號 1）。"""
    from models.database import init_db, get_session, Activity
    engine  = init_db()
    session = get_session(engine)
    acts = (session.query(Activity)
            .filter_by(user_id=user_id)
            .order_by(Activity.started_at.desc())
            .limit(limit).all())
    session.close()

    if not acts:
        return "還沒有任何紀錄！輸入「記錄」開始。"

    lines = [f"最近 {len(acts)} 筆紀錄："]
    for i, a in enumerate(acts, start=1):
        dt = a.started_at.strftime("%m/%d %H:%M") if a.started_at else "?"
        dur = f"{a.duration_minutes}分" if a.duration_minutes else "-"
        lines.append(
            f"{i}. [{dt}] {a.title} ({dur}) "
            f"能{a.performance_score}/熱{a.enjoyment_score}"
        )
    lines.append("\n刪除：「刪除 2」刪掉第 2 筆")
    lines.append("      「刪除最後」刪掉最新的")
    return "\n".join(lines)


def _delete_last_activity(user_id: str) -> str:
    """刪除最新的一筆紀錄。"""
    from models.database import init_db, get_session, Activity
    engine  = init_db()
    session = get_session(engine)
    act = (session.query(Activity)
           .filter_by(user_id=user_id)
           .order_by(Activity.started_at.desc())
           .first())
    if not act:
        session.close()
        return "沒有紀錄可以刪除。"

    info = f"{act.title}（{act.started_at.strftime('%m/%d %H:%M')}）"
    session.delete(act)
    session.commit()
    session.close()
    return f"已刪除：{info}\n剩餘 {_get_count(user_id)} 筆"


def _delete_activity_by_index(user_id: str, index: int) -> str:
    """刪除第 N 筆（依「列表」的編號，從 1 開始，最新的是 1）。"""
    from models.database import init_db, get_session, Activity
    engine  = init_db()
    session = get_session(engine)
    acts = (session.query(Activity)
            .filter_by(user_id=user_id)
            .order_by(Activity.started_at.desc())
            .limit(50).all())

    if index < 1 or index > len(acts):
        session.close()
        return f"找不到第 {index} 筆紀錄。請先輸入「列表」查看編號。"

    act = acts[index - 1]
    info = f"{act.title}（{act.started_at.strftime('%m/%d %H:%M')}）"
    session.delete(act)
    session.commit()
    session.close()
    return f"已刪除第 {index} 筆：{info}\n剩餘 {_get_count(user_id)} 筆"


def _reset_all_activities(user_id: str) -> str:
    """清空此使用者所有紀錄。"""
    from models.database import init_db, get_session, Activity
    engine  = init_db()
    session = get_session(engine)
    n = session.query(Activity).filter_by(user_id=user_id).delete()
    session.commit()
    session.close()
    return f"已清空全部 {n} 筆紀錄。輸入「記錄」可以重新開始。"


def _build_report_message(user_id: str) -> str:
    """產生潛能分析報告文字。"""
    import pandas as pd
    from models.database import init_db, get_session, Activity, ActivityTag, Tag
    from analysis.potential_analyzer import PotentialAnalyzer

    engine  = init_db()
    session = get_session(engine)

    activities = session.query(Activity).filter_by(user_id=user_id).all()
    session.close()

    n = len(activities)
    if n == 0:
        return "還沒有任何紀錄！\n輸入「記錄」開始追蹤你的潛能。"
    if n < 5:
        return f"已累積 {n} 筆紀錄，再多記幾筆才能開始分析！\n（目標：15 筆解鎖探索期報告）"

    # 沒有標籤時用 title 當 tag_name
    rows = [
        {
            "tag_name":          a.title,
            "started_at":        a.started_at,
            "week_number":       a.week_number or 1,
            "year":              a.year or 2024,
            "performance_score": a.performance_score,
            "enjoyment_score":   a.enjoyment_score,
        }
        for a in activities
        if a.performance_score and a.enjoyment_score
    ]

    if not rows:
        return f"有 {n} 筆紀錄，但都還沒有評分，記錄時記得填分數！"

    df       = pd.DataFrame(rows)
    analyzer = PotentialAnalyzer(df)
    report   = analyzer.build_report(user_id)
    return analyzer.format_line_message(report)


def _build_excel_report(user_id: str) -> str:
    """產生 Excel 報告，回傳下載連結訊息。"""
    import pandas as pd
    from models.database import init_db, get_session, Activity
    from analysis.potential_analyzer import PotentialAnalyzer
    from report_generator import generate_excel_report

    engine     = init_db()
    session    = get_session(engine)
    activities = session.query(Activity).filter_by(user_id=user_id).order_by(Activity.started_at).all()
    session.close()

    n = len(activities)
    if n == 0:
        return "還沒有任何紀錄！\n輸入「記錄」開始追蹤你的潛能。"
    if n < 3:
        return f"已累積 {n} 筆，再多記幾筆才能產生報告！"

    rows = [
        {
            "tag_name":          a.title,
            "started_at":        a.started_at,
            "week_number":       a.week_number or 1,
            "year":              a.year or 2024,
            "performance_score": a.performance_score,
            "enjoyment_score":   a.enjoyment_score,
        }
        for a in activities
        if a.performance_score and a.enjoyment_score
    ]

    if not rows:
        return f"有 {n} 筆紀錄但都沒有評分，記錄時記得填分數！"

    df       = pd.DataFrame(rows)
    analyzer = PotentialAnalyzer(df)
    report   = analyzer.build_report(user_id)

    filepath = generate_excel_report(user_id, report, activities)

    # 取得 ngrok/cloudflare 對外網址
    base_url = os.environ.get("PUBLIC_URL", "http://localhost:5000").rstrip("/")
    filename = filepath.name
    download_url = f"{base_url}/download/{filename}"

    phase_zh = {"exploring": "探索期", "patterning": "規律期", "statistical": "穩定期"}
    return (
        f"報告已產生！\n"
        f"階段：{phase_zh.get(report.phase, report.phase)}\n"
        f"累積紀錄：{n} 筆\n"
        f"穩定標籤：{len(report.stable_tags)} 個\n\n"
        f"點此下載 Excel 報告：\n{download_url}"
    )


@app.route("/dashboard")
def dashboard_default():
    """簡易版 dashboard 入口，列出所有使用者讓你點進去看。"""
    from models.database import init_db, get_session, User
    engine  = init_db()
    session = get_session(engine)
    users   = session.query(User).all()
    session.close()

    if not users:
        return "<h1>還沒有任何使用者紀錄</h1>"
    if len(users) == 1:
        from dashboard import render_dashboard
        return render_dashboard(users[0].user_id)

    links = "".join(
        f'<li><a href="/dashboard/{u.user_id}">{u.display_name or u.user_id}</a></li>'
        for u in users
    )
    return f"<h1>選擇使用者</h1><ul>{links}</ul>"


@app.route("/dashboard/<user_id>")
def dashboard_user(user_id: str):
    """指定使用者的 Dashboard。"""
    from dashboard import render_dashboard
    return render_dashboard(user_id)


@app.route("/download/<filename>")
def download_report(filename: str):
    """提供 Excel 報告下載。"""
    filepath = Path(__file__).parent / "reports" / filename
    if not filepath.exists() or not filename.endswith(".xlsx"):
        abort(404)
    return send_file(filepath, as_attachment=True,
                     download_name=filename,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ── 啟動 ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("Bot 啟動中，port 5000...")
    print("接下來請在另一個終端機執行：ngrok http 5000")
    app.run(port=5000, debug=False)
