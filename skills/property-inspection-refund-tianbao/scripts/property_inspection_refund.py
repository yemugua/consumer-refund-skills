import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("验房机构", "验房公司", "查验机构"), "订单号": ("验房订单号", "服务订单号", "工单号"),
    "服务类型": ("验房项目", "查验类型"), "订单状态": ("工单状态", "进度"),
    "退订原因": ("退费原因", "取消原因", "退款原因", "争议原因"), "退费规则": ("验房退费条款", "退款条款", "预约取消条款"),
    "已付款": ("累计付款", "实付金额", "已付验房费"), "已退款": ("已退验房费", "退款金额"),
    "机构扣款": ("机构主张扣款", "平台扣款", "商家扣款"), "规则扣款": ("规则约定扣款", "合同应扣", "约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额", "结算单显示应退"), "定金已付": ("验房定金", "已付定金"),
    "卡余额": ("验房卡余额", "套餐余额", "会员卡余额"), "计费数量": ("计费面积", "服务数量", "数量", "面积"),
    "计费单位": ("计价单位", "收费单位"), "计费单价": ("验房单价", "每平方米单价", "每项单价"),
    "基础验房费": ("验房服务费", "基础项目费", "查验费"), "面积补差费": ("面积差价", "超面积补差"),
    "陪验费": ("陪验服务费", "陪同验房费"), "检测费": ("检测加项费", "空气质量检测费"),
    "报告费": ("验房报告费", "报告制作费"), "交通费": ("上门交通费", "远程交通费"),
    "复查费": ("复验费", "二次验房费"), "加项费": ("加项服务费", "额外项目费"),
    "加急费": ("加急服务费", "加急费用"), "平台手续费": ("平台服务费", "退款手续费"),
    "下单日": ("预约日", "订单创建日"), "预约上门日": ("约定上门日", "计划到场日"), "实际到场日": ("到场日", "上门日", "核销日"),
    "方案确认日": ("服务方案确认日", "项目确认日"), "查验开始日": ("验房开始日", "开始查验日"),
    "查验完成日": ("验房完成日", "完成查验日"), "报告交付日": ("报告出具日", "报告发送日"),
    "验收日": ("客户验收日", "签收日"), "取消申请日": ("取消日", "退订申请日"),
    "承诺退款日": ("承诺退款日期", "预计退款日"), "实际退款日": ("退款到账日", "退款日期"),
    "房屋信息": ("小区楼栋", "房屋位置", "房产信息"), "验房人员": ("验房师", "服务人员", "机构联系人"), "问题描述": ("问题", "争议描述"),
    "服务订单": ("订单截图", "预约订单"), "服务协议": ("服务合同", "验房协议", "预约条款"),
    "付款流水": ("付款凭证", "支付记录"), "预约记录": ("预约截图", "派单记录"),
    "到场记录": ("到场单", "签到记录", "核销单"), "查验前照片": ("验房前照片", "接房照片", "现场原图"),
    "服务方案确认单": ("方案确认单", "项目确认单", "验房方案"), "检测记录": ("检测记录", "仪器记录", "加项记录"),
    "查验记录": ("查验记录", "验房过程记录"), "现场照片": ("验房照片", "现场图片", "问题照片"),
    "报告交付验收记录": ("报告交付记录", "报告验收记录", "签收记录"), "报告状态": ("材料状态", "交付状态"), "退费方案": ("退款方案", "退订结算单"),
    "退款流水": ("退款凭证", "退款到账流水"), "沟通记录": ("客服回复", "协商记录"),
}
CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("基础验房费", "面积补差费", "陪验费", "检测费", "报告费", "交通费", "复查费", "加项费")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "定金已付", "卡余额", "计费单价") + COST_FIELDS + ("加急费", "平台手续费")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "到场记录", "查验前照片", "服务方案确认单", "检测记录", "查验记录", "现场照片", "报告交付验收记录", "退费方案", "退款流水", "沟通记录")
DATE_FIELDS = ("下单日", "预约上门日", "实际到场日", "方案确认日", "查验开始日", "查验完成日", "报告交付日", "验收日", "取消申请日", "承诺退款日", "实际退款日")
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
    text = text.translate(str.maketrans("壹贰叁肆伍陆柒捌玖拾佰仟", "一二三四五六七八九十百千"))
    if text.isdigit():
        return int(text)
    if "亿" in text:
        left, right = text.split("亿", 1)
        return cn_int(left) * 100000000 + cn_int(right)
    if "万" in text:
        left, right = text.split("万", 1)
        tail = {"零": 0, "〇": 0, "壹": 1, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}.get(right, 0) * 1000 if len(right) == 1 else cn_int(right)
        return cn_int(left) * 10000 + tail
    digits = {"零": 0, "〇": 0, "壹": 1, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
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
    if text.startswith("负"):
        return -parse_money(text[1:])
    cn = r"[壹贰叁肆伍陆柒捌玖拾佰仟一二两三四五六七八九十百千万亿零〇\d]+"
    if re.fullmatch(cn, text) and ("万" in text or "亿" in text):
        return float(cn_int(text))
    match = re.fullmatch(r"(-?\d+(?:\.\d+)?)元(?:(\d)角?)?(?:(\d)分)?", text)
    if match:
        return float(match.group(1)) + int(match.group(2) or 0) / 10 + int(match.group(3) or 0) / 100
    match = re.fullmatch(r"(-?\d+(?:\.\d+)?)元(\d)", text)
    if match:
        return float(match.group(1)) + int(match.group(2)) / 10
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
    return float(yuan + jiao + fen)


def parse_number(value):
    amount = parse_money(value)
    return amount


def parse_date(value):
    text = norm(value)
    if not filled(text):
        return None
    text = text.replace("年", "-").replace("月", "-").replace("日", "").replace("/", "-").replace(".", "-")
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def money(value):
    return "待确认" if value is None else "¥%.2f" % value


def fmt_date(value):
    return value.isoformat() if value else "（未填）"


def mask_id(value):
    text = norm(value)
    return text if len(text) <= 4 else text[:2] + "***" + text[-3:]


def service_kind(value):
    text = norm(value)
    if "装修" in text or "竣工" in text:
        return "装修验收服务"
    if "陪验" in text:
        return "陪验服务"
    if "二手" in text:
        return "二手房验房"
    if "精装" in text:
        return "精装房验房"
    if "毛坯" in text or "清水" in text:
        return "毛坯房验房"
    if "验房" in text or "查验" in text:
        return "房屋验房服务"
    return "未明确"


def order_state(value):
    text = norm(value)
    if "取消" in text or "退订" in text:
        return "已取消"
    if "已验收" in text:
        return "已交付/已验收"
    if "查验中" in text or "验房中" in text:
        return "查验中"
    if "已完工" in text or "已完成" in text or "已出报告" in text:
        return "已完工/待交付"
    if any(word in text for word in ("已到场", "已上门", "已核销", "已确认方案")):
        return "已到场/待查验"
    if any(word in text for word in ("已预约", "待上门", "已下单")):
        return "已预约/待到场"
    if "已交付" in text or "已确认" in text:
        return "已交付/已验收"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    for words, label in ((("服务前取消", "预约取消", "改期", "需求变更", "项目变更"), "服务前取消/方案变更"),
                        (("报告不符", "漏项", "误报", "服务不符", "重查", "复验"), "报告或服务不符/重查"),
                        (("额外收费", "乱扣费", "坐地起价", "面积争议", "加项争议"), "收费争议/额外扣款"),
                        (("延期", "超期", "延迟报告"), "延期交付"),
                        (("机构失联", "未到场", "未履约"), "预约未履约"),
                        (("重复", "误下单"), "重复下单/操作失误")):
        if any(word in text for word in words):
            return label
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text) or text == "未明确":
        return "未明确"
    if any(word in text for word in ("到场前全退", "上门前全退", "预约前全退")):
        return "到场前全退"
    if any(word in text for word in ("查验前全退", "验房前全退", "开工前全退")):
        return "查验前全退"
    if any(word in text for word in ("报告交付前全退", "出报告前全退")):
        return "报告交付前全退"
    if any(word in text for word in ("按已发生费用", "按实际费用", "已发生费用结算")):
        return "按已发生费用结算"
    if any(word in text for word in ("查验后不退", "验房后不退", "服务后不退", "已消费不退")):
        return "查验后不退"
    if any(word in text for word in ("服务不符", "重查退款", "复验退款", "报告不符")):
        return "服务不符重查/退款"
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


def evidence_exempt(name, state, refunded, unreturned, received, started, completed, delivered):
    if name in ("到场记录", "查验前照片"):
        return not received and state in ("已预约/待到场", "已取消")
    if name == "服务方案确认单":
        return not received and not started and state in ("已预约/待到场", "已取消")
    if name == "检测记录":
        return not received and not started and state in ("已预约/待到场", "已取消")
    if name == "查验记录":
        return not started and state in ("已预约/待到场", "已取消")
    if name == "现场照片":
        return not started and not completed and not delivered and state != "已交付/已验收"
    if name == "报告交付验收记录":
        return not delivered and state != "已交付/已验收"
    if name == "退款流水":
        return refunded <= 0
    if name == "退费方案":
        return unreturned <= 0.01
    return False


def empty_result(missing, invalid, notes):
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确",
            "核心信息缺失": missing, "无效字段": invalid, "已付款": None, "已退款": 0.0, "机构扣款": None, "规则扣款": None,
            "现金未退": None, "按机构方案尚待退": None, "规则扣款差额": None, "页面应退差额": None,
            "计费数量": None, "计费单价": None, "计费测算": None, "基础验房费测算差额": None, "费用参考合计": None,
            "扣款超费用参考": None, "定金已付": None, "卡余额": None, "报告状态": "未填", "正常项": notes, "风险提示": [], "重大问题": [],
            "证据状态": "待补正", "证据齐全": False, "证据": {}, **{name: None for name in DATE_FIELDS}}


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
    quote_gap = max(0.0, round((values["基础验房费"] or 0) - quote, 2)) if quote is not None and filled(get_text(fields, "基础验房费")) else None
    costs = [values[name] for name in COST_FIELDS]
    cost_reference = round(sum(value for value in costs if value is not None), 2) if any(value is not None for value in costs) else None
    cost_gap = max(0.0, round(claimed - cost_reference, 2)) if claimed is not None and cost_reference is not None else None
    dates = {name: parse_date(get_text(fields, name)) for name in DATE_FIELDS}
    kind, state = service_kind(get_text(fields, "服务类型")), order_state(get_text(fields, "订单状态"))
    reason, rule = reason_kind(get_text(fields, "退订原因")), rule_kind(get_text(fields, "退费规则"))
    received = bool(dates["实际到场日"]) or state in ("已到场/待查验", "查验中", "已完工/待交付", "已交付/已验收")
    started = bool(dates["查验开始日"]) or state in ("查验中", "已完工/待交付", "已交付/已验收")
    completed = bool(dates["查验完成日"]) or state in ("已完工/待交付", "已交付/已验收")
    delivered = bool(dates["报告交付日"] or dates["验收日"]) or state == "已交付/已验收"
    report_state = norm(get_text(fields, "报告状态")) or "未填"
    report_issued = bool(dates["报告交付日"]) or any(word in report_state for word in ("已出具", "已交付"))
    report_delivered = bool(dates["报告交付日"]) or "已交付" in report_state or state == "已交付/已验收"
    normal, risks, critical = [], [], []
    normal.extend(["服务类型：%s；订单状态：%s" % (kind, state), "退订原因：%s；退费规则：%s" % (reason, rule),
                   "报告状态：%s；方案确认不自动等于查验完成或报告交付" % report_state,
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
        normal.append("基础验房计费数量 %s%s × 单价 %s = %s" % (quantity, unit, money(values["计费单价"]), money(quote)))
        if quote_gap is not None and quote_gap > 0.01:
            risks.append("基础验房费高于数量乘单价测算 %s，需核对项目清单与追加授权" % money(quote_gap))
    elif filled(get_text(fields, "计费数量")) or filled(get_text(fields, "计费单价")):
        risks.append("计费数量或单价缺失，无法复算基础验房费")
    if cost_reference is not None:
        normal.append("基础验房、面积补差、陪验、检测、报告、交通、复查和加项费参考合计 %s，不自动等于可扣款" % money(cost_reference))
    for name in ("加急费", "平台手续费"):
        if values[name] is not None and values[name] > 0.01:
            normal.append("%s %s 单列核对，需提供收费依据" % (name, money(values[name])))
            risks.append("已填%s，需核对公示规则、订单状态与实际扣款路径" % name)
    if values["定金已付"] is not None:
        normal.append("定金已付 %s，属于累计已付款的组成部分，不额外加计" % money(values["定金已付"]))
        if values["定金已付"] > paid + 0.01:
            critical.append("定金已付超过累计已付款，需核对付款口径与流水")
    if values["卡余额"] is not None:
        normal.append("卡余额 %s，属于卡内结算口径，不直接加计现金" % money(values["卡余额"]))
    if kind == "未明确":
        risks.append("服务类型未明确，需区分毛坯、精装、二手房、装修验收和陪验")
    if state == "未明确":
        risks.append("订单状态未明确，需核对预约、到场、查验、报告交付和验收节点")
    if reason == "未明确":
        risks.append("退订原因未明确，需区分服务前取消、报告服务不符、收费和延期争议")
    if rule == "未明确":
        risks.append("退费规则未明确，需保存服务协议完整条款")
    elif rule in ("需核对原文", "有条件/协商扣款", "按已发生费用结算"):
        risks.append("退费与费用规则需核对完整原文、查验状态和已发生费用凭证")
    if not filled(get_text(fields, "房屋信息")):
        risks.append("未填写房屋信息，需补充可定位服务的小区、楼栋或房产特征并脱敏")
    if not filled(get_text(fields, "验房人员")):
        risks.append("未填写验房人员，需补充可定位预约和查验记录的信息")
    if refunded > paid + 0.01:
        critical.append("已退款超过已付款")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过现金未退余额")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构扣款超过规则约定扣款 %s" % money(rule_gap))
    if rule == "到场前全退" and not received and claimed is not None and claimed > 0.01:
        critical.append("规则约定到场前全退，且无实际到场记录，但机构仍扣款 %s" % money(claimed))
    if rule == "查验前全退" and not started and claimed is not None and claimed > 0.01:
        critical.append("规则约定查验前全退，且无查验开始记录，但机构仍扣款 %s" % money(claimed))
    if rule == "报告交付前全退" and not report_delivered and claimed is not None and claimed > 0.01:
        critical.append("规则约定报告交付前全退，且无报告交付记录，但机构仍扣款 %s" % money(claimed))
    if rule == "查验后不退" and not started and claimed is not None and claimed > 0.01:
        critical.append("规则约定查验后不退，但无查验开始记录却扣款 %s" % money(claimed))
    service_cost = sum(values[name] or 0 for name in ("基础验房费", "陪验费", "检测费", "报告费", "复查费", "加项费"))
    if service_cost > 0.01 and not started:
        risks.append("已填查验、检测或报告费用但无查验开始记录，需核对实际发生范围")
    if values["报告费"] and values["报告费"] > 0.01 and not report_issued:
        risks.append("已填报告费但无报告出具或交付记录，需核对报告状态")
    if report_issued and not report_delivered and values["报告费"] and values["报告费"] > 0.01:
        risks.append("报告仅确认出具而未确认交付，需区分已完成制作与已履约交付")
    if report_delivered and evidence_state(get_text(fields, "报告交付验收记录")) is not True:
        risks.append("已交付报告但未确认报告交付验收记录")
    if any(values[name] and values[name] > 0.01 for name in ("陪验费", "检测费", "加项费")) and evidence_state(get_text(fields, "服务方案确认单")) is not True:
        risks.append("已填陪验、检测或加项费用但未确认服务方案确认单")
    if reason == "报告或服务不符/重查" and evidence_state(get_text(fields, "查验前照片")) is not True:
        risks.append("主张报告或服务不符但未确认查验前照片")
    if reason == "报告或服务不符/重查" and evidence_state(get_text(fields, "现场照片")) is not True:
        risks.append("主张报告或服务不符但未确认现场照片，需核对漏项、误报和复验范围")
    if state == "已交付/已验收" and not delivered:
        risks.append("订单写已交付验收但无报告交付或验收日期")
    if cost_gap is not None and cost_gap > 0.01:
        risks.append("机构扣款高于已填费用参考合计 %s，需核对其他依据" % money(cost_gap))
    if filled(get_text(fields, "计费数量")) and (quantity is None or quantity <= 0):
        risks.append("计费数量无效，应填写正数并注明件、项或套等单位")
    if quantity is not None and not filled(get_text(fields, "计费单位")):
        risks.append("计费单位未明确，需注明件、项、套或其他单位")
    for later, earlier in (("预约上门日", "下单日"), ("实际到场日", "下单日"), ("方案确认日", "实际到场日"),
                           ("查验开始日", "实际到场日"), ("查验完成日", "查验开始日"), ("报告交付日", "查验完成日"),
                           ("验收日", "报告交付日"), ("实际退款日", "取消申请日")):
        if dates[later] and dates[earlier] and dates[later] < dates[earlier]:
            critical.append("%s早于%s，时间线异常" % (later, earlier))
    if dates["取消申请日"] and dates["查验开始日"] and dates["取消申请日"] > dates["查验开始日"]:
        risks.append("取消申请晚于查验开始，需核对取消是否生效及追加授权")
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
        if evidence_exempt(name, state, refunded, unreturned, received, started, completed, delivered):
            evidence[name] = None
            exempted.add(name)
    if received:
        evidence["到场记录"] = evidence_state(get_text(fields, "到场记录"))
        evidence["查验前照片"] = evidence_state(get_text(fields, "查验前照片"))
        exempted.discard("到场记录")
        exempted.discard("查验前照片")
    if dates["方案确认日"] or any(values[name] and values[name] > 0.01 for name in ("陪验费", "检测费", "加项费")):
        evidence["服务方案确认单"] = evidence_state(get_text(fields, "服务方案确认单"))
        exempted.discard("服务方案确认单")
    if values["检测费"] and values["检测费"] > 0.01:
        evidence["检测记录"] = evidence_state(get_text(fields, "检测记录"))
        exempted.discard("检测记录")
    if started or state in ("查验中", "已完工/待交付", "已交付/已验收"):
        evidence["查验记录"] = evidence_state(get_text(fields, "查验记录"))
        exempted.discard("查验记录")
    if completed or state in ("已完工/待交付", "已交付/已验收"):
        evidence["查验记录"] = evidence_state(get_text(fields, "查验记录"))
        evidence["现场照片"] = evidence_state(get_text(fields, "现场照片"))
        exempted.discard("查验记录")
        exempted.discard("现场照片")
    if delivered:
        evidence["报告交付验收记录"] = evidence_state(get_text(fields, "报告交付验收记录"))
        exempted.discard("报告交付验收记录")
    missing_evidence = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and name not in exempted]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写服务订单号，机构可能无法定位工单与扣款记录")
    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"), "服务类型": kind, "订单状态": state,
            "退订原因": reason, "退费规则": rule, "核心信息缺失": [], "无效字段": [], "已付款": paid, "已退款": refunded,
            "机构扣款": claimed, "规则扣款": values["规则扣款"], "现金未退": unreturned, "按机构方案尚待退": pending,
            "规则扣款差额": rule_gap, "页面应退差额": display_gap, "计费数量": quantity, "计费单位": unit,
            "计费单价": values["计费单价"], "计费测算": quote, "基础验房费测算差额": quote_gap, "费用参考合计": cost_reference,
            "扣款超费用参考": cost_gap, "定金已付": values["定金已付"], "卡余额": values["卡余额"], "报告状态": report_state,
            "正常项": normal, "风险提示": risks, "重大问题": critical, "证据状态": "齐全" if not missing_evidence and not unknown else "不足",
            "证据齐全": not missing_evidence and not unknown, "证据": evidence, **{name: values[name] for name in COST_FIELDS + ("加急费", "平台手续费")}, **dates}


def check_overdue(result, base_date):
    promised = result.get("承诺退款日")
    unresolved = result.get("按机构方案尚待退")
    balance = unresolved if unresolved is not None else result.get("现金未退")
    if not promised or balance is None or balance <= 0.01:
        return
    if promised < base_date:
        result["重大问题"].append("超过承诺退款日期仍有未处理现金余额 %s" % money(balance))
        result["结论"] = "不通过"
    else:
        result["风险提示"].append("承诺退款日期尚未超过，未处理现金余额 %s；到期后再复核" % money(balance))
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    paid = money(result["已付款"]) if result.get("已付款") is not None else "无效"
    claimed = money(result["机构扣款"]) if result.get("机构扣款") is not None else "未填"
    pending = money(result["按机构方案尚待退"]) if result.get("按机构方案尚待退") is not None else "待机构方案确认"
    lines = ["# 验房服务退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result.get("服务类型"), "- 订单状态：%s" % result.get("订单状态"),
             "- 退订原因：%s" % result.get("退订原因"), "- 退费规则：%s" % result.get("退费规则"), "- 已付款：%s" % paid,
             "- 已退款：%s" % money(result.get("已退款", 0)), "- 现金未退：%s" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
             "- 按机构方案尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、预约、到场、查验与报告交付时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 机构 | %s |" % (get_text(fields, "机构") or "未填"), "| 服务订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号")),
              "| 房屋信息（填报） | %s |" % (get_text(fields, "房屋信息") or "未填"),
              "| 验房人员 | %s |" % (get_text(fields, "验房人员") or "未填")]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, fmt_date(result.get(name))))
    displayed = parse_money(get_text(fields, "页面显示应退"))
    lines += ["", "## 三、付款、退款与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |", "| 已付款 | %s |" % paid,
              "| 已退款 | %s |" % money(result.get("已退款", 0)), "| 机构扣款 | %s |" % claimed,
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 现金未退 | %s |" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
              "| 按机构方案尚待退 | %s |" % pending, "| 页面显示应退 | %s |" % (money(displayed) if displayed is not None else "未填"), "",
              "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。",
              "定金属于累计已付款的组成部分，不额外加计；卡余额属于卡内结算口径，不直接加计现金。",
              "基础验房、面积补差、陪验、检测、报告、交通、复查、加项、加急和平台费用分别核对；数量乘单价只作基础验房报价测算。", "",
              "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS:
        lines.append("| %s | %s | 核对项目清单、计价单位与实际发生凭证 |" % (name, money(result.get(name)) if result.get(name) is not None else "未填"))
    for name in ("加急费", "平台手续费"):
        lines.append("| %s | %s | 单列核对收费依据与扣款路径 |" % (name, money(result.get(name)) if result.get(name) is not None else "未填"))
    lines += ["| 基础验房报价测算 | %s | 仅测算，不吞并加项或其他费用 |" % (money(result["计费测算"]) if result.get("计费测算") is not None else "无法测算"),
              "| 基础验房费差额 | %s | 填报基础验房费减报价测算 |" % (money(result["基础验房费测算差额"]) if result.get("基础验房费测算差额") is not None else "无法计算"),
              "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % (money(result["费用参考合计"]) if result.get("费用参考合计") is not None else "未填"), "",
              "## 四、预约、查验、报告交付与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result.get("服务类型"), result.get("订单状态")),
              "- 退订原因：%s；退费规则：%s" % (result.get("退订原因"), result.get("退费规则")),
              "- 报告状态：%s" % result.get("报告状态"),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 扣款超费用参考：%s" % (money(result["扣款超费用参考"]) if result.get("扣款超费用参考") is not None else "无法计算"), "",
              "到场前全退、查验前全退、报告交付前全退、按已发生费用、查验后不退和服务不符重查退款分别核对；方案确认不等于查验完成，报告出具不等于报告交付。",
              "现金未退、基础验房报价测算、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；服务退费、重查与质量损失索赔分别核查。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    if not result.get("重大问题") and not result.get("风险提示"):
        lines.append("- 按已填信息未发现明显金额、时间线或退费规则矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/待确认" if state is None else "待补")))
    lines += ["", "截图保留机构名称、脱敏订单号、服务项目、验房人员、预约到场、查验前后照片、报告状态、金额和完整上下文；另存原始服务协议、付款流水、方案确认、检测记录、查验记录、报告签收和退款凭证。",
              "房屋位置、门牌、现场照片、人脸、联系方式和支付凭证可能暴露住址或隐私，公开投诉附件应单独脱敏，不上传完整源图或原始支付信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；定金、卡余额、基础验房、面积补差、陪验、检测、报告、交通、复查、加项、加急、平台手续费和质量损失索赔应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s使用%s，订单号 %s，当前状态为%s，退订原因为%s。累计已付款 %s、已退款 %s，机构扣款 %s，按机构方案尚待退 %s。请提供服务订单、服务协议、付款流水、预约记录、到场记录、查验前照片、服务方案确认单、检测记录、查验记录、现场照片、报告交付验收记录和扣款依据，逐项说明基础验房费、面积补差费、陪验费、检测费、报告费、交通费、复查费、加项费、加急费及平台手续费如何适用于本次退订，并确认报告交付状态和退款日期；如主张服务不符或质量损失，请另行核对查验前后状态、项目清单和复验记录。" %
              (get_text(fields, "机构") or "该机构", result.get("服务类型"), mask_id(get_text(fields, "订单号")), result.get("订单状态"), result.get("退订原因"), paid,
               money(result.get("已退款", 0)), claimed, pending), "", "## 七、机构、平台与投诉路径", "",
              "1. 向验房机构或下单平台提交书面退订退款核查申请，要求列明预约、到场、查验、报告出具与交付、验收节点和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；涉及格式条款、额外收费、房屋质量或损失索赔时咨询律师或专业机构。",
              "4. 服务不符可申请对照原项目清单复验并固定现场证据；涉嫌诈骗或重大财物损失时及时报警并保全原始证据。", "", "## 八、待办补正动作", ""]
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
        lines.append("- 保存报告、服务协议、预约到场记录、查验前后照片、检测与查验记录、报告签收和原始流水，出现新扣款时继续按订单号核查。")
    lines += ["", "## 九、边界与纪律", "", "本报告按填报信息本地核算，不连接验房机构、下单平台、支付渠道或监管后台，不修改订单，不发起退款，不出具房屋质量鉴定或检测报告。",
              "现金未退、基础验房报价测算、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、重查与质量损失索赔分别处理。",
              "本报告不保证处理结果，不构成法律意见或房屋质量鉴定意见，不替代律师、验房专业人员或检测机构意见；不承诺房屋无缺陷或赔偿金额。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in DATE_FIELDS:
        data[key] = fmt_date(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="验房服务退订退款核查")
    parser.add_argument("input", nargs="?", default="信息采集表.md")
    parser.add_argument("--base", default=date.today().isoformat())
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--out")
    args = parser.parse_args()
    try:
        base_date = date.fromisoformat(args.base)
    except ValueError:
        print("报告基准日无效，请使用 YYYY-MM-DD")
        return 2
    result = analyze(parse_input(args.input))
    check_overdue(result, base_date)
    output = json_output(result, base_date) if args.json else render_report(parse_input(args.input), result, base_date)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(output + ("" if output.endswith("\n") else "\n"))
    else:
        print(output)
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
