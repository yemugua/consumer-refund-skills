import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("清洗机构", "保洁公司", "家政公司", "商家"), "订单号": ("清洗服务订单号", "清洗订单号", "服务订单号", "工单号"),
    "服务类型": ("清洗方式", "服务项目", "清洗类型"), "订单状态": ("清洗状态", "工单状态", "进度"),
    "退订原因": ("退费原因", "取消原因", "退款原因", "争议原因"), "退费规则": ("清洗退费规则", "退款条款", "退订条款"),
    "已付款": ("累计付款", "实付金额", "已付清洗费"), "已退款": ("已退清洗费", "退款金额"),
    "机构扣款": ("机构主张扣款", "平台扣款", "商家扣款"), "规则扣款": ("规则约定扣款", "合同应扣", "约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额", "结算单显示应退"), "计费数量": ("清洗面积", "地毯件数", "面积", "件数"),
    "计费单位": ("计价单位", "收费单位"), "计费单价": ("清洗单价", "每平米单价", "每件单价"),
    "上门费": ("上门服务费", "出勤费"), "取送费": ("取送清洗费", "来回运费", "运输费"), "清洗费已发生": ("清洗费", "已发生清洗费"),
    "除螨费已发生": ("除螨费", "已发生除螨费"), "材料费已发生": ("材料费", "清洗剂费"), "加急费": ("加急服务费", "加急费用"),
    "平台手续费": ("平台服务费", "退款手续费"), "下单日": ("预约日", "订单创建日"), "约定上门日": ("计划上门日", "预约上门日"),
    "实际上门日": ("上门日", "到场日"), "约定取件日": ("预约取件日", "计划取件日"), "实际取件日": ("取件日", "收件日"),
    "清洗完成日": ("完工日", "清洗日"), "约定送回日": ("计划送回日", "预计送回日"), "实际送达日": ("送回日", "送达日"),
    "验收日": ("客户验收日", "签收日"), "取消申请日": ("取消日", "退订申请日"), "承诺退款日": ("承诺退款日期", "预计退款日"),
    "实际退款日": ("退款到账日", "退款日期"), "问题描述": ("问题", "争议描述"), "服务订单": ("订单截图", "清洗订单"),
    "清洗合同": ("服务协议", "保洁合同", "家政合同"), "付款流水": ("付款凭证", "支付记录"), "预约记录": ("预约截图", "派单记录"),
    "取件交接单": ("取件单", "收件单", "取送交接单"), "清洗前照片": ("洗前照片", "污渍照片"), "清洗记录": ("施工记录", "清洗过程记录"),
    "清洗后照片": ("洗后照片", "完工照片"), "送达验收记录": ("送回记录", "验收单", "签收记录"), "退费方案": ("退款方案", "退订结算单"),
    "退款流水": ("退款凭证", "退款到账流水"), "沟通记录": ("客服回复", "协商记录"),
}
CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("上门费", "取送费", "清洗费已发生", "除螨费已发生", "材料费已发生")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "计费单价") + COST_FIELDS + ("加急费", "平台手续费")
EVIDENCE_FIELDS = ("服务订单", "清洗合同", "付款流水", "预约记录", "取件交接单", "清洗前照片", "清洗记录", "清洗后照片", "送达验收记录", "退费方案", "退款流水", "沟通记录")
DATE_FIELDS = ("下单日", "约定上门日", "实际上门日", "约定取件日", "实际取件日", "清洗完成日", "约定送回日", "实际送达日", "验收日", "取消申请日", "承诺退款日", "实际退款日")
EMPTY_TOKENS = ("", "待填", "待补充", "待确认", "未填", "暂无", "无", "没有", "不适用", "无需", "-", "—", "n/a", "na")
NEG_WORDS = ("否", "没有", "无", "未", "不")
POS_WORDS = ("是", "有", "已", "确认", "属实", "存在")


def norm(value):
    return re.sub(r"\s+", "", "" if value is None else str(value))


def filled(value):
    return norm(value).lower() not in EMPTY_TOKENS


def get_text(fields, name):
    for key, value in fields.items():
        if norm(key) == norm(name):
            return value
    for alias in ALIASES.get(name, (name,)):
        for key, value in fields.items():
            if re.sub(r"^\d+[.、)]\s*", "", norm(key)) == norm(alias):
                return value
    return ""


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
        tail = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}.get(right, 0) * 1000 if len(right) == 1 else cn_int(right)
        return cn_int(left) * 10000 + tail
    digits = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    if not all(ch in digits or ch in "十百千" for ch in text):
        return 0
    total = number = 0
    for ch in text:
        if ch in digits:
            number = digits[ch]
        else:
            total += (number or 1) * {"十": 10, "百": 100, "千": 1000}[ch]
            number = 0
    return total + number


def parse_money(value):
    if value is None or not filled(value):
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


def parse_number(value):
    if value is None or not filled(value):
        return None
    match = re.search(r"(-?\d+(?:\.\d+)?)", str(value).replace(",", ""))
    return float(match.group(1)) if match else None


def parse_date(value):
    text = norm(value).replace("年", "-").replace("月", "-").replace("日", "").replace("/", "-").replace(".", "-")
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if not match:
        return None
    try:
        return date(*[int(part) for part in match.groups()])
    except ValueError:
        return None


def money(value):
    return "¥%.2f" % value


def fmt_date(value):
    return value.isoformat() if value else "（未填）"


def mask_id(value):
    text = norm(value)
    if "*" in text:
        return text
    return text[:3] + "***" + text[-3:] if len(text) > 8 else (text[:2] + "***" if text else "（未填）")


def service_kind(value):
    text = norm(value)
    if any(word in text for word in ("取送", "上门收取", "来回运输")):
        return "取送清洗"
    if any(word in text for word in ("上门", "到场清洗", "到家清洗")):
        return "上门清洗"
    if "除螨" in text:
        return "除螨清洗"
    if any(word in text for word in ("地毯", "清洗", "洗护")):
        return "地毯清洗未明确方式"
    return "未明确"


def order_state(value):
    text = norm(value)
    if "取消" in text or "退订" in text:
        return "已取消"
    if any(word in text for word in ("已验收", "已送达", "已送回", "已完成")):
        return "已送达/已验收"
    if any(word in text for word in ("清洗中", "施工中", "已取件")):
        return "清洗中"
    if any(word in text for word in ("已预约", "待上门", "待取件", "已下单")):
        return "已预约/待服务"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    for words, label in ((("上门前取消", "取件前取消", "预约取消"), "服务前取消/需求变更"),
                        (("污渍残留", "清洗不净", "效果不符", "返洗"), "清洗效果不符/污渍残留"),
                        (("缩水", "褪色", "染色", "破损", "损伤", "洗坏"), "清洗损伤/褪色缩水"),
                        (("未履约", "未上门", "未取件", "闭店", "门店关闭"), "预约未履约/闭店"),
                        (("额外收费", "乱扣费", "坐地起价", "面积争议"), "收费争议/额外扣款"),
                        (("延期", "超期", "延迟送回"), "延期交付"),
                        (("重复", "误下单"), "重复下单/操作失误")):
        if any(word in text for word in words):
            return label
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text) or text == "未明确":
        return "未明确"
    if any(word in text for word in ("上门前全退", "上门前取消全退", "上门前退")):
        return "上门前全退"
    if any(word in text for word in ("取件前全退", "取件前取消全退", "取件前退")):
        return "取件前全退"
    if any(word in text for word in ("按面积", "按平米", "按平方")):
        return "按面积结算"
    if any(word in text for word in ("按件", "按块", "按条")):
        return "按件结算"
    if any(word in text for word in ("已清洗不退", "开工后不退", "清洗后不退")):
        return "已清洗不退"
    if any(word in text for word in ("效果不符", "返洗退款", "质量不符")):
        return "效果不符返洗/退款"
    if any(word in text for word in ("协商", "有条件", "扣款")):
        return "有条件/协商扣款"
    return "需核对原文"


def evidence_state(value):
    text = norm(value)
    if text in ("不适用", "无需"):
        return None
    if text.startswith("待"):
        return None
    if any(word in text[:4] for word in NEG_WORDS):
        return False
    if any(word in text for word in POS_WORDS):
        return True
    return True if filled(value) else None


def evidence_exempt(name, kind, state, refunded, unreturned, on_site, picked, completed, delivered):
    if name == "取件交接单":
        return kind != "取送清洗"
    if name == "清洗前照片":
        return not on_site and not picked
    if name == "清洗记录":
        return not completed and state == "已预约/待服务"
    if name == "清洗后照片":
        return not completed and not delivered and state != "已送达/已验收"
    if name == "送达验收记录":
        return kind != "取送清洗" or (not delivered and state != "已送达/已验收")
    if name == "退款流水":
        return refunded <= 0
    if name == "退费方案":
        return unreturned <= 0.01
    return False


def empty_result(missing, invalid, notes):
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确",
            "核心信息缺失": missing, "无效字段": invalid, "已付款": None, "已退款": 0.0, "机构扣款": None, "规则扣款": None,
            "现金未退": None, "按机构方案尚待退": None, "规则扣款差额": None, "页面应退差额": None,
            "计费数量": None, "计费单价": None, "计费测算": None, "清洗费测算差额": None, "费用参考合计": None,
            "扣款超费用参考": None, "正常项": notes, "风险提示": [], "重大问题": [], "证据状态": "待补正", "证据齐全": False,
            "证据": {}, **{name: None for name in DATE_FIELDS}}


def analyze(fields):
    missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    values = {name: parse_money(get_text(fields, name)) for name in MONEY_FIELDS}
    if not filled(get_text(fields, "已退款")):
        values["已退款"] = 0.0
    invalid = [name for name in MONEY_FIELDS if filled(get_text(fields, name)) and (values[name] is None or values[name] < 0)]
    if values["已付款"] is not None and values["已付款"] <= 0:
        invalid.append("已付款")
    if missing or invalid:
        notes = (["核心字段缺失：" + "、".join(missing)] if missing else [])
        if invalid:
            notes.append("无效字段：" + "、".join(invalid))
        return empty_result(missing, invalid, notes)
    paid, refunded, claimed = values["已付款"], values["已退款"], values["机构扣款"]
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - values["规则扣款"], 2)) if claimed is not None and values["规则扣款"] is not None else None
    displayed = values["页面显示应退"]
    display_gap = max(0.0, round((pending if pending is not None else unreturned) - displayed, 2)) if displayed is not None else None
    quantity = parse_number(get_text(fields, "计费数量"))
    unit = norm(get_text(fields, "计费单位")) or "未填"
    quote = round(quantity * values["计费单价"], 2) if quantity is not None and values["计费单价"] is not None else None
    cleaning = values["清洗费已发生"]
    quote_gap = max(0.0, round(cleaning - quote, 2)) if cleaning is not None and quote is not None else None
    costs = [values[name] for name in COST_FIELDS]
    cost_reference = round(sum(value for value in costs if value is not None), 2) if any(value is not None for value in costs) else None
    cost_gap = max(0.0, round(claimed - cost_reference, 2)) if claimed is not None and cost_reference is not None else None
    dates = {name: parse_date(get_text(fields, name)) for name in DATE_FIELDS}
    kind, state = service_kind(get_text(fields, "服务类型")), order_state(get_text(fields, "订单状态"))
    reason, rule = reason_kind(get_text(fields, "退订原因")), rule_kind(get_text(fields, "退费规则"))
    on_site, picked = bool(dates["实际上门日"]), bool(dates["实际取件日"])
    completed, delivered = bool(dates["清洗完成日"]), bool(dates["实际送达日"] or dates["验收日"])
    normal, risks, critical = [], [], []
    normal.extend(["服务类型：%s；订单状态：%s" % (kind, state), "退订原因：%s；退费规则：%s" % (reason, rule),
                   "已付款 %s，已退款 %s，现金未退 %s" % (money(paid), money(refunded), money(unreturned))])
    if claimed is not None:
        normal.append("机构扣款 %s，按机构方案尚待退 %s" % (money(claimed), money(pending)))
    elif unreturned > 0.01:
        risks.append("机构未明确扣款项目与退费结算方案")
    if values["规则扣款"] is not None:
        normal.append("规则约定扣款 %s，机构超过规则差额 %s" % (money(values["规则扣款"]), money(rule_gap) if rule_gap is not None else "待机构扣款确认"))
    elif claimed is not None and claimed > 0:
        risks.append("机构扣款但未填写规则约定扣款，无法核对差额")
    if displayed is not None:
        normal.append("页面显示应退 %s，页面差额 %s" % (money(displayed), money(display_gap)))
        if display_gap > 0.01:
            risks.append("页面显示应退低于核算余额")
    if quote is not None:
        normal.append("计费数量 %s%s × 单价 %s = %s" % (quantity, unit, money(values["计费单价"]), money(quote)))
        if quote_gap > 0.01:
            risks.append("清洗费高于数量乘单价测算 %s，需核对最低收费、加项或面积复测" % money(quote_gap))
    elif filled(get_text(fields, "计费数量")) or filled(get_text(fields, "计费单价")):
        risks.append("计费数量或单价缺失，无法复算清洗费")
    if cost_reference is not None:
        normal.append("上门、取送、清洗、除螨和材料费参考合计 %s，不自动等于可扣款" % money(cost_reference))
    for name in ("加急费", "平台手续费"):
        if values[name] is not None:
            normal.append("%s %s 单列核对，需提供收费依据" % (name, money(values[name])))
            if values[name] > 0.01:
                risks.append("已填%s，需核对公示规则、订单状态与实际扣款路径" % name)
    if kind == "未明确":
        risks.append("服务类型未明确，需区分上门清洗、取送清洗和除螨清洗")
    if state == "未明确":
        risks.append("订单状态未明确，需核对预约、上门取件、清洗、送回与验收节点")
    if reason == "未明确":
        risks.append("退订原因未明确，需区分服务前取消、清洗效果、损伤、未履约和收费争议")
    if rule == "未明确":
        risks.append("退费规则未明确，需保存清洗合同完整条款")
    elif rule in ("需核对原文", "有条件/协商扣款", "按面积结算", "按件结算"):
        risks.append("退费与计价规则需核对完整原文、计价单位、复测和扣款条件")
    if refunded > paid + 0.01:
        critical.append("已退款超过已付款")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过现金未退余额")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构扣款超过规则约定扣款 %s" % money(rule_gap))
    if rule == "上门前全退" and not on_site and claimed is not None and claimed > 0.01:
        critical.append("规则约定上门前全退，且无实际上门记录，但机构仍扣款 %s" % money(claimed))
    if rule == "取件前全退" and not picked and claimed is not None and claimed > 0.01:
        critical.append("规则约定取件前全退，且无实际取件记录，但机构仍扣款 %s" % money(claimed))
    if rule == "已清洗不退" and not dates["清洗完成日"] and claimed is not None and claimed > 0.01:
        critical.append("规则约定已清洗不退，但无清洗完成记录却扣款 %s" % money(claimed))
    if values["上门费"] is not None and values["上门费"] > 0.01 and not on_site:
        risks.append("已填上门费但无实际上门日，需核对出勤和派单记录")
    if values["取送费"] is not None and values["取送费"] > 0.01 and not picked:
        risks.append("已填取送费但无实际取件日，需核对取送任务")
    if cleaning is not None and cleaning > 0.01 and not dates["清洗完成日"]:
        risks.append("已填清洗费但无清洗完成日，需核对施工记录与完成照片")
    if reason == "清洗损伤/褪色缩水" and evidence_state(get_text(fields, "清洗前照片")) is not True:
        risks.append("主张清洗损伤但未确认清洗前照片，需核对原有污渍、损伤与材质")
    if kind == "取送清洗" and state == "已送达/已验收" and not dates["实际送达日"]:
        risks.append("取送订单写已送达验收但无实际送达日")
    if cost_gap is not None and cost_gap > 0.01:
        risks.append("机构扣款高于已填费用参考合计 %s，需核对其他依据" % money(cost_gap))
    if filled(get_text(fields, "计费数量")) and (quantity is None or quantity <= 0):
        risks.append("计费数量无效，应填写正数并注明面积或件数单位")
    if quantity is not None and not filled(get_text(fields, "计费单位")):
        risks.append("计费单位未明确，需注明平方米、㎡、件、块、房间或次")
    for later, earlier in (("约定上门日", "下单日"), ("实际上门日", "下单日"), ("约定取件日", "下单日"), ("实际取件日", "下单日"),
                           ("清洗完成日", "实际上门日"), ("清洗完成日", "实际取件日"), ("约定送回日", "清洗完成日"),
                           ("实际送达日", "清洗完成日"), ("验收日", "实际送达日"), ("实际退款日", "取消申请日")):
        if dates[later] and dates[earlier] and dates[later] < dates[earlier]:
            critical.append("%s早于%s，时间线异常" % (later, earlier))
    if dates["取消申请日"] and dates["清洗完成日"] and dates["取消申请日"] > dates["清洗完成日"]:
        risks.append("取消申请晚于清洗完成，需核对取消是否生效及追加授权")
    if dates["承诺退款日"] and dates["取消申请日"] and dates["承诺退款日"] < dates["取消申请日"]:
        risks.append("承诺退款日早于取消申请日，需核对是否属于其他工单")
    for name, value in dates.items():
        if filled(get_text(fields, name)) and value is None:
            risks.append("%s格式无效" % name)
    status = norm(get_text(fields, "结算状态"))
    balance = pending if pending is not None else unreturned
    if any(word in status for word in ("已结清", "已退款", "处理完成")) and balance > 0.01:
        critical.append("结算状态写已处理，但对应核算余额仍未退 %s" % money(balance))
    elif unreturned <= 0.01:
        normal.append("已退款与已付款能够对应，未发现现金未退余额")
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    exempted = set()
    for name in EVIDENCE_FIELDS:
        if evidence_exempt(name, kind, state, refunded, unreturned, on_site, picked, completed, delivered):
            evidence[name] = None
            exempted.add(name)
    if dates["实际上门日"]:
        evidence["清洗前照片"] = evidence_state(get_text(fields, "清洗前照片"))
        exempted.discard("清洗前照片")
    if dates["实际取件日"]:
        evidence["取件交接单"] = evidence_state(get_text(fields, "取件交接单"))
        evidence["清洗前照片"] = evidence_state(get_text(fields, "清洗前照片"))
        exempted.discard("取件交接单")
        exempted.discard("清洗前照片")
    if dates["清洗完成日"]:
        evidence["清洗记录"] = evidence_state(get_text(fields, "清洗记录"))
        evidence["清洗后照片"] = evidence_state(get_text(fields, "清洗后照片"))
        exempted.discard("清洗记录")
        exempted.discard("清洗后照片")
    if dates["实际送达日"]:
        evidence["送达验收记录"] = evidence_state(get_text(fields, "送达验收记录"))
        exempted.discard("送达验收记录")
    if dates["验收日"]:
        evidence["送达验收记录"] = evidence_state(get_text(fields, "送达验收记录"))
        exempted.discard("送达验收记录")
    missing_evidence = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and name not in exempted]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写清洗服务订单号，机构可能无法定位工单与扣款记录")
    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"), "服务类型": kind, "订单状态": state,
            "退订原因": reason, "退费规则": rule, "核心信息缺失": [], "无效字段": [], "已付款": paid, "已退款": refunded,
            "机构扣款": claimed, "规则扣款": values["规则扣款"], "现金未退": unreturned, "按机构方案尚待退": pending,
            "规则扣款差额": rule_gap, "页面应退差额": display_gap, "计费数量": quantity, "计费单位": unit,
            "计费单价": values["计费单价"], "计费测算": quote, "清洗费测算差额": quote_gap, "费用参考合计": cost_reference,
            "扣款超费用参考": cost_gap, "正常项": normal, "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not missing_evidence and not unknown else "不足", "证据齐全": not missing_evidence and not unknown,
            "证据": evidence, **{name: values[name] for name in COST_FIELDS + ("加急费", "平台手续费")}, **dates}


def check_overdue(result, base_date):
    promised = result.get("承诺退款日")
    balance = result.get("按机构方案尚待退")
    unresolved = balance if balance is not None else result.get("现金未退")
    if not promised or unresolved is None or unresolved <= 0.01:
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
    pending = money(result["按机构方案尚待退"]) if result.get("按机构方案尚待退") is not None else "待机构方案确认"
    lines = ["# 地毯清洗退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result.get("服务类型"), "- 订单状态：%s" % result.get("订单状态"),
             "- 退订原因：%s" % result.get("退订原因"), "- 退费规则：%s" % result.get("退费规则"), "- 已付款：%s" % paid,
             "- 已退款：%s" % money(result.get("已退款", 0)), "- 现金未退：%s" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
             "- 按机构方案尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、预约、清洗与验收时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % (get_text(fields, "机构") or "未填"),
              "| 清洗服务订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, fmt_date(result.get(name))))
    displayed = parse_money(get_text(fields, "页面显示应退"))
    lines += ["", "## 三、付款、退款与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |", "| 已付款 | %s |" % paid,
              "| 已退款 | %s |" % money(result.get("已退款", 0)), "| 机构扣款 | %s |" % claimed,
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 现金未退 | %s |" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
              "| 按机构方案尚待退 | %s |" % pending, "| 页面显示应退 | %s |" % (money(displayed) if displayed is not None else "未填"), "",
              "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。",
              "上门费、取送费、清洗费、除螨费、材料费、加急费和平台手续费分别核对；计价数量乘单价只是报价测算，不自动等于合法扣款。", "",
              "## 四、计价与清洗节点核查", "", "- 服务类型：%s；订单状态：%s" % (result.get("服务类型"), result.get("订单状态")),
              "- 退订原因：%s；退费规则：%s" % (result.get("退订原因"), result.get("退费规则")),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 扣款超费用参考：%s" % (money(result["扣款超费用参考"]) if result.get("扣款超费用参考") is not None else "无法计算"), "",
              "上门前全退、取件前全退、按面积或按件结算、已清洗不退和效果不符返洗退款分别核对；无上门、取件或完工依据时不默认费用发生。",
              "现金未退、报价测算、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；服务退费与地毯损伤索赔分别核查。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    if not result.get("重大问题") and not result.get("风险提示"):
        lines.append("- 按已填信息未发现明显金额、时间线或退费规则矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/待确认" if state is None else "待补")))
    lines += ["", "截图保留机构名称、脱敏订单号、地毯材质尺寸、污渍位置、计价单位、金额和完整上下文；另存原始合同、预约、取件、洗护前后照片、施工、送回验收和沟通凭证。",
              "地毯照片、房屋地址、联系方式和购买凭证可能暴露隐私或财物信息，公开投诉附件应单独脱敏，不上传完整源图或原始支付信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；上门、取送、清洗、除螨、材料、加急、平台手续费和地毯损伤索赔应分别核对，最终以合同、施工事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s使用%s，订单号 %s，当前状态为%s，退订原因为%s。累计已付款 %s、已退款 %s，机构扣款 %s，按机构方案尚待退 %s。请提供服务订单、清洗合同、付款流水、预约记录、取件交接单、清洗前照片、清洗记录、清洗后照片、送达验收记录和扣款依据，逐项说明上门费、取送费、清洗费、除螨费、材料费、加急费及平台手续费如何适用于本次退订，并确认退款日期；如主张地毯损伤，请另行核对原有状态、材质、施工记录和凭证。" %
              (get_text(fields, "机构") or "该机构", result.get("服务类型"), mask_id(get_text(fields, "订单号")), result.get("订单状态"), result.get("退订原因"), paid,
               money(result.get("已退款", 0)), claimed, pending), "", "## 七、机构、平台与投诉路径", "",
              "1. 向清洗机构或下单平台提交书面退订退款核查申请，要求列明预约、上门取件、计价、清洗、送回验收节点和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；涉及格式条款、额外收费或地毯损伤损失时咨询律师。",
              "4. 涉嫌擅自遗弃、调换、诈骗或重大财物损失时及时报警并保全前后照片、交接和沟通记录。", "", "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if result.get("机构扣款") is None and (result.get("现金未退") or 0) > 0.01:
        actions.append("要求机构书面明确扣款项目、适用条款和退款日期")
    if (result.get("规则扣款差额") or 0) > 0.01:
        actions.append("对机构扣款超过规则约定扣款的差额提交书面异议")
    if (result.get("扣款超费用参考") or 0) > 0.01:
        actions.append("核对机构扣款高于已填费用参考的构成与凭证")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if (result.get("按机构方案尚待退") or 0) > 0.01:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、清洗合同、预约与交接、前后照片、计价和原始流水，出现新扣款时继续按订单号核查。")
    lines += ["", "## 九、边界与纪律", "", "本报告按填报信息本地核算，不连接清洗机构、下单平台、支付渠道或监管后台，不修改订单，不发起退款，不处置地毯。",
              "现金未退、报价测算、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；退费与损伤索赔分别处理。",
              "本报告不保证处理结果，不构成法律意见，不替代律师意见；不评估地毯材质或实际价值，不承诺清洗效果或赔偿金额。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in DATE_FIELDS:
        data[key] = fmt_date(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="地毯清洗退订退款核查")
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
    result = analyze(fields) if fields else empty_result(list(CORE_FIELDS), [], ["采集表不存在或未识别到字段"])
    if fields:
        check_overdue(result, base)
    content = json_output(result, base) if args.json else render_report(fields, result, base)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(content)
    else:
        print(content)
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
