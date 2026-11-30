import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("洗护机构", "洗鞋店", "养护门店", "商家"), "订单号": ("洗护服务订单号", "洗护订单号", "服务订单号", "工单号"),
    "服务类型": ("洗护类型", "服务项目", "养护类型"), "订单状态": ("洗护状态", "工单状态", "进度"),
    "退订原因": ("退费原因", "取消原因", "退款原因", "争议原因"), "退费规则": ("洗护退费规则", "退款条款", "退订条款"),
    "已付款": ("累计付款", "实付金额", "已付洗护费"), "已退款": ("已退洗护费", "退款金额"),
    "机构扣款": ("机构主张扣款", "平台扣款", "商家扣款"), "规则扣款": ("规则约定扣款", "合同应扣", "约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额", "结算单显示应退"), "次卡剩余余额": ("洗护卡余额", "次卡余额", "卡余额"),
    "卡已扣金额": ("次卡已扣", "卡已消费", "次卡扣费"), "清洗费已发生": ("清洗费", "洗鞋费"), "修复费已发生": ("修复费", "补色换底费"),
    "材料费已发生": ("材料费", "配件费"), "加急费": ("加急服务费", "加急费用"), "平台手续费": ("平台服务费", "退款手续费"),
    "下单日": ("预约日", "订单创建日"), "约定送洗日": ("计划送洗日", "约定收鞋日"), "实际收鞋日": ("收鞋日", "入库日"),
    "开工确认日": ("项目确认日", "洗护开始日", "修复确认日"), "完成通知日": ("完工通知日", "完成日"),
    "实际取鞋日": ("取鞋日", "交付日"), "取消申请日": ("取消日", "退订申请日"),
    "承诺退款日": ("承诺退款日期", "预计退款日"), "实际退款日": ("退款到账日", "退款日期"),
    "问题描述": ("问题", "争议描述"), "服务订单": ("订单截图", "洗护订单"), "洗护合同": ("服务协议", "会员协议", "次卡协议"),
    "付款流水": ("付款凭证", "支付记录"), "次卡记录": ("次卡扣次记录", "会员卡记录"), "收鞋验鞋单": ("收鞋单", "验鞋单"),
    "送洗前照片": ("收鞋照片", "洗护前照片"), "项目确认单": ("施工确认", "修复确认记录"), "施工记录": ("洗护记录", "施工过程记录"),
    "完成照片": ("完工照片", "洗护后照片"), "交付取鞋记录": ("取鞋记录", "交付记录"), "退费方案": ("退款方案", "退订结算单"),
    "退款流水": ("退款凭证", "退款到账流水"), "沟通记录": ("客服回复", "协商记录"),
}
CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("清洗费已发生", "修复费已发生", "材料费已发生")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "次卡剩余余额", "卡已扣金额") + COST_FIELDS + ("加急费", "平台手续费")
EVIDENCE_FIELDS = ("服务订单", "洗护合同", "付款流水", "次卡记录", "收鞋验鞋单", "送洗前照片", "项目确认单", "施工记录", "完成照片", "交付取鞋记录", "退费方案", "退款流水", "沟通记录")
DATE_FIELDS = ("下单日", "约定送洗日", "实际收鞋日", "开工确认日", "完成通知日", "实际取鞋日", "取消申请日", "承诺退款日", "实际退款日")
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
    if any(word in text for word in ("修鞋", "换底", "补色", "鞋靴修复")):
        return "修鞋换底修复"
    if any(word in text for word in ("洗鞋", "清洗", "养护", "护理", "去渍")):
        return "洗鞋养护"
    return "未明确"


def order_state(value):
    text = norm(value)
    if "取消" in text or "退订" in text:
        return "已取消"
    if any(word in text for word in ("已取鞋", "已交付", "已完成")):
        return "已完成/已取鞋"
    if any(word in text for word in ("养护中", "施工中", "修复中", "已开工")):
        return "养护中"
    if any(word in text for word in ("已收鞋", "待开工", "已送洗")):
        return "已收鞋/待开工"
    if any(word in text for word in ("已预约", "待送洗", "待收鞋", "已下单")):
        return "已预约/待送洗"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    for words, label in ((("未取鞋前取消", "开工前取消", "预约取消"), "开工前取消/需求变更"),
                        (("未履约", "未收鞋", "预约未送洗", "门店关闭", "闭店"), "预约未履约/闭店"),
                        (("洗坏", "褪色", "变形", "掉色", "受损", "划伤"), "洗护损坏/褪色变形"),
                        (("修复不符", "效果不符", "质量瑕疵", "返工"), "修复效果不符/质量瑕疵"),
                        (("额外收费", "乱扣费", "涨价", "坐地起价"), "收费争议/额外扣款"),
                        (("延期", "超期", "延迟交付"), "延期交付"),
                        (("重复", "误下单"), "重复下单/操作失误")):
        if any(word in text for word in words):
            return label
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text) or text == "未明确":
        return "未明确"
    if any(word in text for word in ("开工前全退", "开工前退", "未开工全退", "取鞋前全退")):
        return "开工前全退"
    if any(word in text for word in ("次卡按次", "按次扣减", "扣次不退", "次卡不退")):
        return "次卡按次扣减"
    if any(word in text for word in ("修复前确认", "确认后退", "确认前不收费")):
        return "修复前确认后退"
    if any(word in text for word in ("按已发生费用", "据实结算", "成本费")):
        return "按已发生费用结算"
    if any(word in text for word in ("会员卡余额退", "余额退款", "次卡余额退")):
        return "次卡余额退还"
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


def evidence_exempt(name, state, refunded, unreturned, received):
    if not received and name in ("收鞋验鞋单", "送洗前照片", "施工记录", "完成照片", "交付取鞋记录"):
        return True
    if name == "项目确认单" and state not in ("养护中", "已完成/已取鞋"):
        return True
    if name == "完成照片" and state != "已完成/已取鞋":
        return True
    if name == "交付取鞋记录" and state != "已完成/已取鞋":
        return True
    if name == "退款流水":
        return refunded <= 0
    if name == "退费方案":
        return unreturned <= 0.01
    return False


def empty_result(missing, invalid, notes):
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确",
            "核心信息缺失": missing, "无效字段": invalid, "已付款": None, "已退款": 0.0, "机构扣款": None,
            "规则扣款": None, "现金未退": None, "按机构方案尚待退": None, "规则扣款差额": None, "页面应退差额": None,
            "次卡剩余余额": None, "费用参考合计": None, "扣款超费用参考": None, "正常项": notes, "风险提示": [], "重大问题": [],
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
    costs = [values[name] for name in COST_FIELDS]
    cost_reference = round(sum(value for value in costs if value is not None), 2) if any(value is not None for value in costs) else None
    cost_gap = max(0.0, round(claimed - cost_reference, 2)) if claimed is not None and cost_reference is not None else None
    dates = {name: parse_date(get_text(fields, name)) for name in DATE_FIELDS}
    kind, state = service_kind(get_text(fields, "服务类型")), order_state(get_text(fields, "订单状态"))
    reason, rule = reason_kind(get_text(fields, "退订原因")), rule_kind(get_text(fields, "退费规则"))
    received = state in ("已收鞋/待开工", "养护中", "已完成/已取鞋") or bool(dates["实际收鞋日"])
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
    if values["次卡剩余余额"] is not None:
        normal.append("次卡剩余余额 %s，属于卡内余额口径，不直接加计现金" % money(values["次卡剩余余额"]))
    if values["卡已扣金额"] is not None:
        normal.append("卡已扣金额 %s，需核对扣次或扣款记录" % money(values["卡已扣金额"]))
    if cost_reference is not None:
        normal.append("清洗费、修复费和材料费参考合计 %s，不自动等于可扣款" % money(cost_reference))
    for name in ("加急费", "平台手续费"):
        if values[name] is not None:
            normal.append("%s %s 单列核对，需提供收费依据" % (name, money(values[name])))
            if values[name] > 0.01:
                risks.append("已填%s，需核对公示规则、订单状态与实际扣款路径" % name)
    if kind == "未明确":
        risks.append("服务类型未明确，需区分洗鞋养护与修鞋换底修复")
    if state == "未明确":
        risks.append("订单状态未明确，需核对预约、收鞋、开工、完成与取鞋节点")
    if reason == "未明确":
        risks.append("退订原因未明确，需区分开工前取消、预约未履约、洗护损坏、修复不符与收费争议")
    if rule == "未明确":
        risks.append("退费规则未明确，需保存洗护合同完整条款")
    elif rule in ("需核对原文", "有条件/协商扣款", "次卡按次扣减"):
        risks.append("退费规则需核对完整原文、开工定义、扣次条件和计算过程")
    if refunded > paid + 0.01:
        critical.append("已退款超过已付款")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过现金未退余额")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构扣款超过规则约定扣款 %s" % money(rule_gap))
    if rule == "开工前全退" and not dates["开工确认日"] and claimed is not None and claimed > 0.01:
        critical.append("规则约定开工前全退，且无开工确认记录，但机构仍扣款 %s" % money(claimed))
    if rule == "修复前确认后退" and values["修复费已发生"] is not None and values["修复费已发生"] > 0.01 and not dates["开工确认日"]:
        critical.append("规则约定修复前确认后退，但无修复项目确认记录却收取修复费 %s" % money(values["修复费已发生"]))
    if cost_reference is not None and any(value is not None and value > 0.01 for value in costs) and not dates["实际收鞋日"]:
        risks.append("无实际收鞋记录却填清洗、修复或材料费用，需核对是否属于其他订单")
    if values["加急费"] is not None and values["加急费"] > 0.01 and not dates["开工确认日"]:
        risks.append("已填加急费但无开工确认日，需核对加急约定和服务完成情况")
    if state == "已完成/已取鞋" and not dates["实际取鞋日"]:
        risks.append("订单写已完成取鞋但无实际取鞋日")
    if cost_gap is not None and cost_gap > 0.01:
        risks.append("机构扣款高于已填清洗、修复和材料费参考合计 %s，需核对其他依据" % money(cost_gap))
    for later, earlier in (("约定送洗日", "下单日"), ("实际收鞋日", "下单日"), ("开工确认日", "实际收鞋日"),
                           ("完成通知日", "开工确认日"), ("实际取鞋日", "完成通知日"), ("实际退款日", "取消申请日")):
        if dates[later] and dates[earlier] and dates[later] < dates[earlier]:
            critical.append("%s早于%s，时间线异常" % (later, earlier))
    if dates["取消申请日"] and dates["开工确认日"] and dates["取消申请日"] > dates["开工确认日"]:
        risks.append("取消申请晚于开工确认，需核对取消是否生效及追加授权")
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
        if evidence_exempt(name, state, refunded, unreturned, received):
            evidence[name] = None
            exempted.add(name)
    if dates["实际收鞋日"]:
        for name in ("收鞋验鞋单", "送洗前照片"):
            evidence[name] = evidence_state(get_text(fields, name))
            exempted.discard(name)
    if dates["开工确认日"]:
        evidence["项目确认单"] = evidence_state(get_text(fields, "项目确认单"))
        exempted.discard("项目确认单")
    if state in ("养护中", "已完成/已取鞋") or dates["开工确认日"]:
        evidence["施工记录"] = evidence_state(get_text(fields, "施工记录"))
        exempted.discard("施工记录")
    if dates["完成通知日"]:
        evidence["完成照片"] = evidence_state(get_text(fields, "完成照片"))
        exempted.discard("完成照片")
    if dates["实际取鞋日"]:
        evidence["交付取鞋记录"] = evidence_state(get_text(fields, "交付取鞋记录"))
        exempted.discard("交付取鞋记录")
    if values["修复费已发生"] is not None and values["修复费已发生"] > 0.01:
        evidence["项目确认单"] = evidence_state(get_text(fields, "项目确认单"))
        exempted.discard("项目确认单")
    missing_evidence = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and name not in exempted]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写洗护服务订单号，机构可能无法定位工单与扣款记录")
    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"), "服务类型": kind, "订单状态": state,
            "退订原因": reason, "退费规则": rule, "核心信息缺失": [], "无效字段": [], "已付款": paid, "已退款": refunded,
            "机构扣款": claimed, "规则扣款": values["规则扣款"], "现金未退": unreturned, "按机构方案尚待退": pending,
            "规则扣款差额": rule_gap, "页面应退差额": display_gap, "次卡剩余余额": values["次卡剩余余额"],
            "费用参考合计": cost_reference, "扣款超费用参考": cost_gap, "正常项": normal, "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not missing_evidence and not unknown else "不足", "证据齐全": not missing_evidence and not unknown,
            "证据": evidence, **{name: values[name] for name in MONEY_FIELDS if name not in ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退")}, **dates}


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
    lines = ["# 洗鞋养护退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result.get("服务类型"), "- 订单状态：%s" % result.get("订单状态"),
             "- 退订原因：%s" % result.get("退订原因"), "- 退费规则：%s" % result.get("退费规则"), "- 已付款：%s" % paid,
             "- 已退款：%s" % money(result.get("已退款", 0)), "- 现金未退：%s" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
             "- 按机构方案尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、预约、收鞋与取鞋时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % (get_text(fields, "机构") or "未填"),
              "| 洗护服务订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, fmt_date(result.get(name))))
    displayed = parse_money(get_text(fields, "页面显示应退"))
    lines += ["", "## 三、付款、退款与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |", "| 已付款 | %s |" % paid,
              "| 已退款 | %s |" % money(result.get("已退款", 0)), "| 机构扣款 | %s |" % claimed,
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 现金未退 | %s |" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
              "| 按机构方案尚待退 | %s |" % pending, "| 页面显示应退 | %s |" % (money(displayed) if displayed is not None else "未填"), "",
              "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。",
              "次卡剩余余额、卡已扣金额、清洗费、修复费、材料费、加急费和平台手续费分别核对；次卡余额不自动等于可退现金，不重复加计。", "",
              "## 四、开工节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result.get("服务类型"), result.get("订单状态")),
              "- 退订原因：%s；退费规则：%s" % (result.get("退订原因"), result.get("退费规则")),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 扣款超费用参考：%s" % (money(result["扣款超费用参考"]) if result.get("扣款超费用参考") is not None else "无法计算"), "",
              "开工前全退、次卡按次扣减、修复前确认后退和按已发生费用结算分别核对；无收鞋、项目确认或施工依据时不默认费用已经发生。",
              "现金未退、次卡余额、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；物品损坏索赔与退费也分别核查。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    if not result.get("重大问题") and not result.get("风险提示"):
        lines.append("- 按已填信息未发现明显金额、时间线或退费规则矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/待确认" if state is None else "待补")))
    lines += ["", "截图保留机构名称、脱敏订单号、鞋款、污渍或损伤、项目、金额和完整上下文；另存原始合同、收鞋验鞋单、洗护前后照片、扣次记录、施工记录、取鞋和沟通凭证。",
              "鞋款、照片、购买凭证、地址和联系方式可能暴露隐私或财物信息，公开投诉附件应单独脱敏，不上传完整源图或原始支付信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；次卡余额、清洗费、修复费、材料费、加急费、平台手续费和物品损坏索赔应分别核对，最终以合同、施工事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s使用%s，订单号 %s，当前状态为%s，退订原因为%s。累计已付款 %s、已退款 %s，机构扣款 %s，按机构方案尚待退 %s。请提供服务订单、洗护合同、付款流水、次卡记录、收鞋验鞋单、送洗前照片、项目确认单、施工记录、完成照片、交付取鞋记录和扣款依据，逐项说明清洗费、修复费、材料费、加急费及平台手续费如何适用于本次退订，并确认退款日期；如主张物品损坏，请另行核对责任和凭证。" %
              (get_text(fields, "机构") or "该机构", result.get("服务类型"), mask_id(get_text(fields, "订单号")), result.get("订单状态"), result.get("退订原因"), paid,
               money(result.get("已退款", 0)), claimed, pending), "", "## 七、机构、平台与投诉路径", "",
              "1. 向洗护机构或下单平台提交书面退订退款核查申请，要求列明收鞋、开工、完成、取鞋节点、项目确认、费用依据和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；涉及次卡预付、格式条款或物品损坏损失时咨询律师。",
              "4. 涉嫌擅自更换、遗弃、诈骗或重大财物损失时及时报警并保全前后照片、验鞋单和交接记录。", "", "## 八、待办补正动作", ""]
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
        actions.append("核对机构扣款高于已填清洗、修复和材料费参考的构成与凭证")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if (result.get("按机构方案尚待退") or 0) > 0.01:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、洗护合同、收鞋与取鞋记录、前后照片、次卡流水和原始凭证，出现新扣款时继续按订单号核查。")
    lines += ["", "## 九、边界与纪律", "", "本报告按填报信息本地核算，不连接洗护机构、下单平台、支付渠道或监管后台，不修改订单，不发起退款，不处置物品。",
              "现金未退、次卡余额、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；退费与物品损坏索赔分别处理。",
              "本报告不保证处理结果，不构成法律意见，不替代律师意见；不评估鞋子实际价值，不承诺修复效果或赔偿金额。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in DATE_FIELDS:
        data[key] = fmt_date(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="洗鞋养护退订退款核查")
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
