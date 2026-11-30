import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("护理机构", "修复店", "洗护商家"), "订单号": ("护理服务订单号", "护理订单号", "服务订单号", "工单号"),
    "服务类型": ("护理方式", "服务项目", "护理类型"), "订单状态": ("护理状态", "工单状态", "进度"),
    "退订原因": ("退费原因", "取消原因", "退款原因", "争议原因"), "退费规则": ("护理退费规则", "退款条款", "退订条款"),
    "已付款": ("累计付款", "实付金额", "已付护理费"), "已退款": ("已退护理费", "退款金额"),
    "机构扣款": ("机构主张扣款", "平台扣款", "商家扣款"), "规则扣款": ("规则约定扣款", "合同应扣", "约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额", "结算单显示应退"), "定金已付": ("护理定金", "已付定金"),
    "卡余额": ("护理卡余额", "次卡余额", "会员卡余额"), "计费数量": ("物品数量", "护理数量", "数量", "件数"),
    "计费单位": ("计价单位", "收费单位"), "材料状态": ("领料状态", "耗材状态"), "计费单价": ("护理单价", "每件单价", "每项单价"),
    "取送费": ("取送护理费", "来回运费", "运输费"), "检测费": ("检测鉴定费", "护理检测费"),
    "基础护理费": ("护理费已发生", "基础护理项目费", "清洁养护费"), "补色费": ("补色翻新费", "皮具补色费", "上色费"),
    "修复费": ("皮具修复费", "破损修复费"), "换皮费": ("皮面更换费", "换皮材料施工费"),
    "换五金费": ("五金更换费", "配件更换费"), "材料费": ("护理材料费", "耗材费", "护理辅料费"),
    "加急费": ("加急服务费", "加急费用"), "平台手续费": ("平台服务费", "退款手续费"),
    "下单日": ("预约日", "订单创建日"), "预约收件日": ("约定收件日", "计划收件日"), "实际收件日": ("收件日", "到店日", "取件日"),
    "方案确认日": ("护理方案确认日", "报价确认日"), "材料领用日": ("领料日", "材料出库日"),
    "开工日": ("施工开始日", "护理开工日"), "完工日": ("护理完成日", "完成通知日"), "约定送回日": ("计划送回日", "预计送回日"),
    "实际送达日": ("送回日", "送达日"), "验收日": ("客户验收日", "签收日"), "取消申请日": ("取消日", "退订申请日"),
    "承诺退款日": ("承诺退款日期", "预计退款日"), "实际退款日": ("退款到账日", "退款日期"),
    "物品类型": ("皮具类型", "物品名称"), "材质声称": ("商家声称材质", "皮料描述", "材质描述"), "品牌型号": ("品牌与型号", "品牌型号"),
    "问题描述": ("问题", "争议描述"), "服务订单": ("订单截图", "护理订单"), "护理合同": ("服务协议", "洗护合同", "护理服务协议"),
    "付款流水": ("付款凭证", "支付记录"), "预约记录": ("预约截图", "派单记录"), "收件交接单": ("收件单", "交接单", "取件单"),
    "收件照片": ("收件图", "入库照片", "护理前照片"), "护理方案确认单": ("方案确认单", "报价单", "护理方案"),
    "材料领用记录": ("领料单", "材料出库记录", "耗材记录"), "施工记录": ("护理记录", "修复施工记录"),
    "完工照片": ("护理后照片", "完工图片", "修复后照片"), "送达验收记录": ("送回记录", "验收单", "签收记录"),
    "退费方案": ("退款方案", "退订结算单"), "退款流水": ("退款凭证", "退款到账流水"), "沟通记录": ("客服回复", "协商记录"),
}
CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("取送费", "检测费", "基础护理费", "补色费", "修复费", "换皮费", "换五金费", "材料费")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "定金已付", "卡余额", "计费单价") + COST_FIELDS + ("加急费", "平台手续费")
EVIDENCE_FIELDS = ("服务订单", "护理合同", "付款流水", "预约记录", "收件交接单", "收件照片", "护理方案确认单", "材料领用记录", "施工记录", "完工照片", "送达验收记录", "退费方案", "退款流水", "沟通记录")
DATE_FIELDS = ("下单日", "预约收件日", "实际收件日", "方案确认日", "材料领用日", "开工日", "完工日", "约定送回日", "实际送达日", "验收日", "取消申请日", "承诺退款日", "实际退款日")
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
    if "取送" in text:
        return "上门取送护理"
    if "上门" in text or "到店" in text:
        return "到店/上门护理"
    if any(word in text for word in ("补色", "翻新", "上色")):
        return "皮具补色翻新"
    if any(word in text for word in ("换皮", "换五金", "换件")):
        return "皮具换皮换件"
    if "修复" in text:
        return "皮具破损修复"
    if any(word in text for word in ("清洁", "养护", "清洗", "护理")):
        return "皮具清洁养护"
    return "未明确"


def order_state(value):
    text = norm(value)
    if "取消" in text or "退订" in text:
        return "已取消"
    if any(word in text for word in ("已验收", "已送达", "已送回", "已交付")):
        return "已送达/已验收"
    if any(word in text for word in ("护理中", "施工中", "已开工", "修复中")):
        return "护理中"
    if "已完工" in text or "已完成" in text:
        return "已完工"
    if any(word in text for word in ("已收件", "已入库", "已取件", "已确认方案")):
        return "已收件/待开工"
    if any(word in text for word in ("已预约", "待收件", "已下单")):
        return "已预约/待收件"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    for words, label in ((("收件前取消", "预约取消", "需求变更", "方案变更"), "服务前取消/方案变更"),
                        (("效果不符", "护理不净", "返修"), "护理效果不符/返修"),
                        (("褪色", "补色", "色差", "掉色"), "补色褪色/色差"),
                        (("划痕", "破损", "变形", "开裂", "皮面损伤"), "皮面或结构损伤"),
                        (("五金", "拉链", "扣件"), "五金配件损坏"),
                        (("额外收费", "乱扣费", "坐地起价", "材料争议"), "收费争议/额外扣款"),
                        (("延期", "超期", "延迟送回"), "延期交付"),
                        (("门店关闭", "未履约", "未收件"), "预约未履约/闭店"),
                        (("重复", "误下单"), "重复下单/操作失误")):
        if any(word in text for word in words):
            return label
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text) or text == "未明确":
        return "未明确"
    if any(word in text for word in ("收件前全退", "取件前全退", "入库前全退")):
        return "收件前全退"
    if any(word in text for word in ("开工前全退", "施工前全退")):
        return "开工前全退"
    if any(word in text for word in ("材料未领前全退", "未领料前全退")):
        return "材料未领前全退"
    if any(word in text for word in ("按已发生费用", "按实际费用", "已发生费用结算")):
        return "按已发生费用结算"
    if any(word in text for word in ("开工后不退", "施工后不退", "护理后不退")):
        return "开工后不退"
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
    if name == "收件交接单":
        return not received and state in ("已预约/待收件", "已取消")
    if name == "收件照片":
        return not received and state in ("已预约/待收件", "已取消")
    if name == "护理方案确认单":
        return not received and not started and state in ("已预约/待收件", "已取消")
    if name == "材料领用记录":
        return not received and not started and state in ("已预约/待收件", "已取消")
    if name == "施工记录":
        return not started and state in ("已预约/待收件", "已取消")
    if name == "完工照片":
        return not started and not completed and not delivered and state != "已送达/已验收"
    if name == "送达验收记录":
        return not delivered and state != "已送达/已验收"
    if name == "退款流水":
        return refunded <= 0
    if name == "退费方案":
        return unreturned <= 0.01
    return False


def empty_result(missing, invalid, notes):
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确",
            "核心信息缺失": missing, "无效字段": invalid, "已付款": None, "已退款": 0.0, "机构扣款": None, "规则扣款": None,
            "现金未退": None, "按机构方案尚待退": None, "规则扣款差额": None, "页面应退差额": None,
            "计费数量": None, "计费单价": None, "计费测算": None, "基础护理费测算差额": None, "费用参考合计": None,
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
    quote_gap = max(0.0, round((values["基础护理费"] or 0) - quote, 2)) if quote is not None and filled(get_text(fields, "基础护理费")) else None
    costs = [values[name] for name in COST_FIELDS]
    cost_reference = round(sum(value for value in costs if value is not None), 2) if any(value is not None for value in costs) else None
    cost_gap = max(0.0, round(claimed - cost_reference, 2)) if claimed is not None and cost_reference is not None else None
    dates = {name: parse_date(get_text(fields, name)) for name in DATE_FIELDS}
    kind, state = service_kind(get_text(fields, "服务类型")), order_state(get_text(fields, "订单状态"))
    reason, rule = reason_kind(get_text(fields, "退订原因")), rule_kind(get_text(fields, "退费规则"))
    received, started, completed = bool(dates["实际收件日"]), bool(dates["开工日"]), bool(dates["完工日"])
    delivered = bool(dates["实际送达日"] or dates["验收日"])
    material_state = norm(get_text(fields, "材料状态")) or "未填"
    material_received = bool(dates["材料领用日"]) or any(word in material_state for word in ("已领用", "已使用"))
    material_used = "已使用" in material_state
    normal, risks, critical = [], [], []
    normal.extend(["服务类型：%s；订单状态：%s" % (kind, state), "退订原因：%s；退费规则：%s" % (reason, rule),
                   "材料状态：%s；方案确认不自动等于材料已经领用或使用" % material_state,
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
        normal.append("基础护理计费数量 %s%s × 单价 %s = %s" % (quantity, unit, money(values["计费单价"]), money(quote)))
        if quote_gap is not None and quote_gap > 0.01:
            risks.append("基础护理费高于数量乘单价测算 %s，需核对项目清单与追加授权" % money(quote_gap))
    elif filled(get_text(fields, "计费数量")) or filled(get_text(fields, "计费单价")):
        risks.append("计费数量或单价缺失，无法复算基础护理费")
    if cost_reference is not None:
        normal.append("取送、检测、基础护理、补色、修复、换皮、五金和材料费参考合计 %s，不自动等于可扣款" % money(cost_reference))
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
        risks.append("服务类型未明确，需区分清洁养护、补色翻新、破损修复与换皮换件")
    if state == "未明确":
        risks.append("订单状态未明确，需核对收件、方案、领料、开工、完工和验收节点")
    if reason == "未明确":
        risks.append("退订原因未明确，需区分服务前取消、护理效果、损伤、配件和收费争议")
    if rule == "未明确":
        risks.append("退费规则未明确，需保存护理合同完整条款")
    elif rule in ("需核对原文", "有条件/协商扣款", "按已发生费用结算"):
        risks.append("退费与费用规则需核对完整原文、领料状态和已发生费用凭证")
    if not filled(get_text(fields, "物品类型")):
        risks.append("未填写物品类型，需明确皮包、皮带、皮衣、鞋履或其他皮具")
    if not filled(get_text(fields, "材质声称")):
        risks.append("未填写商家声称材质，需保存原始描述但不据此认定真伪或价值")
    if not filled(get_text(fields, "品牌型号")):
        risks.append("未填写品牌型号，需补充可定位物品的型号或特征")
    if refunded > paid + 0.01:
        critical.append("已退款超过已付款")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过现金未退余额")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构扣款超过规则约定扣款 %s" % money(rule_gap))
    if rule == "收件前全退" and not received and claimed is not None and claimed > 0.01:
        critical.append("规则约定收件前全退，且无实际收件记录，但机构仍扣款 %s" % money(claimed))
    if rule == "开工前全退" and not started and claimed is not None and claimed > 0.01:
        critical.append("规则约定开工前全退，且无开工记录，但机构仍扣款 %s" % money(claimed))
    if rule == "材料未领前全退" and not material_received and claimed is not None and claimed > 0.01:
        critical.append("规则约定材料未领前全退，且无领用记录，但机构仍扣款 %s" % money(claimed))
    if rule == "开工后不退" and not started and claimed is not None and claimed > 0.01:
        critical.append("规则约定开工后不退，但无开工记录却扣款 %s" % money(claimed))
    material_cost = sum(values[name] or 0 for name in ("补色费", "换皮费", "换五金费", "材料费"))
    if material_cost > 0.01 and not material_received:
        risks.append("已填材料或换件费用但无领用记录，需核对领料、施工和余料")
    if material_cost > 0.01 and material_state in ("未填", "待确认"):
        risks.append("材料状态未明确，需区分未领用、已领用未施工和已使用")
    if material_received and evidence_state(get_text(fields, "材料领用记录")) is not True:
        risks.append("已领用材料但未确认材料领用记录，需核对品种、数量和用途")
    if material_received and not material_used and material_cost > 0.01:
        risks.append("材料仅确认领用而未确认实际使用，需区分可退余料与已耗材料")
    if values["取送费"] is not None and values["取送费"] > 0.01 and not received:
        risks.append("已填取送费但无实际收件日，需核对取送任务")
    if dates["方案确认日"] and any(values[name] and values[name] > 0.01 for name in ("补色费", "修复费", "换皮费", "换五金费")) and evidence_state(get_text(fields, "护理方案确认单")) is not True:
        risks.append("已填补色、修复或换件费用但未确认护理方案确认单")
    if (values["基础护理费"] or 0) + (values["修复费"] or 0) + (values["补色费"] or 0) > 0.01 and not started:
        risks.append("已填护理或施工费用但无开工记录，需核对实际发生范围")
    if reason in ("护理效果不符/返修", "补色褪色/色差", "皮面或结构损伤", "五金配件损坏") and evidence_state(get_text(fields, "收件照片")) is not True:
        risks.append("主张护理效果、色差或损伤但未确认收件前照片")
    if reason == "皮面或结构损伤" and evidence_state(get_text(fields, "收件交接单")) is not True:
        risks.append("主张皮面或结构损伤但未确认收件交接单，无法区分原有与新增损伤")
    if state == "已送达/已验收" and not delivered:
        risks.append("订单写已送达验收但无实际送达或验收日期")
    if cost_gap is not None and cost_gap > 0.01:
        risks.append("机构扣款高于已填费用参考合计 %s，需核对其他依据" % money(cost_gap))
    if filled(get_text(fields, "计费数量")) and (quantity is None or quantity <= 0):
        risks.append("计费数量无效，应填写正数并注明件、项或套等单位")
    if quantity is not None and not filled(get_text(fields, "计费单位")):
        risks.append("计费单位未明确，需注明件、项、套或其他单位")
    for later, earlier in (("预约收件日", "下单日"), ("实际收件日", "下单日"), ("方案确认日", "实际收件日"),
                           ("材料领用日", "方案确认日"), ("开工日", "实际收件日"), ("完工日", "开工日"),
                           ("约定送回日", "完工日"), ("实际送达日", "完工日"), ("验收日", "实际送达日"), ("实际退款日", "取消申请日")):
        if dates[later] and dates[earlier] and dates[later] < dates[earlier]:
            critical.append("%s早于%s，时间线异常" % (later, earlier))
    if dates["取消申请日"] and dates["开工日"] and dates["取消申请日"] > dates["开工日"]:
        risks.append("取消申请晚于开工，需核对取消是否生效及追加授权")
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
        evidence["收件交接单"] = evidence_state(get_text(fields, "收件交接单"))
        evidence["收件照片"] = evidence_state(get_text(fields, "收件照片"))
        exempted.discard("收件交接单")
        exempted.discard("收件照片")
    if dates["方案确认日"] or any(values[name] and values[name] > 0.01 for name in ("补色费", "修复费", "换皮费", "换五金费")):
        evidence["护理方案确认单"] = evidence_state(get_text(fields, "护理方案确认单"))
        exempted.discard("护理方案确认单")
    if material_received or material_cost > 0.01:
        evidence["材料领用记录"] = evidence_state(get_text(fields, "材料领用记录"))
        exempted.discard("材料领用记录")
    if started or state in ("护理中", "已完工", "已送达/已验收"):
        evidence["施工记录"] = evidence_state(get_text(fields, "施工记录"))
        exempted.discard("施工记录")
    if completed or state in ("已完工", "已送达/已验收"):
        evidence["施工记录"] = evidence_state(get_text(fields, "施工记录"))
        evidence["完工照片"] = evidence_state(get_text(fields, "完工照片"))
        exempted.discard("施工记录")
        exempted.discard("完工照片")
    if delivered:
        evidence["送达验收记录"] = evidence_state(get_text(fields, "送达验收记录"))
        exempted.discard("送达验收记录")
    missing_evidence = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and name not in exempted]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写护理服务订单号，机构可能无法定位工单与扣款记录")
    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"), "服务类型": kind, "订单状态": state,
            "退订原因": reason, "退费规则": rule, "核心信息缺失": [], "无效字段": [], "已付款": paid, "已退款": refunded,
            "机构扣款": claimed, "规则扣款": values["规则扣款"], "现金未退": unreturned, "按机构方案尚待退": pending,
            "规则扣款差额": rule_gap, "页面应退差额": display_gap, "计费数量": quantity, "计费单位": unit,
            "计费单价": values["计费单价"], "计费测算": quote, "基础护理费测算差额": quote_gap, "费用参考合计": cost_reference,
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
    lines = ["# 皮具护理退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result.get("服务类型"), "- 订单状态：%s" % result.get("订单状态"),
             "- 退订原因：%s" % result.get("退订原因"), "- 退费规则：%s" % result.get("退费规则"), "- 已付款：%s" % paid,
             "- 已退款：%s" % money(result.get("已退款", 0)), "- 现金未退：%s" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
             "- 按机构方案尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、收件、护理与验收时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % (get_text(fields, "机构") or "未填"),
              "| 护理服务订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号")), "| 物品类型 | %s |" % (get_text(fields, "物品类型") or "未填"),
              "| 品牌型号 | %s |" % (get_text(fields, "品牌型号") or "未填"), "| 商家声称材质 | %s |" % (get_text(fields, "材质声称") or "未填")]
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
              "取送、检测、基础护理、补色、修复、换皮、五金、材料、加急和平台费用分别核对；数量乘单价只作基础护理报价测算。", "",
              "## 四、收件、护理与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result.get("服务类型"), result.get("订单状态")),
              "- 退订原因：%s；退费规则：%s" % (result.get("退订原因"), result.get("退费规则")),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 扣款超费用参考：%s" % (money(result["扣款超费用参考"]) if result.get("扣款超费用参考") is not None else "无法计算"), "",
              "收件前全退、开工前全退、材料未领前全退、按已发生费用、开工后不退和效果不符返修退款分别核对；方案确认不等于材料已经领用或使用。",
              "现金未退、基础护理报价测算、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；服务退费与皮具损坏索赔分别核查。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    if not result.get("重大问题") and not result.get("风险提示"):
        lines.append("- 按已填信息未发现明显金额、时间线或退费规则矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/待确认" if state is None else "待补")))
    lines += ["", "截图保留机构名称、脱敏订单号、物品类型、品牌型号、商家声称材质、原有划痕和污渍、方案项目、材料领用、金额和完整上下文；另存原始合同、收件交接、收件照片、护理记录、完工照片和验收记录。",
              "皮具照片、铭牌、地址、联系方式和购买凭证可能暴露隐私或财物信息，公开投诉附件应单独脱敏，不上传完整源图或原始支付信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；定金、卡余额、取送、检测、基础护理、补色、修复、换皮、五金、材料、加急、平台手续费和皮具损坏索赔应分别核对，最终以合同、护理事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s使用%s，订单号 %s，当前状态为%s，退订原因为%s。累计已付款 %s、已退款 %s，机构扣款 %s，按机构方案尚待退 %s。请提供服务订单、护理合同、付款流水、预约记录、收件交接单、收件照片、护理方案确认单、材料领用记录、施工记录、完工照片、送达验收记录和扣款依据，逐项说明取送费、检测费、基础护理费、补色费、修复费、换皮费、换五金费、材料费、加急费及平台手续费如何适用于本次退订，并确认退款日期；如主张皮具损坏，请另行核对收件状态、领料施工和交付凭证。" %
              (get_text(fields, "机构") or "该机构", result.get("服务类型"), mask_id(get_text(fields, "订单号")), result.get("订单状态"), result.get("退订原因"), paid,
               money(result.get("已退款", 0)), claimed, pending), "", "## 七、机构、平台与投诉路径", "",
              "1. 向护理机构或下单平台提交书面退订退款核查申请，要求列明收件、方案、领料、施工、送回验收节点和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；涉及格式条款、额外收费或皮具损坏损失时咨询律师。",
              "4. 涉嫌擅自调换、侵占、诈骗或重大财物损失时及时报警并保全收件照片、交接、施工和沟通记录。", "", "## 八、待办补正动作", ""]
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
        lines.append("- 保存报告、护理合同、收件交接、收件与完工照片、领料施工记录和原始流水，出现新扣款时继续按订单号核查。")
    lines += ["", "## 九、边界与纪律", "", "本报告按填报信息本地核算，不连接护理机构、下单平台、支付渠道或监管后台，不修改订单，不发起退款，不处置皮具。",
              "现金未退、基础护理报价测算、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；退费与损坏索赔分别处理。",
              "本报告不保证处理结果，不构成法律意见，不替代律师意见；不鉴定皮具真伪、材质或价值，不承诺护理效果或赔偿金额。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in DATE_FIELDS:
        data[key] = fmt_date(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="皮具护理退订退款核查")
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
