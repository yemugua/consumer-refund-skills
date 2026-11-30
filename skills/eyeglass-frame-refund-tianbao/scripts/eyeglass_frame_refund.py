import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("验光费", "镜框费", "镜片费", "加工费", "装配费", "调校费", "维修费", "复查费")
EXTRA_COSTS = ("镜盒费", "鼻托费", "镜腿费", "刻字费", "加急费", "配送费", "改期费", "开卡费")
DATE_FIELDS = ("下单日", "预约日", "到店日", "验光日", "选框日", "量尺日", "定制确认日", "加工日", "装配日", "到货日", "交付日", "调校日", "复查日", "取消申请日", "承诺退款日", "实际退款日")
DIMENSIONS = ("镜圈宽", "鼻梁宽", "镜腿长")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "到店记录", "验光记录", "选框记录", "量尺记录", "定制确认单", "加工记录", "装配记录", "到货记录", "交付清单", "调校记录", "复查记录", "商品照片", "退货寄回凭证", "套餐明细", "退费方案", "退款流水", "沟通记录")
NEG_WORDS = ("没有", "未", "无", "缺", "否", "不", "待", "未知")
ALIASES = {
    "机构": ("验配机构", "眼镜店", "商家", "服务商", "平台"),
    "订单号": ("眼镜框订单号", "配镜订单号", "验配订单号"),
    "服务类型": ("项目名称", "商品类型", "镜架类型"),
    "订单状态": ("服务进度", "订单进度", "项目进度"),
    "退订原因": ("退费原因", "取消原因", "争议原因"),
    "退费规则": ("眼镜框退费条款", "配镜退费条款", "退订条款", "退款条款原文", "取消条款", "退费规则（原文）"),
    "页面退货规则": ("退货规则原文", "商品退货规则"),
    "已付款": ("累计付款", "累计已付款", "实付金额", "已付配镜款", "已付款（累计）"),
    "已退款": ("退款金额", "已退配镜款"),
    "机构扣款": ("机构主张扣款", "商家扣款", "验配机构扣款"),
    "规则扣款": ("约定扣款", "合同应扣", "规则约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额"),
    "定金已付": ("配镜定金", "已付定金", "订金已付", "预付款"),
    "卡面金额": ("会员卡金额", "验配卡面值", "套餐卡面值"),
    "卡余额": ("验配卡余额", "配镜卡余额", "会员卡余额"),
    "已用次数": ("已消费次数", "已使用次数"),
    "剩余次数": ("剩余验配次数", "剩余服务次数"),
    "计费数量": ("计价数量", "套餐次数", "购买数量"),
    "计费单位": ("计价单位", "收费单位"),
    "计费单价": ("单次价格", "每次单价", "单价"),
    "验光费": ("医学验光费", "验光检查费"),
    "镜框费": ("镜架费", "镜框商品费", "镜架商品费"),
    "镜片费": ("镜片商品费", "配镜片费"),
    "加工费": ("镜片加工费", "磨边费"),
    "装配费": ("镜片装配费", "装片费"),
    "调校费": ("调整费", "镜架调校费"),
    "维修费": ("维修服务费", "检修费"),
    "复查费": ("复诊费", "佩戴复查费"),
    "镜盒费": ("眼镜盒费", "镜盒商品费"),
    "鼻托费": ("鼻托更换费", "鼻托商品费"),
    "镜腿费": ("镜腿更换费", "镜腿商品费"),
    "刻字费": ("刻字服务费", "激光刻字费"),
    "加急费": ("加急服务费", "插队费"),
    "配送费": ("运费", "快递费"),
    "改期费": ("改约费", "预约改期费"),
    "开卡费": ("制卡费", "会员卡费"),
    "预约日": ("预约到店日", "到店预约日"),
    "验光记录": ("验光单", "医学验光记录", "验光报告"),
    "选框记录": ("选镜记录", "选框单"),
    "量尺记录": ("测量记录", "量尺单", "尺寸测量单"),
    "定制确认单": ("定制单", "定制确认记录"),
    "加工记录": ("加工单", "镜片加工记录"),
    "装配记录": ("装配单", "装片记录"),
    "到货记录": ("到货通知", "收货记录"),
    "交付清单": ("交付记录", "取镜单", "签收清单"),
    "调校记录": ("调整记录", "镜架调整记录"),
    "复查记录": ("复诊记录", "佩戴复查记录"),
    "商品照片": ("镜框照片", "镜片照片", "商品实拍"),
    "退货寄回凭证": ("退货凭证", "寄回凭证", "寄件单"),
    "套餐明细": ("会员卡明细", "验配卡明细", "次卡明细"),
    "服务协议": ("验配合同", "眼镜框服务协议", "商品购买协议"),
    "使用状态": ("佩戴状态", "是否使用"),
    "旧镜框抵扣": ("旧镜框回收价", "旧镜框抵扣金额"),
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


def raw_field(fields, name):
    for key, value in fields.items():
        if norm(key) == norm(name):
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
            if len(cells) >= 2 and norm(cells[0]) not in ("---", "项目", "字段", "费用项目", "节点", "证据", "尺寸项目"):
                key = re.sub(r"^\d+[.、)]\s*", "", cells[0])
                if key in DIMENSIONS and len(cells) >= 4:
                    fields[key + "（订购）"] = cells[1]
                    fields[key + "（实测）"] = cells[2]
                    fields[key + "单位"] = cells[3]
                    continue
                if (filled(cells[1]) or norm(cells[1]) in ("不适用", "无需")) and norm(cells[1]) not in ("内容", "填写", "金额", "日期", "状态", "订购值", "实测值"):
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


def parse_money(value):
    text = norm(value).replace(",", "").replace("，", "")
    if any(word in text for word in ("未知", "待定", "没有", "约", "左右", "年", "月", "日")):
        return None
    if any(word in text for word in ("万一", "万般")) and not any(word in text for word in ("元", "块", "人民币")):
        return None
    text = text.translate(str.maketrans({"壹": "一", "贰": "二", "叁": "三", "肆": "四", "伍": "五", "陆": "六", "柒": "七", "捌": "八", "玖": "九", "拾": "十", "佰": "百", "仟": "千"}))
    match = re.search(r"([-+]?\d+(?:\.\d+)?)\s*(?:元|块|角|分)?", text)
    if match and not re.search(r"[零〇一二两三四五六七八九十百千万亿]", text):
        amount = float(match.group(1))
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
    number = parse_number(value)
    if number is None and re.search(r"[零〇一二两三四五六七八九十百千万亿]", str(value or "")):
        number = parse_money(value)
    return int(number) if number is not None and float(number).is_integer() else number


def parse_date(value):
    match = re.search(r"(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", str(value or "").strip())
    if not match:
        return None
    try:
        return datetime.date(*map(int, match.groups()))
    except ValueError:
        return None


def service_kind(value):
    text = norm(value)
    for label, words in (("眼镜框定制", ("定制", "定做")), ("镜片加工", ("镜片", "加工", "磨边")), ("眼镜框", ("眼镜框", "镜架", "太阳镜")), ("验配套餐", ("套餐", "次卡", "会员卡"))):
        if any(word in text for word in words):
            return label
    return "眼镜框/其他配镜服务"


def order_state(value):
    text = norm(value)
    for label, words in (("已取消", ("取消", "退订")), ("已退款/待核对", ("已退款", "退款完成")), ("已预约/待到店", ("预约", "待到店")), ("已到店/待验光", ("到店", "待验光")), ("已选框/待定制", ("已选框", "待定制", "已量尺")), ("定制加工中", ("定制中", "加工中", "装配中")), ("已到货/待交付", ("已到货", "待交付", "已发货")), ("已交付/待复查", ("已交付", "待复查", "已取镜")), ("已完成/已复查", ("完成", "已复查", "已交付完成"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("视力", "眼痛", "充血", "畏光", "视物模糊", "医疗")):
        return "视力/眼部健康争议"
    if any(word in text for word in ("尺寸", "压鼻", "滑落", "镜腿", "佩戴不适", "调校")):
        return "尺寸/调校/佩戴不适"
    if any(word in text for word in ("色差", "颜色", "材质", "款号", "断裂", "破损", "质量", "变形")):
        return "商品质量/与描述不符"
    if any(word in text for word in ("收费", "加价", "额外", "重复扣", "套餐", "会员卡")):
        return "收费争议/额外扣款"
    if "延期" in text or "逾期" in text or "未到货" in text or "未交付" in text:
        return "延期交付"
    if any(word in text for word in ("取消", "退订", "改期", "不要了")):
        return "取消退订/改期"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if "全退" in text or "全额退" in text:
        for label, words in (("未交付全退", ("未交付", "未取镜", "未领取")), ("未装配全退", ("未装配", "未装片", "装配前")), ("未加工全退", ("未加工", "加工前", "未磨边")), ("未定制全退", ("未定制", "定制前", "未定做")), ("未使用全退", ("未使用", "使用前")), ("未消费全退", ("未消费", "未核销"))):
            if any(word in text for word in words):
                return label
    if ("余额" in text or "剩余次数" in text) and ("卡" in text or "次卡" in text or "会员" in text):
        return "会员卡余额退"
    if "未使用" in text and ("退货" in text or "退回" in text):
        return "未使用退货/使用限制"
    for label, words in (("按已发生费用结算", ("已发生费用", "实际发生费用", "实际费用", "按进度")), ("服务不符返修/退款", ("返修", "服务不符", "质量不符")), ("有条件/协商扣款", ("协商", "扣款", "违约金", "定金", "不退"))):
        if any(word in text for word in words):
            return label
    return "需核对原文"


def evidence_state(value):
    text = norm(value)
    if not text or text in ("不适用", "无需"):
        return None
    return False if text.startswith("待") or any(word in text for word in NEG_WORDS) else True


def empty_result():
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确", "待补正": [], "重大问题": [], "风险": [], "日期": {}, "金额": {}, "费用": {}, "尺寸": {}, "证据": {}}


def money(value):
    return "未填" if value is None else "¥%.2f" % value


def mask_order(value):
    text = str(value or "").strip()
    if not text:
        return "（未填）"
    return text[:2] + "***" + text[-3:] if len(text) > 6 else text[:1] + "***" + text[-1:]


def analyze(fields, base_date):
    result = empty_result()
    invalid = []
    for name in CORE_FIELDS:
        if not filled(get_text(fields, name)):
            result["待补正"].append(name)
    if result["待补正"]:
        return result
    result["服务类型"] = service_kind(get_text(fields, "服务类型"))
    result["订单状态"] = order_state(get_text(fields, "订单状态"))
    result["退订原因"] = reason_kind(get_text(fields, "退订原因"))
    result["退费规则"] = rule_kind(get_text(fields, "退费规则") or get_text(fields, "页面退货规则"))
    amounts = {}
    for name in ("已付款", "已退款", "定金已付", "机构扣款", "规则扣款", "页面显示应退", "卡面金额", "卡余额", "计费单价", "旧镜框抵扣") + COST_FIELDS + EXTRA_COSTS:
        raw, value = get_text(fields, name), None
        if raw:
            value = parse_money(raw)
            if value is None or value < 0:
                invalid.append(name)
        amounts[name] = value
    counts = {}
    for name in ("计费数量", "已用次数", "剩余次数", "赠送次数"):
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
    dimensions = {}
    for name in DIMENSIONS:
        ordered_raw, actual_raw = raw_field(fields, name + "（订购）"), raw_field(fields, name + "（实测）")
        ordered, actual = parse_number(ordered_raw) if ordered_raw else None, parse_number(actual_raw) if actual_raw else None
        if (ordered_raw and (ordered is None or ordered <= 0)) or (actual_raw and (actual is None or actual <= 0)):
            invalid.append(name)
        dimensions[name] = {"订购": ordered, "实测": actual, "差额": round(actual - ordered, 2) if ordered is not None and actual is not None else None}
    if invalid:
        result["待补正"] = sorted(set(result["待补正"] + invalid))
        return result
    if amounts["已付款"] is None or amounts["已付款"] <= 0:
        result["待补正"].append("已付款需为正数")
        return result
    paid, refunded, claimed = amounts["已付款"], amounts["已退款"] or 0.0, amounts["机构扣款"]
    unreturned = round(paid - refunded, 2)
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - amounts["规则扣款"], 2)) if claimed is not None and amounts["规则扣款"] is not None else None
    display_gap = max(0.0, round(pending - amounts["页面显示应退"], 2)) if pending is not None and amounts["页面显示应退"] is not None else None
    quantity, used, remaining = counts["计费数量"], counts["已用次数"], counts["剩余次数"]
    count_gap = abs(round(quantity - used - remaining, 2)) if quantity is not None and used is not None and remaining is not None else None
    estimate = round(quantity * amounts["计费单价"], 2) if quantity is not None and amounts["计费单价"] is not None else None
    cost_total = round(sum(amounts[name] or 0.0 for name in COST_FIELDS), 2)
    cost_over = max(0.0, round(claimed - cost_total, 2)) if claimed is not None else None
    result["金额"] = {"已付款": paid, "已退款": refunded, "现金未退": unreturned, "定金已付": amounts["定金已付"], "机构扣款": claimed, "规则扣款": amounts["规则扣款"], "按机构方案尚待退": pending, "页面显示应退": amounts["页面显示应退"], "卡面金额": amounts["卡面金额"], "卡余额": amounts["卡余额"], "旧镜框抵扣": amounts["旧镜框抵扣"], "规则扣款差额": rule_gap, "页面应退差额": display_gap, "扣款超费用参考": cost_over}
    result["费用"] = {name: amounts[name] for name in COST_FIELDS + EXTRA_COSTS}
    result["费用"].update({"八项费用参考合计": cost_total, "报价测算": estimate, "计费数量": quantity, "计费单价": amounts["计费单价"], "已用次数": used, "剩余次数": remaining, "赠送次数": counts["赠送次数"], "次数差额": count_gap})
    result["日期"] = {name: value.isoformat() if value else None for name, value in dates.items()}
    result["尺寸"] = dimensions
    major, risks = result["重大问题"], result["风险"]
    if unreturned < 0:
        major.append("已退款超过累计已付款 %.2f 元，需核对付款与退款口径" % -unreturned)
    if claimed is not None and claimed > unreturned:
        major.append("机构扣款超过现金未退 %.2f 元" % round(claimed - unreturned, 2))
    if rule_gap:
        major.append("机构扣款超过规则约定扣款 %.2f 元" % rule_gap)
    if dates["承诺退款日"] and base_date > dates["承诺退款日"] and pending is not None and pending > 0:
        major.append("超过承诺退款日期仍有未处理现金余额 %.2f 元" % pending)
    if display_gap:
        risks.append("页面显示应退低于按机构方案核算余额 %.2f 元" % display_gap)
    if cost_over:
        risks.append("机构扣款高于已填八项费用参考 %.2f 元" % cost_over)
    if count_gap:
        risks.append("次数台账与计费次数相差 %g 次，需核对赠送次数、冻结和有效期" % count_gap)
    if amounts["定金已付"]:
        risks.append("定金属于累计已付款的组成部分，不额外加计")
    if amounts["卡余额"]:
        risks.append("卡余额不直接加计现金，需另按套餐明细核对退卡或结转规则")
    if amounts["旧镜框抵扣"]:
        risks.append("旧镜框抵扣独立列示，不冲减现金退款")
    if counts["赠送次数"]:
        risks.append("赠送次数不自动折算现金，需核对套餐与有效期")
    for name in EXTRA_COSTS:
        if amounts[name]:
            risks.append("已填%s，需核对收费依据、实际服务、授权与扣款路径" % name)
    for name, date_name in (("加工费", "加工日"), ("装配费", "装配日"), ("调校费", "调校日"), ("维修费", "调校日"), ("复查费", "复查日")):
        if amounts[name] and not dates[date_name]:
            risks.append("已填%s但无%s，需核对实际发生与套餐归属" % (name, date_name))
    if amounts["镜片费"] and not dates["交付日"]:
        risks.append("已填镜片费但无交付日，需核对镜片交付与加工装配状态")
    for name, dimension in dimensions.items():
        if dimension["差额"]:
            risks.append("%s订购与实测相差 %g，需核对单位、量尺记录与调校事实" % (name, dimension["差额"]))
    nodes = {name: bool(dates[name]) for name in DATE_FIELDS if name not in ("下单日", "取消申请日", "承诺退款日", "实际退款日")}
    state = result["订单状态"]
    if state == "定制加工中":
        nodes["定制确认日"] = nodes["加工日"] = nodes["装配日"] = True
    elif state == "已到货/待交付":
        for name in ("定制确认日", "加工日", "装配日", "到货日"):
            nodes[name] = True
    elif state == "已交付/待复查":
        for name in ("定制确认日", "加工日", "装配日", "到货日", "交付日"):
            nodes[name] = True
    elif state == "已完成/已复查":
        for name in ("定制确认日", "加工日", "装配日", "到货日", "交付日", "调校日", "复查日"):
            nodes[name] = True
    elif state == "已选框/待定制":
        nodes["选框日"] = nodes["量尺日"] = True
    elif state == "已预约/待到店":
        nodes["预约日"] = True
    elif state == "已到店/待验光":
        nodes["到店日"] = True
    stages = {
        "未交付全退": (nodes["交付日"], "未交付全退遇已交付，需拆分已交付商品与未发生服务"),
        "未装配全退": (nodes["装配日"], "未装配全退遇已装配或交付，需拆分已完成项目与未完成费用"),
        "未加工全退": (nodes["加工日"], "未加工全退遇已加工或后续装配，需拆分已完成项目与未完成费用"),
        "未定制全退": (nodes["定制确认日"], "未定制全退遇已确认定制或后续加工，需拆分已完成项目与未完成费用"),
        "未使用全退": (nodes["调校日"] or nodes["复查日"], "未使用全退遇调校或复查，需核对实际使用与服务事实"),
        "未消费全退": (used is not None and used > 0, "未消费全退与已用次数台账冲突"),
        "未使用退货/使用限制": (False, "未使用退货需核对商品状态、使用事实与寄回凭证，不预设统一退货期限"),
    }
    if result["退费规则"] in stages:
        conflict, message = stages[result["退费规则"]]
        if conflict:
            major.append(message)
        elif result["退费规则"] == "未使用退货/使用限制":
            risks.append(message)
        elif any(nodes.values()):
            risks.append(message)
    elif result["退费规则"] == "需核对原文":
        risks.append("退费规则需有完整原文，遇已发生服务只拆分，不直接推定全退或全扣")
    if state == "已取消" and any(nodes.values()):
        risks.append("订单已取消但存在选框、量尺、定制、加工或交付节点，需核对取消生效时间和追加授权")
    cancel = dates["取消申请日"]
    service_dates = [dates[name] for name in DATE_FIELDS if name not in ("下单日", "取消申请日", "承诺退款日", "实际退款日") and dates[name]]
    if cancel and service_dates and cancel > max(service_dates):
        risks.append("取消申请晚于全部已记录服务节点，需核对取消是否生效及追加授权")
    for before, after in (("加工日", "装配日"), ("装配日", "到货日"), ("到货日", "交付日"), ("交付日", "复查日"), ("下单日", "预约日")):
        if dates[before] and dates[after] and dates[after] < dates[before]:
            major.append("日期矛盾：%s早于%s" % (after, before))
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    result["证据"] = evidence
    required = ["服务订单", "服务协议", "付款流水"]
    if unreturned > 0:
        required.append("退费方案")
    if refunded > 0:
        required.append("退款流水")
    for node_name, evidence_name in (("预约日", "预约记录"), ("到店日", "到店记录"), ("验光日", "验光记录"),
                                     ("选框日", "选框记录"), ("量尺日", "量尺记录"), ("定制确认日", "定制确认单"),
                                     ("加工日", "加工记录"), ("装配日", "装配记录"), ("到货日", "到货记录"),
                                     ("交付日", "交付清单"), ("调校日", "调校记录"), ("复查日", "复查记录")):
        if nodes[node_name]:
            required.append(evidence_name)
    if result["服务类型"] == "眼镜框定制":
        required.append("定制确认单")
    if any(dimension["差额"] for dimension in dimensions.values()):
        required.append("量尺记录")
    if nodes["交付日"] or result["退订原因"] in ("尺寸/调校/佩戴不适", "视力/眼部健康争议"):
        required.append("调校记录")
    if result["退订原因"] != "未明确":
        required.append("沟通记录")
    if result["退订原因"] in ("商品质量/与描述不符", "尺寸/调校/佩戴不适"):
        required.append("商品照片")
    if result["退费规则"] == "未使用退货/使用限制":
        required.append("退货寄回凭证")
    if result["退订原因"] == "视力/眼部健康争议":
        required.append("复查记录")
    missing = [name for name in dict.fromkeys(required) if evidence.get(name) is not True]
    result["缺失证据"] = missing
    if missing:
        risks.append("关键证据缺失或状态待确认：%s" % "、".join(missing))
    if result["退订原因"] == "视力/眼部健康争议":
        risks.append("视力或眼部健康争议只核对验光、交付、调校与就医事实，不自行诊断、归责或承诺赔偿；视力突然下降、眼痛、明显充血、畏光或视物模糊时应及时到眼科就诊，紧急时联系急救")
    result["重大异常"] = major
    result["结论"] = "不通过" if major else ("有风险" if risks or missing else "通过")
    return result


def render_report(result, fields, base_date):
    amounts, fees, dates, sizes = result["金额"], result["费用"], result["日期"], result["尺寸"]
    for name in ("已付款", "已退款", "现金未退", "定金已付", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "卡面金额", "卡余额", "旧镜框抵扣", "规则扣款差额", "页面应退差额", "扣款超费用参考"):
        amounts.setdefault(name, None)
    for name in COST_FIELDS + EXTRA_COSTS + ("八项费用参考合计", "报价测算", "计费数量", "计费单价", "已用次数", "剩余次数", "赠送次数", "次数差额"):
        fees.setdefault(name, None)
    for name in DATE_FIELDS:
        dates.setdefault(name, None)
    institution = get_text(fields, "机构") or "（未填机构）"
    lines = ["# 眼镜框定制退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"], "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % result["退费规则"]]
    for label, key in (("已付款", "已付款"), ("已退款", "已退款"), ("现金未退", "现金未退"), ("机构扣款", "机构扣款"), ("按机构方案尚待退", "按机构方案尚待退"), ("规则约定扣款", "规则扣款"), ("页面显示应退", "页面显示应退")):
        lines.append("- %s：%s" % (label, money(amounts[key])))
    for label, value in (("规则约定扣款差额", amounts["规则扣款差额"]), ("页面应退差额", amounts["页面应退差额"]), ("八项费用参考合计", fees["八项费用参考合计"]), ("报价测算", fees["报价测算"]), ("卡余额", amounts["卡余额"])):
        lines.append("- %s：%s" % (label, money(value)))
    lines.append("- 次数差额：%s" % ("未计算" if fees["次数差额"] is None else "%g次" % fees["次数差额"]))
    if fees["计费数量"] is not None:
        lines.append("- 计费数量 %g次 × 单价 %s = %s" % (fees["计费数量"], money(fees["计费单价"]), money(fees["报价测算"])))
    lines += ["- 定金不重复加计；镜框与镜片费用分开核对；旧镜框抵扣、卡余额和赠送次数不直接折现", "- 八项费用参考合计不自动等于可扣款"]
    for item in result.get("重大问题", []):
        lines.append("- 重大问题：%s" % item)
    for item in result.get("风险", []):
        lines.append("- 风险：%s" % item)
    for item in result.get("待补正", []):
        lines.append("- 待补正：%s" % item)
    lines += ["", "## 二、订单与服务时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % institution, "| 订单号（脱敏） | %s |" % mask_order(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, dates[name] or "未填"))
    lines += ["", "| 尺寸项目 | 订购值 | 实测值 | 差额 |", "| --- | --- | --- | --- |"]
    for name, values in sizes.items():
        lines.append("| %s | %s | %s | %s |" % (name, values["订购"], values["实测"], values["差额"]))
    lines += ["", "预约不反推到店，到店不反推验光，验光不反推选框或量尺，选框不反推定制，定制确认不反推加工，加工不反推装配，装配不反推到货，到货不反推交付，交付不反推调校或复查。", "", "## 三、付款、退款、卡余额与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |"]
    for label, key in (("已付款", "已付款"), ("已退款", "已退款"), ("现金未退", "现金未退"), ("机构扣款", "机构扣款"), ("规则扣款", "规则扣款"), ("按机构方案尚待退", "按机构方案尚待退"), ("页面显示应退", "页面显示应退")):
        lines.append("| %s | %s |" % (label, money(amounts[key])))
    lines += ["", "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。定金不重复加计，旧镜框抵扣不冲减现金，卡余额不直接加计现金，赠送次数不自动折算现金。", "", "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS + EXTRA_COSTS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与套餐归属 |" % (name, money(fees[name])))
    lines += ["| 报价测算 | %s | 数量乘单价仅作报价参考 |" % money(fees["报价测算"]), "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % money(fees["八项费用参考合计"]), "| 卡面金额 | %s | 核对有效期与退卡规则 |" % money(amounts["卡面金额"]), "| 卡余额 | %s | 不直接加计现金 |" % money(amounts["卡余额"]), "", "## 四、服务节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result["服务类型"], result["订单状态"]), "- 退订原因：%s；退费规则：%s" % (result["退订原因"], result["退费规则"])]
    for item in result.get("重大问题", []) + result.get("风险", []):
        lines.append("- %s" % item)
    lines += ["", "全退规则须有全退原文；遇到已定制、加工、装配、交付或调校事实只提示拆分，不直接认定全部扣款错误。退货期限按适用规则和商品事实核对，不预设统一天数。", "", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name, value in result["证据"].items():
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "不适用" if value is None else "已填" if value else "待补"))
    lines += ["", "保留原始订单、验配协议、付款流水、预约、到店、验光、选框、量尺、定制确认、加工、装配、到货、交付、调校、复查、商品照片、套餐明细、退费方案和退款凭证。", "姓名、电话、病历号、完整验光结果、面部照片和完整眼科记录应单独脱敏；仅向处理争议的必要方提供必要范围，不上传完整源图或原始支付信息。", "", "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % money(amounts["按机构方案尚待退"]), "", "该金额不等于法定应退金额；八项费用、附加收费、旧镜框抵扣、卡余额、赠送次数与不同服务节点应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "", "> 本人通过%s办理%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，现金未退%s；机构扣款%s，按机构方案尚待退%s。请提供服务订单、验配协议、付款流水、预约、到店、验光、选框、量尺、定制确认、加工、装配、到货、交付、调校、复查、商品照片、套餐明细和扣款依据，分别说明镜框与镜片的款号、颜色、材质、尺寸、数量和费用，逐项说明验光费、镜框费、镜片费、加工费、装配费、调校费、维修费、复查费及附加费用如何适用，并确认订购与实测尺寸、使用状态、旧镜框抵扣、卡面金额、卡余额、已用次数、剩余次数、赠送次数、有效期、退卡或结转规则和退款到账日期。" % (institution, result["服务类型"], mask_order(get_text(fields, "订单号")), result["订单状态"], result["退订原因"], money(amounts["已付款"]), money(amounts["已退款"]), money(amounts["现金未退"]), money(amounts["机构扣款"]), money(amounts["按机构方案尚待退"])), "", "## 七、机构、平台与投诉路径", "", "1. 向验配机构或商家提交书面核查申请，要求列明预约、到店、验光、选框、量尺、定制、加工、装配、到货、交付、调校、复查和退款日期，保存工单号。", "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水；会员卡或次卡应同时核对套餐明细、消费扣次和余额。", "3. 未解决时向属地市场监管部门或全国12315平台投诉；眼部健康与医疗质量争议可向属地卫生健康行政部门反映，具体受理口径以当地规定为准。", "4. 尺寸、质量或佩戴争议应固定选框、量尺、定制、交付、调校、商品照片、就医和沟通资料，由有资质的专业机构和人员判断，不自行诊断或归责。", "5. 视力突然下降、眼痛、明显充血、畏光或视物模糊时应及时到眼科就诊，紧急时联系急救。本工具不提供镜架加热、弯折、焊接、切割、镜片磨边、装配、调校、用药或居家处置指导。", "", "## 八、待办补正动作", ""]
    actions = []
    if amounts["规则扣款差额"]:
        actions.append("对机构扣款超过规则约定扣款的差额提交书面异议")
    if amounts["扣款超费用参考"]:
        actions.append("核对机构扣款高于已填费用参考的构成与凭证")
    if fees["次数差额"]:
        actions.append("核对计费次数、已用次数、剩余次数、赠送次数、冻结和有效期")
    actions.extend("补充" + name for name in result.get("缺失证据", []))
    if amounts["按机构方案尚待退"] and amounts["按机构方案尚待退"] > 0:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    actions.extend(result.get("待补正", []))
    lines.extend(["- %s" % item for item in dict.fromkeys(actions)] or ["- 当前无额外待办，保留全部原件与完整上下文"])
    lines += ["", "## 九、边界与纪律", "", "本报告按填报信息本地核算，不连接验配机构、医疗平台、支付渠道或监管后台，不修改订单，不发起退款，不提供验光、视力诊断、镜架或镜片制作改装、调校、用药或居家处置指导。", "现金未退、报价测算、规则差额、页面差额、旧镜框抵扣、卡余额、赠送次数和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、眼部健康争议与安全异常分别处理。", "预约不反推到店，到店不反推验光，验光不反推选框或量尺，选框不反推定制，定制确认不反推加工，加工不反推装配，装配不反推到货，到货不反推交付，交付不反推调校或复查。", "本报告不诊断眼科疾病、不鉴定医疗过错、不判断伤残或因果关系、不承诺治疗效果、整改效果或赔偿金额，不构成法律意见或专业医疗意见，不替代眼科医师、医疗机构、律师、鉴定机构或有权机关。", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="眼镜框定制退订退款核查")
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
