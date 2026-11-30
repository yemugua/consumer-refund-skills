import argparse
import json
import os
import re
import sys
from datetime import date, datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "住宿类型": ("酒店类型", "房源类型", "房型", "住宿产品"),
    "入住状态": ("住宿状态", "订单状态", "用房状态"),
    "退订原因": ("取消原因", "退房原因", "争议原因", "无法入住原因"),
    "取消规则": ("退订规则", "退款规则", "退改政策", "取消政策", "订单条款"),
    "订单状态": ("退款进度", "处理状态", "退款状态"),
    "已付款": ("已付款总额", "已支付金额", "实付金额", "住宿实付"),
    "已退款": ("已退金额", "已退款金额", "退款金额"),
    "商家扣款": ("商家主张扣款", "平台主张扣款", "总扣款", "扣款金额"),
    "规则扣款": ("规则约定扣款", "约定扣款", "规则应扣", "应收手续费"),
    "手续费": ("退票手续费", "服务费", "平台手续费", "页面手续费"),
    "平台显示应退": ("页面显示应退", "订单显示应退", "退款页面金额"),
    "商家": ("酒店/民宿/商家", "酒店/民宿", "酒店名称", "民宿名称", "住宿商家", "房源名称"),
    "购买渠道": ("预订渠道", "平台", "预订平台"),
    "预订时间": ("下单时间", "支付时间", "订房时间"),
    "入住时间": ("入住日期", "到店日期", "入住日"),
    "退房时间": ("退房日期", "离店日期", "退房日"),
    "取消申请时间": ("退订时间", "取消时间", "申请退款时间", "提交退订时间"),
    "承诺退款时间": ("承诺退款日期", "预计到账时间", "退款期限"),
    "实际退款时间": ("退款到账时间", "最后退款时间"),
    "问题描述": ("问题", "争议描述"),
    "订单": ("订单截图", "预订凭证", "订单凭证"),
    "支付流水": ("付款流水", "支付凭证"),
    "规则截图": ("退订规则截图", "取消政策截图", "订单条款截图"),
    "状态截图": ("入住状态截图", "订单状态截图", "用房记录截图"),
    "取消公告": ("停业公告", "关闭公告", "无法履约公告", "取消通知"),
    "扣款明细": ("扣款截图", "扣款流水", "退订扣款明细"),
    "退款流水": ("退款凭证", "退款到账流水"),
    "商家损失证据": ("损失凭证", "空房损失证据", "损失证明"),
    "减损证据": ("转售证据", "重新售出凭证", "减损凭证"),
    "客服回复": ("平台回复", "酒店回复", "民宿回复", "工单回复"),
}
CORE_FIELDS = ("问题描述", "住宿类型", "入住状态", "已付款")
EVIDENCE_FIELDS = ("订单", "支付流水", "规则截图", "状态截图", "取消公告", "扣款明细", "退款流水", "客服回复")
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
    total = number = 0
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
    match = re.fullmatch(r"(-?\d+(?:\.\d+)?)元(?:(\d)角?)?(?:(\d)分)?", text)
    if match:
        return float(match.group(1)) + int(match.group(2) or 0) / 10 + int(match.group(3) or 0) / 100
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


def stay_kind(value):
    text = norm(value)
    if any(word in text for word in ("民宿", "客栈", "青旅")):
        return "民宿/客栈"
    if any(word in text for word in ("公寓", "长租", "月租")):
        return "公寓/长租"
    if "钟点" in text:
        return "钟点房"
    if "酒店" in text or "宾馆" in text or "旅馆" in text:
        return "酒店/宾馆"
    return str(value).strip()[:50] if filled(value) else "未明确"


def stay_state(value):
    text = norm(value)
    if any(word in text for word in ("已退房", "已离店", "完成入住", "已结束")):
        return "已退房/已结束"
    if "部分入住" in text or "提前退房" in text:
        return "部分入住/提前退房"
    if any(word in text for word in ("已入住", "入住中", "在住", "已到店")):
        return "已入住"
    if any(word in text for word in ("未入住", "未到店", "未使用", "已取消", "no-show", "noshow")):
        return "未入住/未使用"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("停业", "拆除", "无法履约", "房源下架", "酒店取消", "民宿取消")):
        return "商家取消/无法履约"
    if any(word in text for word in ("到店无房", "满房", "重复预订", "超售", "未预留")):
        return "到店无房/超售"
    if any(word in text for word in ("描述不符", "实物不符", "严重不符", "卫生", "设施", "服务")):
        return "服务/描述不符"
    if any(word in text for word in ("重复扣款", "盗刷", "多扣", "未授权")):
        return "重复扣款/未授权"
    if any(word in text for word in ("个人", "行程", "自己", "不去", "改变", "no-show", "noshow")):
        return "个人原因/未入住"
    if text in ("无", "不适用", "无需"):
        return "非退订事项"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text):
        return "未明确"
    if any(word in text for word in ("不可取消", "不可退", "不支持退", "一经预订", "特价不退")):
        return "不可取消/不可退"
    if any(word in text for word in ("有条件", "阶梯", "扣款", "违约金", "按时", "收取")):
        return "有条件/按时间扣款"
    if any(word in text for word in ("免费取消", "可退", "全额退", "随时退", "入住前")):
        return "可退/有条件免费取消"
    return "需核对原文"


def evidence_state(value):
    text = norm(value)
    if text in ("不适用", "无需"):
        return None
    if any(word in text for word in NEG_WORDS):
        return False
    if any(word in text for word in POS_WORDS):
        return True
    return True if filled(value) else None


def empty_result(missing, invalid, notes):
    return {"结论": "待补正", "住宿类型": "未明确", "入住状态": "未明确", "取消规则": "未明确",
            "退订原因": "未明确", "核心信息缺失": missing, "无效字段": invalid,
            "已付款": None, "已退款": 0.0, "商家扣款": None, "规则扣款": None, "手续费": None,
            "平台显示应退": None, "未退余额": None, "按商家主张尚待退": None,
            "规则扣款差额": None, "页面应退差额": None, "取消提前小时": None,
            "商家主张损失": None, "减损金额": None, "可争辩损失余额": None,
            "正常项": notes, "风险提示": [], "重大问题": [], "证据状态": "待补正",
            "证据齐全": False, "预订时间": None, "入住时间": None, "退房时间": None,
            "取消申请时间": None, "承诺退款时间": None, "实际退款时间": None}


def analyze(fields):
    missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    booked = parse_datetime(get_text(fields, "预订时间"))
    checkin = parse_datetime(get_text(fields, "入住时间"))
    checkout = parse_datetime(get_text(fields, "退房时间"))
    requested = parse_datetime(get_text(fields, "取消申请时间"))
    promised = parse_datetime(get_text(fields, "承诺退款时间"))
    refunded_at = parse_datetime(get_text(fields, "实际退款时间"))
    paid = parse_money(get_text(fields, "已付款"))
    refunded = parse_money(get_text(fields, "已退款"))
    if not filled(get_text(fields, "已退款")):
        refunded = 0.0
    values = {name: parse_money(get_text(fields, name)) for name in
              ("商家扣款", "规则扣款", "手续费", "平台显示应退", "商家主张损失", "减损金额")}
    invalid = []
    if filled(get_text(fields, "已付款")) and (paid is None or paid < 0):
        invalid.append("已付款")
    for name, value in values.items():
        if filled(get_text(fields, name)) and (value is None or value < 0):
            invalid.append(name)
    if refunded is None or refunded < 0:
        invalid.append("已退款")
    if missing or invalid:
        notes = (["核心字段缺失：" + "、".join(missing)] if missing else [])
        if invalid:
            notes.append("无效字段：" + "、".join(invalid))
        return empty_result(missing, invalid, notes)

    normal, risks, critical = [], [], []
    kind, state = stay_kind(get_text(fields, "住宿类型")), stay_state(get_text(fields, "入住状态"))
    reason, rule = reason_kind(get_text(fields, "退订原因")), rule_kind(get_text(fields, "取消规则"))
    claimed, rule_deduction = values["商家扣款"], values["规则扣款"]
    fee, displayed = values["手续费"], values["平台显示应退"]
    loss, mitigated = values["商家主张损失"], values["减损金额"]
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - rule_deduction, 2)) if claimed is not None and rule_deduction is not None else None
    display_base = pending if pending is not None else unreturned
    display_gap = max(0.0, round(display_base - displayed, 2)) if displayed is not None else None
    hours_before = round((checkin - requested).total_seconds() / 3600, 1) if checkin and requested else None
    loss_balance = max(0.0, round(loss - mitigated, 2)) if loss is not None and mitigated is not None else None

    normal.extend(["住宿类型：%s；入住状态：%s" % (kind, state),
                   "退订原因：%s；取消规则：%s" % (reason, rule),
                   "已付款 %s，已退款 %s，未退余额 %s" % (money(paid), money(refunded), money(unreturned))])
    if paid == 0:
        normal.append("已付款为0，按到店现付或尚未支付口径核查，不生成现金退款余额")
    if claimed is not None:
        normal.append("商家主张扣款 %s，按商家方案尚待退 %s" % (money(claimed), money(pending)))
    elif unreturned > 0.01:
        normal.append("商家未明确扣款，按商家方案尚待退无法计算")
        risks.append("商家未明确扣款项目与退款方案，未退余额处理依据不足")
    if rule_deduction is not None:
        normal.append("规则约定扣款 %s，商家超过规则差额 %s" %
                      (money(rule_deduction), money(rule_gap) if rule_gap is not None else "待商家扣款确认"))
    elif claimed is not None and claimed > 0:
        risks.append("商家主张扣款但未填写规则约定扣款，无法核对差额")
    if fee is not None:
        normal.append("页面手续费 %s；如已计入商家总扣款，不重复相加" % money(fee))
        if claimed is not None and abs(fee - claimed) > 0.01:
            risks.append("手续费与商家总扣款不一致，需核对总扣款包含项目")
    if displayed is not None:
        normal.append("页面显示应退 %s，与商家方案余额差额 %s" % (money(displayed), money(display_gap)))
        if display_gap > 0.01:
            risks.append("退款页面显示应退低于核算余额，需核对扣款口径")
    if loss is not None:
        normal.append("商家主张损失 %s；仅作争议线索，不自动认定为应扣金额" % money(loss))
    if mitigated is not None:
        normal.append("已核实减损/转售金额 %s；需与商家损失证据对应" % money(mitigated))
    if loss_balance is not None:
        normal.append("商家主张损失扣除已填减损后的余额 %s；不直接等同法定扣款" % money(loss_balance))

    if rule == "未明确":
        risks.append("取消规则未明确，需保存预订时展示的退订条款及适用房型")
    elif rule == "需核对原文":
        risks.append("取消规则需核对完整原文、时区和截止时间")
    if state == "未明确":
        risks.append("入住状态未明确，无法核对是否已实际用房")
    if reason == "未明确":
        risks.append("退订原因未明确，需区分个人取消、商家违约与到店无房")
    elif reason not in ("个人原因/未入住", "非退订事项"):
        risks.append("涉及%s，需核对取消通知、履约事实和平台方案，不自动套用个人退订规则" % reason)
    if refunded > paid + 0.01:
        critical.append("已退款金额超过已付款总额")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("商家主张扣款超过未退余额，可能混入其他订单或未付款项")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("商家主张扣款超过规则约定扣款 %s" % money(rule_gap))
    if rule == "可退/有条件免费取消" and claimed is not None and claimed > 0 and reason == "个人原因/未入住":
        risks.append("个人退订与可退规则并存，商家扣款依据不足")
    if rule == "不可取消/不可退" and reason not in ("个人原因/未入住", "非退订事项", "未明确"):
        risks.append("订单写不可取消但存在商家履约障碍，需核对特别约定与通知，不直接套用个人退订规则")
    if reason == "到店无房/超售" and state == "未入住/未使用":
        risks.append("到店无房需核对预订确认、到店时间和商家另行安排，不把已付房费直接视为全部损失")
    if state in ("已入住", "部分入住/提前退房", "已退房/已结束") and unreturned > 0.01:
        risks.append("已入住或已结束入住但仍有未退余额，需区分房费、额外消费和住宿押金")
    if loss is not None and mitigated is not None and mitigated > loss:
        risks.append("减损金额超过商家主张损失，需核实是否对应同一房源与时段")
    if loss is not None and evidence_state(get_text(fields, "商家损失证据")) is not True:
        risks.append("商家主张损失但未填报可核对的损失证据")
    if mitigated is not None and mitigated > 0 and evidence_state(get_text(fields, "减损证据")) is not True:
        risks.append("已填报减损金额但未填报转售或减损凭证")
    if requested is None:
        risks.append("缺少有效取消申请时间，无法核对退订截止时间")
    if checkin is None:
        risks.append("缺少有效入住时间，无法计算取消提前量")
    if booked is None:
        risks.append("缺少有效预订时间，无法核对下单与取消顺序")
    if requested and booked and requested < booked:
        critical.append("取消申请时间早于预订时间，时间线异常")
    if hours_before is not None:
        normal.append("取消提前量：%.1f小时" % hours_before)
        if hours_before < 0:
            risks.append("取消申请晚于入住时间，需按实际用房与提前离店事实核查")
        elif hours_before < 24 and claimed is not None and claimed > 0:
            risks.append("距入住不足24小时取消且有扣款，需核对阶梯截止时间及实际履约")
    if checkout and checkin and checkout <= checkin:
        critical.append("退房时间早于或等于入住时间")
    if refunded_at and requested and refunded_at < requested:
        risks.append("实际退款时间早于取消申请时间，需核对是否为其他交易")
    if filled(get_text(fields, "承诺退款时间")) and promised is None:
        risks.append("承诺退款时间格式无效")
    status_text = norm(get_text(fields, "订单状态"))
    if any(word in status_text for word in ("已退款", "已处理", "处理完成", "已结清")) and unreturned > 0.01:
        critical.append("订单状态写已处理，但金额仍显示未退余额 %s" % money(unreturned))
    elif unreturned <= 0.01:
        normal.append("已退款与已付款能够对应，未发现现金未退余额")

    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    reply_raw = norm(get_text(fields, "客服回复"))
    if reply_raw:
        evidence["客服回复"] = False if reply_raw in ("无", "没有", "否") else True
    if claimed is not None and claimed <= 0:
        evidence["扣款明细"] = None
    if refunded <= 0:
        evidence["退款流水"] = None
    if reason in ("个人原因/未入住", "非退订事项"):
        evidence["取消公告"] = None
    missing_evidence = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and
               not (name == "扣款明细" and claimed is not None and claimed <= 0) and
               not (name == "退款流水" and refunded <= 0) and
               not (name == "取消公告" and reason in ("个人原因/未入住", "非退订事项"))]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if refunded > 0 and evidence.get("退款流水") is not True:
        risks.append("已填报退款但缺少对应到账流水")
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写订单号，商家或平台可能无法定位交易")
    reply = norm(get_text(fields, "客服回复"))
    if reply and any(word in reply for word in ("拒绝", "不退", "无法处理", "未回复")):
        risks.append("商家或平台尚未解决或拒绝处理，保留工单号和完整回复")

    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"),
            "住宿类型": kind, "入住状态": state, "取消规则": rule, "退订原因": reason,
            "核心信息缺失": [], "无效字段": [], "已付款": paid, "已退款": refunded,
            "商家扣款": claimed, "规则扣款": rule_deduction, "手续费": fee, "平台显示应退": displayed,
            "未退余额": unreturned, "按商家主张尚待退": pending, "规则扣款差额": rule_gap,
            "页面应退差额": display_gap, "取消提前小时": hours_before,
            "商家主张损失": loss, "减损金额": mitigated, "可争辩损失余额": loss_balance,
            "正常项": normal, "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not missing_evidence and not unknown else "不足",
            "证据齐全": not missing_evidence and not unknown, "证据": evidence,
            "预订时间": booked, "入住时间": checkin, "退房时间": checkout,
            "取消申请时间": requested, "承诺退款时间": promised, "实际退款时间": refunded_at}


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
    paid = money(result["已付款"]) if result.get("已付款") is not None else "无效"
    claimed = money(result["商家扣款"]) if result.get("商家扣款") is not None else "未填"
    pending = money(result["按商家主张尚待退"]) if result.get("按商家主张尚待退") is not None else "待商家方案确认"
    lines = ["# 酒店住宿退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "",
             "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"],
             "- 住宿类型：%s" % result.get("住宿类型"), "- 入住状态：%s" % result.get("入住状态"),
             "- 退订原因：%s" % result.get("退订原因"), "- 取消规则：%s" % result.get("取消规则"),
             "- 已付款：%s" % paid, "- 已退款：%s" % money(result.get("已退款", 0)),
             "- 未退余额：%s" % (money(result["未退余额"]) if result.get("未退余额") is not None else "无法计算"),
             "- 按商家主张尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、订单与住宿时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 酒店/民宿/商家 | %s |" % (get_text(fields, "商家") or "未填"),
              "| 订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号")),
              "| 预订渠道 | %s |" % (get_text(fields, "购买渠道") or "未填"),
              "| 预订时间 | %s |" % fmt_dt(result.get("预订时间")),
              "| 入住时间 | %s |" % fmt_dt(result.get("入住时间")),
              "| 退房时间 | %s |" % fmt_dt(result.get("退房时间")),
              "| 取消申请时间 | %s |" % fmt_dt(result.get("取消申请时间")),
              "| 承诺退款时间 | %s |" % fmt_dt(result.get("承诺退款时间")),
              "| 实际退款时间 | %s |" % fmt_dt(result.get("实际退款时间")),
              "| 取消提前量 | %s |" % ("%.1f小时" % result["取消提前小时"] if result.get("取消提前小时") is not None else "无法计算"), "",
              "## 三、退款与扣款金额对照", "", "| 项目 | 金额/状态 |", "| --- | --- |",
              "| 已付款 | %s |" % paid, "| 已退款 | %s |" % money(result.get("已退款", 0)),
              "| 商家主张扣款 | %s |" % claimed,
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 页面手续费 | %s |" % (money(result["手续费"]) if result.get("手续费") is not None else "未填"),
              "| 页面显示应退 | %s |" % (money(result["平台显示应退"]) if result.get("平台显示应退") is not None else "未填"),
              "| 未退余额 | %s |" % (money(result["未退余额"]) if result.get("未退余额") is not None else "无法计算"),
              "| 按商家主张尚待退 | %s |" % pending, "",
              "未退余额按已付款减已退款核算；到店现付且尚未支付时可为0，不据此生成现金退款余额。",
              "房费、额外消费与住宿押金应在扣款明细中逐项区分；页面手续费如已计入总扣款，不重复相加。", "",
              "## 四、取消条件、履约与损失核查", "",
              "- 退订原因：%s" % result.get("退订原因"), "- 入住状态：%s" % result.get("入住状态"),
              "- 取消规则：%s" % result.get("取消规则"),
              "- 商家超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面显示应退与商家方案余额差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 商家主张损失扣除已填减损后的余额：%s" % (money(result["可争辩损失余额"]) if result.get("可争辩损失余额") is not None else "无法计算"), "",
              "个人取消、到店无房、商家停业与服务不符可能适用不同约定，应保存取消通知、入住记录与平台方案。",
              "商家主张损失、转售减损与规则扣款分别核对；不把损失余额或减损金额自动认定为法定应扣或应退金额。",
              "已入住不代表所有费用不可退，未入住也不自动等于全额可退；按房型、订单规则和实际履约判断。"]
    issues = result.get("重大问题", []) + result.get("风险提示", [])
    lines.extend("- %s" % item for item in issues)
    if not issues:
        lines.append("- 按已填信息未发现明显金额、期限或状态矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" %
                     (name, "已填" if state is True else ("不适用/无需" if state is None else "待补")))
    lines += ["", "截图保留商家名称、订单号、房型、入住日期、取消条款、金额与完整上下文；原始凭证由用户自行保管。",
              "", "## 六、退款余额与协商文本", "", "本次填报按商家主张尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；到店现付、已入住、押金和额外消费争议应先核对订单与实际履约。", "", "协商申诉文本：", "",
              "> 订单 %s 预订%s，入住时间为 %s，本人于 %s 申请取消/退款。已付款 %s、已退款 %s，商家目前主张扣款 %s，按商家方案尚待退 %s。请提供预订时展示的取消规则、入住及退房记录、逐项扣款明细和退款时间；如主张空房损失，请一并说明损失计算、同一房源时段的转售或减损情况。如涉及到店无房、停业或服务不符，请说明替代安排与处理依据。请确认最终退款金额与到账时间。" %
              (mask_id(get_text(fields, "订单号")), result.get("住宿类型"), fmt_dt(result.get("入住时间")),
               fmt_dt(result.get("取消申请时间")), paid, money(result.get("已退款", 0)), claimed, pending),
              "", "## 七、平台、支付机构与投诉路径", "",
              "1. 向原预订平台或住宿商家提交书面退订核查申请，保存工单号、取消规则和完整回复。",
              "2. 通过原支付渠道发起交易咨询或争议，保留支付订单号与退款流水。",
              "3. 未解决时通过全国12315平台或属地市场监管渠道投诉，附订单、支付流水、退订规则、入住记录和扣款明细。",
              "4. 涉及格式条款、商家违约或大额争议时咨询律师；涉嫌伪造订单或盗刷时及时止损并视情况报警。",
              "", "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if result.get("商家扣款") is None and (result.get("未退余额") or 0) > 0.01:
        actions.append("要求商家书面明确总扣款项目、适用取消规则和退款时间")
    if result.get("规则扣款差额") is not None and result["规则扣款差额"] > 0.01:
        actions.append("对商家扣款超过规则约定扣款的差额提交书面异议")
    if result.get("退订原因") not in ("个人原因/未入住", "非退订事项") and evidence.get("取消公告") is not True:
        actions.append("补充并固定取消、停业或到店无房通知及适用范围")
    if result.get("商家主张损失") is not None:
        actions.append("核对商家损失证据及同一房源时段的转售减损情况")
    if result.get("入住状态") == "未明确":
        actions.append("向平台索取入住、退房及房费消费记录")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if result.get("按商家主张尚待退") is not None and result["按商家主张尚待退"] > 0.01:
        actions.append("按商家方案尚待退金额提交退款申请，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、取消规则与原始流水，出现新扣款时继续按订单号核查。")
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息核算，不连接酒店、民宿、平台、支付机构或监管部门后台，不修改订单，不发起退款。",
              "未退余额、规则扣款差额、商家损失与减损金额属于不同核对口径，不直接相加为最终应退金额；最终以订单规则、证据和有权机关处理为准。",
              "本报告不保证处理结果，不构成法律意见。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in ("预订时间", "入住时间", "退房时间", "取消申请时间", "承诺退款时间", "实际退款时间"):
        data[key] = fmt_dt(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="酒店住宿退订退款核查")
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
