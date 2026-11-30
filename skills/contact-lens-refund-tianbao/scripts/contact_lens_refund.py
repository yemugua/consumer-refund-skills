import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("验光费", "眼病筛查费", "试戴费", "定制费", "加工费", "镜片费", "护理用品费", "复查费")
EXTRA_COSTS = ("专家费", "加急费", "调片费", "换片费", "破损费", "配送费", "改期费", "开卡费")
DATE_FIELDS = ("下单日", "预约日", "到店日", "验光日", "试戴日", "定制确认日", "加工日", "到货日", "取镜日", "佩戴指导日", "复查日", "取消申请日", "承诺退款日", "实际退款日")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "到店记录", "验光记录", "试戴记录", "定制确认单", "加工记录", "到货记录", "取镜记录", "佩戴指导记录", "复查记录", "商品标签", "未拆封证明", "套餐明细", "退费方案", "退款流水", "沟通记录")
NEG_WORDS = ("没有", "未", "无", "缺", "否", "不", "待", "未知")
ALIASES = {
    "机构": ("验配机构", "眼镜店", "商家", "服务商", "平台"),
    "订单号": ("隐形眼镜订单号", "验配订单号", "美瞳订单号"),
    "服务类型": ("项目名称", "镜片类型", "验配类型", "商品类型"),
    "订单状态": ("服务进度", "订单进度", "项目进度"),
    "退订原因": ("退费原因", "取消原因", "争议原因"),
    "退费规则": ("隐形眼镜退费条款", "验配退费条款", "退订条款", "退款条款原文", "取消条款", "退费规则（原文）"),
    "页面退货规则": ("退货规则原文", "商品退货规则"),
    "已付款": ("累计付款", "累计已付款", "实付金额", "已付验配款", "已付款（累计）"),
    "已退款": ("退款金额", "已退验配款"),
    "机构扣款": ("机构主张扣款", "商家扣款", "验配机构扣款"),
    "规则扣款": ("约定扣款", "合同应扣", "规则约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额"),
    "定金已付": ("验光定金", "配镜定金", "已付定金", "订金已付", "预付款"),
    "卡面金额": ("会员卡金额", "验配卡面值", "套餐卡面值"),
    "卡余额": ("验配卡余额", "配镜卡余额", "会员卡余额"),
    "已用次数": ("已消费次数", "已使用次数"),
    "剩余次数": ("剩余验配次数", "剩余服务次数"),
    "计费数量": ("计价数量", "套餐次数", "购买数量"),
    "计费单位": ("计价单位", "收费单位"),
    "计费单价": ("单次价格", "每次单价", "单价"),
    "验光费": ("医学验光费", "验光检查费"),
    "眼病筛查费": ("眼病检查费", "眼部检查费", "裂隙灯费"),
    "试戴费": ("试戴体验费", "试戴评估费"),
    "定制费": ("定制服务费", "个性化定制费"),
    "加工费": ("镜片加工费", "装配费"),
    "镜片费": ("隐形眼镜费", "美瞳费", "角膜塑形镜费", "商品费"),
    "护理用品费": ("护理液费", "护理产品费"),
    "复查费": ("复诊费", "术后复查费", "佩戴复查费"),
    "专家费": ("专家特需费", "特需费", "主任医师费"),
    "加急费": ("加急服务费", "插队费"),
    "调片费": ("调整费", "参数调整费"),
    "换片费": ("更换镜片费", "补片费"),
    "破损费": ("镜片破损费", "破损赔偿"),
    "配送费": ("运费", "快递费"),
    "改期费": ("改约费", "预约改期费"),
    "开卡费": ("制卡费", "会员卡费"),
    "预约日": ("预约到店日", "到店预约日"),
    "验光记录": ("验光单", "医学验光记录", "验光报告"),
    "试戴记录": ("试戴评估单", "试戴记录单"),
    "定制确认单": ("定制单", "参数确认单", "定制确认记录"),
    "加工记录": ("加工单", "镜片加工记录"),
    "到货记录": ("到货通知", "收货记录"),
    "取镜记录": ("取镜单", "交付记录", "签收记录"),
    "佩戴指导记录": ("佩戴教学记录", "使用指导记录"),
    "复查记录": ("复诊记录", "佩戴复查记录"),
    "商品标签": ("产品标签", "包装标签"),
    "未拆封证明": ("未开封证明", "包装完好证明"),
    "套餐明细": ("会员卡明细", "验配卡明细", "次卡明细"),
    "服务协议": ("验配合同", "隐形眼镜服务协议", "商品购买协议"),
    "拆封状态": ("包装状态", "开封状态"),
    "佩戴状态": ("使用状态", "是否佩戴"),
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
                if (filled(cells[1]) or norm(cells[1]) in ("不适用", "无需")) and norm(cells[1]) not in ("内容", "填写", "金额", "日期", "状态"):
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
    if any(word in text for word in ("年", "月", "日")):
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
    for label, words in (("角膜塑形镜", ("角膜塑形", "ok镜", "硬性隐形")), ("美瞳", ("美瞳", "彩色隐形")), ("验配套餐", ("套餐", "次卡", "会员卡")), ("隐形眼镜验配", ("验配", "隐形眼镜", "隐形")), ("护理用品", ("护理液", "护理用品", "镜盒"))):
        if any(word in text for word in words):
            return label
    return "隐形眼镜/其他验配服务"


def order_state(value):
    text = norm(value)
    for label, words in (("已取消", ("取消", "退订")), ("已退款/待核对", ("已退款", "退款完成")), ("已预约/待到店", ("预约", "待到店")), ("已到店/待验光", ("到店", "待验光")), ("已验光/待试戴", ("已验光", "待试戴")), ("定制中", ("定制中", "加工中")), ("已到货/待取镜", ("已到货", "待取镜", "已发货")), ("已取镜/待复查", ("已取镜", "待复查", "已佩戴")), ("已完成/已复查", ("完成", "已复查", "已交付"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("眼痛", "疼痛", "充血", "红肿", "畏光", "分泌物", "视物模糊", "视力", "损伤", "过敏", "医疗")):
        return "佩戴不适/眼部健康争议"
    if any(word in text for word in ("度数", "参数", "不适", "效果不符", "服务不符", "看不清")):
        return "度数/参数/服务不符"
    if any(word in text for word in ("收费", "加价", "额外", "重复扣", "套餐", "会员卡", "调片", "换片")):
        return "收费争议/额外扣款"
    if any(word in text for word in ("破损", "镜片裂", "质量")):
        return "商品质量/破损争议"
    if "延期" in text or "逾期" in text or "未到货" in text or "未交付" in text:
        return "延期交付"
    if any(word in text for word in ("取消", "退订", "改期", "不要了")):
        return "取消退订/改期"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if "全退" in text or "全额退" in text:
        for label, words in (("未取镜全退", ("未取镜", "未领取", "未交付")), ("未加工全退", ("未加工", "加工前", "未制作")), ("未定制全退", ("未定制", "定制前", "未下单生产")), ("未使用全退", ("未使用", "未佩戴", "使用前")), ("未消费全退", ("未消费", "未核销"))):
            if any(word in text for word in words):
                return label
    if ("余额" in text or "剩余次数" in text) and ("卡" in text or "次卡" in text or "会员" in text):
        return "会员卡余额退"
    if "拆封" in text or "开封" in text or "包装" in text:
        return "未拆封退货/拆封限制"
    for label, words in (("按已发生费用结算", ("已发生费用", "实际发生费用", "实际费用", "按进度")), ("服务不符返修/退款", ("返修", "服务不符", "质量不符")), ("有条件/协商扣款", ("协商", "扣款", "违约金", "定金", "不退"))):
        if any(word in text for word in words):
            return label
    return "需核对原文"


def evidence_state(value):
    text = norm(value)
    if not text or text in ("不适用", "无需"):
        return None
    if text.startswith("待") or any(word in text for word in NEG_WORDS):
        return False
    return True


def empty_result():
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确", "待补正": [], "重大问题": [], "风险": [], "日期": {}, "金额": {}, "费用": {}, "证据": {}}


def money(value):
    return "未填" if value is None else "¥%.2f" % value


def short_money(value):
    return "%.2f" % value


def mask_order(value):
    text = str(value or "").strip()
    if not text:
        return "（未填）"
    return text[:2] + "***" + text[-3:] if len(text) > 6 else text[:1] + "***" + text[-1:]


def analyze(fields, base_date):
    result = empty_result()
    invalid = []
    for name in CORE_FIELDS:
        raw = get_text(fields, name)
        if not filled(raw):
            result["待补正"].append(name)
    if result["待补正"]:
        return result
    raw_type = get_text(fields, "服务类型")
    result["服务类型"] = service_kind(raw_type) if filled(raw_type) else "未明确"
    result["订单状态"] = order_state(get_text(fields, "订单状态"))
    result["退订原因"] = reason_kind(get_text(fields, "退订原因"))
    result["退费规则"] = rule_kind(get_text(fields, "退费规则") or get_text(fields, "页面退货规则"))
    amount_names = ("已付款", "已退款", "定金已付", "机构扣款", "规则扣款", "页面显示应退", "卡面金额", "卡余额", "计费单价") + COST_FIELDS + EXTRA_COSTS
    amounts = {}
    for name in amount_names:
        raw = get_text(fields, name)
        value = parse_money(raw) if raw else None
        if raw and value is None:
            invalid.append(name)
        if value is not None and value < 0:
            invalid.append(name)
        amounts[name] = value
    count_names = ("计费数量", "已用次数", "剩余次数", "赠送次数")
    counts = {}
    for name in count_names:
        raw = get_text(fields, name)
        uncertain = any(word in norm(raw) for word in ("未知", "待定", "待核对"))
        value = parse_count(raw) if raw else None
        if raw and not uncertain and (value is None or value < 0 or int(value) != value):
            invalid.append(name)
        counts[name] = None if uncertain else value
    dates = {}
    for name in DATE_FIELDS:
        raw = get_text(fields, name)
        value = parse_date(raw) if raw else None
        if raw and value is None:
            invalid.append(name)
        dates[name] = value
    if invalid:
        result["待补正"].extend(sorted(set(invalid)))
        result["待补正"] = list(dict.fromkeys(result["待补正"]))
        return result
    if amounts["已付款"] is None or amounts["已付款"] <= 0:
        result["待补正"].append("已付款需为正数")
        return result
    paid = amounts["已付款"]
    refunded = amounts["已退款"] or 0.0
    claimed = amounts["机构扣款"]
    unreturned = round(paid - refunded, 2)
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - amounts["规则扣款"], 2)) if claimed is not None and amounts["规则扣款"] is not None else None
    display_gap = max(0.0, round(pending - amounts["页面显示应退"], 2)) if pending is not None and amounts["页面显示应退"] is not None else None
    quantity, used, remaining = counts["计费数量"], counts["已用次数"], counts["剩余次数"]
    count_gap = abs(round(quantity - used - remaining, 2)) if quantity is not None and used is not None and remaining is not None else None
    estimate = round(quantity * amounts["计费单价"], 2) if quantity is not None and amounts["计费单价"] is not None else None
    cost_total = round(sum(amounts[name] or 0.0 for name in COST_FIELDS), 2)
    cost_over = max(0.0, round(claimed - cost_total, 2)) if claimed is not None else None
    result["金额"] = {"已付款": paid, "已退款": refunded, "现金未退": unreturned, "定金已付": amounts["定金已付"], "机构扣款": claimed, "规则扣款": amounts["规则扣款"], "按机构方案尚待退": pending, "页面显示应退": amounts["页面显示应退"], "卡面金额": amounts["卡面金额"], "卡余额": amounts["卡余额"]}
    result["费用"] = {name: amounts[name] for name in COST_FIELDS + EXTRA_COSTS}
    result["费用"].update({"八项费用参考合计": cost_total, "报价测算": estimate, "计费数量": quantity, "计费单价": amounts["计费单价"], "已用次数": used, "剩余次数": remaining, "赠送次数": counts["赠送次数"], "次数差额": count_gap})
    result["日期"] = {name: value.isoformat() if value else None for name, value in dates.items()}
    result["金额"].update({"规则扣款差额": rule_gap, "页面应退差额": display_gap, "扣款超费用参考": cost_over, "次数差额": count_gap})
    major, risks = result["重大问题"], result["风险"]
    if unreturned < 0:
        major.append("已退款超过累计已付款 %.2f 元，需核对付款与退款口径" % (-unreturned))
    if claimed is not None and claimed > unreturned:
        major.append("机构扣款超过现金未退 %.2f 元" % round(claimed - unreturned, 2))
    if rule_gap:
        major.append("机构扣款超过规则约定扣款 %.2f 元" % rule_gap)
    promised = dates["承诺退款日"]
    if promised and base_date > promised and pending is not None and pending > 0:
        major.append("超过承诺退款日期仍有未处理现金余额 %.2f 元" % pending)
    if display_gap:
        risks.append("页面显示应退低于按机构方案核算余额 %.2f 元" % display_gap)
    if cost_over:
        risks.append("机构扣款高于已填八项费用参考 %.2f 元" % cost_over)
    if count_gap:
        risks.append("次数台账与计费次数相差 %s 次，需核对赠送次数、冻结和有效期" % ("%g" % count_gap))
    if amounts["定金已付"]:
        risks.append("定金属于累计已付款的组成部分，不额外加计")
    if amounts["卡余额"]:
        risks.append("卡余额不直接加计现金，需另按套餐明细核对退卡或结转规则")
    if counts["赠送次数"]:
        risks.append("赠送次数不自动折算现金，需核对套餐与有效期")
    for name in EXTRA_COSTS:
        if amounts[name]:
            risks.append("已填%s，需核对收费依据、实际服务、授权与扣款路径" % name)
    for name in ("定制费", "加工费"):
        if amounts[name] and not dates.get({"定制费": "定制确认日", "加工费": "加工日"}[name]):
            risks.append("已填%s但无对应服务日期，需核对实际发生与套餐归属" % name)
    if amounts["复查费"] and not dates["复查日"]:
        risks.append("已填复查费但无复查日，需核对实际发生与套餐归属")
    if amounts["镜片费"] and not dates["取镜日"]:
        risks.append("已填镜片费但无取镜日，需核对商品交付与拆封状态")
    if amounts["调片费"] or amounts["换片费"]:
        risks.append("调片或换片需核对原始参数确认、问题记录、重新授权和收费路径，不重复计入套餐")
    if amounts["开卡费"]:
        risks.append("开卡或制卡费需核对开卡时告知、服务内容和退卡条件，不自动等同会员余额")
    nodes = {name: bool(dates[name]) for name in DATE_FIELDS if name not in ("下单日", "取消申请日", "承诺退款日", "实际退款日")}
    state = result["订单状态"]
    if state == "定制中":
        nodes["定制确认日"] = nodes["加工日"] = True
    elif state == "已到货/待取镜":
        for name in ("定制确认日", "加工日", "到货日"):
            nodes[name] = True
    elif state == "已取镜/待复查":
        for name in ("定制确认日", "加工日", "到货日", "取镜日"):
            nodes[name] = True
    elif state == "已完成/已复查":
        for name in ("定制确认日", "加工日", "到货日", "取镜日", "佩戴指导日", "复查日"):
            nodes[name] = True
    elif state == "已验光/待试戴":
        nodes["到店日"] = nodes["验光日"] = True
    elif state == "已到店/待验光":
        nodes["到店日"] = True
    elif state == "已预约/待到店":
        nodes["预约日"] = True
    stages = {
        "未取镜全退": (nodes["取镜日"], nodes["取镜日"], "未取镜全退遇已取镜，需拆分已交付镜片与未发生服务"),
        "未加工全退": (nodes["加工日"], nodes["定制确认日"] or nodes["加工日"] or nodes["取镜日"], "未加工全退遇已定制、加工或取镜，需拆分已完成项目与未完成费用"),
        "未定制全退": (nodes["定制确认日"], nodes["定制确认日"] or nodes["加工日"] or nodes["取镜日"], "未定制全退遇已确认定制或后续加工，需拆分已完成项目与未完成费用"),
        "未使用全退": (nodes["佩戴指导日"] or nodes["复查日"], nodes["取镜日"] or nodes["佩戴指导日"] or nodes["复查日"], "未使用全退遇已取镜、佩戴指导或复查，需核对商品使用与服务事实"),
        "未消费全退": (used is not None and used > 0, used is not None and used > 0, "未消费全退与已用次数台账冲突"),
        "未拆封退货/拆封限制": (False, True, "未拆封退货需核对商品标签、包装、拆封、佩戴和寄回事实，不预设统一退货期限"),
    }
    if result["退费规则"] in stages:
        conflict, occurred, message = stages[result["退费规则"]]
        if conflict:
            major.append(message)
        elif occurred:
            risks.append(message)
    elif result["退费规则"] == "需核对原文":
        risks.append("退费规则需有完整原文，遇已发生服务只拆分，不直接推定全退或全扣")
    if result["订单状态"] == "已取消" and any(nodes.values()):
        risks.append("订单已取消但存在到店、验光、定制、加工或取镜节点，需核对取消生效时间和追加授权")
    cancel = dates["取消申请日"]
    service_dates = [dates[name] for name in DATE_FIELDS if name not in ("下单日", "取消申请日", "承诺退款日", "实际退款日") and dates[name]]
    if cancel and service_dates and cancel > max(service_dates):
        risks.append("取消申请晚于全部已记录服务节点，需核对取消是否生效及追加授权")
    for before, after, label in (("加工日", "到货日", "到货早于加工"), ("到货日", "取镜日", "取镜早于到货"), ("取镜日", "复查日", "复查早于取镜"), ("下单日", "预约日", "预约早于下单")):
        if dates[before] and dates[after] and dates[after] < dates[before]:
            major.append("日期矛盾：%s" % label)
    evidence = {}
    missing = []
    for name in EVIDENCE_FIELDS:
        state_value = evidence_state(get_text(fields, name))
        evidence[name] = state_value
        if state_value is False:
            missing.append(name)
    result["证据"] = evidence
    required = ["服务订单", "服务协议", "付款流水"]
    if unreturned > 0:
        required.append("退费方案")
    if refunded > 0:
        required.append("退款流水")
    if result["服务类型"] == "角膜塑形镜" or nodes["试戴日"] or nodes["定制确认日"]:
        required.append("定制确认单")
    if nodes["取镜日"] or nodes["佩戴指导日"] or result["退订原因"] == "佩戴不适/眼部健康争议":
        required.append("复查记录")
    if result["退费规则"] == "未拆封退货/拆封限制":
        required.extend(["商品标签", "未拆封证明"])
    if result["退订原因"] not in ("未明确", "取消退订/改期"):
        required.append("沟通记录")
    for name in dict.fromkeys(required):
        if evidence.get(name) is not True:
            missing.append(name)
    if missing:
        risks.append("关键证据缺失或状态待确认：%s" % "、".join(dict.fromkeys(missing)))
    if result["退订原因"] == "佩戴不适/眼部健康争议":
        risks.append("佩戴不适或眼部健康争议只核对参数、佩戴记录与就医事实，不自行诊断、归责或承诺赔偿；眼痛、明显充血、畏光、分泌物或视物模糊应停止佩戴并及时到眼科就诊，突发视力明显下降或剧烈眼痛应立即就医，紧急时联系急救")
    result["重大异常"] = major
    result["缺失证据"] = list(dict.fromkeys(missing))
    result["结论"] = "不通过" if major else ("有风险" if risks or missing else "通过")
    return result


def render_report(result, fields, base_date):
    amounts, fees, dates = result["金额"], result["费用"], result["日期"]
    for name in ("已付款", "已退款", "现金未退", "定金已付", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "卡面金额", "卡余额", "规则扣款差额", "页面应退差额", "扣款超费用参考"):
        amounts.setdefault(name, None)
    for name in COST_FIELDS + EXTRA_COSTS + ("八项费用参考合计", "报价测算", "计费数量", "计费单价", "已用次数", "剩余次数", "赠送次数", "次数差额"):
        fees.setdefault(name, None)
    for name in DATE_FIELDS:
        dates.setdefault(name, None)
    institution = get_text(fields, "机构") or "（未填机构）"
    lines = ["# 隐形眼镜退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"], "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % result["退费规则"]]
    for label, key in (("已付款", "已付款"), ("已退款", "已退款"), ("现金未退", "现金未退"), ("机构扣款", "机构扣款"), ("按机构方案尚待退", "按机构方案尚待退"), ("规则约定扣款", "规则扣款"), ("页面显示应退", "页面显示应退")):
        value = amounts.get(key)
        lines.append("- %s：%s" % (label, money(value) if value is not None else "未填"))
    for label, key in (("规则约定扣款差额", "规则扣款差额"), ("页面应退差额", "页面应退差额"), ("八项费用参考合计", "八项费用参考合计"), ("报价测算", "报价测算"), ("卡余额", "卡余额"), ("次数差额", "次数差额")):
        value = fees.get(key, amounts.get(key))
        shown = "未计算" if value is None else (("%g次" % value) if key == "次数差额" else money(value))
        lines.append("- %s：%s" % (label, shown))
    if fees["计费数量"] is not None:
        lines.append("- 计费数量 %g次 × 单价 %s = %s" % (fees["计费数量"], money(fees["计费单价"]) if fees["计费单价"] is not None else "未填", money(fees["报价测算"]) if fees["报价测算"] is not None else "未计算"))
    lines.append("- 定金已付：%s，属于累计已付款的组成部分，不额外加计" % (money(amounts["定金已付"]) if amounts["定金已付"] is not None else "未填"))
    lines.append("- 卡面金额：%s、卡余额：%s，需按套餐明细、已用次数、剩余次数和有效期核对，不直接加计现金" % (money(amounts["卡面金额"]) if amounts["卡面金额"] is not None else "未填", money(amounts["卡余额"]) if amounts["卡余额"] is not None else "未填"))
    lines.append("- 八项费用参考合计不自动等于可扣款；赠送次数不自动折算现金")
    for item in result.get("重大问题", []):
        lines.append("- 重大问题：%s" % item)
    for item in result.get("风险", []):
        lines.append("- 风险：%s" % item)
    for item in result.get("待补正", []):
        lines.append("- 待补正：%s" % item)
    lines += ["", "## 二、订单与服务时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % institution, "| 订单号（脱敏） | %s |" % mask_order(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, dates[name] or "未填"))
    lines += ["", "| 卡与计次项目 | 填报结果 |", "| --- | --- |"]
    for name in ("计费数量", "已用次数", "剩余次数", "赠送次数"):
        lines.append("| %s | %s |" % (name, "未填" if fees[name] is None else "%g" % fees[name]))
    lines += ["| 未解释次数差额 | %s |" % ("未计算" if fees["次数差额"] is None else "%g" % fees["次数差额"]), "", "预约不反推到店，到店不反推验光，验光不反推试戴，试戴不反推定制确认，定制确认不反推加工，加工不反推到货，到货不反推取镜，取镜不反推佩戴指导或复查。", "", "## 三、付款、退款、卡余额与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |"]
    for label, key in (("已付款", "已付款"), ("已退款", "已退款"), ("现金未退", "现金未退"), ("机构扣款", "机构扣款"), ("规则扣款", "规则扣款"), ("按机构方案尚待退", "按机构方案尚待退"), ("页面显示应退", "页面显示应退")):
        value = amounts[key]
        lines.append("| %s | %s |" % (label, money(value) if value is not None else "未填"))
    lines += ["", "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。定金不重复加计，卡余额不直接加计现金，赠送次数不自动折算现金。", "", "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS + EXTRA_COSTS:
        value = fees[name]
        lines.append("| %s | %s | 核对合同、实际发生、授权与套餐归属 |" % (name, money(value) if value is not None else "未填"))
    for label, key in (("验配项目报价测算", "报价测算"), ("八项费用参考合计", "八项费用参考合计"), ("卡面金额", "卡面金额"), ("卡余额", "卡余额")):
        value = fees.get(key, amounts.get(key))
        note = "数量乘单价仅作报价参考" if key == "报价测算" else "不自动等于可扣款" if key == "八项费用参考合计" else "核对有效期、赠送次数与退卡规则"
        lines.append("| %s | %s | %s |" % (label, money(value) if value is not None else "未填", note))
    lines += ["", "## 四、服务节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result["服务类型"], result["订单状态"]), "- 退订原因：%s；退费规则：%s" % (result["退订原因"], result["退费规则"])]
    for item in result.get("重大问题", []) + result.get("风险", []):
        lines.append("- %s" % item)
    lines += ["", "全退规则须有全退原文；遇到已定制、加工、拆封、取镜或佩戴事实只提示拆分，不直接认定全部扣款错误。退货期限按适用规则和商品事实核对，不预设统一天数。", "", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name, value in result["证据"].items():
        status = "不适用" if value is None else "已填" if value else "待补"
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, status))
    lines += ["", "保留原始订单、验配协议、付款流水、预约、到店、验光、试戴、定制确认、加工、到货、取镜、佩戴指导、复查、商品标签、套餐明细、退费方案和退款凭证。", "姓名、电话、病历号、完整验光结果、眼压、面部照片和完整眼科记录应单独脱敏；仅向处理争议的必要方提供必要范围，不上传完整源图或原始支付信息。", "", "## 六、退款余额与协商文本", ""]
    pending = amounts["按机构方案尚待退"]
    lines.append("本次填报按机构方案尚待退：**%s**。" % (money(pending) if pending is not None else "未计算"))
    lines += ["", "该金额不等于法定应退金额；八项费用、附加收费、卡余额、赠送次数与不同服务节点应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "", "> 本人通过%s办理%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，现金未退%s；机构扣款%s，按机构方案尚待退%s。请提供服务订单、验配协议、付款流水、预约、到店、验光、试戴、定制确认、加工、到货、取镜、佩戴指导、复查、商品标签、套餐明细和扣款依据，逐项说明验光费、眼病筛查费、试戴费、定制费、加工费、镜片费、护理用品费、复查费及附加费用如何适用，并确认包装与拆封、佩戴事实、卡面金额、卡余额、已用次数、剩余次数、赠送次数、有效期、退卡或结转规则和退款到账日期；如主张佩戴不适或效果不符，请保留参数确认、服务前后记录、就医资料与工单。" % (institution, result["服务类型"], mask_order(get_text(fields, "订单号")), result["订单状态"], result["退订原因"], money(amounts["已付款"]), money(amounts["已退款"]), money(amounts["现金未退"]), money(claimed) if (claimed := amounts["机构扣款"]) is not None else "未填", money(pending) if pending is not None else "未计算"), "", "## 七、机构、平台与投诉路径", "", "1. 向验配机构或商家提交书面核查申请，要求列明预约、到店、验光、试戴、定制、加工、到货、取镜、佩戴指导、复查和退款日期，保存工单号。", "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水；会员卡或次卡应同时核对套餐明细、消费扣次和余额。", "3. 未解决时向属地市场监管部门或全国12315平台投诉；眼部健康与医疗质量争议可向属地卫生健康行政部门反映，具体受理口径以当地规定为准。", "4. 度数、参数、佩戴不适或效果争议应固定验光、试戴、定制确认、佩戴指导、复查、就医和沟通资料，由有资质的专业机构和人员判断，不自行诊断或归责。", "5. 眼痛、明显充血、畏光、分泌物或视物模糊应停止佩戴并及时到眼科就诊；突发视力明显下降或剧烈眼痛应立即就医，紧急时联系急救。本工具不提供滴眼液、用药、镜片参数调整或居家处置指导。", "", "## 八、待办补正动作", ""]
    actions = []
    if amounts["规则扣款差额"]:
        actions.append("对机构扣款超过规则约定扣款的差额提交书面异议")
    if amounts["扣款超费用参考"]:
        actions.append("核对机构扣款高于已填费用参考的构成与凭证")
    if fees["次数差额"]:
        actions.append("核对计费次数、已用次数、剩余次数、赠送次数、冻结和有效期")
    for name in result.get("缺失证据", []):
        actions.append("补充%s" % name)
    if pending is not None and pending > 0:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    actions.extend(result.get("待补正", []))
    lines.extend(["- %s" % item for item in dict.fromkeys(actions)] or ["- 当前无额外待办，保留全部原件与完整上下文"])
    lines += ["", "## 九、边界与纪律", "", "本报告按填报信息本地核算，不连接验配机构、医疗平台、支付渠道或监管后台，不修改订单，不发起退款，不提供验光、眼病诊断、镜片参数调整、用药或居家处置指导。", "现金未退、报价测算、规则差额、页面差额、卡余额、赠送次数和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、眼部健康争议与安全异常分别处理。", "预约不反推到店，到店不反推验光，验光不反推试戴，试戴不反推定制确认，定制确认不反推加工，加工不反推到货，到货不反推取镜，取镜不反推佩戴指导或复查。", "本报告不诊断眼科疾病、不鉴定医疗过错、不判断伤残或因果关系、不承诺治疗效果、整改效果或赔偿金额，不构成法律意见或专业医疗意见，不替代眼科医师、医疗机构、律师、鉴定机构或有权机关。", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="隐形眼镜退订退款核查")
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
    result = analyze(parse_input(args.input), base_date)
    report = render_report(result, parse_input(args.input), base_date)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(report)
    if args.json:
        payload = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
        if args.json == "-":
            print(payload)
        else:
            with open(args.json, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload + "\n")
    else:
        print(report)
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
