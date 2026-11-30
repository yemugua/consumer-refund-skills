import argparse
import json
import os
import re
import sys
from datetime import date, datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "影院": ("影院/商家", "影院/平台", "影院名称", "商家名称", "售票平台"),
    "订单号": ("订单编号", "电影票订单号", "购票订单号"),
    "购票时间": ("下单时间", "支付时间", "购买时间"),
    "开场时间": ("放映时间", "场次时间", "电影开场时间"),
    "退改申请时间": ("退票时间", "退款申请时间", "改签申请时间", "申请时间"),
    "承诺退款时间": ("承诺退款日期", "预计到账时间", "退款期限"),
    "实际退款时间": ("退款到账时间", "最后退款时间"),
    "办理类型": ("退改类型", "申请类型", "诉求类型"),
    "票状态": ("取票状态", "核销状态", "门票状态"),
    "退改规则": ("退款规则", "退票规则", "改签规则", "购票条款"),
    "异常原因": ("取消原因", "退改原因", "无法观影原因"),
    "现金实付": ("现金支付", "实付现金", "已付款总额", "实付金额"),
    "券抵扣": ("优惠券抵扣", "兑换券抵扣", "券面额", "优惠券面额"),
    "积分抵扣": ("积分抵扣金额", "积分支付", "积分面额"),
    "已退现金": ("已退款金额", "已退金额", "退款金额"),
    "券退回状态": ("优惠券退回状态", "券退回", "兑换券退回"),
    "积分退回状态": ("积分退回", "积分返还状态"),
    "商家扣款": ("商家主张扣款", "商家主张现金扣款", "平台主张扣款", "总扣款", "扣款金额"),
    "规则扣款": ("规则约定扣款", "约定扣款", "应收手续费"),
    "手续费": ("退票手续费", "服务费", "平台手续费", "页面手续费"),
    "改签补差价": ("改签差价", "补差价金额"),
    "改签费": ("改签服务费", "改签手续费"),
    "页面显示应退": ("退款页面金额", "订单显示应退", "页面应退"),
    "问题描述": ("问题", "争议描述"),
    "订单状态": ("退款状态", "处理状态"),
    "订单": ("订单截图", "购票订单", "订单凭证"),
    "支付流水": ("付款流水", "支付凭证"),
    "规则截图": ("退改规则截图", "购票条款截图"),
    "票状态截图": ("取票状态截图", "取票/核销状态截图", "核销状态截图"),
    "扣款明细": ("扣款截图", "扣款流水"),
    "退款流水": ("退款凭证", "退款到账流水"),
    "改签凭证": ("改签记录", "改签流水", "新场次订单"),
    "异常公告": ("取消公告", "故障公告", "撤档公告"),
    "客服回复": ("平台回复", "影院回复", "工单回复"),
}
CORE_FIELDS = ("问题描述", "现金实付", "票状态", "办理类型")
EVIDENCE_FIELDS = ("订单", "支付流水", "规则截图", "票状态截图", "扣款明细", "退款流水", "改签凭证", "异常公告")
EMPTY_TOKENS = ("", "待填", "待补充", "未填", "暂无", "无", "没有", "不适用", "无需", "-", "—", "n/a", "na")
NEG_WORDS = ("否", "没有", "无", "未", "不")
POS_WORDS = ("是", "有", "已", "确认", "属实", "存在")
CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def norm(value):
    return re.sub(r"\s+", "", str(value or ""))


def filled(value):
    return norm(value).lower() not in EMPTY_TOKENS


def parse_input(path):
    fields = {}
    if not os.path.isfile(path):
        return fields
    with open(path, "r", encoding="utf-8-sig", errors="replace") as handle:
        for line in handle:
            text = line.strip()
            if not text:
                continue
            if text.startswith("|") and text.endswith("|"):
                cells = [cell.strip() for cell in text.strip("|").split("|")]
                if len(cells) >= 2 and not all(set(norm(cell)) <= set("-: ") for cell in cells):
                    fields.setdefault(cells[0], cells[1])
                continue
            match = re.match(r"^[-*]?\s*([^:：]+)[:：]\s*(.*)$", text)
            if match:
                fields.setdefault(match.group(1).strip(), match.group(2).strip())
    return fields


def get_text(fields, name):
    for key, value in fields.items():
        if norm(key) == norm(name):
            return value
    for alias in ALIASES.get(name, (name,)):
        for key, value in fields.items():
            if re.sub(r"^\d+[.、)]\s*", "", norm(key)) == norm(alias):
                return value
    return ""


def parse_date(value):
    text = norm(value).replace("年", "-").replace("月", "-").replace("日", "")
    text = text.replace("/", "-").replace(".", "-")
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if not match:
        return None
    try:
        return date(*[int(part) for part in match.groups()])
    except ValueError:
        return None


def parse_datetime(value):
    text = str(value or "").strip()
    text = re.sub(r"日\s*(?=\d)", "日 ", text)
    text = text.replace("年", "-").replace("月", "-").replace("日", "")
    text = text.replace("/", "-").replace(".", "-")
    text = text.replace("时", ":").replace("点", ":")
    text = re.sub(r"分(?=\d)", ":", text).replace("分", "").replace("秒", "")
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})[ T](\d{1,2}):(\d{1,2})(?::(\d{1,2}))?", text)
    if not match:
        return None
    try:
        return datetime(*[int(part or 0) for part in match.groups()])
    except ValueError:
        return None


def cn_int(text):
    if not text:
        return 0
    if text.isdigit():
        return int(text)
    if "亿" in text:
        left, right = text.split("亿", 1)
        return cn_int(left) * 100000000 + cn_int(right)
    if "万" in text:
        left, right = text.split("万", 1)
        tail = CN_DIGITS[right] * 1000 if len(right) == 1 and right in CN_DIGITS else cn_int(right)
        return cn_int(left) * 10000 + tail
    if not all(ch in CN_DIGITS or ch in "十百千" for ch in text):
        return 0
    total = 0
    number = 0
    for ch in text:
        if ch in CN_DIGITS:
            number = CN_DIGITS[ch]
        else:
            total += (number or 1) * {"十": 10, "百": 100, "千": 1000}[ch]
            number = 0
    return total + number


def parse_money(value):
    if value is None or filled(value) is False:
        return None
    text = str(value).strip().replace(",", "").replace("，", "")
    cn = r"[一二两三四五六七八九十百千万亿零〇\d]+"
    if re.fullmatch(cn, text) and ("万" in text or "亿" in text):
        return float(cn_int(text))
    numeric_parts = re.fullmatch(r"(-?\d+(?:\.\d+)?)元(?:(\d)角?)?(?:(\d)分)?", text)
    if numeric_parts:
        return float(numeric_parts.group(1)) + int(numeric_parts.group(2) or 0) / 10 + int(numeric_parts.group(3) or 0) / 100
    match = re.search(r"(-?\d+(?:\.\d+)?)", text)
    if match:
        number = float(match.group(1))
        suffix = text[match.end():]
        if "万" in suffix:
            number *= 10000
        elif "千" in suffix:
            number *= 1000
        return number
    if not any(word in text for word in ("元", "块", "角", "毛", "分")):
        return None
    yuan_match = re.search(r"(%s)(?:元|块)" % cn, text)
    jiao_match = re.search(r"(%s)(?:角|毛)" % cn, text)
    fen_match = re.search(r"(%s)分" % cn, text)
    yuan = cn_int(yuan_match.group(1)) if yuan_match else 0
    jiao = cn_int(jiao_match.group(1)) / 10 if jiao_match else 0.0
    fen = cn_int(fen_match.group(1)) / 100 if fen_match else 0.0
    if not jiao_match and yuan_match:
        tail = re.search(r"(?:元|块)(%s)$" % cn, text)
        if tail and tail.group(1):
            jiao = cn_int(tail.group(1)) / 10
    elif not yuan_match and not jiao_match:
        clean = re.sub(r"[人民币¥￥]", "", text)
        clean = re.sub(r"分.*$", "", clean)
        implicit = re.fullmatch(r"(%s)([一二两三四五六七八九零〇])" % cn, clean)
        if implicit:
            yuan = cn_int(implicit.group(1))
            jiao = cn_int(implicit.group(2)) / 10
    return round(yuan + jiao + fen, 2)


def money(value):
    return "¥%.2f" % value


def fmt_dt(value):
    return value.strftime("%Y-%m-%d %H:%M") if value else "（未填或无效）"


def mask_id(value):
    text = norm(value)
    if not filled(text):
        return "（未填）"
    return text[:2] + "***" if len(text) <= 6 else text[:3] + "***" + text[-3:]


def action_kind(value):
    text = norm(value)
    if "改签" in text:
        return "改签"
    if any(word in text for word in ("退款", "退票")):
        return "退款/退票"
    return "未明确"


def ticket_state(value):
    text = norm(value)
    if any(word in text for word in ("已核销", "已入场", "已观影", "已使用")):
        return "已核销/已入场"
    if any(word in text for word in ("未核销", "未取票", "未入场", "未使用")):
        return "未取票/未核销"
    if any(word in text for word in ("已取票", "已出票", "待核销")):
        return "已取票待核销"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text):
        return "未明确"
    if "特价" in text or "特殊" in text or "活动票" in text:
        return "特殊票种规则"
    if any(word in text for word in ("不可退", "不支持退", "售出不退", "开场后不可")):
        return "不可退/限时退"
    if any(word in text for word in ("可退", "全额退", "免费退", "开场前可")):
        return "可退/全额退"
    if any(word in text for word in ("改签", "补差价", "收取")):
        return "改签/扣款规则"
    return "需核对原文"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("影院取消", "场次取消", "影片撤档", "停映")):
        return "影院/影片取消"
    if any(word in text for word in ("系统", "故障", "支付", "重复")):
        return "系统或支付异常"
    if any(word in text for word in ("个人", "行程", "不去", "改变", "错过")):
        return "个人原因"
    if text in ("无", "不适用", "无需"):
        return "非异常退改"
    return "未明确"


def evidence_state(value):
    text = norm(value)
    if text in ("不适用", "无需"):
        return None
    if any(word in text for word in NEG_WORDS):
        return False
    if any(word in text for word in POS_WORDS):
        return True
    return True if filled(value) else None


def empty_result(core_missing, invalid, notes):
    return {"结论": "待补正", "办理类型": "未明确", "票状态": "未明确", "退改规则": "未明确",
            "异常原因": "未明确", "核心信息缺失": core_missing, "无效字段": invalid,
            "现金实付": None, "券抵扣": 0.0, "积分抵扣": 0.0, "已退现金": 0.0,
            "商家扣款": None, "规则扣款": None, "手续费": None, "改签补差价": None, "改签费": None,
            "现金未退": None, "按商家主张尚待退": None, "规则扣款差额": None, "页面应退差额": None,
            "距离开场小时": None, "正常项": notes, "风险提示": [], "重大问题": [],
            "证据状态": "待补正", "证据齐全": False, "购票时间": None, "开场时间": None,
            "退改申请时间": None, "承诺退款时间": None, "实际退款时间": None}


def analyze(fields):
    core_missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    bought = parse_datetime(get_text(fields, "购票时间"))
    show = parse_datetime(get_text(fields, "开场时间"))
    requested = parse_datetime(get_text(fields, "退改申请时间"))
    promised = parse_datetime(get_text(fields, "承诺退款时间"))
    refunded_at = parse_datetime(get_text(fields, "实际退款时间"))
    paid = parse_money(get_text(fields, "现金实付"))
    coupon = parse_money(get_text(fields, "券抵扣"))
    points = parse_money(get_text(fields, "积分抵扣"))
    refunded = parse_money(get_text(fields, "已退现金"))
    claimed = parse_money(get_text(fields, "商家扣款"))
    rule_deduction = parse_money(get_text(fields, "规则扣款"))
    fee = parse_money(get_text(fields, "手续费"))
    price_diff = parse_money(get_text(fields, "改签补差价"))
    change_fee = parse_money(get_text(fields, "改签费"))
    displayed = parse_money(get_text(fields, "页面显示应退"))
    if not filled(get_text(fields, "已退现金")):
        refunded = 0.0
    coupon = coupon or 0.0
    points = points or 0.0
    invalid = []
    for name, value in (("现金实付", paid), ("券抵扣", coupon), ("积分抵扣", points),
                        ("商家扣款", claimed), ("规则扣款", rule_deduction), ("手续费", fee),
                        ("改签补差价", price_diff), ("改签费", change_fee), ("页面显示应退", displayed)):
        if filled(get_text(fields, name)) and (value is None or value < 0):
            invalid.append(name)
    if filled(get_text(fields, "现金实付")) and paid == 0 and coupon <= 0 and points <= 0:
        invalid.append("现金实付/券积分抵扣")
    if refunded is None or refunded < 0:
        invalid.append("已退现金")
    if core_missing or invalid:
        notes = []
        if core_missing:
            notes.append("核心字段缺失：" + "、".join(core_missing))
        if invalid:
            notes.append("无效字段：" + "、".join(invalid))
        return empty_result(core_missing, invalid, notes)

    normal, risks, critical = [], [], []
    action = action_kind(get_text(fields, "办理类型"))
    state = ticket_state(get_text(fields, "票状态"))
    rule = rule_kind(get_text(fields, "退改规则"))
    reason = reason_kind(get_text(fields, "异常原因"))
    status_text = norm(get_text(fields, "订单状态"))
    normal.append("办理类型：%s；票状态：%s" % (action, state))
    normal.append("退改规则：%s；异常原因：%s" % (rule, reason))
    if action == "未明确":
        risks.append("办理类型未明确，需区分退款退票与改签")
    if state == "未明确":
        risks.append("取票或核销状态未明确，无法判断是否已观影")
    if rule == "未明确":
        risks.append("退改规则未明确，需保存购票时展示的票种条款")
    elif rule == "需核对原文":
        risks.append("退改规则需核对完整原文、适用场次和截止时间")
    if reason == "未明确":
        risks.append("退改原因未明确，需区分个人原因与影院、影片或系统异常")
    elif reason not in ("个人原因", "非异常退改"):
        risks.append("涉及%s，需核对影院或平台通知及处理方案，不自动认定全额退款" % reason)
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - rule_deduction, 2)) if claimed is not None and rule_deduction is not None else None
    display_base = pending if pending is not None else unreturned
    display_gap = max(0.0, round(display_base - displayed, 2)) if displayed is not None else None
    hours_before = round((show - requested).total_seconds() / 3600, 1) if show and requested else None
    normal.append("现金实付 %s，已退现金 %s，现金未退 %s" % (money(paid), money(refunded), money(unreturned)))
    normal.append("券抵扣 %s、积分抵扣 %s，仅作权益核对，不计入现金实付" % (money(coupon), money(points)))
    if action == "改签":
        extra = round((price_diff or 0) + (change_fee or 0), 2)
        normal.append("改签新增现金支出 %s（补差价与改签费合计）" % money(extra))
        risks.append("改签不等同于退款；如需退现金，应另行取得退款方案与到账流水")
    elif claimed is not None:
        normal.append("商家主张现金扣款 %s，按商家方案尚待退 %s" % (money(claimed), money(pending)))
    else:
        normal.append("商家未明确现金扣款，按商家方案尚待退无法计算")
        if unreturned > 0.01:
            risks.append("商家未明确扣款总额与退款方案，现金未退余额处理依据不足")
    if rule_deduction is not None:
        gap_text = money(rule_gap) if rule_gap is not None else "待商家扣款确认"
        normal.append("规则约定扣款 %s，商家超过规则差额 %s" % (money(rule_deduction), gap_text))
    elif action != "改签" and claimed is not None and claimed > 0:
        risks.append("商家主张扣款但未填写规则约定扣款，无法核对差额")
    if fee is not None:
        normal.append("页面手续费 %s；已计入商家总扣款时不重复相加" % money(fee))
        if claimed is not None and abs(fee - claimed) > 0.01:
            risks.append("手续费与商家总扣款不一致，需确认是否包含其他现金项目")
    if displayed is not None and action != "改签":
        normal.append("页面显示应退 %s，与商家方案余额差额 %s" % (money(displayed), money(display_gap)))
        if display_gap > 0.01:
            risks.append("页面显示应退低于商家方案余额，需核对退款口径")
    if refunded > paid + 0.01:
        critical.append("已退现金超过现金实付")
    if action != "改签" and claimed is not None and claimed > unreturned + 0.01:
        critical.append("商家主张现金扣款超过现金未退余额，可能混入券抵扣或其他订单")
    if action != "改签" and rule_gap is not None and rule_gap > 0.01:
        critical.append("商家主张扣款超过规则约定扣款 %s" % money(rule_gap))
    if action == "退款/退票" and rule == "可退/全额退" and claimed is not None and claimed > 0 and reason == "个人原因":
        risks.append("个人原因退款与全额可退规则并存，商家扣款依据不足")
    if state == "已核销/已入场" and action == "退款/退票" and (refunded > 0 or (claimed is not None and claimed > 0)):
        risks.append("电影票已核销或已入场，但存在现金退款或扣款记录，需核对实际观影与订单")
    if state == "已核销/已入场" and unreturned > 0.01:
        risks.append("电影票已核销但仍有现金未退余额，需确认是否属于其他未使用订单")
    if coupon > 0:
        coupon_state = evidence_state(get_text(fields, "券退回状态"))
        if coupon_state is not True:
            risks.append("订单使用优惠券或兑换券，券退回状态未确认")
    if points > 0:
        points_state = evidence_state(get_text(fields, "积分退回状态"))
        if points_state is not True:
            risks.append("订单使用积分抵扣，积分退回状态未确认")
    if requested is None:
        risks.append("缺少有效退改申请时间，无法核对开场截止时间")
    if show is None:
        risks.append("缺少有效开场时间，无法判断是否开场后退改")
    if bought is None:
        risks.append("缺少有效购票时间，无法核对下单与申请顺序")
    if requested and bought and requested < bought:
        critical.append("退改申请时间早于购票时间，时间线异常")
    if hours_before is not None:
        normal.append("距离开场：%.1f小时" % hours_before)
        if hours_before < 0 and action == "退款/退票":
            risks.append("退票申请晚于开场时间，需核对是否已观影及特别退款约定")
        elif 0 <= hours_before < 2 and action != "改签" and claimed is not None and claimed > 0:
            risks.append("开场前不足2小时申请退票且有扣款，需核对截止时间与适用规则")
    if refunded_at and requested and refunded_at < requested:
        risks.append("实际退款时间早于退改申请时间，需核对是否为其他交易")
    if filled(get_text(fields, "承诺退款时间")) and promised is None:
        risks.append("承诺退款时间格式无效")
    if any(word in status_text for word in ("已退款", "已处理", "处理完成", "已结清")) and unreturned > 0.01:
        critical.append("订单状态写已处理，但现金仍显示未退余额 %s" % money(unreturned))
    elif unreturned <= 0.01:
        normal.append("已退现金与现金实付能够对应，未发现现金未退余额")

    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    if claimed is not None and claimed <= 0:
        evidence["扣款明细"] = None
    if refunded <= 0:
        evidence["退款流水"] = None
    if action != "改签":
        evidence["改签凭证"] = None
    if reason in ("个人原因", "非异常退改"):
        evidence["异常公告"] = None
    missing = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and
               not (name == "扣款明细" and claimed is not None and claimed <= 0) and
               not (name == "退款流水" and refunded <= 0) and
               not (name == "改签凭证" and action != "改签") and
               not (name == "异常公告" and reason in ("个人原因", "非异常退改"))]
    if missing:
        risks.append("关键证据缺失：" + "、".join(missing))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if refunded > 0 and evidence.get("退款流水") is not True:
        risks.append("已填报现金退款但缺少对应到账流水")
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写订单号，影院或平台可能无法定位交易")
    reply = norm(get_text(fields, "客服回复"))
    if reply and any(word in reply for word in ("拒绝", "不退", "无法处理", "未回复")):
        risks.append("影院或平台尚未解决或拒绝处理，保留工单号和完整回复")

    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"),
            "办理类型": action, "票状态": state, "退改规则": rule, "异常原因": reason,
            "核心信息缺失": [], "无效字段": [], "现金实付": paid, "券抵扣": coupon,
            "积分抵扣": points, "已退现金": refunded, "商家扣款": claimed,
            "规则扣款": rule_deduction, "手续费": fee, "改签补差价": price_diff,
            "改签费": change_fee, "平台显示应退": displayed, "现金未退": unreturned,
            "按商家主张尚待退": pending, "规则扣款差额": rule_gap, "页面应退差额": display_gap,
            "距离开场小时": hours_before, "正常项": normal, "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not missing and not unknown else "不足",
            "证据齐全": not missing and not unknown, "证据": evidence,
            "购票时间": bought, "开场时间": show, "退改申请时间": requested,
            "承诺退款时间": promised, "实际退款时间": refunded_at}


def check_overdue(result, base_date):
    if result.get("办理类型") == "改签":
        return
    promised = result.get("承诺退款时间")
    pending = result.get("按商家主张尚待退")
    unresolved = pending if pending is not None else result.get("现金未退")
    if unresolved is None or unresolved <= 0.01 or not promised:
        return
    if promised.date() < base_date:
        result["重大问题"].append("超过承诺退款日期仍有未处理现金余额 %s" % money(unresolved))
        result["结论"] = "不通过"
    else:
        result["风险提示"].append("承诺退款日期尚未超过，未处理现金余额 %s；到期后再复核" % money(unresolved))
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    lines = ["# 电影票退改与现金退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "",
             "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"],
             "- 办理类型：%s" % result.get("办理类型"), "- 票状态：%s" % result.get("票状态"),
             "- 退改规则：%s" % result.get("退改规则"), "- 异常原因：%s" % result.get("异常原因"),
             "- 现金实付：%s" % (money(result["现金实付"]) if result.get("现金实付") is not None else "无效"),
             "- 已退现金：%s" % money(result.get("已退现金", 0)),
             "- 现金未退：%s" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
             "- 按商家主张尚待退：%s" % (money(result["按商家主张尚待退"]) if result.get("按商家主张尚待退") is not None else "待商家方案确认"), ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、订单与开场时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 影院/平台 | %s |" % (get_text(fields, "影院") or "未填"),
              "| 订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号")),
              "| 影片 | %s |" % (get_text(fields, "影片") or "未填"),
              "| 购票渠道 | %s |" % (get_text(fields, "购票渠道") or "未填"),
              "| 购票时间 | %s |" % fmt_dt(result.get("购票时间")),
              "| 开场时间 | %s |" % fmt_dt(result.get("开场时间")),
              "| 退改申请时间 | %s |" % fmt_dt(result.get("退改申请时间")),
              "| 承诺退款时间 | %s |" % fmt_dt(result.get("承诺退款时间")),
              "| 实际退款时间 | %s |" % fmt_dt(result.get("实际退款时间")),
              "| 距离开场 | %s |" % ("%.1f小时" % result["距离开场小时"] if result.get("距离开场小时") is not None else "无法计算"), "",
              "## 三、现金与权益金额对照", "", "| 项目 | 金额/状态 |", "| --- | --- |",
              "| 现金实付 | %s |" % (money(result["现金实付"]) if result.get("现金实付") is not None else "无效"),
              "| 券抵扣（不计入现金） | %s |" % money(result.get("券抵扣", 0)),
              "| 积分抵扣（不计入现金） | %s |" % money(result.get("积分抵扣", 0)),
              "| 已退现金 | %s |" % money(result.get("已退现金", 0)),
              "| 商家主张现金扣款 | %s |" % (money(result["商家扣款"]) if result.get("商家扣款") is not None else "未填"),
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 页面手续费 | %s |" % (money(result["手续费"]) if result.get("手续费") is not None else "未填"),
              "| 现金未退 | %s |" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
              "| 按商家主张尚待退 | %s |" % (money(result["按商家主张尚待退"]) if result.get("按商家主张尚待退") is not None else "待商家方案确认"), "",
              "优惠券、兑换券和积分抵扣不是现金实付；券或积分是否返还应单独核对，不与现金退款重复相加。",
              "改签补差价与改签费属于新增现金支出，不等同于退款；页面手续费若已计入商家总扣款，不重复相加。", "",
              "## 四、退改条件与扣款核查", "",
              "- 办理类型：%s" % result.get("办理类型"), "- 票状态：%s" % result.get("票状态"),
              "- 退改规则：%s" % result.get("退改规则"), "- 异常原因：%s" % result.get("异常原因"),
              "- 券退回状态：%s" % (get_text(fields, "券退回状态") or "未填/不适用"),
              "- 积分退回状态：%s" % (get_text(fields, "积分退回状态") or "未填/不适用"),
              "- 商家超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面显示应退与商家方案余额差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"), "",
              "已取票不等于已核销；是否已观影以影院核销和入场记录为准。",
              "个人原因、影院取消、影片撤档和系统支付异常分别核对，不自动套用同一种退改结论。",
              "现金未退、规则扣款差额和券积分退回属于不同核对口径，不直接叠加为最终应退金额。"]
    issues = result.get("重大问题", []) + result.get("风险提示", [])
    lines.extend("- %s" % item for item in issues)
    if not issues:
        lines.append("- 按已填信息未发现明显金额、期限或状态矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        label = "已填" if state is True else ("不适用/无需" if state is None else "待补")
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, label))
    lines += ["", "截图保留影院或平台名称、订单号、影片、场次、票状态、金额和完整上下文；原始凭证由用户自行保管。",
              "", "## 六、退款余额与协商文本", "",
              "本次填报按商家主张尚待退：**%s**。" % (money(result["按商家主张尚待退"]) if result.get("按商家主张尚待退") is not None else "待商家方案确认"), "",
              "该金额只表示现金口径，不等于法定应退金额；券和积分退回另行核对，改签不直接视为退款。", "", "协商申诉文本：", "",
              "> 订单 %s 购买影片%s，开场时间为 %s，本人于 %s 申请%s。现金实付 %s、已退现金 %s，商家目前主张现金扣款 %s，按商家方案尚待退 %s。请提供购票时展示的退改规则、取票及核销记录、逐项扣款明细和退款时间，并单独确认优惠券或积分是否退回。如涉及影院取消、影片撤档或系统异常，请说明适用方案与依据。" %
              (mask_id(get_text(fields, "订单号")), get_text(fields, "影片") or "（未填）", fmt_dt(result.get("开场时间")),
               fmt_dt(result.get("退改申请时间")), result.get("办理类型"),
               money(result["现金实付"]) if result.get("现金实付") is not None else "未填",
               money(result.get("已退现金", 0)), money(result["商家扣款"]) if result.get("商家扣款") is not None else "未填",
               money(result["按商家主张尚待退"]) if result.get("按商家主张尚待退") is not None else "待确认"),
              "", "## 七、平台、影院、支付机构与投诉路径", "",
              "1. 向原购票平台或影院提交书面退改核查申请，保存工单号、规则截图和完整回复。",
              "2. 通过原支付渠道发起交易咨询或争议，保留支付订单号与退款流水。",
              "3. 未解决时通过全国12315平台或属地市场监管渠道投诉，附订单、支付流水、退改规则、核销记录和扣款明细。",
              "4. 涉及格式条款、影院违约或大额争议时咨询律师；涉嫌伪造订单或盗刷时及时止损并视情况报警。",
              "", "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if result.get("办理类型") == "改签":
        actions.append("保存新场次订单、补差价与改签费流水；如需退款另行取得书面方案")
    if result.get("商家扣款") is None and result.get("现金未退") is not None and result["现金未退"] > 0.01:
        actions.append("要求商家书面明确现金扣款项目、适用规则和退款时间")
    if result.get("规则扣款差额") is not None and result["规则扣款差额"] > 0.01:
        actions.append("对商家扣款超过规则约定扣款的差额提交书面异议")
    if result.get("券抵扣", 0) > 0 and evidence_state(get_text(fields, "券退回状态")) is not True:
        actions.append("单独确认优惠券或兑换券是否原路退回及有效期限")
    if result.get("积分抵扣", 0) > 0 and evidence_state(get_text(fields, "积分退回状态")) is not True:
        actions.append("单独确认积分是否返还及到账时间")
    if result.get("异常原因") not in ("个人原因", "非异常退改") and evidence.get("异常公告") is not True:
        actions.append("补充并固定影院取消、影片撤档或系统异常公告")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if result.get("办理类型") != "改签" and result.get("按商家主张尚待退") is not None and result["按商家主张尚待退"] > 0.01:
        actions.append("按商家方案尚待退现金提交退款申请，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、购票规则与原始流水，出现新扣款时继续按订单号核查。")
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息核算，不连接影院、平台、支付机构或监管部门后台，不修改订单，不发起退款。",
              "现金未退、规则扣款差额和券积分退回属于不同核对口径，不直接相加为最终应退金额；最终以订单规则、证据和有权机关处理为准。",
              "本报告不保证处理结果，不构成法律意见。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in ("购票时间", "开场时间", "退改申请时间", "承诺退款时间", "实际退款时间"):
        data[key] = fmt_dt(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="电影票退改与现金退款核查")
    parser.add_argument("input", help="信息采集表 Markdown 路径")
    parser.add_argument("--base", default=date.today().isoformat(), help="报告基准日 YYYY-MM-DD")
    parser.add_argument("--out", help="报告输出路径")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()
    base = parse_date(args.base)
    if base is None:
        error = "基准日期无效，应为 YYYY-MM-DD"
        print(json.dumps({"错误": error}, ensure_ascii=False) if args.json else error)
        return 2
    fields = parse_input(args.input)
    if fields:
        result = analyze(fields)
        check_overdue(result, base)
    else:
        result = empty_result(list(CORE_FIELDS), [], ["采集表不存在或未识别到字段"])
    content = json_output(result, base) if args.json else render_report(fields, result, base)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(content)
    else:
        print(content)
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
