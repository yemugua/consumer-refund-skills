import argparse
import json
import os
import re
import sys
from datetime import date, datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "景区": ("景区/商家", "景区名称", "商家名称", "主办方", "平台名称"),
    "订单号": ("订单编号", "购票订单号", "门票订单号"),
    "购票时间": ("下单时间", "支付时间", "购买时间"),
    "游玩日期": ("入园日期", "使用日期", "演出日期", "出行日期"),
    "退票申请时间": ("退票时间", "申请退款时间", "取消时间", "提交退票时间"),
    "承诺退款时间": ("承诺退款日期", "退款期限", "预计到账时间"),
    "实际退款时间": ("退款到账时间", "最后退款时间"),
    "门票类型": ("票种", "门票种类", "产品类型"),
    "购买渠道": ("购票渠道", "渠道", "售票平台"),
    "退票规则": ("票种规则", "退款规则", "退改规则", "购票条款"),
    "取票状态": ("核销状态", "门票状态", "使用状态"),
    "关闭原因": ("取消原因", "退票原因", "无法入园原因", "停演原因"),
    "已付款": ("已付款总额", "已支付金额", "实付金额", "门票款"),
    "已退款": ("已退金额", "已退款金额", "退款金额"),
    "商家扣款": ("商家主张扣款", "商家主张总扣款", "景区/平台主张扣款", "总扣款", "扣款金额"),
    "规则扣款": ("规则约定扣款", "规则应扣", "约定扣款", "应收手续费"),
    "手续费": ("退票手续费", "服务费", "平台手续费", "页面手续费"),
    "平台显示应退": ("页面显示应退", "订单显示应退", "退款页面金额"),
    "问题描述": ("问题", "争议描述"),
    "订单状态": ("退款状态", "处理状态", "订单处理状态"),
    "订单": ("订单截图", "购票订单", "订单凭证"),
    "支付流水": ("付款流水", "支付凭证"),
    "规则截图": ("退票规则截图", "购票条款截图", "票种规则截图"),
    "状态截图": ("取票状态截图", "取票/核销状态截图", "核销状态截图", "门票状态截图"),
    "关闭公告": ("景区关闭公告", "停演公告", "天气公告", "取消公告"),
    "扣款明细": ("扣款截图", "扣款流水", "退票扣款明细"),
    "退款流水": ("退款凭证", "退款到账流水"),
    "客服回复": ("平台回复", "景区回复", "工单回复"),
}
CORE_FIELDS = ("问题描述", "已付款", "门票类型", "取票状态")
EVIDENCE_FIELDS = ("订单", "支付流水", "规则截图", "状态截图", "关闭公告", "扣款明细", "退款流水")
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


def rule_kind(value):
    text = norm(value)
    if not filled(text):
        return "未明确"
    if any(word in text for word in ("不可退", "不支持退", "售出不退", "一经售出")):
        return "不可退/不支持退票"
    if "有条件" in text or "阶梯" in text or "按时" in text or "扣除" in text:
        return "有条件/按时间扣款"
    if any(word in text for word in ("可退", "免费退", "全额退", "随时退")):
        return "可退/全额退"
    return "需核对原文"


def ticket_kind(value):
    text = norm(value)
    if not filled(text):
        return "未明确"
    if any(word in text for word in ("年卡", "季卡", "月卡")):
        return "期限卡"
    if any(word in text for word in ("套票", "联票", "组合")):
        return "套票/联票"
    if "儿童" in text:
        return "儿童票"
    if any(word in text for word in ("优待", "老人", "学生", "军人", "残疾")):
        return "优待票"
    if "成人" in text:
        return "成人票"
    return str(value).strip()[:50]


def ticket_state(value):
    text = norm(value)
    if any(word in text for word in ("已核销", "已使用", "已入园", "已验票")):
        return "已核销/已使用"
    if any(word in text for word in ("未核销", "未使用", "未入园", "未取票", "未验票")):
        return "未核销/未取票"
    if any(word in text for word in ("已取票", "已出票", "待使用")):
        return "已取票待核销"
    return "未明确"


def closure_kind(value):
    text = norm(value)
    if any(word in text for word in ("景区关闭", "临时关闭", "停演", "活动取消", "演出取消")):
        return "景区/活动取消"
    if any(word in text for word in ("天气", "暴雨", "台风", "大雪", "雷电", "高温")):
        return "天气原因"
    if any(word in text for word in ("政府", "管制", "征用", "安全原因", "安全隐患")):
        return "管制/安全原因"
    if any(word in text for word in ("个人", "行程", "自己", "不去", "改变")):
        return "个人原因"
    if text in ("无", "不适用", "无需"):
        return "非关闭退票"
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
    return {"结论": "待补正", "门票类型": "未明确", "取票状态": "未明确", "退票规则": "未明确",
            "关闭原因": "未明确", "核心信息缺失": core_missing, "无效字段": invalid,
            "已付款": None, "已退款": 0.0, "商家扣款": None, "规则扣款": None, "手续费": None,
            "未退余额": None, "按商家主张尚待退": None, "规则扣款差额": None, "页面应退差额": None,
            "退票提前小时": None, "正常项": notes, "风险提示": [], "重大问题": [],
            "证据状态": "待补正", "证据齐全": False, "购票时间": None, "游玩日期": None,
            "退票申请时间": None, "承诺退款时间": None, "实际退款时间": None}


def analyze(fields):
    core_missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    bought = parse_datetime(get_text(fields, "购票时间"))
    visit = parse_datetime(get_text(fields, "游玩日期"))
    requested = parse_datetime(get_text(fields, "退票申请时间"))
    promised = parse_datetime(get_text(fields, "承诺退款时间"))
    refunded_at = parse_datetime(get_text(fields, "实际退款时间"))
    paid = parse_money(get_text(fields, "已付款"))
    refunded = parse_money(get_text(fields, "已退款"))
    claimed = parse_money(get_text(fields, "商家扣款"))
    rule_deduction = parse_money(get_text(fields, "规则扣款"))
    fee = parse_money(get_text(fields, "手续费"))
    displayed = parse_money(get_text(fields, "平台显示应退"))
    if not filled(get_text(fields, "已退款")):
        refunded = 0.0
    invalid = []
    for name, value in (("已付款", paid), ("商家扣款", claimed), ("规则扣款", rule_deduction),
                        ("手续费", fee), ("平台显示应退", displayed)):
        raw = get_text(fields, name)
        if filled(raw) and (value is None or value < 0):
            invalid.append(name)
    if filled(get_text(fields, "已付款")) and (paid is None or paid <= 0):
        invalid.append("已付款")
    if refunded is None or refunded < 0:
        invalid.append("已退款")
    if core_missing or invalid:
        notes = []
        if core_missing:
            notes.append("核心字段缺失：" + "、".join(core_missing))
        if invalid:
            notes.append("无效字段：" + "、".join(invalid))
        return empty_result(core_missing, invalid, notes)

    normal, risks, critical = [], [], []
    kind = ticket_kind(get_text(fields, "门票类型"))
    state = ticket_state(get_text(fields, "取票状态"))
    rule = rule_kind(get_text(fields, "退票规则"))
    closure = closure_kind(get_text(fields, "关闭原因"))
    status_text = norm(get_text(fields, "订单状态"))
    normal.append("门票类型：%s；取票状态：%s" % (kind, state))
    normal.append("退票规则：%s；关闭原因：%s" % (rule, closure))
    if rule == "未明确":
        risks.append("退票规则未明确，需保存购票时展示的票种退改条款")
    elif rule == "需核对原文":
        risks.append("退票规则需核对完整原文、适用票种与退款截止时间")
    if state == "未明确":
        risks.append("取票或核销状态未明确，无法判断门票是否仍可退")
    if closure == "未明确":
        risks.append("退票或无法入园原因未明确，需区分个人退票与景区关闭")
    elif closure != "非关闭退票" and closure != "个人原因":
        risks.append("涉及%s，需核对关闭公告、适用范围及平台处理方案，不自动认定全额退款" % closure)
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - rule_deduction, 2)) if claimed is not None and rule_deduction is not None else None
    display_base = pending if pending is not None else unreturned
    display_gap = max(0.0, round(display_base - displayed, 2)) if displayed is not None else None
    hours_before = round((visit - requested).total_seconds() / 3600, 1) if visit and requested else None
    normal.append("已付款 %s，已退款 %s，未退余额 %s" % (money(paid), money(refunded), money(unreturned)))
    if claimed is not None:
        normal.append("商家主张总扣款 %s，按商家方案尚待退 %s" % (money(claimed), money(pending)))
    else:
        normal.append("商家未明确总扣款，按商家方案尚待退无法计算")
        if unreturned > 0.01:
            risks.append("商家未明确扣款总额与退款方案，未退余额处理依据不足")
    if rule_deduction is not None:
        gap_text = money(rule_gap) if rule_gap is not None else "待商家扣款确认"
        normal.append("规则约定扣款 %s，商家超过规则差额 %s" % (money(rule_deduction), gap_text))
    elif claimed is not None and claimed > 0:
        risks.append("商家主张扣款但未填写规则约定扣款，无法核对差额")
    if fee is not None:
        normal.append("页面手续费 %s；手续费如已计入商家总扣款，不重复相加" % money(fee))
        if claimed is not None and abs(fee - claimed) > 0.01:
            risks.append("手续费与商家总扣款不一致，需确认总扣款是否包含其他项目")
    if displayed is not None:
        normal.append("退款页面显示应退 %s，与商家方案余额差额 %s" % (money(displayed), money(display_gap)))
        if display_gap > 0.01:
            risks.append("退款页面显示应退低于未退余额，需核对页面口径与扣款项目")
    if refunded > paid + 0.01:
        critical.append("已退款金额超过已付款总额")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("商家主张扣款超过未退余额，可能混入其他订单或未付款项")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("商家主张扣款超过票种规则约定扣款 %s" % money(rule_gap))
    if rule == "不可退/不支持退票" and closure not in ("非关闭退票", "个人原因", "未明确"):
        risks.append("票面写不可退但存在景区关闭或履行障碍，需核对特别约定及公告，不直接套用个人退票规则")
    if rule == "可退/全额退" and claimed is not None and claimed > 0 and closure == "个人原因":
        risks.append("个人原因退票与全额可退规则并存，商家扣款依据不足")
    if state == "已核销/已使用" and (refunded > 0 or (claimed is not None and claimed > 0)):
        risks.append("门票已核销或已使用，但存在退款或扣款记录，需核对实际入园与订单对应关系")
    if state == "已核销/已使用" and unreturned > 0.01:
        risks.append("门票已核销但仍有未退余额，需先确认是否存在其他未使用订单")
    if requested is None:
        risks.append("缺少有效退票申请时间，无法核对退票截止时间")
    if visit is None:
        risks.append("缺少有效游玩日期，无法判断退票提前量")
    if bought is None:
        risks.append("缺少有效购票时间，无法核对下单与退票顺序")
    if requested and bought and requested < bought:
        critical.append("退票申请时间早于购票时间，时间线异常")
    if hours_before is not None:
        normal.append("退票提前量：%.1f小时" % hours_before)
        if hours_before < 0:
            risks.append("退票申请晚于游玩日期，需核对门票使用与退票先后关系")
        elif hours_before < 24 and claimed is not None and claimed > 0:
            risks.append("距游玩不足24小时申请退票且有扣款，需核对阶梯截止时间及实际损失")
    if refunded_at and requested and refunded_at < requested:
        risks.append("实际退款时间早于退票申请时间，需核对是否为其他交易")
    if filled(get_text(fields, "承诺退款时间")) and promised is None:
        risks.append("承诺退款时间格式无效")
    if any(word in status_text for word in ("已退款", "已处理", "处理完成", "已结清")) and unreturned > 0.01:
        critical.append("订单状态写已处理，但金额仍显示未退余额 %s" % money(unreturned))
    elif unreturned <= 0.01:
        normal.append("已退款与已付款能够对应，未发现未退余额")

    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    if claimed is not None and claimed <= 0:
        evidence["扣款明细"] = None
    if refunded <= 0:
        evidence["退款流水"] = None
    if closure in ("非关闭退票", "个人原因"):
        evidence["关闭公告"] = None
    missing = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and
               not (name == "扣款明细" and claimed is not None and claimed <= 0) and
               not (name == "退款流水" and refunded <= 0) and
               not (name == "关闭公告" and closure in ("非关闭退票", "个人原因"))]
    if missing:
        risks.append("关键证据缺失：" + "、".join(missing))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if refunded > 0 and evidence.get("退款流水") is not True:
        risks.append("已填报退款但缺少对应到账流水")
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写订单号，景区或平台可能无法定位交易")
    reply = norm(get_text(fields, "客服回复"))
    if reply and any(word in reply for word in ("拒绝", "不退", "无法处理", "未回复")):
        risks.append("景区或平台尚未解决或拒绝处理，保留工单号和完整回复")

    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"),
            "门票类型": kind, "取票状态": state, "退票规则": rule, "关闭原因": closure,
            "核心信息缺失": [], "无效字段": [], "已付款": paid, "已退款": refunded,
            "商家扣款": claimed, "规则扣款": rule_deduction, "手续费": fee,
            "平台显示应退": displayed, "未退余额": unreturned, "按商家主张尚待退": pending,
            "规则扣款差额": rule_gap, "页面应退差额": display_gap, "退票提前小时": hours_before,
            "正常项": normal, "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not missing and not unknown else "不足",
            "证据齐全": not missing and not unknown, "证据": evidence,
            "购票时间": bought, "游玩日期": visit, "退票申请时间": requested,
            "承诺退款时间": promised, "实际退款时间": refunded_at}


def check_overdue(result, base_date):
    promised = result.get("承诺退款时间")
    pending = result.get("按商家主张尚待退")
    unresolved = pending if pending is not None else result.get("未退余额")
    if unresolved is None or unresolved <= 0.01 or not promised:
        return
    if promised.date() < base_date:
        result["重大问题"].append("超过承诺退款日期仍有未处理余额 %s" % money(unresolved))
        result["结论"] = "不通过"
    else:
        result["风险提示"].append("承诺退款日期尚未超过，未处理余额 %s；到期后再复核" % money(unresolved))
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    lines = ["# 景区门票退票退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "",
             "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"],
             "- 门票类型：%s" % result.get("门票类型"), "- 取票状态：%s" % result.get("取票状态"),
             "- 退票规则：%s" % result.get("退票规则"), "- 关闭原因：%s" % result.get("关闭原因"),
             "- 已付款：%s" % (money(result["已付款"]) if result.get("已付款") is not None else "无效"),
             "- 已退款：%s" % money(result.get("已退款", 0)),
             "- 未退余额：%s" % (money(result["未退余额"]) if result.get("未退余额") is not None else "无法计算"),
             "- 按商家主张尚待退：%s" % (money(result["按商家主张尚待退"]) if result.get("按商家主张尚待退") is not None else "待商家方案确认"), ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、订单与退票时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 景区/商家 | %s |" % (get_text(fields, "景区") or "未填"),
              "| 订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号")),
              "| 购买渠道 | %s |" % (get_text(fields, "购买渠道") or "未填"),
              "| 购票时间 | %s |" % fmt_dt(result.get("购票时间")),
              "| 游玩日期 | %s |" % fmt_dt(result.get("游玩日期")),
              "| 退票申请时间 | %s |" % fmt_dt(result.get("退票申请时间")),
              "| 承诺退款时间 | %s |" % fmt_dt(result.get("承诺退款时间")),
              "| 实际退款时间 | %s |" % fmt_dt(result.get("实际退款时间")),
              "| 退票提前量 | %s |" % ("%.1f小时" % result["退票提前小时"] if result.get("退票提前小时") is not None else "无法计算"), "",
              "## 三、票种规则与金额对照", "", "| 项目 | 金额/状态 |", "| --- | --- |",
              "| 已付款 | %s |" % (money(result["已付款"]) if result.get("已付款") is not None else "无效"),
              "| 已退款 | %s |" % money(result.get("已退款", 0)),
              "| 商家主张总扣款 | %s |" % (money(result["商家扣款"]) if result.get("商家扣款") is not None else "未填"),
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 页面手续费 | %s |" % (money(result["手续费"]) if result.get("手续费") is not None else "未填"),
              "| 页面显示应退 | %s |" % (money(result["平台显示应退"]) if result.get("平台显示应退") is not None else "未填"),
              "| 未退余额 | %s |" % (money(result["未退余额"]) if result.get("未退余额") is not None else "无法计算"),
              "| 按商家主张尚待退 | %s |" % (money(result["按商家主张尚待退"]) if result.get("按商家主张尚待退") is not None else "待商家方案确认"), "",
              "商家主张总扣款应为门票扣款、手续费等项目合计；页面手续费若已计入总扣款，不重复相加。",
              "套票、联票和期限卡只按实际购票订单核算，不把未使用部分自动推算为可退金额。", "",
              "## 四、退票条件与扣款核查", "",
              "- 退票规则：%s" % result.get("退票规则"), "- 取票状态：%s" % result.get("取票状态"),
              "- 关闭原因：%s" % result.get("关闭原因"),
              "- 商家超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面显示应退与商家方案余额差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"), "",
              "景区关闭、天气影响或管制可能与个人退票适用不同约定，应保存关闭公告及平台处理通知。",
              "已取票不等于已核销；是否已入园、是否属于不可退特殊票种，应以订单记录与实际核销为准。",
              "扣款规则、页面应退和实际退款分别核对，不把规则差额与页面差额直接叠加为最终应退金额。"]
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
    lines += ["", "截图保留景区名称、订单号、票种、游玩日期、退改条款、金额和完整上下文；原始凭证由用户自行保管。",
              "", "## 六、退款余额与协商文本", "",
              "本次填报按商家主张尚待退：**%s**。" % (money(result["按商家主张尚待退"]) if result.get("按商家主张尚待退") is not None else "待商家方案确认"), "",
              "该金额不等于法定应退金额；景区关闭、套票部分使用等争议应先核对票种规则与实际核销。", "", "协商申诉文本：", "",
              "> 订单 %s 购买%s，游玩日期为 %s，本人于 %s 申请退票。已付款 %s、已退款 %s，商家目前主张总扣款 %s，按商家方案尚待退 %s。请提供购票时展示的退票规则、取票及核销记录、逐项扣款明细和退款时间；如涉及景区关闭或天气原因，请一并说明适用规则与处理依据。请确认最终退款金额与到账时间。" %
              (mask_id(get_text(fields, "订单号")), result.get("门票类型"), fmt_dt(result.get("游玩日期")),
               fmt_dt(result.get("退票申请时间")), money(result["已付款"]) if result.get("已付款") is not None else "未填",
               money(result.get("已退款", 0)), money(result["商家扣款"]) if result.get("商家扣款") is not None else "未填",
               money(result["按商家主张尚待退"]) if result.get("按商家主张尚待退") is not None else "待确认"),
              "", "## 七、平台、支付机构与投诉路径", "",
              "1. 向原购票平台或景区提交书面退票核查申请，保存工单号、规则截图和完整回复。",
              "2. 通过原支付渠道发起交易咨询或争议，保留支付订单号与退款流水。",
              "3. 未解决时通过全国12315平台或属地市场监管渠道投诉，附订单、支付流水、退改规则、关闭公告和扣款明细。",
              "4. 涉及格式条款效力、景区违约或大额争议时咨询律师；涉嫌伪造订单或盗刷时及时止损并视情况报警。",
              "", "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if result.get("商家扣款") is None and result.get("未退余额") is not None and result["未退余额"] > 0.01:
        actions.append("要求商家书面明确总扣款项目、适用票种规则和退款时间")
    if result.get("规则扣款差额") is not None and result["规则扣款差额"] > 0.01:
        actions.append("对商家扣款超过票种规则约定扣款的差额提交书面异议")
    if result.get("关闭原因") not in ("非关闭退票", "个人原因") and evidence.get("关闭公告") is not True:
        actions.append("补充并固定景区关闭、天气或管制公告及适用范围")
    if result.get("取票状态") == "未明确":
        actions.append("向平台索取取票与核销状态记录")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if result.get("按商家主张尚待退") is not None and result["按商家主张尚待退"] > 0.01:
        actions.append("按商家方案尚待退金额提交退款申请，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、购票规则与原始流水，出现新扣款时继续按订单号核查。")
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息核算，不连接景区、平台、支付机构或监管部门后台，不修改订单，不发起退款。",
              "未退余额、规则扣款差额和页面应退差额属于不同核对口径，不直接相加为最终应退金额；最终以订单规则、证据和有权机关处理为准。",
              "本报告不保证处理结果，不构成法律意见。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in ("购票时间", "游玩日期", "退票申请时间", "承诺退款时间", "实际退款时间"):
        data[key] = fmt_dt(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="景区门票退票退款核查")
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
