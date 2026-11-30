import argparse
import json
import os
import re
import sys
from datetime import date, datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("养老机构", "养老院/护理院", "养老院", "护理院", "机构名称", "商家"),
    "合同号": ("服务合同号", "入住协议号", "协议编号"),
    "机构类型": ("养老类型", "机构类别", "服务类型"),
    "入住状态": ("退住状态", "在住状态", "服务状态"),
    "退住原因": ("退费原因", "取消原因", "离开原因", "退住事由"),
    "退住规则": ("退费规则", "退住条款", "结算规则", "合同条款"),
    "已付款": ("已付款总额", "已支付金额", "实付金额", "现金实付"),
    "已退款": ("已退金额", "已退款金额", "退款金额"),
    "机构扣款": ("机构主张扣款", "商家主张扣款", "总扣款", "扣款金额"),
    "规则扣款": ("规则约定扣款", "约定扣款", "规则应扣"),
    "手续费": ("服务费", "平台手续费", "页面手续费"),
    "页面显示应退": ("平台显示应退", "结算单显示应退", "订单显示应退"),
    "月床位费": ("床位费", "房费", "月床位费标准"),
    "月护理费": ("护理费", "护理费标准", "照护费"),
    "月餐费": ("餐费", "伙食费", "餐饮费"),
    "已发生费用": ("机构主张已发生费用", "机构主张服务费用", "已产生费用"),
    "服务开始日": ("入住日期", "开始服务日期", "入住时间"),
    "服务截止日": ("应服务至", "合同截止日", "计划退住日"),
    "退住申请日": ("申请退住日期", "退住通知日期", "申请日期"),
    "实际退住日": ("离院日期", "实际离院日", "退院日期"),
    "承诺退款日": ("承诺退款日期", "退款期限", "预计退款日"),
    "实际退款日": ("退款到账日", "退款日期"),
    "问题描述": ("问题", "争议描述"),
    "合同": ("入住合同", "服务协议", "合同截图"),
    "付款流水": ("支付流水", "支付凭证"),
    "收费清单": ("收费明细", "费用清单", "收费凭证"),
    "护理记录": ("照护记录", "护理等级记录", "服务记录"),
    "退住结算单": ("退费结算单", "结算单", "退住结算"),
    "退款流水": ("退款凭证", "退款到账流水"),
    "沟通记录": ("客服回复", "工单回复", "协商记录"),
}
CORE_FIELDS = ("问题描述", "机构类型", "入住状态", "已付款")
EVIDENCE_FIELDS = ("合同", "付款流水", "收费清单", "护理记录", "退住结算单", "退款流水", "沟通记录")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "手续费", "页面显示应退",
                "住宿押金", "已退押金", "月床位费", "月护理费", "月餐费", "已发生费用", "长护险抵扣", "医保抵扣")
EMPTY_TOKENS = ("", "待填", "待补充", "未填", "暂无", "无", "没有", "不适用", "无需", "-", "—", "n/a", "na")
NEG_WORDS = ("否", "没有", "无", "未", "不")
POS_WORDS = ("是", "有", "已", "确认", "属实", "存在")
CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def norm(value):
    return re.sub(r"\s+", "", "" if value is None else str(value))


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
        return number * 10000 if "万" in suffix else (number * 1000 if "千" in suffix else number)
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


def fmt_date(value):
    return value.isoformat() if value else "（未填或无效）"


def mask_id(value):
    text = norm(value)
    if not filled(text):
        return "（未填）"
    return text[:2] + "***" if len(text) <= 6 else text[:3] + "***" + text[-3:]


def institution_kind(value):
    text = norm(value)
    if any(word in text for word in ("护理院", "护理型", "医养")):
        return "护理院/医养结合"
    if any(word in text for word in ("养老公寓", "老年公寓", "持续照料")):
        return "养老公寓/CCRC"
    if any(word in text for word in ("居家", "社区", "驿站", "日间照料")):
        return "社区/居家养老"
    if "养老院" in text or "敬老院" in text:
        return "养老院"
    return str(value).strip()[:50] if filled(value) else "未明确"


def resident_state(value):
    text = norm(value)
    if any(word in text for word in ("已退住", "已离院", "已退院", "服务终止", "已结束")):
        return "已退住/已结束"
    if any(word in text for word in ("住院", "转院", "暂停服务", "临时离开")):
        return "住院/暂停服务"
    if any(word in text for word in ("在住", "已入住", "正在服务", "入住中")):
        return "在住/服务中"
    if any(word in text for word in ("未入住", "未开始", "已取消")):
        return "未入住/未开始"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("停业", "关闭", "无法履约", "取消服务", "搬迁")):
        return "机构停业/无法履约"
    if any(word in text for word in ("死亡", "身故")):
        return "老人身故"
    if any(word in text for word in ("住院", "转院", "医疗", "病情")):
        return "住院/转院或健康变化"
    if any(word in text for word in ("安全", "虐待", "伤害", "事故", "服务不符", "缩水", "护理不符")):
        return "服务/安全争议"
    if any(word in text for word in ("个人", "家属", "自己", "不便", "不再入住")):
        return "个人/家庭原因"
    if text in ("无", "不适用", "无需"):
        return "非退住事项"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text):
        return "未明确"
    if any(word in text for word in ("不可退", "不退费", "概不退还", "一经入住")):
        return "不可退/高额扣款条款"
    if any(word in text for word in ("按日", "按月", "实际发生", "据实结算")):
        return "按实际服务结算"
    if any(word in text for word in ("阶梯", "违约金", "提前通知", "扣款", "有条件")):
        return "有条件/阶梯扣款"
    if any(word in text for word in ("可退", "随时退", "全额退", "剩余退", "剩余费用退")):
        return "可退/剩余费用退还"
    return "需核对原文"


def care_level(value):
    text = norm(value)
    if not filled(text):
        return "未明确"
    for label, words in (("特护/完全失能", ("特护", "完全失能", "全护理")),
                         ("重度/失能", ("重度", "失能", "三级")),
                         ("中度/半失能", ("中度", "半失能", "二级")),
                         ("轻度/自理", ("轻度", "自理", "一级"))):
        if any(word in text for word in words):
            return label
    return str(value).strip()[:30]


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
    return {"结论": "待补正", "机构类型": "未明确", "入住状态": "未明确", "退住原因": "未明确",
            "退住规则": "未明确", "约定护理等级": "未明确", "实际护理等级": "未明确",
            "核心信息缺失": missing, "无效字段": invalid, "已付款": None, "已退款": 0.0,
            "机构扣款": None, "规则扣款": None, "现金未退": None, "按机构主张尚待退": None,
            "规则扣款差额": None, "页面应退差额": None, "押金未退": None,
            "月费参考日额": None, "现金与抵扣说明": [], "正常项": notes, "风险提示": [],
            "重大问题": [], "证据状态": "待补正", "证据齐全": False, "服务开始日": None,
            "服务截止日": None, "退住申请日": None, "实际退住日": None,
            "承诺退款日": None, "实际退款日": None}


def analyze(fields):
    missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    values = {name: parse_money(get_text(fields, name)) for name in MONEY_FIELDS}
    if not filled(get_text(fields, "已退款")):
        values["已退款"] = 0.0
    if not filled(get_text(fields, "已退押金")):
        values["已退押金"] = 0.0
    invalid = []
    if filled(get_text(fields, "已付款")) and (values["已付款"] is None or values["已付款"] < 0):
        invalid.append("已付款")
    for name in MONEY_FIELDS:
        if name == "已付款":
            continue
        if filled(get_text(fields, name)) and (values[name] is None or values[name] < 0):
            invalid.append(name)
    if missing or invalid:
        notes = (["核心字段缺失：" + "、".join(missing)] if missing else [])
        if invalid:
            notes.append("无效字段：" + "、".join(invalid))
        return empty_result(missing, invalid, notes)

    paid, refunded, claimed = values["已付款"], values["已退款"], values["机构扣款"]
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_deduction = values["规则扣款"]
    rule_gap = max(0.0, round(claimed - rule_deduction, 2)) if claimed is not None and rule_deduction is not None else None
    displayed = values["页面显示应退"]
    display_base = pending if pending is not None else unreturned
    display_gap = max(0.0, round(display_base - displayed, 2)) if displayed is not None else None
    deposit, deposit_refunded = values["住宿押金"], values["已退押金"]
    deposit_balance = max(0.0, round(deposit - deposit_refunded, 2)) if deposit is not None else None
    monthly_known = [values[name] for name in ("月床位费", "月护理费", "月餐费") if values[name] is not None]
    daily_reference = round(sum(monthly_known) / 30, 2) if monthly_known else None
    started, until = parse_date(get_text(fields, "服务开始日")), parse_date(get_text(fields, "服务截止日"))
    requested, departed = parse_date(get_text(fields, "退住申请日")), parse_date(get_text(fields, "实际退住日"))
    promised, refunded_at = parse_date(get_text(fields, "承诺退款日")), parse_date(get_text(fields, "实际退款日"))
    normal, risks, critical, benefit_notes = [], [], [], []
    kind = institution_kind(get_text(fields, "机构类型"))
    state = resident_state(get_text(fields, "入住状态"))
    reason, rule = reason_kind(get_text(fields, "退住原因")), rule_kind(get_text(fields, "退住规则"))
    agreed, actual = care_level(get_text(fields, "约定护理等级")), care_level(get_text(fields, "实际护理等级"))
    normal.extend(["机构类型：%s；入住状态：%s" % (kind, state),
                   "退住原因：%s；退住规则：%s" % (reason, rule),
                   "约定护理等级：%s；实际护理等级：%s" % (agreed, actual),
                   "已付款 %s，已退款 %s，现金未退 %s" % (money(paid), money(refunded), money(unreturned))])
    if paid == 0:
        normal.append("现金实付为0，按尚未支付或费用由抵扣承担的口径核查，不生成现金退款余额")
    if claimed is not None:
        normal.append("机构主张扣款 %s，按机构方案尚待退 %s" % (money(claimed), money(pending)))
    elif unreturned > 0.01:
        normal.append("机构未明确扣款，按机构方案尚待退无法计算")
        risks.append("机构未明确扣款项目与退住结算方案，现金未退处理依据不足")
    if rule_deduction is not None:
        normal.append("规则约定扣款 %s，机构超过规则差额 %s" %
                      (money(rule_deduction), money(rule_gap) if rule_gap is not None else "待机构扣款确认"))
    elif claimed is not None and claimed > 0:
        risks.append("机构主张扣款但未填写规则约定扣款，无法核对差额")
    if values["手续费"] is not None:
        normal.append("页面手续费 %s；如已计入机构总扣款，不重复相加" % money(values["手续费"]))
        if claimed is not None and values["手续费"] > 0.01 and abs(values["手续费"] - claimed) > 0.01:
            risks.append("手续费与机构总扣款不一致，需核对总扣款包含项目")
    if displayed is not None:
        normal.append("结算单显示应退 %s，与机构方案余额差额 %s" % (money(displayed), money(display_gap)))
        if display_gap > 0.01:
            risks.append("结算单显示应退低于核算余额，需核对结算口径")
    if deposit is not None:
        normal.append("住宿押金 %s，已退押金 %s，押金未退 %s；押金余额不重复加入现金尚待退" %
                      (money(deposit), money(deposit_refunded or 0), money(deposit_balance)))
    if daily_reference is not None:
        normal.append("已填月床位费、护理费和餐费折算日参考 %s；仅作比较，不自动确定应扣天数" % money(daily_reference))
    incurred = values["已发生费用"]
    if incurred is not None:
        normal.append("机构主张已发生费用 %s；应与收费清单和服务期间对应，不重复加入总扣款" % money(incurred))
        if claimed is not None and incurred > claimed + 0.01:
            risks.append("机构主张已发生费用超过总扣款，需核对总扣款是否已包含该项目")
    benefit_notes.append("长护险抵扣 %s、医保抵扣 %s不计入现金实付，也不自动转为现金退款" %
                         (money(values["长护险抵扣"] or 0), money(values["医保抵扣"] or 0)))
    if (values["长护险抵扣"] or 0) > 0 or (values["医保抵扣"] or 0) > 0:
        status = norm(get_text(fields, "抵扣结算状态"))
        benefit_notes.append("抵扣结算状态：%s" % (status or "未填"))
        if status not in ("已核对", "已结算", "核对完成", "不涉及退回"):
            risks.append("存在长护险或医保抵扣，抵扣结算与退住期间对应关系尚未确认")
    normal.extend(benefit_notes)

    if rule == "未明确":
        risks.append("退住规则未明确，需保存入住合同与结算条款")
    elif rule == "需核对原文":
        risks.append("退住规则需核对完整原文、费用组成和通知期限")
    if state == "未明确":
        risks.append("入住状态未明确，无法核对实际服务期间")
    if reason == "未明确":
        risks.append("退住原因未明确，需区分个人退住、机构履约与安全服务争议")
    elif reason not in ("个人/家庭原因", "非退住事项"):
        risks.append("涉及%s，需核对合同、服务记录和机构处理方案，不自动套用个人退住规则" % reason)
    if agreed == "未明确" or actual == "未明确":
        risks.append("约定或实际护理等级未明确，护理费标准无法对应")
    elif agreed != actual:
        risks.append("约定护理等级与实际护理等级不一致，需核对评估记录与收费依据")
    if refunded > paid + 0.01:
        critical.append("已退款金额超过已付款总额")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构主张扣款超过现金未退余额，可能混入其他费用或抵扣项目")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构主张扣款超过规则约定扣款 %s" % money(rule_gap))
    if deposit_balance is not None and deposit_refunded is not None and deposit_refunded > deposit + 0.01:
        critical.append("已退押金超过已付押金")
    if deposit is not None and deposit > paid + 0.01:
        risks.append("押金金额超过已付款，需确认已付款是否包含押金")
    if deposit_balance is not None and deposit_balance > unreturned + 0.01:
        risks.append("押金未退超过现金未退，需核对已付款与已退款是否包含押金")
    if state in ("在住/服务中", "住院/暂停服务") and unreturned > 0.01:
        risks.append("仍在住或服务暂停但存在现金未退，需核对服务是否实际终止")
    if until and departed and departed > until:
        risks.append("实际退住日晚于计划服务截止日，需核对延长服务费用")
    if requested and started and requested < started:
        critical.append("退住申请日早于服务开始日，时间线异常")
    if refunded_at and requested and refunded_at < requested:
        risks.append("实际退款日早于退住申请日，需核对是否为其他交易")
    for name, value in (("服务开始日", started), ("服务截止日", until), ("退住申请日", requested), ("实际退住日", departed)):
        if filled(get_text(fields, name)) and value is None:
            risks.append("%s格式无效" % name)
    if filled(get_text(fields, "承诺退款日")) and promised is None:
        risks.append("承诺退款日格式无效")
    status = norm(get_text(fields, "结算状态"))
    if any(word in status for word in ("已结清", "已退款", "处理完成")):
        status_balance = pending if pending is not None else unreturned
        if status_balance > 0.01:
            critical.append("结算状态写已处理，但对应核算余额仍未退 %s" % money(status_balance))
    elif unreturned <= 0.01:
        normal.append("已退款与已付款能够对应，未发现现金未退余额")

    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    if claimed is not None and claimed <= 0:
        evidence["收费清单"] = None
    if refunded <= 0:
        evidence["退款流水"] = None
    reply = norm(get_text(fields, "沟通记录"))
    if reply:
        evidence["沟通记录"] = False if reply in ("无", "没有", "否") else True
    missing_evidence = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and
               not (name == "收费清单" and claimed is not None and claimed <= 0) and
               not (name == "退款流水" and refunded <= 0)]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if refunded > 0 and evidence.get("退款流水") is not True:
        risks.append("已填报退款但缺少对应到账流水")
    if not filled(get_text(fields, "合同号")):
        risks.append("未填写合同号，机构可能无法定位入住协议与结算记录")
    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"),
            "机构类型": kind, "入住状态": state, "退住原因": reason, "退住规则": rule,
            "约定护理等级": agreed, "实际护理等级": actual, "核心信息缺失": [], "无效字段": [],
            "已付款": paid, "已退款": refunded, "机构扣款": claimed, "规则扣款": rule_deduction,
            "现金未退": unreturned, "按机构主张尚待退": pending, "规则扣款差额": rule_gap,
            "页面应退差额": display_gap, "押金未退": deposit_balance, "月费参考日额": daily_reference,
            "现金与抵扣说明": benefit_notes, "正常项": normal, "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not missing_evidence and not unknown else "不足",
            "证据齐全": not missing_evidence and not unknown, "证据": evidence,
            "服务开始日": started, "服务截止日": until, "退住申请日": requested,
            "实际退住日": departed, "承诺退款日": promised, "实际退款日": refunded_at}


def check_overdue(result, base_date):
    promised = result.get("承诺退款日")
    pending = result.get("按机构主张尚待退")
    unresolved = pending if pending is not None else result.get("现金未退")
    if unresolved is None or unresolved <= 0.01 or not promised:
        return
    if promised < base_date:
        result["重大问题"].append("超过承诺退款日期仍有未处理现金余额 %s" % money(unresolved))
        result["结论"] = "不通过"
    else:
        result["风险提示"].append("承诺退款日期尚未超过，未处理现金余额 %s；到期后再复核" % money(unresolved))
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    paid = money(result["已付款"]) if result.get("已付款") is not None else "无效"
    claimed = money(result["机构扣款"]) if result.get("机构扣款") is not None else "未填"
    pending = money(result["按机构主张尚待退"]) if result.get("按机构主张尚待退") is not None else "待机构方案确认"
    lines = ["# 养老机构退住退费与护理费核查报告", "", "报告基准日：%s" % base_date.isoformat(), "",
             "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"],
             "- 机构类型：%s" % result.get("机构类型"), "- 入住状态：%s" % result.get("入住状态"),
             "- 退住原因：%s" % result.get("退住原因"), "- 退住规则：%s" % result.get("退住规则"),
             "- 已付款：%s" % paid, "- 已退款：%s" % money(result.get("已退款", 0)),
             "- 现金未退：%s" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
             "- 按机构主张尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、入住与退住时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 养老机构/护理院 | %s |" % (get_text(fields, "机构") or "未填"),
              "| 合同号（脱敏） | %s |" % mask_id(get_text(fields, "合同号")),
              "| 服务开始日 | %s |" % fmt_date(result.get("服务开始日")),
              "| 服务截止日 | %s |" % fmt_date(result.get("服务截止日")),
              "| 退住申请日 | %s |" % fmt_date(result.get("退住申请日")),
              "| 实际退住日 | %s |" % fmt_date(result.get("实际退住日")),
              "| 承诺退款日 | %s |" % fmt_date(result.get("承诺退款日")),
              "| 实际退款日 | %s |" % fmt_date(result.get("实际退款日")), "",
              "## 三、现金、押金与抵扣金额对照", "", "| 项目 | 金额/状态 |", "| --- | --- |",
              "| 已付款 | %s |" % paid, "| 已退款 | %s |" % money(result.get("已退款", 0)),
              "| 机构主张扣款 | %s |" % claimed,
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 页面手续费 | %s |" % (money(parse_money(get_text(fields, "手续费"))) if parse_money(get_text(fields, "手续费")) is not None else "未填"),
              "| 结算单显示应退 | %s |" % (money(parse_money(get_text(fields, "页面显示应退"))) if parse_money(get_text(fields, "页面显示应退")) is not None else "未填"),
              "| 现金未退 | %s |" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
              "| 按机构主张尚待退 | %s |" % pending,
              "| 押金未退 | %s |" % (money(result["押金未退"]) if result.get("押金未退") is not None else "未填"), "",
              "现金未退按已付款减已退款核算；已付款包含实际交付的床位费、护理费、餐费、押金等现金项目。",
              "押金余额只作单独核对，不重复加入现金尚待退；长护险和医保抵扣不计入现金实付，也不自动转为现金退款。", "",
              "## 四、退住规则、护理等级与费用核查", "",
              "- 退住原因：%s" % result.get("退住原因"), "- 入住状态：%s" % result.get("入住状态"),
              "- 退住规则：%s" % result.get("退住规则"),
              "- 约定护理等级：%s" % result.get("约定护理等级"), "- 实际护理等级：%s" % result.get("实际护理等级"),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 结算单显示应退与机构方案余额差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"), "",
              "个人退住、住院转院、机构停业和服务安全争议分别核对，不自动套用同一结算规则。",
              "护理费按约定等级、实际评估与收费清单对应；月费折算日额只作比较，不自动确定应扣天数。",
              "现金未退、押金、抵扣、规则差额和页面差额分别核对，不直接叠加为最终应退金额。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    if not result.get("重大问题") and not result.get("风险提示"):
        lines.append("- 按已填信息未发现明显金额、护理等级或状态矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" %
                     (name, "已填" if state is True else ("不适用/无需" if state is None else "待补")))
    lines += ["", "截图保留机构名称、合同号、老人姓名脱敏、护理等级、服务期间、金额与完整上下文；原始凭证由用户自行保管。",
              "", "## 六、退款余额与协商文本", "", "本次填报按机构主张尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；护理费、餐费、押金和长护险抵扣应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 合同 %s 对应服务自 %s 起，本人于 %s 申请退住，实际退住日为 %s。已付款 %s、已退款 %s，机构目前主张扣款 %s，按机构方案尚待退 %s。请提供入住合同、约定与实际护理等级、逐项收费清单、实际服务期间、押金结算、长护险或医保抵扣结算和退款时间。请确认最终退款金额与到账日期；如涉及停业、住院转院或服务安全争议，请说明适用规则与处理依据。" %
              (mask_id(get_text(fields, "合同号")), fmt_date(result.get("服务开始日")), fmt_date(result.get("退住申请日")),
               fmt_date(result.get("实际退住日")), paid, money(result.get("已退款", 0)), claimed, pending),
              "", "## 七、机构、支付机构与投诉路径", "",
              "1. 向养老机构提交书面退住结算核查申请，保存工单号、合同和完整回复。",
              "2. 通过原支付渠道发起交易咨询或争议，保留支付订单号与退款流水。",
              "3. 未解决时向属地民政、卫生健康、市场监管部门或全国12315平台投诉，附合同、收费清单、护理记录和结算单。",
              "4. 涉及诊疗行为、护理伤害或大额争议时咨询律师并视情况申请鉴定；涉嫌诈骗、虐待或盗刷时及时止损并报警。",
              "", "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if result.get("机构扣款") is None and (result.get("现金未退") or 0) > 0.01:
        actions.append("要求机构书面明确总扣款项目、适用退住规则和退款日期")
    if result.get("规则扣款差额") is not None and result["规则扣款差额"] > 0.01:
        actions.append("对机构扣款超过规则约定扣款的差额提交书面异议")
    if result.get("约定护理等级") != result.get("实际护理等级"):
        actions.append("核对约定与实际护理等级、评估日期和护理费收费依据")
    if result.get("押金未退") is not None and result["押金未退"] > 0.01:
        actions.append("单独核对住宿押金退还条件与到账流水")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if result.get("按机构主张尚待退") is not None and result["按机构主张尚待退"] > 0.01:
        actions.append("按机构方案尚待退金额提交退款申请，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、入住合同与原始流水，出现新扣款时继续按合同号核查。")
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息核算，不连接养老机构、民政、卫健、支付机构或监管部门后台，不修改合同，不发起退款。",
              "现金未退、押金、抵扣、规则差额和页面差额属于不同核对口径，不直接相加为最终应退金额；最终以合同规则、服务证据和有权机关处理为准。",
              "本报告不保证处理结果，不构成法律意见。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in ("服务开始日", "服务截止日", "退住申请日", "实际退住日", "承诺退款日", "实际退款日"):
        data[key] = fmt_date(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="养老机构退住退费与护理费核查")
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
