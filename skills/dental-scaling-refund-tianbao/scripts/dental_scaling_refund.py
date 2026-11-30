import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("口腔检查费", "洗牙洁治费", "喷砂费", "抛光费", "脱敏费", "上药费", "牙周护理费", "术后复查费")
EXTRA_COSTS = ("麻醉费", "专家特需费", "药费", "材料耗材费", "团购平台费", "改期费", "加急费", "会员卡费")
DATE_FIELDS = ("下单日", "预约日", "到院日", "口腔检查日", "洗牙洁治日", "喷砂日", "抛光日", "脱敏日", "上药日", "牙周护理日", "术后复查日", "取消申请日", "承诺退款日", "实际退款日")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "到院记录", "口腔检查记录", "洗牙洁治记录", "喷砂记录", "抛光记录", "脱敏记录", "上药记录", "牙周护理记录", "术后复查记录", "耗材领用记录", "套餐明细", "退费方案", "退款流水", "沟通记录")
NEG_WORDS = ("没有", "未", "无", "缺", "否", "不", "待", "未知")
ALIASES = {
    "机构": ("口腔机构", "牙科诊所", "口腔医院", "洁牙机构", "服务商"),
    "订单号": ("洁牙订单号", "口腔订单号", "洗牙订单号"),
    "服务类型": ("洁牙类型", "项目名称", "洗牙项目"),
    "订单状态": ("服务进度", "治疗进度", "项目进度"),
    "退订原因": ("退费原因", "取消原因", "争议原因"),
    "退费规则": ("洁牙退费条款", "口腔退费条款", "退订条款", "退款条款原文", "取消条款", "退费规则（原文）"),
    "已付款": ("累计付款", "累计已付款", "实付金额", "已付洁牙款", "已付款（累计）"),
    "已退款": ("退款金额", "已退洁牙款"),
    "机构扣款": ("机构主张扣款", "诊所扣款", "医院扣款"),
    "规则扣款": ("约定扣款", "合同应扣", "规则约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额"),
    "定金已付": ("洁牙定金", "洗牙定金", "已付定金", "订金已付", "预付款"),
    "卡面金额": ("会员卡金额", "洁牙卡面值", "洗牙卡面值"),
    "卡余额": ("洁牙卡余额", "洗牙卡余额", "会员卡余额"),
    "已用次数": ("已消费次数", "已使用次数"),
    "剩余次数": ("剩余洁牙次数", "剩余洗牙次数", "剩余服务次数"),
    "计费数量": ("计价数量", "洁牙次数", "套餐次数"),
    "计费单位": ("计价单位", "收费单位"),
    "计费单价": ("单次价格", "每次单价", "单价"),
    "口腔检查费": ("检查费", "口腔检查费用"),
    "洗牙洁治费": ("洗牙费", "洁牙费", "洁治费", "超声波洁治费"),
    "喷砂费": ("喷砂洁牙费", "喷砂治疗费"),
    "抛光费": ("牙齿抛光费", "抛光护理费"),
    "脱敏费": ("脱敏治疗费", "抗敏感费"),
    "上药费": ("上药护理费", "药物涂布费"),
    "牙周护理费": ("牙周治疗费", "牙周基础治疗费", "龈下刮治费"),
    "术后复查费": ("复查费", "复诊费", "术后维护费"),
    "麻醉费": ("局部麻醉费", "表麻费"),
    "专家特需费": ("专家费", "特需费", "主任医师费"),
    "药费": ("药品费", "处方药费"),
    "材料耗材费": ("材料费", "耗材费", "喷砂粉费"),
    "团购平台费": ("团购费", "平台费", "平台服务费"),
    "改期费": ("改约费", "预约改期费"),
    "加急费": ("加急服务费", "插队费"),
    "会员卡费": ("开卡费", "制卡费"),
    "口腔检查记录": ("检查报告", "口腔检查单", "牙周检查记录"),
    "洗牙洁治记录": ("洁牙记录", "洁治记录", "治疗记录", "洗牙记录"),
    "套餐明细": ("会员卡明细", "洁牙卡明细", "洗牙卡明细", "次卡明细"),
    "服务协议": ("洁牙合同", "口腔服务协议", "治疗协议"),
}


def norm(value):
    return re.sub(r"\s+", "", str(value or "")).strip().lower()


def filled(value):
    text = norm(value).strip("（）()【】[]")
    return bool(text) and text not in ("未填", "无", "没有", "未知", "不适用", "无需")


def field_name(value):
    return re.sub(r"[（(][^）)]*[）)]", "", re.sub(r"^\d+[.、)]\s*", "", norm(value)))


def get_text(fields, name):
    for key, value in fields.items():
        if field_name(key) == field_name(name):
            return value
    for alias in ALIASES.get(name, (name,)):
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
            if len(cells) >= 2 and norm(cells[0]) not in ("---", "项目", "字段"):
                key = re.sub(r"^\d+[.、)]\s*", "", cells[0])
                if filled(cells[1]) and norm(cells[1]) not in ("内容", "填写"):
                    fields[key] = cells[1]
            continue
        match = re.match(r"^([^:：]{1,30})\s*[:：]\s*(.+)$", text)
        if match:
            current = re.sub(r"^\d+[.、)]\s*", "", match.group(1).strip())
            fields[current] = match.group(2).strip()
        elif text.startswith("-") and current:
            fields[current] += " " + text.lstrip("- ").strip()
    return fields


CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def cn_section(text):
    total, number = 0, 0
    units = {"十": 10, "拾": 10, "百": 100, "佰": 100, "千": 1000, "仟": 1000}
    for char in text:
        if char in CN_DIGITS:
            number = CN_DIGITS[char]
        elif char in units:
            total += (number or 1) * units[char]
            number = 0
    return total + number


def parse_money(value):
    text = norm(value).replace(",", "").replace("，", "")
    if any(word in text for word in ("未知", "待定", "没有", "约", "左右")):
        return None
    if any(word in text for word in ("万一", "万般")) and not any(word in text for word in ("元", "块", "人民币")):
        return None
    financial = str.maketrans({"壹": "一", "贰": "二", "叁": "三", "肆": "四", "伍": "五", "陆": "六", "柒": "七", "捌": "八", "玖": "九", "拾": "十", "佰": "百", "仟": "千"})
    text = text.translate(financial)
    match = re.search(r"([-+]?\d+(?:\.\d+)?)\s*(?:元|块|角|分)?", text)
    if match and not re.search(r"[零〇一二两三四五六七八九十百千万亿]", text):
        amount = float(match.group(1))
        if "角" in text or "分" in text:
            tail = re.search(r"(\d+)\s*角(?:\s*(\d+)\s*分)?", text)
            if tail:
                amount = int(match.group(1)) + int(tail.group(1)) / 10 + (int(tail.group(2)) / 100 if tail.group(2) else 0)
        loose = re.search(r"\d+\s*元\s*([0-9])\s*$", text)
        if loose:
            amount = float(match.group(1)) + int(loose.group(1)) / 10
        return amount
    if not re.search(r"[零〇一二两三四五六七八九十百千万亿]", text):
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
            unit = 100000000 if char in ("億", "亿") else 10000
            total += (section or 1) * unit
            section, number = 0, 0
    amount = total + section + number
    if total and number and not section and len(body) >= 2 and body[-2] in ("万", "亿") and (len(body) < 3 or body[-3] not in ("零", "〇")):
        amount = total + number * 1000
    amount += decimal
    return -amount if negative else amount


def parse_number(value):
    text = norm(value)
    if any(word in text for word in ("未知", "待定", "约", "左右", "没有")):
        return None
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    return float(match.group(0)) if match else None


def parse_count(value):
    number = parse_number(value)
    if number is None and re.search(r"[零〇一二两三四五六七八九十百千万亿]", str(value or "")):
        number = parse_money(value)
    return int(number) if number is not None and float(number).is_integer() else number


def parse_date(value):
    text = str(value or "").strip()
    match = re.search(r"(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", text)
    if not match:
        return None
    try:
        return datetime.date(*map(int, match.groups()))
    except ValueError:
        return None


def service_kind(value):
    text = norm(value)
    for label, words in (("喷砂洁牙", ("喷砂",)), ("牙周护理", ("牙周", "龈下", "刮治")), ("洁牙套餐", ("套餐", "次卡", "会员卡")), ("洗牙洁治", ("洗牙", "洁牙", "洁治", "超声")), ("抛光护理", ("抛光",)), ("口腔检查", ("口腔检查", "牙周检查"))):
        if any(word in text for word in words):
            return label
    return "洗牙洁牙/其他口腔护理"


def order_state(value):
    text = norm(value)
    for label, words in (("已取消", ("取消", "退订")), ("已退款/待核对", ("已退款", "退款完成")), ("已预约/待到院", ("预约", "待到院")), ("已到院/待检查", ("到院", "待检查")), ("已检查/待洁治", ("已检查", "待洁治", "待洗牙")), ("洁治中", ("洁治中", "洗牙中", "治疗中")), ("已洁治/待复查", ("已洁治", "待复查", "已洗牙")), ("已完成/已复查", ("完成", "已复查", "已验收"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("洗坏", "损伤", "出血", "过敏", "敏感", "疼痛", "误伤", "划伤", "医疗", "事故")):
        return "洁牙损伤/医疗争议"
    if any(word in text for word in ("结石", "残留", "未洁", "未洗", "效果不符", "服务不符")):
        return "洁治效果/服务不符"
    if any(word in text for word in ("收费", "加价", "额外", "重复扣", "套餐", "会员卡")):
        return "收费争议/额外扣款"
    if "延期" in text or "逾期" in text or "未交付" in text:
        return "延期交付"
    if "未上门" in text or "未履约" in text or "失约" in text or "未到院" in text:
        return "预约未履约"
    if any(word in text for word in ("取消", "退订", "改期", "不要了")):
        return "取消退订/改期"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if "全退" in text or "全额退" in text:
        for label, words in (("预约前全退", ("预约前", "预约前取消")), ("到院检查前全退", ("到院前", "检查前", "未到院")), ("洗牙前全退", ("洗牙前", "洁牙前", "未洗", "未洁治")), ("治疗前全退", ("治疗前", "操作前", "未治疗"))):
            if any(word in text for word in words):
                return label
    if ("余额" in text or "剩余次数" in text) and ("卡" in text or "次卡" in text or "会员" in text):
        return "会员卡余额退"
    if ("未消费" in text or "未使用" in text) and ("全退" in text or "全额退" in text):
        return "未消费全退"
    for label, words in (("按已发生费用结算", ("已发生费用", "实际费用", "按进度")), ("服务不符返修/退款", ("返修", "服务不符", "质量不符")), ("有条件/协商扣款", ("协商", "扣款", "违约金", "定金", "不退"))):
        if any(word in text for word in words):
            return label
    return "需核对原文"


def evidence_state(value):
    text = norm(value)
    if text in ("不适用", "无需"):
        return None
    if not text or text.startswith("待") or any(word in text for word in NEG_WORDS):
        return False
    return True


def empty_result():
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确",
            "核心信息缺失": [], "无效字段": [], "已付款": None, "已退款": 0.0, "机构扣款": None, "规则扣款": None,
            "现金未退": None, "按机构方案尚待退": None, "规则扣款差额": None, "页面显示应退": None, "页面应退差额": None,
            "计费数量": None, "计费单位": "", "计费单价": None, "计费测算": None, "卡面金额": None, "卡余额": None,
            "已用次数": None, "剩余次数": None, "次数差额": None, "费用参考合计": None, "扣款超费用参考": None,
            "定金已付": None, "重大问题": [], "风险提示": [], "正常项": [], "证据状态": "待补正", "证据齐全": False, "证据": {},
            **{name: None for name in DATE_FIELDS + COST_FIELDS + EXTRA_COSTS}}


def analyze(fields):
    result = empty_result()
    missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    result["核心信息缺失"] = missing
    invalid, values, dates = [], {}, {}
    money_fields = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "定金已付", "卡面金额", "卡余额", "计费单价") + COST_FIELDS + EXTRA_COSTS
    for name in money_fields:
        raw = get_text(fields, name)
        values[name] = parse_money(raw)
        if filled(raw) and (values[name] is None or values[name] < 0):
            invalid.append(name)
        if name == "已退款" and not filled(raw):
            values[name] = 0.0
    count_fields = ("计费数量", "已用次数", "剩余次数")
    for name in count_fields:
        raw = get_text(fields, name)
        values[name] = parse_count(raw)
        uncertain = any(word in norm(raw) for word in ("未知", "待定"))
        if filled(raw) and not uncertain and (values[name] is None or values[name] < 0 or int(values[name]) != values[name]):
            invalid.append(name)
    for name in DATE_FIELDS:
        raw = get_text(fields, name)
        dates[name] = parse_date(raw)
        if filled(raw) and dates[name] is None:
            invalid.append(name)
    result["无效字段"] = invalid
    if missing or invalid or values["已付款"] is None or values["已付款"] <= 0:
        return result
    result.update({"服务类型": service_kind(get_text(fields, "服务类型")), "订单状态": order_state(get_text(fields, "订单状态")),
                   "退订原因": reason_kind(get_text(fields, "退订原因")), "退费规则": rule_kind(get_text(fields, "退费规则"))})
    state = result["订单状态"]
    booked, arrived, checked, cleaned = (bool(dates[name]) for name in ("预约日", "到院日", "口腔检查日", "洗牙洁治日"))
    sanded, polished, desensitized, medicated, periodontal, reviewed = (bool(dates[name]) for name in ("喷砂日", "抛光日", "脱敏日", "上药日", "牙周护理日", "术后复查日"))
    if state == "洁治中":
        cleaned = True
    elif state == "已洁治/待复查":
        cleaned = True
    elif state == "已完成/已复查":
        cleaned, reviewed = True, True
    elif state == "已检查/待洁治":
        checked = True
    elif state == "已到院/待检查":
        arrived = True
    elif state == "已预约/待到院":
        booked = True
    paid, refunded, claimed = values["已付款"], values["已退款"], values["机构扣款"]
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - values["规则扣款"], 2)) if claimed is not None and values["规则扣款"] is not None else None
    display_gap = max(0.0, round(pending - values["页面显示应退"], 2)) if pending is not None and values["页面显示应退"] is not None else None
    quantity, price = values["计费数量"], values["计费单价"]
    quote = round(quantity * price, 2) if quantity is not None and price is not None else None
    entered = [values[name] for name in COST_FIELDS if values[name] is not None]
    cost_reference = round(sum(entered), 2) if entered else None
    cost_gap = max(0.0, round(claimed - cost_reference, 2)) if claimed is not None and cost_reference is not None else None
    used, remaining = values["已用次数"], values["剩余次数"]
    count_gap = abs(round(quantity - used - remaining, 2)) if quantity is not None and used is not None and remaining is not None else None
    result.update({"已付款": paid, "已退款": refunded, "机构扣款": claimed, "规则扣款": values["规则扣款"], "现金未退": unreturned,
                   "按机构方案尚待退": pending, "规则扣款差额": rule_gap, "页面显示应退": values["页面显示应退"], "页面应退差额": display_gap,
                   "计费数量": quantity, "计费单位": norm(get_text(fields, "计费单位")), "计费单价": price, "计费测算": quote,
                   "卡面金额": values["卡面金额"], "卡余额": values["卡余额"], "已用次数": used, "剩余次数": remaining, "次数差额": count_gap,
                   "费用参考合计": cost_reference, "扣款超费用参考": cost_gap, "定金已付": values["定金已付"], **dates})
    result.update({name: values[name] for name in COST_FIELDS + EXTRA_COSTS})
    critical, risks, normal = result["重大问题"], result["风险提示"], result["正常项"]
    if refunded > paid + 0.01:
        critical.append("已退款超过累计已付款")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过现金未退余额")
    if values["规则扣款"] is not None and values["规则扣款"] > unreturned + 0.01:
        critical.append("规则约定扣款超过现金未退余额")
    if values["定金已付"] is not None and values["定金已付"] > paid + 0.01:
        critical.append("定金已付超过累计已付款")
    if values["卡面金额"] is not None and values["卡余额"] is not None and values["卡余额"] > values["卡面金额"] + 0.01:
        risks.append("卡余额超过卡面金额，需核对赠次、有效期和结转规则")
    if values["页面显示应退"] is not None and pending is not None and values["页面显示应退"] > pending + 0.01:
        risks.append("页面显示应退高于按机构方案核算余额")
    if norm(get_text(fields, "结算状态")) in ("已结清", "已完成", "退款完成") and unreturned > 0.01:
        critical.append("结算状态与现金未退余额矛盾")
    if claimed is None and unreturned > 0.01:
        risks.append("未明确机构扣款，无法计算按机构方案尚待退")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构扣款超过规则约定扣款 %s" % money(rule_gap))
    if display_gap is not None and display_gap > 0.01:
        risks.append("页面显示应退低于按机构方案核算余额 %s" % money(display_gap))
    if cost_gap is not None and cost_gap > 0.01:
        risks.append("机构扣款高于已填八项费用参考 %s" % money(cost_gap))
    if quote is not None and not result["计费单位"]:
        risks.append("计费单位未明确，数量乘单价仅作报价参考")
    if count_gap is not None and count_gap > 0:
        risks.append("次数台账与计费次数相差 %s次，需核对赠送次数、冻结和有效期" % count_gap)
    for name in EXTRA_COSTS:
        if (values[name] or 0) > 0:
            risks.append("已填%s，需核对收费依据、授权与扣款路径" % name)
    if (values["定金已付"] or 0) > 0:
        risks.append("定金属于累计已付款的组成部分，不额外加计")
    if (values["卡余额"] or 0) > 0:
        risks.append("卡余额不直接加计现金，需另按套餐明细核对退卡或结转规则")
    stage_map = {"口腔检查费": ("口腔检查日", checked), "洗牙洁治费": ("洗牙洁治日", cleaned), "喷砂费": ("喷砂日", sanded),
                 "抛光费": ("抛光日", polished), "脱敏费": ("脱敏日", desensitized), "上药费": ("上药日", medicated),
                 "牙周护理费": ("牙周护理日", periodontal), "术后复查费": ("术后复查日", reviewed)}
    for name, (node, happened) in stage_map.items():
        if (values[name] or 0) > 0 and not happened:
            risks.append("已填%s但无%s，需核对实际发生与套餐归属" % (name, node))
    if (values["材料耗材费"] or 0) > 0 and cleaned:
        risks.append("已填材料耗材费且已洁治，需核对喷砂粉、药物或耗材领用，不重复计入套餐")
    if (values["会员卡费"] or 0) > 0:
        risks.append("开卡或制卡费需核对开卡时告知、服务内容和退卡条件，不自动等同会员余额")
    rule = result["退费规则"]
    if (claimed or 0) > 0.01:
        stages = {"预约前全退": (booked, booked, "预约", "预约"),
                  "到院检查前全退": (arrived, booked or arrived, "到院检查", "预约或到院"),
                  "洗牙前全退": (cleaned, arrived or checked or cleaned, "洗牙", "到院、检查或洁治"),
                  "治疗前全退": (periodontal or desensitized or medicated, arrived or checked or cleaned or sanded or polished or desensitized or medicated or periodontal, "治疗", "到院、检查、洁治、喷砂、抛光或治疗")}
        if rule in stages:
            happened, had_prior, label, prior_label = stages[rule]
            if happened or had_prior:
                risks.append("%s前全退遇已发生%s，需拆分已完成项目与未完成费用" % (label, prior_label))
            elif state != "未明确":
                critical.append("规则约定%s前全退，但无已发生%s记录且机构仍扣款" % (label, label))
            else:
                risks.append("订单状态未明确，无法确认%s前全退条款是否冲突" % label)
        if rule == "会员卡余额退" and values["卡余额"] is None:
            risks.append("退费规则为会员卡余额退但卡余额未填，需补充开卡、消费和剩余次数明细")
        if rule == "未消费全退" and (used or 0) > 0:
            risks.append("未消费全退遇已填已用次数，需核对是否另有单次服务或次数误记")
        if rule == "按已发生费用结算":
            risks.append("按已发生费用结算不等于八项填报费用均可扣款，需逐项核对实际发生、授权与未完成项目")
        if rule == "服务不符返修/退款":
            risks.append("服务不符返修或退款需核对检查、洁治记录和争议证据，不直接认定责任")
    if rule in ("需核对原文", "有条件/协商扣款") and (claimed or 0) > 0.01:
        risks.append("退费规则不明确或需核对原文，不自动认定扣款合法")
    if state == "已取消" and (arrived or checked or cleaned or sanded or polished or periodontal):
        risks.append("订单已取消但存在到院、检查、洁治或护理节点，需核对取消生效时间和追加授权")
    inferred = {"已预约/待到院": "预约日", "已到院/待检查": "到院日", "已检查/待洁治": "口腔检查日", "已洁治/待复查": "洗牙洁治日", "已完成/已复查": "术后复查日"}
    if state in inferred and not dates[inferred[state]]:
        risks.append("订单状态显示%s但%s未填，需补充节点日期" % (state, inferred[state]))
    date_checks = (("下单日", "预约日", "预约日早于下单日", risks), ("预约日", "到院日", "到院日早于预约日", risks),
                   ("到院日", "口腔检查日", "口腔检查日早于到院日", risks), ("口腔检查日", "洗牙洁治日", "洗牙洁治日早于口腔检查日", critical),
                   ("洗牙洁治日", "喷砂日", "喷砂日早于洗牙洁治日", risks), ("洗牙洁治日", "抛光日", "抛光日早于洗牙洁治日", risks),
                   ("洗牙洁治日", "上药日", "上药日早于洗牙洁治日", risks), ("牙周护理日", "术后复查日", "术后复查日早于牙周护理日", risks),
                   ("洗牙洁治日", "术后复查日", "术后复查日早于洗牙洁治日", critical), ("取消申请日", "承诺退款日", "承诺退款日早于取消申请日", risks))
    for left, right, message, target in date_checks:
        if dates[left] and dates[right] and dates[right] < dates[left]:
            target.append(message)
    service_dates = [dates[name] for name in ("到院日", "口腔检查日", "洗牙洁治日", "喷砂日", "抛光日", "脱敏日", "上药日", "牙周护理日", "术后复查日") if dates[name]]
    if dates["取消申请日"] and service_dates and dates["取消申请日"] > max(service_dates):
        risks.append("取消申请晚于全部已记录服务节点，需核对取消是否生效及追加授权")
    reason = result["退订原因"]
    required = {"服务订单": True, "服务协议": True, "付款流水": True, "预约记录": True, "到院记录": arrived,
                "口腔检查记录": checked or reason == "洁牙损伤/医疗争议", "洗牙洁治记录": cleaned or reason in ("洁牙损伤/医疗争议", "洁治效果/服务不符") or (values["洗牙洁治费"] or 0) > 0,
                "喷砂记录": sanded or (values["喷砂费"] or 0) > 0, "抛光记录": polished or (values["抛光费"] or 0) > 0,
                "脱敏记录": desensitized or (values["脱敏费"] or 0) > 0, "上药记录": medicated or (values["上药费"] or 0) > 0,
                "牙周护理记录": periodontal or (values["牙周护理费"] or 0) > 0, "术后复查记录": reviewed or reason == "洁牙损伤/医疗争议" or (values["术后复查费"] or 0) > 0,
                "耗材领用记录": (values["材料耗材费"] or 0) > 0, "套餐明细": (values["卡面金额"] or 0) > 0 or (values["卡余额"] or 0) > 0 or result["服务类型"] == "洁牙套餐",
                "退费方案": unreturned > 0.01, "退款流水": refunded > 0.01, "沟通记录": True}
    evidence, unknown, exempt = {}, set(), set()
    for name in EVIDENCE_FIELDS:
        raw = get_text(fields, name)
        evidence[name] = evidence_state(raw)
        if norm(raw).startswith("待"):
            unknown.add(name)
        if not required.get(name):
            evidence[name] = None
            exempt.add(name)
    unknown -= exempt
    for name in EVIDENCE_FIELDS:
        if required.get(name) and evidence.get(name) is False:
            risks.append("未确认%s" % name)
        if required.get(name) and evidence.get(name) is None:
            risks.append("节点或事项已发生但%s填写为不适用，需补充对应凭证" % name)
    if reason in ("洁牙损伤/医疗争议", "洁治效果/服务不符"):
        for name in ("服务订单", "服务协议", "口腔检查记录", "洗牙洁治记录", "术后复查记录", "沟通记录"):
            if evidence.get(name) is not True:
                risks.append("洁牙损伤或效果争议需确认%s" % name)
        risks.append("洁牙损伤或效果争议只核对记录与就医事实，不自行诊断、归责或承诺赔偿；急性大量出血、呼吸困难或明显肿胀时应及时就医，紧急时联系急救")
    missing_evidence = [name for name in EVIDENCE_FIELDS if name not in exempt and evidence.get(name) is not True]
    if missing_evidence:
        risks.append("关键证据缺失或状态待确认：%s" % "、".join(missing_evidence))
    result["证据"] = evidence
    result["证据状态"] = "齐全" if not missing_evidence and not unknown else "不足"
    result["证据齐全"] = not missing_evidence and not unknown
    if unreturned <= 0.01:
        normal.append("未发现现金未退余额")
    result["结论"] = "不通过" if critical else ("有风险" if risks or missing_evidence or unknown else "通过")
    return result


def money(value):
    return "¥%.2f" % value


def fmt_date(value):
    return value.isoformat() if isinstance(value, datetime.date) else "（未填）"


def mask_id(value):
    text = str(value or "").strip()
    if not text:
        return "未填"
    return text[:2] + "***" + text[-3:] if len(text) >= 6 else text[:1] + "***"


def md_cell(value):
    return str(value).replace("|", "｜").replace("\n", " ")


def check_overdue(result, base_date):
    promise, pending = result.get("承诺退款日"), result.get("按机构方案尚待退")
    if isinstance(promise, datetime.date) and (pending or 0) > 0.01 and base_date > promise:
        result["重大问题"].append("超过承诺退款日期仍有未处理现金余额 %s" % money(pending))
        result["结论"] = "不通过"
    elif isinstance(promise, datetime.date) and (pending or 0) > 0.01:
        result["风险提示"].append("尚未超过承诺退款日期，保留约定与沟通记录")
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    paid = money(result["已付款"]) if result.get("已付款") is not None else "无效"
    refunded = money(result["已退款"]) if result.get("已退款") is not None else "未填"
    unreturned = money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"
    claimed = money(result["机构扣款"]) if result.get("机构扣款") is not None else "未填"
    pending = money(result["按机构方案尚待退"]) if result.get("按机构方案尚待退") is not None else "待机构方案确认"
    institution, order_id = norm(get_text(fields, "机构")) or "未填机构", mask_id(get_text(fields, "订单号"))
    lines = ["# 洗牙洁牙退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"],
             "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % result["退费规则"], "- 已付款：%s" % paid, "- 已退款：%s" % refunded,
             "- 现金未退：%s" % unreturned, "- 按机构方案尚待退：%s" % pending,
             "- 机构扣款 %s，按机构方案尚待退 %s" % (claimed, pending),
             "- 规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
             "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算")]
    if result.get("计费测算") is not None:
        lines.append("- 计费数量 %s%s × 单价 %s = %s" % (result["计费数量"], result["计费单位"], money(result["计费单价"]), money(result["计费测算"])))
    if result.get("费用参考合计") is not None:
        lines.append("- 八项费用参考合计 %s，不自动等于可扣款" % money(result["费用参考合计"]))
    if (result.get("卡面金额") or 0) > 0 or (result.get("卡余额") or 0) > 0:
        lines.append("- 卡面金额 %s、卡余额 %s，需按套餐明细、已用次数、剩余次数和有效期核对，不直接加计现金" % (money(result["卡面金额"]) if result.get("卡面金额") is not None else "未填", money(result["卡余额"]) if result.get("卡余额") is not None else "未填"))
    if (result.get("定金已付") or 0) > 0:
        lines.append("- 定金已付 %s，属于累计已付款的组成部分，不额外加计" % money(result["定金已付"]))
    if result.get("核心信息缺失"):
        lines.append("- 待补正：%s" % "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        lines.append("- 无效字段：%s" % "、".join(result["无效字段"]))
    lines.extend("- 重大问题：%s" % item for item in result["重大问题"])
    lines.extend("- 风险：%s" % item for item in result["风险提示"])
    lines.extend("- 正常项：%s" % item for item in result["正常项"])
    lines += ["", "## 二、订单与服务时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % md_cell(institution),
              "| 洁牙订单号（脱敏） | %s |" % order_id]
    lines.extend("| %s | %s |" % (name, fmt_date(result.get(name))) for name in DATE_FIELDS)
    lines += ["", "| 卡与计次项目 | 填报结果 |", "| --- | --- |",
              "| 计费次数 | %s |" % (result["计费数量"] if result["计费数量"] is not None else "未填"),
              "| 已用次数 | %s |" % (result["已用次数"] if result["已用次数"] is not None else "未填"),
              "| 剩余次数 | %s |" % (result["剩余次数"] if result["剩余次数"] is not None else "未填"),
              "| 未解释次数差额 | %s |" % (result["次数差额"] if result["次数差额"] is not None else "无法计算"), "",
              "预约、到院、检查、洁治、喷砂、抛光、脱敏、上药、牙周护理和复查是不同节点，不互相替代；赠次、冻结、有效期和结转规则应单独核对。"]
    lines += ["", "## 三、付款、退款、卡余额与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |", "| 已付款 | %s |" % paid,
              "| 已退款 | %s |" % refunded, "| 现金未退 | %s |" % unreturned, "| 机构扣款 | %s |" % claimed,
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 按机构方案尚待退 | %s |" % pending, "| 页面显示应退 | %s |" % (money(result["页面显示应退"]) if result.get("页面显示应退") is not None else "未填"), "",
              "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。定金不重复加计，卡余额不直接加计现金，赠送次数不自动折算现金。", "",
              "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS + EXTRA_COSTS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与套餐归属 |" % (name, money(result[name]) if result.get(name) is not None else "未填"))
    lines += ["| 洁牙项目报价测算 | %s | 数量乘单价仅作报价参考 |" % (money(result["计费测算"]) if result.get("计费测算") is not None else "无法计算"),
              "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % (money(result["费用参考合计"]) if result.get("费用参考合计") is not None else "无法计算"),
              "| 卡面金额 | %s | 核对开卡合同、有效期与赠送次数 |" % (money(result["卡面金额"]) if result.get("卡面金额") is not None else "未填"),
              "| 卡余额 | %s | 不直接加计现金，按套餐明细核算 |" % (money(result["卡余额"]) if result.get("卡余额") is not None else "未填"), "",
              "## 四、服务节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result["服务类型"], result["订单状态"]),
              "- 退订原因：%s；退费规则：%s" % (result["退订原因"], result["退费规则"]),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 机构扣款高于八项费用参考的差额：%s" % (money(result["扣款超费用参考"]) if result.get("扣款超费用参考") is not None else "无法计算"), "",
              "预约不反推到院，到院不反推检查，检查不反推洁治，洁治不反推喷砂、抛光、上药、牙周护理或复查。",
              "前期全退须有全退或全额退原文；遇到已发生前序服务只提示拆分，不直接认定全部扣款错误。"]
    lines.extend("- %s" % item for item in result["重大问题"] + result["风险提示"])
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name in EVIDENCE_FIELDS:
        state = result["证据"].get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/待确认" if state is None else "待补")))
    lines += ["", "保留原始服务订单、洁牙合同、付款流水、预约、到院、口腔检查、洁治、喷砂、抛光、脱敏、上药、牙周护理、术后复查、耗材、套餐明细、退费方案和退款凭证。",
              "姓名、电话、病历号、面部照片、牙片和完整医疗记录应单独脱敏；仅向处理争议的必要方提供必要范围，不上传完整源图或原始支付信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；八项费用、附加收费、卡余额、赠送次数与不同服务节点应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s办理%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，机构扣款%s，按机构方案尚待退%s。请提供服务订单、洁牙合同、付款流水、预约、到院、口腔检查、洗牙洁治、喷砂、抛光、脱敏、上药、牙周护理、术后复查、耗材领用、套餐明细和扣款依据，逐项说明口腔检查费、洗牙洁治费、喷砂费、抛光费、脱敏费、上药费、牙周护理费、术后复查费及附加费用如何适用，并确认卡面金额、卡余额、已用次数、剩余次数、赠送次数、有效期、退卡或结转规则和退款到账日期；如主张损伤或效果不符，请保留治疗前后记录、就医资料与工单。" % (institution, result["服务类型"], order_id, result["订单状态"], result["退订原因"], paid, refunded, claimed, pending), "",
              "## 七、机构、平台与投诉路径", "",
              "1. 向洁牙或口腔机构提交书面核查申请，要求列明预约、到院、检查、洁治、喷砂、抛光、脱敏、上药、牙周护理、复查和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水；会员卡或次卡应同时核对套餐明细、消费扣次和余额。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；医疗质量争议可向属地卫生健康行政部门反映，具体受理口径以当地规定为准。",
              "4. 服务效果或损伤争议应固定治疗前后记录、口腔检查、洁治记录、术后复查和沟通资料，由有资质的专业机构判断，不自行诊断或归责。",
              "5. 急性大量出血、呼吸困难或明显肿胀时应及时就医，紧急时联系急救；本工具不提供居家处置、用药或牙科操作指导。", "",
              "## 八、待办补正动作", ""]
    actions = []
    if result["核心信息缺失"]:
        actions.append("补正核心信息：%s" % "、".join(result["核心信息缺失"]))
    if result["无效字段"]:
        actions.append("补正无效金额、日期或次数：%s" % "、".join(result["无效字段"]))
    if (result.get("规则扣款差额") or 0) > 0.01:
        actions.append("对机构扣款超过规则约定扣款的差额提交书面异议")
    if (result.get("扣款超费用参考") or 0) > 0.01:
        actions.append("核对机构扣款高于已填费用参考的构成与凭证")
    if (result.get("次数差额") or 0) > 0:
        actions.append("核对计费次数、已用次数、剩余次数、赠送次数、冻结和有效期")
    actions.extend("补充%s" % name for name in EVIDENCE_FIELDS if result["证据"].get(name) is False)
    if (result.get("按机构方案尚待退") or 0) > 0.01:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    lines.extend("- %s" % item for item in actions or ["按现有材料补充书面说明并持续跟进"])
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接口腔机构、医疗平台、支付渠道或监管后台，不修改订单，不发起退款，不提供洁牙、喷砂、抛光、上药、牙周治疗、用药或居家处置指导。",
              "现金未退、报价测算、规则差额、页面差额、卡余额、赠送次数和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、医疗争议与安全异常分别处理。",
              "预约不反推到院，到院不反推检查，检查不反推洁治，洁治不反推喷砂、抛光、脱敏、上药、牙周护理或复查。",
              "本报告不诊断口腔疾病、不鉴定医疗过错、不判断伤残或因果关系、不承诺治疗效果、整改效果或赔偿金额，不构成法律意见或专业医疗意见，不替代口腔医师、医疗机构、律师、鉴定机构或有权机关。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for name in DATE_FIELDS:
        data[name] = fmt_date(data.get(name))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="洗牙洁牙退订退款核查（本地测算）")
    parser.add_argument("input", nargs="?", help="信息采集表 Markdown 路径")
    parser.add_argument("--base", default=datetime.date.today().isoformat(), help="报告基准日 YYYY-MM-DD")
    parser.add_argument("--out", help="报告输出路径")
    parser.add_argument("--json", nargs="?", const="-", help="输出结构化 JSON；可指定 JSON 文件路径")
    args = parser.parse_args()
    try:
        base_date = parse_date(args.base)
        if base_date is None:
            raise ValueError("基准日格式无效")
        fields = parse_input(args.input) if args.input else {}
        result = analyze(fields)
        check_overdue(result, base_date)
        if args.json:
            payload = json_output(result, base_date)
            if args.json == "-":
                print(payload)
            else:
                with open(args.json, "w", encoding="utf-8") as handle:
                    handle.write(payload)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as handle:
                handle.write(render_report(fields, result, base_date))
        elif not args.json:
            print(render_report(fields, result, base_date))
    except (OSError, ValueError) as exc:
        print("错误：%s" % exc, file=sys.stderr)
        return 2
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
