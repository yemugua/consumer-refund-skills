import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("预付租金", "租赁押金", "买断抵扣", "运输安装费", "调律维护费", "清洁费", "损坏赔偿", "提前终止费")
EXTRA_COSTS = ("归还运费", "延期租金", "上门服务费", "配件费", "平台服务费")
MONEY_FIELDS = ("买断价", "已付买断款")
DATE_FIELDS = ("下单日", "起租日", "送达日", "归还预约日", "实际归还日", "验收日", "买断日", "维修日", "取消申请日", "承诺退款日", "实际退款日", "到期日")
COUNT_FIELDS = ("租赁期数", "已租期数", "剩余期数", "赠送期数", "配件数量", "已还配件数量")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "租赁账单", "送达签收", "验收记录", "归还记录", "配件清单", "损坏照片", "维修记录", "买断记录", "退订记录", "押金凭证", "退费方案", "退款流水", "收费明细", "平台规则", "沟通记录", "门店通知")
NEG_WORDS = ("没有", "未", "无", "缺", "否", "不", "待", "未知")
ALIASES = {
    "机构": ("乐器租赁机构", "租琴公司", "琴行", "乐器店", "租赁商", "商家", "平台", "服务商"),
    "订单号": ("租赁订单号", "合同编号", "租琴订单号"),
    "服务类型": ("乐器类型", "租赁标的", "租赁项目", "乐器名称"),
    "订单状态": ("租赁状态", "租期状态", "归还状态"),
    "退订原因": ("退费原因", "取消原因", "争议原因"),
    "退费规则": ("租赁退费条款", "退租条款", "退款条款原文", "退费规则（原文）"),
    "页面退货规则": ("页面退款规则", "页面退租规则"),
    "已付款": ("累计付款", "累计已付款", "实付金额", "租赁实付"),
    "已退款": ("退款金额", "累计已退款"),
    "机构扣款": ("机构主张扣款", "商家扣款", "租赁扣款"),
    "规则扣款": ("约定扣款", "合同应扣", "规则约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额"),
    "预付租金": ("预付租金", "预缴租金", "租金总额", "已付租金", "租期费用"),
    "租赁押金": ("租赁押金", "租琴押金", "乐器押金", "器材押金", "押金", "保证金"),
    "买断抵扣": ("租金抵扣买断", "买断租金抵扣", "租金抵扣", "买断抵扣款"),
    "运输安装费": ("运输安装费", "配送费", "运费", "送货费", "上门安装费", "钢琴搬运费", "送琴费"),
    "调律维护费": ("调律维护费", "调音费", "调律费", "乐器保养费", "维护费"),
    "清洁费": ("清洁费", "深度清洁费", "清洁消毒费"),
    "损坏赔偿": ("损坏赔偿", "损坏扣款", "维修赔偿", "损伤赔偿"),
    "提前终止费": ("提前终止费", "提前退租费", "提前退租手续费", "退租违约金", "终止手续费"),
    "归还运费": ("归还运费", "退租运费", "拉回运费", "收回运费"),
    "延期租金": ("延期租金", "逾期租金", "超期租金"),
    "上门服务费": ("上门服务费", "上门费", "取件费"),
    "配件费": ("配件费", "乐器配件费", "耗材费"),
    "平台服务费": ("平台服务费", "平台费", "技术服务费"),
    "计费单价": ("每期租金", "月租金", "租金单价", "单价"),
    "租赁期数": ("租期数", "租赁期数", "总期数", "租赁月数", "租期"),
    "已租期数": ("已租期数", "已发生租金期数", "已计租期数"),
    "剩余期数": ("剩余期数", "剩余租期数", "未使用期数"),
    "配件清单": ("随琴配件清单", "配件清单", "附件清单"),
    "归还记录": ("归还记录", "乐器归还记录", "退租记录", "归还单"),
    "租赁账单": ("租赁账单", "租金账单", "租期账单", "账单明细"),
    "服务协议": ("租赁合同", "乐器租赁协议", "租琴合同"),
}


def norm(value):
    return re.sub(r"\s+", "", str(value or "")).strip().lower()


def filled(value):
    text = norm(value).strip("（）()【】[]")
    return bool(text) and text not in ("未填", "无", "没有", "未知", "不适用", "无需", "待核对")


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
            if len(cells) >= 2 and norm(cells[0]) not in ("---", "项目", "字段", "费用项目", "节点", "证据"):
                key = re.sub(r"^\d+[.、)]\s*", "", cells[0])
                if (filled(cells[1]) or norm(cells[1]) in ("不适用", "无需")) and norm(cells[1]) not in ("内容", "填写", "金额", "日期", "状态", "数量"):
                    fields[key] = cells[1]
            continue
        match = re.match(r"^([^:：]{1,30})\s*[:：]\s*(.*)$", text)
        if match:
            current = re.sub(r"^\d+[.、)]\s*", "", match.group(1).strip())
            fields[current] = match.group(2).strip()
        elif text.startswith("-") and current:
            fields[current] += "；" + text.lstrip("- ").strip()
    return fields


CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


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
        tail = re.search(r"(\d+)\s*[角](?:\s*(\d+)\s*分)?", text)
        if tail:
            amount = int(match.group(1)) + int(tail.group(1)) / 10 + (int(tail.group(2)) / 100 if tail.group(2) else 0)
        loose = re.search(r"\d+\s*(?:元|块)\s*([0-9])\s*$", text)
        if loose:
            amount = float(match.group(1)) + int(loose.group(1)) / 10
        return amount
    if not chinese_number:
        return None
    if not re.search(r"[万千百亿]", text) and not re.search(r"[元块角分]", text):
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


def parse_number(value):
    text = norm(value)
    if any(word in text for word in ("未知", "待定", "约", "左右", "没有")):
        return None
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    return float(match.group(0)) if match else None


def parse_count(value):
    text = norm(value)
    number = parse_number(value)
    if number is None and text in ("十", "二十", "三十", "四十", "五十", "六十", "七十", "八十", "九十"):
        return {"十": 10, "二十": 20, "三十": 30, "四十": 40, "五十": 50, "六十": 60, "七十": 70, "八十": 80, "九十": 90}[text]
    if number is None:
        chinese = re.fullmatch(r"([零〇一二两三四五六七八九十百千万亿]+)(?:件|期|个|次|月|天|份|台|套)?", text)
        if chinese:
            number = parse_money(chinese.group(1) + "元")
    return int(number) if number is not None and float(number).is_integer() else number


def parse_date(value):
    match = re.search(r"(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", str(value or "").strip())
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
    if any(word in text for word in ("租转购", "租购", "以租代购")):
        return "乐器租转购"
    if "混合" in text or "组合" in text:
        return "多乐器混合租赁"
    if any(word in text for word in ("钢琴", "电钢")):
        return "钢琴租赁"
    if any(word in text for word in ("小提琴", "大提琴", "中提琴", "低音提琴", "萨克斯", "长笛", "单簧管", "小号", "长号", "圆号", "双簧管")):
        return "管弦乐器租赁"
    if any(word in text for word in ("架子鼓", "爵士鼓", "非洲鼓", "马林巴", "定音鼓")):
        return "打击乐器租赁"
    if any(word in text for word in ("吉他", "贝斯", "电钢琴", "合成器", "电子琴", "音箱")):
        return "电声乐器租赁"
    if any(word in text for word in ("古筝", "琵琶", "二胡", "笛子", "古琴", "扬琴", "唢呐")):
        return "民族乐器租赁"
    if any(word in text for word in ("长笛", "黑管", "阮", "尤克里里")):
        return "其他乐器租赁"
    return "其他乐器租赁"


def order_state(value):
    text = norm(value)
    for label, words in (("已取消", ("取消", "退订", "退租")), ("已买断", ("买断", "租转购", "已购")), ("已归还", ("已归还", "已退回", "已还")), ("已退款", ("已退款", "退款完成")), ("租赁中", ("租赁中", "租用中", "使用中")), ("待归还", ("待归还", "归还预约", "待退租")), ("待送达", ("待送达", "待配送", "未送达"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("押金", "扣款", "收费", "损坏", "赔偿")):
        return "押金或损坏扣款争议"
    if any(word in text for word in ("质量", "故障", "维修", "音准", "音色", "损坏")):
        return "乐器质量或维修争议"
    if any(word in text for word in ("闭店", "停业", "搬迁")):
        return "门店停业或搬迁"
    if any(word in text for word in ("搬", "配送", "送达", "安装")):
        return "运输配送争议"
    if any(word in text for word in ("买断", "抵扣")):
        return "买断抵扣争议"
    if any(word in text for word in ("取消", "退租", "退订", "不租")):
        return "取消退租"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    for label, words in (("起租前全退", ("起租前全退", "未起租全退", "开租前全退")), ("押金无损全退", ("押金无损全退", "无损退押金", "无损坏全退押金")),
                         ("租金抵扣买断", ("租金抵扣买断", "租金可抵扣买断", "买断抵扣")), ("剩余天数退", ("剩余天数退", "按剩余天数", "剩余租金退")),
                         ("提前取消免费退", ("提前取消免费退", "免费取消", "提前退租免费")), ("门店停业余额退", ("停业余额退", "闭店退", "搬迁退")),
                         ("按已发生费用结算", ("按已发生费用", "已租期结算", "实际发生费用")), ("协商扣款", ("协商", "违约金", "手续费"))):
        if any(word in text for word in words):
            return label
    return "需核对原文"


def rule_kinds(value):
    text = norm(value)
    rules = []
    for clause in re.split(r"[；;。\n]+", text):
        label = rule_kind(clause)
        if label != "需核对原文" and label not in rules:
            rules.append(label)
    return rules or [rule_kind(text)]


def empty_result():
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确", "适用规则": [],
            "待补正": [], "重大问题": [], "风险": [], "缺失证据": [], "日期": {}, "金额": {}, "费用": {}, "证据": {}}


def money(value):
    return "未填" if value is None else "¥%.2f" % value


def mask_order(value):
    text = str(value or "").strip()
    if not text:
        return "（未填）"
    return text[:2] + "***" + text[-3:] if len(text) > 6 else text[:1] + "***" + text[-1:]


def analyze(fields, base_date):
    result = empty_result()
    for name in CORE_FIELDS:
        if not filled(get_text(fields, name)):
            result["待补正"].append(name)
    if result["待补正"]:
        return result
    result["服务类型"] = service_kind(get_text(fields, "服务类型"))
    result["订单状态"] = order_state(get_text(fields, "订单状态"))
    result["退订原因"] = reason_kind(get_text(fields, "退订原因"))
    rule_text = get_text(fields, "退费规则") or get_text(fields, "页面退货规则")
    result["退费规则"] = rule_kind(rule_text)
    result["适用规则"] = rule_kinds(rule_text)
    rules = result["适用规则"]
    amounts, invalid = {}, []
    for name in ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "计费单价") + COST_FIELDS + EXTRA_COSTS + MONEY_FIELDS:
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
    if amounts["已付款"] is None or amounts["已付款"] <= 0:
        result["待补正"].append("已付款需为正数")
        return result
    paid = amounts["已付款"]
    refunded = amounts["已退款"]
    claimed = amounts["机构扣款"]
    unreturned = round(paid - refunded, 2) if refunded is not None else None
    pending = max(0.0, round(unreturned - claimed, 2)) if unreturned is not None and claimed is not None else None
    rule_gap = max(0.0, round(claimed - amounts["规则扣款"], 2)) if claimed is not None and amounts["规则扣款"] is not None else None
    page_gap = max(0.0, round(pending - amounts["页面显示应退"], 2)) if pending is not None and amounts["页面显示应退"] is not None else None
    total_periods, used_periods, remaining_periods = counts["租赁期数"], counts["已租期数"], counts["剩余期数"]
    period_gap = abs(total_periods - used_periods - remaining_periods) if all(value is not None for value in (total_periods, used_periods, remaining_periods)) else None
    original_days = (dates["到期日"] - dates["起租日"]).days + 1 if dates["起租日"] and dates["到期日"] else None
    remaining_days = max(0, min(original_days, (dates["到期日"] - base_date).days + 1)) if original_days and dates["到期日"] else None
    rent_reference = round(amounts["预付租金"] / original_days * remaining_days, 2) if amounts["预付租金"] is not None and original_days and remaining_days is not None else None
    accessory_out = max(0, counts["配件数量"] - counts["已还配件数量"]) if counts["配件数量"] is not None and counts["已还配件数量"] is not None else None
    cost_known = any(amounts[name] is not None for name in COST_FIELDS)
    cost_total = round(sum(amounts[name] or 0.0 for name in COST_FIELDS), 2) if cost_known else None
    estimate = round(total_periods * amounts["计费单价"], 2) if total_periods is not None and amounts["计费单价"] is not None else None
    result["金额"] = {"已付款": paid, "已退款": amounts["已退款"], "现金未退": unreturned, "机构扣款": claimed, "规则扣款": amounts["规则扣款"],
                      "按机构方案尚待退": pending, "页面显示应退": amounts["页面显示应退"], "规则扣款差额": rule_gap, "页面应退差额": page_gap,
                      "买断价": amounts["买断价"], "已付买断款": amounts["已付买断款"], "扣款超费用参考": max(0.0, round(claimed - cost_total, 2)) if claimed is not None and cost_total is not None else None}
    result["费用"] = {name: amounts[name] for name in COST_FIELDS + EXTRA_COSTS}
    result["费用"].update({"八项费用参考合计": cost_total, "报价测算": estimate, "计费单价": amounts["计费单价"], "租赁期数": total_periods,
                           "已租期数": used_periods, "剩余期数": remaining_periods, "赠送期数": counts["赠送期数"], "期数差额": period_gap,
                           "配件数量": counts["配件数量"], "已还配件数量": counts["已还配件数量"], "未还配件数量": accessory_out,
                           "原始租期天数": original_days, "基准日剩余天数": remaining_days, "剩余租金参考": rent_reference})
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
    if period_gap:
        risks.append("租赁期数与已租、剩余期数相差 %g 期" % period_gap)
    if accessory_out:
        risks.append("尚有 %g 件配件未登记归还，需核对配件清单与归还记录，不自动抵扣退款" % accessory_out)
    if counts["配件数量"] is not None and counts["已还配件数量"] is None:
        risks.append("已填配件数量但未填已还配件数量，不能据此推定已归还")
    if amounts["租赁押金"]:
        risks.append("租赁押金单列，不重复加计现金，也不因尚未归还自动认定全额扣除")
    if amounts["买断抵扣"]:
        risks.append("买断抵扣只核对买断价与租金抵扣记录，不作为现金退款加计")
    if amounts["预付租金"]:
        risks.append("预付租金按租期与实际发生核对，剩余租金参考不等于最终应退金额")
    if counts["赠送期数"]:
        risks.append("赠送期数不自动折算现金")
    if original_days is not None and original_days <= 0:
        major.append("到期日不晚于起租日，需核对租期口径")
    if dates["买断日"] and not amounts["买断价"]:
        risks.append("已填买断日但未填买断价，需核对买断记录与租金抵扣")
    if amounts["已付买断款"] and amounts["买断价"] is not None and amounts["已付买断款"] > amounts["买断价"]:
        major.append("已付买断款超过买断价 %.2f 元" % round(amounts["已付买断款"] - amounts["买断价"], 2))
    if amounts["损坏赔偿"] and not dates["验收日"]:
        risks.append("已填损坏赔偿但未填验收日，需核对送达验收、归还状态与损坏证据")
    if amounts["损坏赔偿"] and not dates["实际归还日"]:
        risks.append("已填损坏赔偿但未填实际归还日，需核对损坏发现时间与责任期间")
    if amounts["提前终止费"] and not dates["取消申请日"]:
        risks.append("已填提前终止费但未填取消申请日，需核对终止时点与规则")
    if amounts["归还运费"] and not dates["归还预约日"]:
        risks.append("已填归还运费但未填归还预约日，需核对收费约定与实际取件")
    for name, date_name in (("运输安装费", "送达日"), ("调律维护费", "维修日"), ("提前终止费", "取消申请日"), ("归还运费", "实际归还日"), ("上门服务费", "归还预约日")):
        if amounts[name] and not dates[date_name]:
            risks.append("已填%s但无%s，需核对实际服务与授权" % (name, date_name))
    for name in EXTRA_COSTS:
        if amounts[name]:
            risks.append("已填%s，需核对收费依据、实际服务、授权与扣款路径" % name)
    for applicable_rule in rules:
        if applicable_rule == "起租前全退" and (dates["起租日"] or dates["送达日"] or used_periods):
            major.append("起租前全退遇已起租、送达或已租期数，需拆分预付租金、押金和服务费")
        elif applicable_rule == "押金无损全退" and (amounts["损坏赔偿"] or accessory_out):
            major.append("押金无损全退遇损坏赔偿或未登记归还配件，需核对损坏证据与配件清单")
        elif applicable_rule == "租金抵扣买断" and not amounts["买断抵扣"]:
            risks.append("租金抵扣买断规则缺少买断抵扣金额，需核对买断价与抵扣流水")
        elif applicable_rule == "剩余天数退" and original_days is None:
            risks.append("剩余天数退缺少起租日或到期日，无法核算剩余租金参考")
        elif applicable_rule == "提前取消免费退" and any(amounts[name] for name in ("提前终止费", "归还运费")):
            major.append("提前取消免费退规则与已填提前终止费或归还运费存在冲突，需核对时点与授权")
        elif applicable_rule == "需核对原文":
            risks.append("退费规则需保留完整原文，不直接推定全退或全扣")
    for before, after in (("下单日", "起租日"), ("起租日", "送达日"), ("归还预约日", "实际归还日"), ("实际归还日", "验收日"), ("起租日", "买断日")):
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
    for node, name in (("送达日", "送达签收"), ("验收日", "验收记录"), ("实际归还日", "归还记录"), ("配件数量", "配件清单"), ("损坏赔偿", "损坏照片"), ("维修日", "维修记录"), ("买断日", "买断记录"), ("取消申请日", "退订记录"), ("租赁押金", "押金凭证")):
        if dates.get(node) or counts.get(node) or amounts.get(node):
            required.append(name)
    if claimed is not None:
        required.append("收费明细")
    if any(amounts[name] for name in EXTRA_COSTS):
        required.append("平台规则")
    if result["退订原因"] == "门店停业或搬迁":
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
    for name in ("已付款", "已退款", "现金未退", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "规则扣款差额", "页面应退差额", "买断价", "已付买断款", "扣款超费用参考"):
        amounts.setdefault(name, None)
    for name in COST_FIELDS + EXTRA_COSTS + ("八项费用参考合计", "报价测算", "计费单价", "租赁期数", "已租期数", "剩余期数", "赠送期数", "期数差额", "配件数量", "已还配件数量", "未还配件数量", "原始租期天数", "基准日剩余天数", "剩余租金参考"):
        fees.setdefault(name, None)
    for name in DATE_FIELDS:
        dates.setdefault(name, None)
    institution = get_text(fields, "机构") or "（未填机构）"
    rules = "；".join(result.get("适用规则") or [result["退费规则"]])
    lines = ["# 乐器租赁退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"],
             "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"], "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % rules]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "按机构方案尚待退", "规则扣款", "页面显示应退", "租赁押金", "买断价", "买断抵扣", "已付买断款"):
        value = fees.get(label, amounts.get(label))
        lines.append("- %s：%s" % (label, money(value)))
    for label, key in (("规则约定扣款差额", "规则扣款差额"), ("页面应退差额", "页面应退差额"), ("八项费用参考合计", "八项费用参考合计"), ("报价测算", "报价测算"), ("剩余租金参考", "剩余租金参考")):
        value = amounts.get(key, fees.get(key))
        lines.append("- %s：%s" % (label, "未计算" if value is None else money(value)))
    for label, unit in (("期数差额", "期"), ("租赁期数", "期"), ("已租期数", "期"), ("剩余期数", "期"), ("赠送期数", "期"), ("配件数量", "件"), ("已还配件数量", "件"), ("未还配件数量", "件"), ("原始租期天数", "天"), ("基准日剩余天数", "天")):
        value = fees[label]
        lines.append("- %s：%s" % (label, "未计算" if value is None else "%g%s" % (value, unit)))
    lines += ["- 起租、送达、验收、归还、损坏、维修、买断与取消分别取证；预约不推定送达，送达不推定验收，买断不推定押金已退，领用不推定使用或归还",
              "- 现金未退、机构方案余额、规则差额、页面差额、押金、买断抵扣、费用参考和剩余租金参考不相加为法定应退金额"]
    lines += ["- 重大问题：%s" % item for item in result["重大问题"]]
    lines += ["- 风险：%s" % item for item in result["风险"]]
    lines += ["", "## 二、订单与租赁时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % institution, "| 租赁订单号（脱敏） | %s |" % mask_order(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, dates[name] or "未填"))
    lines += ["", "预约不推定送达或起租；送达不推定验收、实际使用或起租；买断不推定押金已退；归还预约不推定实际归还；实际归还不推定验收或损坏责任。", "",
              "## 三、付款、退款、押金与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |"]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "买断价", "买断抵扣", "已付买断款"):
        lines.append("| %s | %s |" % (label, money(amounts.get(label, fees.get(label)))))
    lines += ["", "现金未退按累计已付款减已退款；押金若包含在已付款内不重复加计；买断抵扣只用于核对买断交易，不作为现金退款。", "", "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS + EXTRA_COSTS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与套餐归属 |" % (name, money(fees[name])))
    lines += ["| 报价测算 | %s | 租期数乘每期租金仅作报价参考 |" % money(fees["报价测算"]), "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % money(fees["八项费用参考合计"]),
              "| 剩余租金参考 | %s | 仅以预付租金、起租日、到期日与基准日计算 |" % money(fees["剩余租金参考"]), "",
              "## 四、租赁节点与退费核查", "- 服务类型：%s；订单状态：%s；退订原因：%s；适用规则：%s" % (result["服务类型"], result["订单状态"], result["退订原因"], rules)]
    lines += ["- %s" % item for item in result["重大问题"] + result["风险"]]
    lines += ["", "全退规则须有完整原文；遇已起租、已送达、已验收、已租期或买断事实时只拆分核对，不直接推定全部扣款错误。押金、损坏赔偿、配件归还、运输安装、维修、买断抵扣、预付租金与提前终止费分别处理，不预设统一退款比例或损坏责任。", "",
              "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name, status in result["证据"].items():
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "不适用" if status is None else "已填" if status else "待补"))
    lines += ["", "保留原始租赁订单、合同、付款退款流水、租期账单、送达签收、验收、归还记录、配件清单、损坏照片、维修记录、买断记录、退订记录、押金凭证、退费方案、收费明细、平台规则和沟通记录。",
              "姓名、电话、详细住址、完整支付凭证和订单号按最小必要范围脱敏；不要求账号口令或乐器完整序列号，仅记录必要的脱敏乐器标识。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % money(amounts["按机构方案尚待退"]), "",
              "该金额不等于法定应退金额；预付租金、押金、买断抵扣、运输安装、调律维护、清洁、损坏赔偿、提前终止、租期与配件归还应分别核对。", "", "协商申诉文本：", "",
              "> 本人通过%s租赁%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，现金未退%s；机构扣款%s，按机构方案尚待退%s。请提供租赁订单、合同、付款流水、租期账单、送达签收、验收、归还记录、配件清单、损坏照片、维修记录、买断记录、押金凭证与扣款依据，分别说明预付租金、押金、买断抵扣、运输安装、调律维护、清洁、损坏赔偿、提前终止费、归还运费和延期租金如何适用，并确认退款金额、方式、承诺日期与到账流水。" % (institution, result["服务类型"], mask_order(get_text(fields, "订单号")), result["订单状态"], result["退订原因"], money(amounts["已付款"]), money(amounts["已退款"]), money(amounts["现金未退"]), money(amounts["机构扣款"]), money(amounts["按机构方案尚待退"])), "",
              "## 七、机构、平台与投诉路径", "", "1. 向乐器租赁机构或平台提交书面核查申请，要求列明起租、送达、验收、归还、维修、买断、取消与退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。", "3. 未解决时向属地市场监管部门或全国12315平台投诉，具体受理以当地规定为准。",
              "4. 只固定交易与服务事实，不自行认定损坏责任、乐器价值或法律结果。", "5. 出现重物搬运受伤、乐器倾倒、现场冲突或其他紧急危险信号时，先停止相关操作并联系现场工作人员或急救帮助，不等待退款核查。", "",
              "## 八、待办补正动作", "- 核对现金未退、机构扣款、规则扣款和页面应退的独立口径", "- 核对起租、送达、验收、归还与租期账单",
              "- 核对押金、损坏赔偿、配件归还、维修、运输安装与提前终止费", "- 核对买断价、已付买断款、租金抵扣和买断记录", "- 核对完整退费规则与承诺退款日期"]
    lines += ["- 补充%s" % name for name in result.get("缺失证据", [])]
    lines += ["- 按机构方案尚待退金额申请退款，并核对到账流水", "", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接乐器租赁机构、平台、支付渠道或监管后台，不修改订单，不发起退款，不提供乐器维修、调律、搬运安装操作指导，不鉴定乐器真伪、价值、损坏原因或责任，不出具法律意见。",
              "现金未退、机构方案余额、规则差额、页面差额、押金、买断抵扣、费用参考、报价测算、租期和剩余天数属于不同核对口径，不直接相加为最终应退金额。",
              "预约不推定送达或起租，送达不推定验收或使用，归还预约不推定实际归还，实际归还不推定验收或损坏责任；配件领用不推定使用或归还，买断不推定押金已退，买断抵扣、租金抵扣不冒充现金退款。",
              "不采集账号口令或乐器完整序列号；损坏、维修、健康争议与紧急危险分别处理，由具备相应资质的专业人员和有权机关判断。", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="乐器租赁退订退款核查")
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
    raise SystemExit(main())
