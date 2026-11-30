import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("预付租金", "配送费", "清洁费", "延期费", "损坏赔偿", "丢失赔偿", "装备使用费", "平台服务费")
EXTRA_COSTS = ("改期费", "超时费", "安装费")
MONEY_FIELDS = ("装备价值", "优惠抵扣", "会员储值")
DATE_FIELDS = ("下单日", "预约日", "付款日", "出库日", "领取日", "送达日", "验收日", "实际使用日", "归还预约日", "实际归还日", "归还验收日", "取消申请日", "改期申请日", "改期生效日", "承诺退款日", "实际退款日")
COUNT_FIELDS = ("装备件数", "已出库件数", "已归还件数", "未归还件数", "赠送件数")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "租赁账单", "预约记录", "出库记录", "领取记录", "配送记录", "验收记录", "使用记录", "归还预约记录", "归还记录", "归还验收记录", "清洁记录", "损坏核对", "取消记录", "改期记录", "押金凭证", "退费方案", "退款流水", "收费明细", "平台规则", "沟通记录", "门店通知")
NEG_WORDS = ("没有", "未", "无", "缺", "否", "不", "待", "未知")
CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
ALIASES = {
    "机构": ("租赁商家", "装备租赁店", "露营基地", "营地", "商家", "服务商"),
    "订单号": ("租赁订单号", "租单号", "合同编号"),
    "服务类型": ("租赁类型", "装备类型", "露营项目"),
    "订单状态": ("租赁状态", "租单状态", "归还状态"),
    "退订原因": ("退费原因", "取消原因", "争议原因"),
    "退费规则": ("租赁退款条款", "退费条款原文", "退款规则原文"),
    "页面退货规则": ("页面退款规则", "页面退订规则"),
    "已付款": ("累计付款", "累计已付款", "实付金额", "租金实付"),
    "已退款": ("退款金额", "累计已退款"),
    "机构扣款": ("机构主张扣款", "商家扣款", "租赁扣款"),
    "规则扣款": ("约定扣款", "合同应扣", "规则约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额"),
    "预付租金": ("预付租金", "租金预付款", "预付房租", "租赁预付款", "租金"),
    "配送费": ("配送费", "运费", "运输费", "送货运费", "归还运费"),
    "清洁费": ("清洁费", "清洗费", "保洁费"),
    "延期费": ("延期费", "续租费", "逾期归还费", "滞纳金"),
    "损坏赔偿": ("损坏赔偿", "损坏费", "维修费", "维修赔偿"),
    "丢失赔偿": ("丢失赔偿", "遗失赔偿", "灭失赔偿"),
    "装备使用费": ("装备使用费", "器材使用费", "损耗费"),
    "平台服务费": ("平台服务费", "平台费", "技术服务费"),
    "计费单价": ("单日租金", "每日租金", "日租金", "单件日租金", "单价"),
    "装备价值": ("装备价值", "器材价值", "赔偿价值", "重置价"),
    "优惠抵扣": ("优惠抵扣", "优惠金额", "折扣金额"),
    "会员储值": ("会员储值", "卡余额", "储值余额"),
    "租赁账单": ("租赁账单", "租单账单", "装备账单", "账单明细"),
    "服务协议": ("租赁合同", "租赁协议", "租单协议"),
    "取消记录": ("退订记录", "取消记录", "退款申请记录"),
    "押金凭证": ("押金凭证", "装备押金凭证", "租押金凭证"),
    "押金已退": ("押金已退", "已退押金", "押金退款"),
    "装备押金": ("装备押金", "押金金额", "租赁押金"),
    "装备件数": ("装备件数", "租赁件数", "租品件数", "总件数"),
    "已出库件数": ("已出库件数", "出库件数", "已领取件数"),
    "已归还件数": ("已归还件数", "归还件数", "已退租件数"),
    "未归还件数": ("未归还件数", "未退租件数", "缺少件数"),
    "赠送件数": ("赠送件数", "赠送装备数", "赠品件数"),
}


def norm(value):
    return re.sub(r"\s+", "", str(value or "")).strip().lower()


def filled(value):
    text = norm(value).strip("（）()【】[]")
    return bool(text) and text not in ("未填", "无", "没有", "未知", "不适用", "无需", "待核对")


def field_name(value):
    return re.sub(r"[（(][^）)]*[）)]", "", re.sub(r"^\d+[.、)]\s*", "", norm(value)))


def get_text(fields, name):
    for alias in (name,) + ALIASES.get(name, ()):
        for key, value in fields.items():
            if field_name(key) == field_name(alias):
                return value
    return ""


def parse_input(path):
    if not path or not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8-sig", errors="replace") as handle:
        lines = handle.read().splitlines()
    fields, current = {}, None
    for line in lines:
        text = line.strip()
        if text.startswith("|") and text.endswith("|"):
            cells = [item.strip() for item in text.strip("|").split("|")]
            if len(cells) >= 2 and norm(cells[0]) not in ("---", "项目", "字段", "费用项目", "节点", "证据"):
                if filled(cells[1]) and norm(cells[1]) not in ("内容", "填写", "金额", "日期", "状态", "数量"):
                    fields[re.sub(r"^\d+[.、)]\s*", "", cells[0])] = cells[1]
            continue
        match = re.match(r"^([^:：]{1,30})\s*[:：]\s*(.*)$", text)
        if match:
            current, fields[match.group(1)] = match.group(1), match.group(2).strip()
        elif current and text.startswith("-"):
            fields[current] = (fields[current] + "；" + text.lstrip("-").strip()).strip("；")
    return fields


def parse_money(value):
    text = norm(value).replace(",", "").replace("，", "")
    if any(word in text for word in ("未知", "待定", "没有", "约", "左右", "年", "月", "日")):
        return None
    if any(word in text for word in ("万一", "万般")) and not any(word in text for word in ("元", "块", "人民币")):
        return None
    text = text.translate(str.maketrans({"壹": "一", "贰": "二", "叁": "三", "肆": "四", "伍": "五", "陆": "六", "柒": "七", "捌": "八", "玖": "九", "拾": "十", "佰": "百", "仟": "千"}))
    if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", text):
        return float(text)
    chinese_number = bool(re.search(r"[零〇一二两三四五六七八九十百千万亿]", text))
    match = re.search(r"([-+]?\d+(?:\.\d+)?)\s*(?:元|块|角|分)", text)
    if match and not chinese_number:
        amount = float(match.group(1))
        tail = re.search(r"(\d+)\s*角(?:\s*(\d+)\s*分)?", text)
        if tail:
            amount = int(match.group(1)) + int(tail.group(1)) / 10 + (int(tail.group(2)) / 100 if tail.group(2) else 0)
        loose = re.search(r"\d+\s*(?:元|块)\s*([0-9])\s*$", text)
        if loose:
            amount = float(match.group(1)) + int(loose.group(1)) / 10
        return amount
    if not chinese_number or (not re.search(r"[万千百亿]", text) and not re.search(r"[元块角分]", text)):
        return None
    negative = "-" in text or "负" in text
    compact = re.sub(r"人民币|元|块|整|圆|负|[-+]", "", text)
    compact = re.sub(r"([0-9])(?=[万千百十亿])", lambda hit: "零一二三四五六七八九"[int(hit.group(1))], compact)
    fraction = re.search(r"([零〇一二两三四五六七八九])角(?:([零〇一二两三四五六七八九])分)?", compact)
    decimal = 0.0
    if fraction:
        decimal = CN_DIGITS[fraction.group(1)] / 10 + (CN_DIGITS[fraction.group(2)] / 100 if fraction.group(2) else 0)
        compact = compact[:fraction.start()]
    match = re.search(r"[零〇一二两三四五六七八九十百千万亿]+", compact)
    if not match:
        return None
    body = match.group(0)
    total, section, number = 0.0, 0, 0
    for char in body:
        if char in CN_DIGITS:
            number = CN_DIGITS[char]
        elif char in ("十", "百", "千"):
            section += (number or 1) * (10 if char == "十" else 100 if char == "百" else 1000)
            number = 0
        elif char in ("万", "億", "亿"):
            section += number
            total += (section or 1) * (100000000 if char in ("億", "亿") else 10000)
            section, number = 0, 0
    amount = total + section + number
    if total and number and not section and len(body) >= 2 and body[-2] in ("万", "亿") and (len(body) < 3 or body[-3] not in ("零", "〇")):
        amount = total + number * 1000
    return -(amount + decimal) if negative else amount + decimal


def parse_count(value):
    text = str(value or "").strip().replace(",", "")
    match = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:件|个|套|份|天|次|人|日)?", text)
    if match:
        return float(match.group(1))
    digits = dict(CN_DIGITS)
    units = {"十": 10, "百": 100, "千": 1000, "万": 10000}
    number, total, section, last_digit = "", 0, 0, 0
    for char in text:
        if char in digits:
            last_digit = digits[char]
            number += char
        elif char in units:
            unit = units[char]
            if unit == 10000:
                total += (section + (int(number) if number.isdigit() else last_digit or 1)) * unit
                section = 0
            else:
                section += (int(number) if number.isdigit() else last_digit or 1) * unit
            number, last_digit = "", 0
    return float(total + section + (int(number) if number.isdigit() else last_digit)) if number or total or section else None


def parse_date(value):
    match = re.search(r"(20\d{2})[-/年](\d{1,2})[-/月](\d{1,2})", str(value or ""))
    if not match:
        return None
    try:
        return datetime.date(*map(int, match.groups()))
    except ValueError:
        return None


def evidence_state(value):
    text = norm(value)
    if not text or text in ("不适用", "无需"):
        return None
    return False if text.startswith("待") or any(word in text for word in NEG_WORDS) else True


def service_kind(value):
    text = norm(value)
    for label, words in (("帐篷天幕租赁", ("帐篷", "天幕", "露营装备")), ("露营家具租赁", ("桌椅", "桌子", "椅子", "折叠床")),
                         ("寝具租赁", ("睡袋", "防潮垫", "睡垫", "枕头")), ("炉具餐具租赁", ("炉具", "炊具", "餐具", "烧烤")),
                         ("照明收纳租赁", ("照明", "营地灯", "收纳", "电源")), ("运载器材租赁", ("营地车", "推车", "运载")),
                         ("露营场地服务", ("营地", "露营基地", "场地", "过夜")), ("户外体验", ("户外体验", "徒步体验", "亲子露营"))):
        if any(word in text for word in words):
            return label
    return "其他露营租赁"


def order_state(value):
    text = norm(value)
    for label, words in (("已退款", ("已退款", "退款完成")), ("已归还", ("已归还", "已退租", "归还完成")),
                         ("使用中", ("使用中", "租用中", "已领取")), ("已出库", ("已出库", "待领取", "配送中")),
                         ("已取消", ("取消", "退订")), ("预约成功", ("预约成功", "已预约", "待出库"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    for label, words in (("押金或扣款争议", ("押金", "扣款", "赔偿", "收费")), ("损坏或丢失争议", ("损坏", "丢失", "遗失")),
                         ("改期或延期争议", ("改期", "延期", "续租", "超时")), ("装备质量争议", ("质量", "故障", "无法使用", "卫生")),
                         ("门店停业、搬迁或转让", ("闭店", "停业", "搬迁", "转让")), ("天气或行程取消", ("天气", "行程", "下雨", "取消"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def rule_kind(value):
    text = norm(value)
    for label, words in (("未出库全退", ("未出库全退", "未领取全退", "未使用全退", "取货前全退", "出发前全退")),
                         ("押金全退", ("押金全退", "装备押金全退", "无损坏全退")), ("已使用租金不退", ("已使用租金不退", "租用后不退", "已出库不退")),
                         ("免费改期", ("免费改期", "改期不收费", "免费变更租期")), ("会员储值不退", ("会员储值不退", "储值不退", "卡余额不退")),
                         ("门店停业余额退", ("停业余额退", "闭店退", "搬迁退")), ("按已发生费用结算", ("按已发生费用", "已使用结算", "实际发生费用"))):
        if any(word in text for word in words):
            return label
    return "需核对原文"


def rule_kinds(value):
    rules = []
    for clause in re.split(r"[；;。\n]+", norm(value)):
        label = rule_kind(clause)
        if label != "需核对原文" and label not in rules:
            rules.append(label)
    return rules or [rule_kind(value)]


def empty_result():
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确", "适用规则": [],
            "待补正": [], "重大问题": [], "风险": [], "缺失证据": [], "日期": {}, "金额": {}, "费用": {}, "证据": {}}


def money(value):
    return "未填" if value is None else "¥%.2f" % value


def mask_order(value):
    text = str(value or "").strip()
    return text[:2] + "***" + text[-3:] if len(text) > 6 else text[:1] + "***" + text[-1:]


def analyze(fields, base_date):
    result = empty_result()
    result["待补正"] = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    if result["待补正"]:
        return result
    result["服务类型"] = service_kind(get_text(fields, "服务类型"))
    result["订单状态"] = order_state(get_text(fields, "订单状态"))
    result["退订原因"] = reason_kind(get_text(fields, "退订原因"))
    rule_text = get_text(fields, "退费规则") or get_text(fields, "页面退货规则")
    result["退费规则"] = rule_kind(rule_text)
    result["适用规则"] = rule_kinds(rule_text)
    amounts, invalid = {}, []
    for name in ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "装备押金", "押金已退", "计费单价") + COST_FIELDS + EXTRA_COSTS + MONEY_FIELDS:
        raw = get_text(fields, name)
        uncertain = any(word in norm(raw) for word in ("未知", "待定"))
        value = None if uncertain or not raw else parse_money(raw)
        if raw and not uncertain and (value is None or value < 0):
            invalid.append(name)
        amounts[name] = value
    counts = {}
    for name in COUNT_FIELDS:
        raw = get_text(fields, name)
        uncertain = any(word in norm(raw) for word in ("未知", "待定", "待核对"))
        value = None if uncertain or not raw else parse_count(raw)
        if raw and not uncertain and (value is None or value < 0 or not float(value).is_integer()):
            invalid.append(name)
        counts[name] = value
    dates = {}
    for name in DATE_FIELDS:
        raw = get_text(fields, name)
        value = parse_date(raw) if raw else None
        if raw and value is None:
            invalid.append(name)
        dates[name] = value
    if invalid:
        result["待补正"] = sorted(set(invalid))
        return result
    paid = amounts["已付款"]
    if paid is None or paid <= 0:
        result["待补正"].append("已付款需为正数")
        return result
    refunded, claimed = amounts["已退款"], amounts["机构扣款"]
    unreturned = round(paid - refunded, 2) if refunded is not None else None
    pending = max(0.0, round(unreturned - claimed, 2)) if unreturned is not None and claimed is not None else None
    rule_gap = max(0.0, round(claimed - amounts["规则扣款"], 2)) if claimed is not None and amounts["规则扣款"] is not None else None
    page_gap = max(0.0, round(pending - amounts["页面显示应退"], 2)) if pending is not None and amounts["页面显示应退"] is not None else None
    item_gap = abs(counts["装备件数"] - counts["已出库件数"] - counts["未归还件数"]) if all(counts[name] is not None for name in ("装备件数", "已出库件数", "未归还件数")) else None
    return_gap = abs(counts["已出库件数"] - counts["已归还件数"] - counts["未归还件数"]) if all(counts[name] is not None for name in ("已出库件数", "已归还件数", "未归还件数")) else None
    rental_days = (dates["实际归还日"] - dates["领取日"]).days + 1 if dates["实际归还日"] and dates["领取日"] else None
    cost_total = round(sum(amounts[name] or 0.0 for name in COST_FIELDS), 2) if any(amounts[name] is not None for name in COST_FIELDS) else None
    estimate = round(counts["装备件数"] * amounts["计费单价"], 2) if counts["装备件数"] is not None and amounts["计费单价"] is not None else None
    result["金额"] = {"已付款": paid, "已退款": refunded, "现金未退": unreturned, "机构扣款": claimed, "规则扣款": amounts["规则扣款"],
                      "按机构方案尚待退": pending, "页面显示应退": amounts["页面显示应退"], "规则扣款差额": rule_gap, "页面应退差额": page_gap,
                      "装备押金": amounts["装备押金"], "装备价值": amounts["装备价值"], "优惠抵扣": amounts["优惠抵扣"], "会员储值": amounts["会员储值"],
                      "押金已退": amounts["押金已退"],
                      "押金未退": max(0.0, round(amounts["装备押金"] - amounts["押金已退"], 2)) if amounts["装备押金"] is not None and amounts["押金已退"] is not None else None,
                      "扣款超费用参考": max(0.0, round(claimed - cost_total, 2)) if claimed is not None and cost_total is not None else None}
    result["费用"] = {name: amounts[name] for name in COST_FIELDS + EXTRA_COSTS}
    result["费用"].update({"八项费用参考合计": cost_total, "租金测算": estimate, "计费单价": amounts["计费单价"], "装备件数": counts["装备件数"],
                           "已出库件数": counts["已出库件数"], "已归还件数": counts["已归还件数"], "未归还件数": counts["未归还件数"], "赠送件数": counts["赠送件数"],
                           "装备件数差额": item_gap, "归还件数差额": return_gap, "实际租赁天数": rental_days})
    result["日期"] = {name: value.isoformat() if value else None for name, value in dates.items()}
    major, risks = result["重大问题"], result["风险"]
    if refunded is None:
        risks.append("已退款未知，现金未退与机构方案余额不计算，不按零退款处理")
    elif unreturned < 0:
        major.append("已退款超过累计已付款 %.2f 元" % -unreturned)
    if claimed is not None and unreturned is not None and claimed > unreturned:
        major.append("机构扣款超过现金未退 %.2f 元" % round(claimed - unreturned, 2))
    if rule_gap:
        major.append("机构扣款超过规则约定扣款 %.2f 元" % rule_gap)
    if dates["承诺退款日"] and base_date > dates["承诺退款日"] and pending is not None and pending > 0:
        major.append("超过承诺退款日期仍有未处理现金余额 %.2f 元" % pending)
    if page_gap:
        risks.append("页面显示应退低于机构方案余额 %.2f 元" % page_gap)
    if result["金额"]["扣款超费用参考"]:
        risks.append("机构扣款高于已填八项费用参考 %.2f 元" % result["金额"]["扣款超费用参考"])
    if item_gap or return_gap:
        risks.append("装备件数或归还件数存在差额，需逐件核对出库、归还与损坏记录")
    if amounts["装备押金"] is not None and claimed is not None and claimed > amounts["装备押金"]:
        risks.append("机构扣款超过装备押金，需区分租金、赔偿与押金路径")
    if amounts["装备押金"]:
        risks.append("装备押金单列核对，不重复加计现金，也不自动抵扣租金或赔偿")
    if amounts["押金已退"] is not None and amounts["装备押金"] is not None and amounts["押金已退"] > amounts["装备押金"]:
        major.append("押金已退超过装备押金 %.2f 元" % round(amounts["押金已退"] - amounts["装备押金"], 2))
    elif amounts["装备押金"] is not None and amounts["押金已退"] is None:
        risks.append("押金已退未知，押金未退不计算，不由机构扣款倒推")
    if amounts["装备价值"]:
        risks.append("装备价值或重置价不等于实际损失，需核对权属、折旧、维修和赔偿依据")
    for name in COST_FIELDS + EXTRA_COSTS:
        if amounts[name]:
            risks.append("已填%s，需核对收费依据、实际发生、授权与扣款路径" % name)
    if amounts["优惠抵扣"]:
        risks.append("优惠抵扣不是现金退款，不自动按装备价值或原价折算余额")
    if amounts["会员储值"]:
        risks.append("会员储值与现金未退独立核对，不直接相加或按储值余额折现")
    if counts["赠送件数"]:
        risks.append("赠送装备不自动折算现金，也不自动冲抵已归还或未归还件数")
    if rental_days is not None and rental_days <= 0:
        major.append("实际归还日应晚于领取日，需核对租赁期间口径")
    for applicable_rule in result["适用规则"]:
        if applicable_rule == "未出库全退" and (dates["出库日"] or dates["领取日"] or dates["送达日"] or dates["实际使用日"]):
            major.append("未出库全退遇已出库、领取、送达或使用事实，需拆分未使用装备与已发生费用")
        elif applicable_rule == "已使用租金不退" and dates["取消申请日"] and not any(dates[name] for name in ("领取日", "送达日", "实际使用日")):
            major.append("已使用租金不退遇未领取或未使用事实，需核对扣款依据")
        elif applicable_rule == "押金全退" and claimed:
            major.append("押金全退规则与机构扣款同时存在，需区分押金与租金并核对损坏事实")
        elif applicable_rule == "免费改期" and (amounts["改期费"] or amounts["延期费"]):
            major.append("免费改期规则与改期费或延期费冲突，需核对改期事实与授权")
        elif applicable_rule == "会员储值不退" and amounts["会员储值"]:
            risks.append("会员储值不退需核对完整原文、实际扣减与现金退款路径")
        elif applicable_rule == "门店停业余额退" and claimed is not None:
            major.append("门店停业余额退规则与机构扣款同时存在，需核对余额、已发生服务和扣款依据")
        elif applicable_rule == "需核对原文":
            risks.append("退费规则需保留完整原文，不直接推定全退或全扣")
    for before, after in (("下单日", "付款日"), ("下单日", "预约日"), ("付款日", "出库日"), ("出库日", "领取日"), ("领取日", "送达日"),
                          ("送达日", "验收日"), ("验收日", "实际使用日"), ("领取日", "实际归还日"), ("归还预约日", "实际归还日"),
                          ("实际归还日", "归还验收日"), ("下单日", "取消申请日"), ("下单日", "改期申请日"), ("改期申请日", "改期生效日"), ("下单日", "承诺退款日")):
        if dates[before] and dates[after] and dates[after] < dates[before]:
            major.append("日期矛盾：%s早于%s" % (after, before))
    if dates["承诺退款日"] and dates["实际退款日"] and dates["实际退款日"] > dates["承诺退款日"]:
        risks.append("实际退款日晚于承诺退款日，需保留退款流水")
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    result["证据"] = evidence
    required = ["服务订单", "服务协议", "付款流水", "租赁账单"]
    if unreturned is None or unreturned > 0:
        required.append("退费方案")
    if refunded is not None and refunded > 0:
        required.append("退款流水")
    for node, name in (("预约日", "预约记录"), ("出库日", "出库记录"), ("领取日", "领取记录"), ("送达日", "配送记录"), ("验收日", "验收记录"),
                       ("实际使用日", "使用记录"), ("归还预约日", "归还预约记录"), ("实际归还日", "归还记录"), ("归还验收日", "归还验收记录"),
                       ("装备押金", "押金凭证"), ("清洁费", "清洁记录"), ("损坏赔偿", "损坏核对"), ("取消申请日", "取消记录"), ("改期申请日", "改期记录"),
                       ("装备件数", "出库记录"), ("已归还件数", "归还记录")):
        if dates.get(node) or counts.get(node) or amounts.get(node):
            required.append(name)
    if claimed is not None:
        required.append("收费明细")
    if any(amounts[name] for name in COST_FIELDS + EXTRA_COSTS):
        required.append("平台规则")
    if result["退订原因"] == "门店停业、搬迁或转让":
        required.append("门店通知")
    if result["退订原因"] != "未明确":
        required.append("沟通记录")
    missing = list(dict.fromkeys([name for name in required if evidence.get(name) is not True] + [name for name, status in evidence.items() if status is False]))
    result["缺失证据"] = missing
    if missing:
        risks.append("关键证据缺失或状态待确认：%s" % "、".join(missing))
    result["重大异常"] = major
    result["结论"] = "不通过" if major else ("有风险" if risks or missing else "通过")
    return result


def render_report(result, fields, base_date):
    amounts, fees, dates = result["金额"], result["费用"], result["日期"]
    for name in ("已付款", "已退款", "现金未退", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "装备押金", "押金已退", "装备价值", "优惠抵扣", "会员储值", "规则扣款差额", "页面应退差额", "押金未退", "扣款超费用参考"):
        amounts.setdefault(name, None)
    for name in COST_FIELDS + EXTRA_COSTS + ("八项费用参考合计", "租金测算", "计费单价", "装备件数", "已出库件数", "已归还件数", "未归还件数", "赠送件数", "装备件数差额", "归还件数差额", "实际租赁天数"):
        fees.setdefault(name, None)
    for name in DATE_FIELDS:
        dates.setdefault(name, None)
    institution = get_text(fields, "机构") or "（未填机构）"
    rules = "；".join(result.get("适用规则") or [result["退费规则"]])
    lines = ["# 露营装备租赁退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"],
             "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"], "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % rules]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "按机构方案尚待退", "规则扣款", "页面显示应退", "装备押金", "押金已退", "装备价值", "优惠抵扣", "会员储值", "押金未退"):
        lines.append("- %s：%s" % (label, money(amounts.get(label))))
    for label in ("规则扣款差额", "页面应退差额", "八项费用参考合计", "租金测算", "扣款超费用参考"):
        value = amounts.get(label) if amounts.get(label) is not None else fees.get(label)
        lines.append("- %s：%s" % (label, "未计算" if value is None else money(value)))
    for label, unit in (("装备件数", "件"), ("已出库件数", "件"), ("已归还件数", "件"), ("未归还件数", "件"), ("赠送件数", "件"), ("装备件数差额", "件"), ("归还件数差额", "件"), ("实际租赁天数", "天")):
        value = fees[label]
        lines.append("- %s：%s" % (label, "未计算" if value is None else "%g%s" % (value, unit)))
    lines += ["- 预约不推定领取或出库；出库不推定送达、验收或实际使用；归还预约不推定实际归还；实际归还不推定损坏责任",
              "- 现金未退、机构余额、规则差额、页面差额、押金、装备价值、优惠、会员储值、费用参考和租金测算不相加为法定应退金额"]
    lines += ["- 重大问题：%s" % item for item in result["重大问题"]]
    lines += ["- 风险：%s" % item for item in result["风险"]]
    lines += ["", "## 二、订单与租赁服务时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % institution, "| 租赁订单号（脱敏） | %s |" % mask_order(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, dates[name] or "未填"))
    lines += ["", "预约不推定领取或出库；出库不推定送达、验收或使用；送达不推定验收；使用不推定正常归还；归还预约不推定实际归还；实际归还不推定损坏责任或押金已退。", "",
              "## 三、付款、退款、押金与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |"]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "装备押金", "押金已退", "装备价值", "优惠抵扣", "会员储值", "押金未退"):
        lines.append("| %s | %s |" % (label, money(amounts.get(label))))
    lines += ["", "现金未退按累计已付款减已退款；装备押金若包含在已付款内不重复加计；装备价值和重置价不等于实际损失；优惠抵扣不是现金退款；会员储值与现金退款独立核对。", "", "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS + EXTRA_COSTS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与订单归属 |" % (name, money(fees[name])))
    lines += ["| 八项费用参考合计 | %s | 不自动等于可扣款 |" % money(fees["八项费用参考合计"]), "| 租金测算 | %s | 装备件数乘单件日租金，仅作报价参考 |" % money(fees["租金测算"]), "",
              "## 四、租赁节点与退费核查", "- 服务类型：%s；订单状态：%s；退订原因：%s；适用规则：%s" % (result["服务类型"], result["订单状态"], result["退订原因"], rules)]
    lines += ["- %s" % item for item in result["重大问题"] + result["风险"]]
    lines += ["", "全退规则须有完整原文；遇出库、领取、送达、验收、使用、归还或损坏事实时只拆分核对，不直接推定全部扣款错误或全部费用可退。预付租金、配送、清洁、延期、损坏、丢失、装备使用、改期、超时、安装和平台费用分别处理，不预设统一退款比例。", "",
              "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name, status in result["证据"].items():
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "不适用" if status is None else "已填" if status else "待补"))
    lines += ["", "保留原始租赁订单、合同、付款退款流水、租赁账单、预约、出库、领取、配送、验收、使用、归还预约、归还、归还验收、清洁、损坏核对、取消、改期、押金、退费方案、收费明细、平台规则和沟通记录。",
              "姓名、电话、详细住址、完整支付凭证和订单号按最小必要范围脱敏；不要求账号口令或儿童完整身份信息，仅记录必要的脱敏订单与装备标识；不要求提交与退款无关的行程、健康或位置信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % money(amounts["按机构方案尚待退"]), "",
              "该金额不等于法定应退金额；预付租金、配送、清洁、延期、损坏、丢失、装备使用、改期、超时、安装、平台费用、装备押金、装备价值、优惠和会员储值应分别核对。", "", "协商申诉文本：", "",
              "> 本人通过%s租赁%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，现金未退%s；机构扣款%s，按机构方案尚待退%s，装备押金%s。请提供租赁订单、合同、付款流水、租赁账单、预约、出库、领取、配送、验收、使用、归还、清洁、损坏核对、取消、改期、押金与扣款依据，逐件逐项说明预付租金、配送费、清洁费、延期费、损坏赔偿、丢失赔偿、装备使用费、改期费、超时费、安装费和平台服务费如何适用，并确认退款金额、方式、承诺日期与到账流水。" % (institution, result["服务类型"], mask_order(get_text(fields, "订单号")), result["订单状态"], result["退订原因"], money(amounts["已付款"]), money(amounts["已退款"]), money(amounts["现金未退"]), money(amounts["机构扣款"]), money(amounts["按机构方案尚待退"]), money(amounts["装备押金"])), "",
              "## 七、机构、平台与投诉路径", "", "1. 向租赁机构或平台提交书面核查申请，要求列明出库、领取、送达、验收、使用、归还、清洁、损坏与退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。", "3. 未解决时向属地市场监管部门或全国12315平台投诉，具体受理以当地规定为准。",
              "4. 只固定交易、装备和服务事实，不自行认定装备质量、损坏原因、安全性能或法律结果。", "5. 出现雷雨、火灾、一氧化碳不适、失温、受伤、走失或其他紧急危险信号时，先停止相关操作并联系现场工作人员或急救帮助，不等待退款核查。", "",
              "## 八、待办补正动作", "- 核对现金未退、机构扣款、规则扣款、页面应退和押金未退的独立口径", "- 核对预约、付款、出库、领取、送达、验收、使用、归还与取消节点",
              "- 核对装备件数、已出库、已归还、未归还与赠送件数", "- 核对预付租金、配送、清洁、延期、损坏、丢失、装备使用、改期、超时、安装与平台费用",
              "- 核对完整退费规则、装备价值、优惠抵扣、会员储值与承诺退款日"]
    lines += ["- 补充%s" % name for name in result.get("缺失证据", [])]
    lines += ["- 按机构方案尚待退金额申请退款，并核对到账流水", "", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接租赁机构、平台、支付渠道或监管后台，不修改订单，不发起退款，不提供帐篷搭建、炉具点火、用火用气、户外露营、装备维修、天气判断或应急处置指导，不鉴定装备质量、损坏原因、安全性能或法律责任，不出具法律意见。",
              "现金未退、机构余额、规则差额、页面差额、装备押金、装备价值、优惠抵扣、会员储值、费用参考和租金测算属于不同核对口径，不直接相加为最终应退金额。",
              "预约不推定领取或出库；出库不推定送达、验收或使用；归还预约不推定实际归还；实际归还不推定损坏责任；装备押金不自动抵扣租金；赠送装备、优惠抵扣和会员储值不冒充现金退款。",
              "不采集账号口令或儿童完整身份信息；健康、安全、行程、消费体验与紧急危险分别处理，由具备相应资质的专业人员和有权机关判断。", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="露营装备租赁退订退款核查")
    parser.add_argument("input", nargs="?", help="信息采集表或文本文件")
    parser.add_argument("--base", default=datetime.date.today().isoformat(), help="核查基准日 YYYY-MM-DD")
    parser.add_argument("--out", help="Markdown 报告输出路径")
    parser.add_argument("--json", nargs="?", const="-", help="输出结构化 JSON；可指定 JSON 文件路径")
    args = parser.parse_args()
    try:
        base_date = datetime.date.fromisoformat(args.base)
    except ValueError:
        print("错误：--base 必须是有效的 YYYY-MM-DD", file=sys.stderr)
        return 2
    fields = parse_input(args.input)
    result = analyze(fields, base_date)
    report = render_report(result, fields, base_date)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(report)
    if args.json:
        text = json.dumps(result, ensure_ascii=False, indent=2)
        if args.json == "-":
            print(text)
        else:
            with open(args.json, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text + "\n")
    else:
        print(report)
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    sys.exit(main())
