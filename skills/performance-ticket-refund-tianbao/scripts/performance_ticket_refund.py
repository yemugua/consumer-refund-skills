import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("票款", "预售服务费", "配送费", "选座费", "保险服务费", "改期手续费", "退票手续费", "平台服务费")
MONEY_FIELDS = ("优惠抵扣", "会员余额", "赠品权益", "门票押金", "押金已退")
DATE_FIELDS = ("下单日", "付款日", "原定演出日", "取消申请日", "改期申请日", "新演出日", "入场日", "承诺退款日", "实际退款日")
COUNT_FIELDS = ("订单票数", "已使用票数", "已退票数", "待退票数", "赠送票数")
EVIDENCE_FIELDS = ("票务订单", "购票须知", "付款流水", "电子票券", "实名信息", "退改规则", "票款明细", "收费明细", "退款流水", "退票记录", "改期记录", "取消公告", "延期公告", "入场记录", "核验记录", "押金凭证", "平台规则", "沟通记录")
NEG_WORDS = ("没有", "未", "无", "缺", "否", "不", "待", "未知")
CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
ALIASES = {
    "机构": ("主办方", "票务平台", "售票平台", "演出机构", "票务商家"),
    "订单号": ("票务订单号", "购票订单号", "订单编号"),
    "服务类型": ("演出类型", "票种类型", "活动类型"),
    "订单状态": ("票务状态", "出票状态", "退票状态"),
    "退订原因": ("退票原因", "取消原因", "争议原因"),
    "退费规则": ("退票规则", "退改规则原文", "购票须知原文"),
    "页面退货规则": ("页面退票规则", "购票页面规则"),
    "已付款": ("累计付款", "累计已付款", "实付金额", "票款实付"),
    "已退款": ("退款金额", "累计已退款", "已退票款"),
    "机构扣款": ("机构主张扣款", "票务扣款", "主办方扣款"),
    "规则扣款": ("约定扣款", "规则应扣", "退票规则扣款"),
    "页面显示应退": ("页面应退", "退票页面金额"),
    "票款": ("票款", "门票金额", "票价", "票面金额"),
    "预售服务费": ("预售服务费", "预售费", "服务费"),
    "配送费": ("配送费", "快递费", "电子票配送费"),
    "选座费": ("选座费", "选票服务费", "座位服务费"),
    "保险服务费": ("保险服务费", "退票险", "演出取消险"),
    "改期手续费": ("改期手续费", "换场手续费", "改签费"),
    "退票手续费": ("退票手续费", "退票费", "退改手续费"),
    "平台服务费": ("平台服务费", "平台费", "技术服务费"),
    "优惠抵扣": ("优惠抵扣", "优惠金额", "折扣金额"),
    "会员余额": ("会员余额", "账户余额", "储值余额"),
    "赠品权益": ("赠品权益", "赠送权益", "周边赠品"),
    "门票押金": ("门票押金", "赛事押金", "活动押金"),
    "押金已退": ("押金已退", "已退押金", "押金退款"),
    "票务订单": ("票务订单", "购票订单", "订单记录"),
    "购票须知": ("购票须知", "购票协议", "购票说明"),
    "票款明细": ("票款明细", "扣款明细", "费用明细"),
    "收费明细": ("收费明细", "扣款明细", "费用明细"),
    "取消公告": ("取消公告", "演出取消通知", "取消通知"),
    "延期公告": ("延期公告", "演出延期通知", "延期通知"),
    "电子票券": ("电子票券", "门票", "电子票", "票券二维码"),
    "退改规则": ("退改规则", "退票规则", "退改政策"),
    "订单票数": ("订单票数", "购票张数", "购票数量"),
    "已使用票数": ("已使用票数", "已入场票数", "已核销票数"),
    "已退票数": ("已退票数", "已退张数", "已退数量"),
    "待退票数": ("待退票数", "申请退票数", "待退张数"),
    "赠送票数": ("赠送票数", "赠票数", "赠品票数"),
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
    match = re.search(r"(-?\d+(?:\.\d+)?)\s*(?:张|件|个|套|份|人)?", text)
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
    for label, words in (("演唱会音乐节", ("演唱会", "音乐节", "音乐节")), ("音乐会话剧", ("音乐会", "话剧", "歌剧", "舞剧", "戏曲")),
                         ("现场娱乐喜剧", ("livehouse", "live", "脱口秀", "喜剧", "酒吧演出")),
                         ("体育赛事", ("球赛", "足球", "篮球", "体育比赛", "赛事门票")),
                         ("马拉松活动", ("马拉松", "跑步赛事", "越野赛", "报名")),
                         ("展览演艺", ("展览", "博物馆", "演艺", "景区演出"))):
        if any(word in text for word in words):
            return label
    return "其他演出票务"


def order_state(value):
    text = norm(value)
    for label, words in (("已退款", ("已退款", "退款完成")), ("已入场", ("已入场", "已核销", "已使用")),
                         ("待入场", ("待入场", "未使用", "有效")), ("已取消", ("取消", "退票", "退订")),
                         ("已改期", ("改期", "换场", "延期")), ("已出票", ("已出票", "出票成功", "预约成功"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    for label, words in (("演出取消或延期", ("取消", "延期", "改期", "停演")), ("退票扣费争议", ("退票", "扣费", "手续费", "退改")),
                         ("实名或入场争议", ("实名", "核验", "入场", "人证", "转赠")), ("票券未交付", ("未出票", "未收到", "假票", "无法使用")),
                         ("主办方或平台停业", ("停业", "闭店", "失联", "转让")), ("行程或个人原因", ("行程", "个人", "不去", "冲突"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def rule_kind(value):
    text = norm(value)
    for label, words in (("演出取消全退", ("取消全退", "取消退款", "取消退全款", "取消可退")),
                         ("演出延期可退", ("延期可退", "延期退款", "延期全退", "延期退全款")),
                         ("免费改期", ("免费改期", "免费换场", "改期不收费")),
                         ("限时不可退", ("不可退", "不支持退票", "售出不退", "一经售出")),
                         ("已入场不退", ("已入场不退", "已核销不退", "已使用不退")),
                         ("未使用可退", ("未使用可退", "未入场可退", "开场前可退")),
                         ("实名不得转赠", ("实名", "不得转赠", "不可转让", "限购")),
                         ("按阶梯手续费", ("阶梯", "分阶段", "按比例", "百分比"))):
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
    if not text:
        return ""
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
    for name in ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退") + COST_FIELDS + MONEY_FIELDS:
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
    order_gap = abs(counts["订单票数"] - counts["已使用票数"] - counts["待退票数"] - counts["赠送票数"]) if all(counts[name] is not None for name in ("订单票数", "已使用票数", "待退票数", "赠送票数")) else None
    used_gap = abs(counts["已使用票数"] - counts["已退票数"]) if counts["已使用票数"] is not None and counts["已退票数"] is not None else None
    estimate = round(counts["订单票数"] * amounts["票款"], 2) if counts["订单票数"] is not None and amounts["票款"] is not None else None
    cost_total = round(sum(amounts[name] or 0.0 for name in COST_FIELDS), 2) if any(amounts[name] is not None for name in COST_FIELDS) else None
    deposit_unreturned = max(0.0, round(amounts["门票押金"] - amounts["押金已退"], 2)) if amounts["门票押金"] is not None and amounts["押金已退"] is not None else None
    result["金额"] = {"已付款": paid, "已退款": refunded, "现金未退": unreturned, "机构扣款": claimed, "规则扣款": amounts["规则扣款"],
                      "按机构方案尚待退": pending, "页面显示应退": amounts["页面显示应退"], "规则扣款差额": rule_gap, "页面应退差额": page_gap,
                      "优惠抵扣": amounts["优惠抵扣"], "会员余额": amounts["会员余额"], "赠品权益": amounts["赠品权益"],
                      "门票押金": amounts["门票押金"], "押金已退": amounts["押金已退"], "押金未退": deposit_unreturned,
                      "扣款超费用参考": max(0.0, round(claimed - cost_total, 2)) if claimed is not None and cost_total is not None else None}
    result["费用"] = {name: amounts[name] for name in COST_FIELDS}
    result["费用"].update({"八项费用参考合计": cost_total, "票款测算": estimate, **counts,
                           "订单票数差额": order_gap, "票数状态差额": used_gap})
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
    if order_gap or used_gap:
        risks.append("票数存在差额或状态重叠，需逐张核对已使用、已退、待退与赠送票")
    if amounts["门票押金"] is not None and amounts["押金已退"] is None:
        risks.append("押金已退未知，押金未退不计算，不由机构扣款倒推")
    elif deposit_unreturned:
        risks.append("押金未退 %.2f 元，与票款退款分开核对" % deposit_unreturned)
    if amounts["门票押金"] is not None and amounts["押金已退"] is not None and amounts["押金已退"] > amounts["门票押金"]:
        major.append("押金已退超过门票押金 %.2f 元" % round(amounts["押金已退"] - amounts["门票押金"], 2))
    if amounts["优惠抵扣"]:
        risks.append("优惠抵扣不是现金退款，不按票面原价自动折算")
    if amounts["会员余额"]:
        risks.append("会员余额与现金退款独立核对，不直接相加或按余额折现")
    if amounts["赠品权益"]:
        risks.append("赠品权益不是现金退款，不自动计入法定应退金额")
    if amounts["保险服务费"]:
        risks.append("保险服务费需核对承保事项、报案与保险退费，不混同票款退款")
    for name in COST_FIELDS:
        if amounts[name]:
            risks.append("已填%s，需核对收费项目、实际发生、授权与退费路径" % name)
    if counts["赠送票数"]:
        risks.append("赠送票不自动折算现金，也不冲抵付费票数")
    for applicable_rule in result["适用规则"]:
        if applicable_rule == "演出取消全退" and (dates["入场日"] or counts["已使用票数"]):
            major.append("演出取消全退遇已入场或已使用票，需拆分未使用票与已发生费用")
        elif applicable_rule == "演出延期可退" and not dates["原定演出日"]:
            risks.append("演出延期可退需保留原定场次、延期公告与原购票规则")
        elif applicable_rule == "已入场不退" and counts["已使用票数"] == 0 and not dates["入场日"]:
            major.append("已入场不退遇未入场事实，需核对入场与票券核销记录")
        elif applicable_rule == "免费改期" and (amounts["改期手续费"] or claimed):
            major.append("免费改期规则与改期手续费或机构扣款并存，需核对改期事实与授权")
        elif applicable_rule == "限时不可退" and result["退订原因"] == "演出取消或延期":
            major.append("不可退规则与演出取消或延期并存，需核对适用条款和完整公告")
        elif applicable_rule == "实名不得转赠":
            risks.append("实名票不得转赠需核对购票人、实际观演人与入场规则，不采集无关身份信息")
        elif applicable_rule == "按阶梯手续费":
            risks.append("阶梯退票费需核对下单时规则版本、申请时间和票券状态，不以现行规则替代")
        elif applicable_rule == "需核对原文":
            risks.append("退改规则需保留下单时完整原文，不直接推定全退或全扣")
    for before, after in (("下单日", "付款日"), ("下单日", "原定演出日"), ("付款日", "取消申请日"), ("下单日", "改期申请日"),
                          ("改期申请日", "新演出日"), ("原定演出日", "入场日"), ("新演出日", "入场日"),
                          ("下单日", "承诺退款日"), ("承诺退款日", "实际退款日")):
        if dates[before] and dates[after] and dates[after] < dates[before]:
            major.append("日期矛盾：%s早于%s" % (after, before))
    if dates["入场日"] and dates["原定演出日"] and dates["入场日"] > dates["原定演出日"]:
        major.append("日期矛盾：入场日晚于原定演出日")
    if dates["入场日"] and dates["新演出日"] and dates["入场日"] > dates["新演出日"]:
        major.append("日期矛盾：入场日晚于新演出日")
    if dates["承诺退款日"] and dates["实际退款日"] and dates["实际退款日"] > dates["承诺退款日"]:
        risks.append("实际退款日晚于承诺退款日，需保留退款流水")
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    result["证据"] = evidence
    required = ["票务订单", "购票须知", "付款流水", "票款明细"]
    if dates["原定演出日"] or counts["订单票数"]:
        required.append("电子票券")
    if unreturned is None or unreturned > 0:
        required.append("退改规则")
    if refunded is not None and refunded > 0:
        required.append("退款流水")
    if claimed is not None:
        required.append("收费明细")
    for node, name in (("取消申请日", "退票记录"), ("改期申请日", "改期记录"), ("入场日", "入场记录"),
                       ("已使用票数", "核验记录"), ("门票押金", "押金凭证"), ("承诺退款日", "沟通记录")):
        if dates.get(node) or counts.get(node) or amounts.get(node):
            required.append(name)
    if result["退订原因"] == "演出取消或延期":
        required.append("取消公告" if "取消" in get_text(fields, "退订原因") else "延期公告")
    if result["退订原因"] == "实名或入场争议":
        required.append("实名信息")
    if any(amounts[name] for name in COST_FIELDS):
        required.append("平台规则")
    missing = list(dict.fromkeys([name for name in required if evidence.get(name) is not True] + [name for name, status in evidence.items() if status is False]))
    result["缺失证据"] = missing
    if missing:
        risks.append("关键证据缺失或状态待确认：%s" % "、".join(missing))
    result["重大异常"] = major
    result["结论"] = "不通过" if major else ("有风险" if risks or missing else "通过")
    return result


def render_report(result, fields, base_date):
    amounts, fees, dates = result["金额"], result["费用"], result["日期"]
    for name in ("已付款", "已退款", "现金未退", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "优惠抵扣", "会员余额", "赠品权益", "门票押金", "押金已退", "押金未退", "规则扣款差额", "页面应退差额", "扣款超费用参考"):
        amounts.setdefault(name, None)
    for name in COST_FIELDS + ("八项费用参考合计", "票款测算") + COUNT_FIELDS + ("订单票数差额", "票数状态差额"):
        fees.setdefault(name, None)
    for name in DATE_FIELDS:
        dates.setdefault(name, None)
    institution = get_text(fields, "机构") or "（未填机构）"
    rules = "；".join(result.get("适用规则") or [result["退费规则"]])
    lines = ["# 演出票务退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"],
             "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"], "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % rules]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "按机构方案尚待退", "规则扣款", "页面显示应退", "优惠抵扣", "会员余额", "赠品权益", "门票押金", "押金已退", "押金未退"):
        lines.append("- %s：%s" % (label, money(amounts.get(label))))
    for label in ("规则扣款差额", "页面应退差额", "八项费用参考合计", "票款测算", "扣款超费用参考"):
        value = amounts.get(label) if amounts.get(label) is not None else fees.get(label)
        lines.append("- %s：%s" % (label, "未计算" if value is None else money(value)))
    for label in COUNT_FIELDS + ("订单票数差额", "票数状态差额"):
        value = fees[label]
        lines.append("- %s：%s" % (label, "未计算" if value is None else "%g张" % value))
    lines += ["- 购票不推定出票、送达、入场或使用；已出票不推定已入场；已入场不推定全部票券均已使用",
              "- 现金未退、机构余额、规则差额、页面差额、优惠、会员余额、赠品权益、押金、费用参考和票款测算不相加为法定应退金额"]
    lines += ["- 重大问题：%s" % item for item in result["重大问题"]]
    lines += ["- 风险：%s" % item for item in result["风险"]]
    lines += ["", "## 二、订单与演出时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 主办方或票务平台 | %s |" % institution, "| 票务订单号（脱敏） | %s |" % mask_order(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, dates[name] or "未填"))
    lines += ["", "下单、付款、出票、原定演出、取消、改期、新演出、入场、承诺退款和实际退款分别核对。演出取消或延期不替代逐张票券状态，改期不推定原票已退。", "",
              "## 三、付款、退款、押金与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |"]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "优惠抵扣", "会员余额", "赠品权益", "门票押金", "押金已退", "押金未退"):
        lines.append("| %s | %s |" % (label, money(amounts.get(label))))
    lines += ["", "现金未退按累计已付款减已退款；门票押金包含在已付款内时不重复加计。优惠抵扣、会员余额、赠品权益和保险退费分别核对，不冒充现金票款退款。", "", "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS:
        lines.append("| %s | %s | 核对下单时规则、实际发生、授权与扣款主体 |" % (name, money(fees[name])))
    lines += ["| 八项费用参考合计 | %s | 不自动等于可扣款 |" % money(fees["八项费用参考合计"]), "| 票款测算 | %s | 订单票数乘所填单张票款，仅作报价参考 |" % money(fees["票款测算"]), "",
              "## 四、票券节点与退改核查", "- 服务类型：%s；订单状态：%s；退订原因：%s；适用规则：%s" % (result["服务类型"], result["订单状态"], result["退订原因"], rules)]
    lines += ["- %s" % item for item in result["重大问题"] + result["风险"]]
    lines += ["", "以下单时购票须知、完整页面规则和主办方公告为准，不以现行规则替代历史规则。主办方、票务平台与经销商的责任和退款入口分别核对；阶梯手续费需绑定申请时间、场次和逐张票券状态。票款、预售服务、配送、选座、保险、改期、退票和平台费用分别处理，不预设统一退款比例。", "",
              "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name, status in result["证据"].items():
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "不适用" if status is None else "已填" if status else "待补"))
    lines += ["", "保留原购票订单、购票须知、付款退款流水、电子票券、实名核验记录、退改规则、票款明细、退票改期记录、取消延期公告、入场核验记录、押金凭证和沟通记录。", "姓名、电话、证件号、详细地址、票券二维码与完整支付凭证按最小必要范围脱敏；不要求账号口令，不要求提交与退票无关的行程、健康或位置信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % money(amounts["按机构方案尚待退"]), "",
              "该金额不等于法定应退金额；现金未退、机构扣款、规则差额、页面差额、优惠、会员余额、赠品权益、门票押金、保险退费、八项费用参考和票款测算应分别核对。", "", "协商申诉文本：", "",
              "> 本人通过%s购买%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，现金未退%s；机构扣款%s，按机构方案尚待退%s。请提供下单时购票须知、票务订单、付款流水、电子票券、退改规则、取消或延期公告、逐张入场核销记录和扣款明细，说明票款、预售服务费、配送费、选座费、保险服务费、改期手续费、退票手续费和平台服务费如何适用，并确认主办方、平台与经销商各自退款金额、方式、承诺日期和到账流水。" % (institution, result["服务类型"], mask_order(get_text(fields, "订单号")), result["订单状态"], result["退订原因"], money(amounts["已付款"]), money(amounts["已退款"]), money(amounts["现金未退"]), money(amounts["机构扣款"]), money(amounts["按机构方案尚待退"])), "",
              "## 七、主办方、平台与投诉路径", "", "1. 向购票平台、主办方或经销商提交书面核查申请，要求逐张列明票券状态、退改规则版本、扣款主体和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。", "3. 未解决时向属地市场监管部门或全国12315平台投诉，具体受理以当地规定为准。",
              "4. 只固定交易、票券与演出事实，不自行认定演出质量、实名规则效力、保险责任或法律结果。", "5. 出现拥挤踩踏、冲突、受伤、突发疾病或其他紧急危险信号时，先停止相关操作并联系现场工作人员或急救帮助，不等待退款核查。", "",
              "## 八、待办补正动作", "- 核对现金未退、机构扣款、规则扣款、页面应退与押金未退的独立口径", "- 核对下单、付款、出票、原定演出、取消、改期、新演出与入场节点",
              "- 核对订单票数、已使用、已退、待退与赠送票数", "- 核对票款、预售服务、配送、选座、保险、改期、退票与平台费用",
              "- 保留下单时退改规则、取消延期公告与主办方平台经销商责任入口"]
    lines += ["- 补充%s" % name for name in result.get("缺失证据", [])]
    lines += ["- 按机构方案尚待退金额申请退款，并核对到账流水", "", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接主办方、票务平台、支付渠道或监管后台，不修改订单，不发起退票，不出售或转让票券，不绕过实名核验，不提供法律意见，不鉴定演出质量、保险责任或实名规则效力。",
              "现金未退、机构余额、规则差额、页面差额、优惠抵扣、会员余额、赠品权益、门票押金、保险退费、费用参考和票款测算属于不同核对口径，不直接相加为最终应退金额。",
              "购票不推定出票、送达、入场或使用；已出票不推定已入场；已入场不推定全部票券已使用；演出取消不推定已退款；改期不推定原票已退；押金不自动抵扣票款。",
              "不采集账号口令或无关实名信息；票券二维码、证件号和完整支付凭证按最小必要范围脱敏。健康、安全与紧急危险分别处理，由具备相应资质的专业人员和有权机关判断。", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="演出票务退订退款核查")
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
