import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("美甲店", "美睫店", "美容门店", "服务商家"), "订单号": ("服务订单号", "预约订单号", "工单号"),
    "服务类型": ("服务项目", "消费项目", "美甲美睫项目"), "订单状态": ("预约状态", "工单状态", "进度"),
    "退订原因": ("退费原因", "取消原因", "退款原因", "争议原因"), "退费规则": ("退费条款", "退款条款", "预约取消条款"),
    "已付款": ("累计付款", "实付金额", "已付服务费"), "已退款": ("已退服务费", "退款金额"),
    "机构扣款": ("机构主张扣款", "平台扣款", "商家扣款"), "规则扣款": ("规则约定扣款", "合同应扣", "约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额", "结算单显示应退"), "定金已付": ("预约定金", "已付定金"),
    "卡余额": ("美甲卡余额", "美睫卡余额", "次卡余额", "会员卡余额"), "计费数量": ("服务数量", "款式数量", "数量", "次数"),
    "计费单位": ("计价单位", "收费单位"), "材料状态": ("产品状态", "耗材状态", "开封状态"), "计费单价": ("服务单价", "每款单价", "每项单价"),
    "基础服务费": ("基础服务费", "基础项目费", "到店服务费"), "卸甲费": ("卸甲服务费", "卸美甲费"),
    "美甲材料费": ("美甲耗材费", "甲油胶费用"), "款式费": ("美甲款式费", "款式设计费"),
    "美睫嫁接费": ("美睫服务费", "嫁接费", "美睫人工费"), "美睫材料费": ("美睫耗材费", "睫毛材料费"),
    "补睫费": ("补睫毛费", "补种费"), "修复费": ("修复服务费", "受损修复费"),
    "加急费": ("加急服务费", "加急费用"), "平台手续费": ("平台服务费", "退款手续费"),
    "下单日": ("预约日", "订单创建日"), "预约到店日": ("约定到店日", "计划到店日"), "实际到店日": ("到店日", "核销日"),
    "方案确认日": ("服务方案确认日", "款式确认日"), "产品开封日": ("材料开封日", "耗材开封日"),
    "操作开始日": ("服务开始日", "施工开始日", "开始服务日"), "操作完成日": ("服务完成日", "操作完成日", "完成通知日"),
    "验收日": ("客户验收日", "签收日"), "取消申请日": ("取消日", "退订申请日"),
    "承诺退款日": ("承诺退款日期", "预计退款日"), "实际退款日": ("退款到账日", "退款日期"),
    "门店技师": ("服务人员", "技师", "门店名称", "门店或技师"), "问题描述": ("问题", "争议描述"),
    "服务订单": ("订单截图", "预约订单"), "服务协议": ("护理合同", "服务合同", "会员协议", "预约条款"),
    "付款流水": ("付款凭证", "支付记录"), "预约记录": ("预约截图", "排班记录", "核销记录"),
    "到店记录": ("到店单", "签到记录", "核销单"), "服务前照片": ("操作前照片", "服务前图", "甲面照片", "眼部照片"),
    "服务方案确认单": ("方案确认单", "款式确认单", "服务方案"), "产品使用记录": ("耗材记录", "产品领用记录", "开封记录"),
    "服务记录": ("服务记录", "操作记录", "服务过程记录"), "完工照片": ("服务后照片", "完工图片", "效果图"),
    "验收记录": ("验收单", "签收记录", "确认记录"), "退费方案": ("退款方案", "退订结算单"),
    "退款流水": ("退款凭证", "退款到账流水"), "沟通记录": ("客服回复", "协商记录"),
}
CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("基础服务费", "卸甲费", "美甲材料费", "款式费", "美睫嫁接费", "美睫材料费", "补睫费", "修复费")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "定金已付", "卡余额", "计费单价") + COST_FIELDS + ("加急费", "平台手续费")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "到店记录", "服务前照片", "服务方案确认单", "产品使用记录", "服务记录", "完工照片", "验收记录", "退费方案", "退款流水", "沟通记录")
DATE_FIELDS = ("下单日", "预约到店日", "实际到店日", "方案确认日", "产品开封日", "操作开始日", "操作完成日", "验收日", "取消申请日", "承诺退款日", "实际退款日")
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
    if "美甲" in text and "美睫" in text:
        return "美甲美睫组合服务"
    if "美睫" in text:
        return "美睫嫁接服务"
    if any(word in text for word in ("美甲", "甲油", "款式", "手足护理")):
        return "美甲服务"
    return "未明确"


def order_state(value):
    text = norm(value)
    if "取消" in text or "退订" in text:
        return "已取消"
    if "已验收" in text:
        return "已完成/已验收"
    if "操作中" in text or "服务中" in text or "已开工" in text or "嫁接中" in text:
        return "服务中"
    if "已完工" in text or "已完成" in text:
        return "已完工"
    if any(word in text for word in ("已到店", "已核销", "已确认方案")):
        return "已到店/待操作"
    if any(word in text for word in ("已预约", "待到店", "已下单")):
        return "已预约/待到店"
    if "已确认" in text:
        return "已完成/已验收"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    for words, label in ((("服务前取消", "预约取消", "改期", "需求变更", "款式变更"), "服务前取消/方案变更"),
                        (("效果不符", "美甲效果", "美睫效果", "脱落", "不持久", "返修"), "效果不符/返修"),
                        (("眼部不适", "皮肤不适", "过敏", "刺激", "疼痛"), "操作不适/疑似损伤"),
                        (("甲面损伤", "睫毛损伤", "灼伤", "红肿", "溃破"), "疑似操作损伤"),
                        (("额外收费", "乱扣费", "坐地起价", "临时加项", "产品争议"), "收费争议/额外扣款"),
                        (("延期", "超期", "迟到"), "服务延期"),
                        (("门店关闭", "未履约", "未到店"), "预约未履约/闭店"),
                        (("重复", "误下单"), "重复下单/操作失误")):
        if any(word in text for word in words):
            return label
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text) or text == "未明确":
        return "未明确"
    if any(word in text for word in ("到店前全退", "预约前全退", "核销前全退")):
        return "到店前全退"
    if any(word in text for word in ("操作前全退", "开工前全退", "服务前全退")):
        return "操作前全退"
    if any(word in text for word in ("产品未拆封前全退", "耗材未开封前全退", "未开封前全退")):
        return "产品未开封前全退"
    if any(word in text for word in ("按已发生费用", "按实际费用", "已发生费用结算")):
        return "按已发生费用结算"
    if any(word in text for word in ("操作后不退", "开工后不退", "服务后不退", "已消费不退")):
        return "操作后不退"
    if any(word in text for word in ("效果不符", "返修退款", "质量不符")):
        return "效果不符返修/退款"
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
    if name in ("到店记录", "服务前照片"):
        return not received and state in ("已预约/待到店", "已取消")
    if name == "服务方案确认单":
        return not received and not started and state in ("已预约/待到店", "已取消")
    if name == "产品使用记录":
        return not received and not started and state in ("已预约/待到店", "已取消")
    if name == "服务记录":
        return not started and state in ("已预约/待到店", "已取消")
    if name == "完工照片":
        return not started and not completed and not delivered and state != "已完成/已验收"
    if name == "验收记录":
        return not delivered and state != "已完成/已验收"
    if name == "退款流水":
        return refunded <= 0
    if name == "退费方案":
        return unreturned <= 0.01
    return False


def empty_result(missing, invalid, notes):
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确",
            "核心信息缺失": missing, "无效字段": invalid, "已付款": None, "已退款": 0.0, "机构扣款": None, "规则扣款": None,
            "现金未退": None, "按机构方案尚待退": None, "规则扣款差额": None, "页面应退差额": None,
            "计费数量": None, "计费单价": None, "计费测算": None, "基础服务费测算差额": None, "费用参考合计": None,
            "扣款超费用参考": None, "定金已付": None, "卡余额": None, "材料状态": "未填", "正常项": notes, "风险提示": [], "重大问题": [],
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
    quote_gap = max(0.0, round((values["基础服务费"] or 0) - quote, 2)) if quote is not None and filled(get_text(fields, "基础服务费")) else None
    costs = [values[name] for name in COST_FIELDS]
    cost_reference = round(sum(value for value in costs if value is not None), 2) if any(value is not None for value in costs) else None
    cost_gap = max(0.0, round(claimed - cost_reference, 2)) if claimed is not None and cost_reference is not None else None
    dates = {name: parse_date(get_text(fields, name)) for name in DATE_FIELDS}
    kind, state = service_kind(get_text(fields, "服务类型")), order_state(get_text(fields, "订单状态"))
    reason, rule = reason_kind(get_text(fields, "退订原因")), rule_kind(get_text(fields, "退费规则"))
    received = bool(dates["实际到店日"]) or state in ("已到店/待操作", "服务中", "已完工", "已完成/已验收")
    started = bool(dates["操作开始日"]) or state in ("服务中", "已完工", "已完成/已验收")
    completed = bool(dates["操作完成日"]) or state in ("已完工", "已完成/已验收")
    delivered = bool(dates["验收日"]) or state == "已完成/已验收"
    material_state = norm(get_text(fields, "材料状态")) or "未填"
    material_received = bool(dates["产品开封日"]) or any(word in material_state for word in ("已开封", "已拆封", "已使用", "已消耗"))
    material_used = any(word in material_state for word in ("已使用", "已消耗"))
    normal, risks, critical = [], [], []
    normal.extend(["服务类型：%s；订单状态：%s" % (kind, state), "退订原因：%s；退费规则：%s" % (reason, rule),
                   "产品状态：%s；方案确认不自动等于产品已经开封或使用" % material_state,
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
        normal.append("基础服务计费数量 %s%s × 单价 %s = %s" % (quantity, unit, money(values["计费单价"]), money(quote)))
        if quote_gap is not None and quote_gap > 0.01:
            risks.append("基础服务费高于数量乘单价测算 %s，需核对项目清单与追加授权" % money(quote_gap))
    elif filled(get_text(fields, "计费数量")) or filled(get_text(fields, "计费单价")):
        risks.append("计费数量或单价缺失，无法复算基础服务费")
    if cost_reference is not None:
        normal.append("基础服务、卸甲、美甲材料、款式、美睫嫁接、美睫材料、补睫和修复费参考合计 %s，不自动等于可扣款" % money(cost_reference))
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
        risks.append("服务类型未明确，需区分美甲、美睫及组合服务")
    if state == "未明确":
        risks.append("订单状态未明确，需核对了预约、到店、产品开封、操作、完工和验收节点")
    if reason == "未明确":
        risks.append("退订原因未明确，需区分服务前取消、效果、疑似损伤和收费争议")
    if rule == "未明确":
        risks.append("退费规则未明确，需保存服务协议完整条款")
    elif rule in ("需核对原文", "有条件/协商扣款", "按已发生费用结算"):
        risks.append("退费与费用规则需核对完整原文、产品状态和已发生费用凭证")
    if not filled(get_text(fields, "门店技师")):
        risks.append("未填写门店或服务人员，需补充可定位预约和操作记录的信息")
    if refunded > paid + 0.01:
        critical.append("已退款超过已付款")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过现金未退余额")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构扣款超过规则约定扣款 %s" % money(rule_gap))
    if rule == "到店前全退" and not received and claimed is not None and claimed > 0.01:
        critical.append("规则约定到店前全退，且无实际到店记录，但机构仍扣款 %s" % money(claimed))
    if rule == "操作前全退" and not started and claimed is not None and claimed > 0.01:
        critical.append("规则约定操作前全退，且无操作开始记录，但机构仍扣款 %s" % money(claimed))
    if rule == "产品未开封前全退" and not material_received and claimed is not None and claimed > 0.01:
        critical.append("规则约定产品未开封前全退，且无开封记录，但机构仍扣款 %s" % money(claimed))
    if rule == "操作后不退" and not started and claimed is not None and claimed > 0.01:
        critical.append("规则约定操作后不退，但无操作开始记录却扣款 %s" % money(claimed))
    material_cost = sum(values[name] or 0 for name in ("美甲材料费", "款式费", "美睫嫁接费", "美睫材料费", "补睫费", "修复费", "卸甲费"))
    if material_cost > 0.01 and not material_received:
        risks.append("已填产品或操作费用但无开封记录，需核对产品、操作和剩余数量")
    if material_cost > 0.01 and material_state in ("未填", "待确认"):
        risks.append("产品状态未明确，需区分未开封、已开封未使用和已使用")
    if material_received and evidence_state(get_text(fields, "产品使用记录")) is not True:
        risks.append("已开封产品但未确认产品使用记录，需核对品种、数量和用途")
    if material_received and not material_used and material_cost > 0.01:
        risks.append("产品仅确认开封而未确认实际使用，需区分单支产品剩余与已耗材料")
    if dates["方案确认日"] and any(values[name] and values[name] > 0.01 for name in ("款式费", "美睫嫁接费", "补睫费")) and evidence_state(get_text(fields, "服务方案确认单")) is not True:
        risks.append("已填款式、嫁接或补睫费用但未确认服务方案确认单")
    if any(values[name] and values[name] > 0.01 for name in ("基础服务费", "卸甲费", "美睫嫁接费", "补睫费", "修复费")) and not started:
        risks.append("已填服务或操作费用但无操作开始记录，需核对实际发生范围")
    if reason in ("效果不符/返修", "操作不适/疑似损伤", "疑似操作损伤") and evidence_state(get_text(fields, "服务前照片")) is not True:
        risks.append("主张效果、不适或疑似损伤但未确认服务前照片")
    if reason == "疑似操作损伤" and evidence_state(get_text(fields, "到店记录")) is not True:
        risks.append("主张疑似操作损伤但未确认到店记录，无法定位服务人员与操作时间")
    if reason in ("操作不适/疑似损伤", "疑似操作损伤"):
        risks.append("疑似损伤应另行就医并保全病历与费用凭证，退款核查不替代医疗诊断")
    if state == "已完成/已验收" and not delivered:
        risks.append("订单写已完成验收但无验收日期")
    if cost_gap is not None and cost_gap > 0.01:
        risks.append("机构扣款高于已填费用参考合计 %s，需核对其他依据" % money(cost_gap))
    if filled(get_text(fields, "计费数量")) and (quantity is None or quantity <= 0):
        risks.append("计费数量无效，应填写正数并注明件、项或套等单位")
    if quantity is not None and not filled(get_text(fields, "计费单位")):
        risks.append("计费单位未明确，需注明件、项、套或其他单位")
    for later, earlier in (("预约到店日", "下单日"), ("实际到店日", "下单日"), ("方案确认日", "实际到店日"),
                           ("产品开封日", "方案确认日"), ("操作开始日", "实际到店日"), ("操作完成日", "操作开始日"),
                           ("验收日", "操作完成日"), ("实际退款日", "取消申请日")):
        if dates[later] and dates[earlier] and dates[later] < dates[earlier]:
            critical.append("%s早于%s，时间线异常" % (later, earlier))
    if dates["取消申请日"] and dates["操作开始日"] and dates["取消申请日"] > dates["操作开始日"]:
        risks.append("取消申请晚于操作开始，需核对取消是否生效及追加授权")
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
        evidence["到店记录"] = evidence_state(get_text(fields, "到店记录"))
        evidence["服务前照片"] = evidence_state(get_text(fields, "服务前照片"))
        exempted.discard("到店记录")
        exempted.discard("服务前照片")
    if dates["方案确认日"] or any(values[name] and values[name] > 0.01 for name in ("款式费", "美睫嫁接费", "补睫费")):
        evidence["服务方案确认单"] = evidence_state(get_text(fields, "服务方案确认单"))
        exempted.discard("服务方案确认单")
    if material_received or material_cost > 0.01:
        evidence["产品使用记录"] = evidence_state(get_text(fields, "产品使用记录"))
        exempted.discard("产品使用记录")
    if started or state in ("服务中", "已完工", "已完成/已验收"):
        evidence["服务记录"] = evidence_state(get_text(fields, "服务记录"))
        exempted.discard("服务记录")
    if completed or state in ("已完工", "已完成/已验收"):
        evidence["服务记录"] = evidence_state(get_text(fields, "服务记录"))
        evidence["完工照片"] = evidence_state(get_text(fields, "完工照片"))
        exempted.discard("服务记录")
        exempted.discard("完工照片")
    if delivered:
        evidence["验收记录"] = evidence_state(get_text(fields, "验收记录"))
        exempted.discard("验收记录")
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
            "计费单价": values["计费单价"], "计费测算": quote, "基础服务费测算差额": quote_gap, "费用参考合计": cost_reference,
            "扣款超费用参考": cost_gap, "定金已付": values["定金已付"], "卡余额": values["卡余额"], "材料状态": material_state,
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
    lines = ["# 美甲美睫退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result.get("服务类型"), "- 订单状态：%s" % result.get("订单状态"),
             "- 退订原因：%s" % result.get("退订原因"), "- 退费规则：%s" % result.get("退费规则"), "- 已付款：%s" % paid,
             "- 已退款：%s" % money(result.get("已退款", 0)), "- 现金未退：%s" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
             "- 按机构方案尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、预约、到店、操作与验收时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 机构 | %s |" % (get_text(fields, "机构") or "未填"), "| 服务订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号")),
              "| 门店或技师 | %s |" % (get_text(fields, "门店技师") or "未填")]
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
              "基础服务、卸甲、美甲材料、款式、美睫嫁接、美睫材料、补睫、修复、加急和平台费用分别核对；数量乘单价只作基础服务报价测算。", "",
              "## 四、预约、操作与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result.get("服务类型"), result.get("订单状态")),
              "- 退订原因：%s；退费规则：%s" % (result.get("退订原因"), result.get("退费规则")),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 扣款超费用参考：%s" % (money(result["扣款超费用参考"]) if result.get("扣款超费用参考") is not None else "无法计算"), "",
              "到店前全退、操作前全退、产品未开封前全退、按已发生费用、操作后不退和效果不符返修退款分别核对；方案确认不等于产品已经开封或使用。",
              "现金未退、基础服务报价测算、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；服务退费、返修和疑似损伤索赔分别核查。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    if not result.get("重大问题") and not result.get("风险提示"):
        lines.append("- 按已填信息未发现明显金额、时间线或退费规则矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/待确认" if state is None else "待补")))
    lines += ["", "截图保留机构名称、脱敏订单号、服务项目、门店或技师、服务前后照片、产品开封、操作时间、金额和完整上下文；另存原始服务协议、预约到店记录、方案确认、产品记录、操作记录和验收凭证。",
              "人脸、眼部、甲面、地址、联系方式和支付凭证可能暴露隐私或健康信息，公开投诉附件应单独脱敏，不上传完整源图或原始支付信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；定金、卡余额、基础服务、卸甲、美甲材料、款式、美睫嫁接、美睫材料、补睫、修复、加急、平台手续费和疑似损伤索赔应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s使用%s，订单号 %s，当前状态为%s，退订原因为%s。累计已付款 %s、已退款 %s，机构扣款 %s，按机构方案尚待退 %s。请提供服务订单、服务协议、付款流水、预约记录、到店记录、服务前照片、服务方案确认单、产品使用记录、服务记录、完工照片、验收记录和扣款依据，逐项说明基础服务费、卸甲费、美甲材料费、款式费、美睫嫁接费、美睫材料费、补睫费、修复费、加急费及平台手续费如何适用于本次退订，并确认退款日期；如主张效果或疑似损伤，请另行核对服务前后状态、操作记录和验收凭证。" %
              (get_text(fields, "机构") or "该机构", result.get("服务类型"), mask_id(get_text(fields, "订单号")), result.get("订单状态"), result.get("退订原因"), paid,
               money(result.get("已退款", 0)), claimed, pending), "", "## 七、机构、平台与投诉路径", "",
              "1. 向服务机构或下单平台提交书面退订退款核查申请，要求列明预约、到店、产品开封、操作、完工验收节点和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；涉及格式条款、额外收费或疑似损伤损失时咨询律师。",
              "4. 出现眼部、皮肤或其他不适时及时就医并保全病历和费用凭证；涉嫌诈骗或重大财物损失时及时报警并保全原始证据。", "", "## 八、待办补正动作", ""]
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
        lines.append("- 保存报告、服务协议、预约到店记录、服务前后照片、产品与操作记录、验收凭证和原始流水，出现新扣款时继续按订单号核查。")
    lines += ["", "## 九、边界与纪律", "", "本报告按填报信息本地核算，不连接服务机构、下单平台、支付渠道或监管后台，不修改订单，不发起退款，不诊断或治疗。",
              "现金未退、基础服务报价测算、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、返修与疑似损伤索赔分别处理。",
              "本报告不保证处理结果，不构成法律意见或医疗意见，不替代律师、医疗专业人员意见；不承诺护理效果或赔偿金额。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in DATE_FIELDS:
        data[key] = fmt_date(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="美甲美睫退订退款核查")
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
