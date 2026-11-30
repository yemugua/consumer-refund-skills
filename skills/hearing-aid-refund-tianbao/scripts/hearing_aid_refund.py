import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("听力检查费", "验配费", "左耳设备费", "右耳设备费", "耳模费", "调试费", "维修费", "复诊费")
EXTRA_COSTS = ("上门费", "差旅费", "加急费", "改期费", "平台费", "电池费", "清洁保养费", "质保服务费")
DATE_FIELDS = ("下单日", "预约日", "到店日", "听力检查日", "试戴日", "验配确认日", "定制日", "耳模制作日", "到货日", "交付日", "调试日", "维修日", "复诊日", "取消申请日", "承诺退款日", "实际退款日")
DEVICE_FIELDS = ("左耳设备数", "右耳设备数")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "到店记录", "听力检查资料", "试戴记录", "验配确认单", "定制确认单", "耳模记录", "到货记录", "交付清单", "调试记录", "维修记录", "复诊记录", "设备照片", "耳模照片", "套餐明细", "退费方案", "退款流水", "沟通记录", "质保凭证", "旧机回收凭证")
NEG_WORDS = ("没有", "未", "无", "缺", "否", "不", "待", "未知")
ALIASES = {
    "机构": ("验配机构", "听力中心", "助听器门店", "商家", "服务商", "平台"),
    "订单号": ("助听器订单号", "验配订单号"),
    "服务类型": ("项目名称", "设备类型", "助听器类型", "购买类型"),
    "订单状态": ("服务进度", "订单进度", "验配进度"),
    "退订原因": ("退费原因", "取消原因", "争议原因"),
    "退费规则": ("助听器退费条款", "验配退费条款", "退订条款", "退款条款原文", "取消条款", "退费规则（原文）"),
    "页面退货规则": ("退货规则原文", "商品退货规则"),
    "已付款": ("累计付款", "累计已付款", "实付金额", "已付设备款", "已付款（累计）"),
    "已退款": ("退款金额", "已退设备款"),
    "机构扣款": ("机构主张扣款", "商家扣款", "验配机构扣款"),
    "规则扣款": ("约定扣款", "合同应扣", "规则约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额"),
    "定金已付": ("验配定金", "已付定金", "订金已付", "预付款"),
    "卡面金额": ("会员卡金额", "验配卡面值", "套餐卡面值"),
    "卡余额": ("验配卡余额", "助听器卡余额", "会员卡余额"),
    "已用次数": ("已消费次数", "已使用次数"),
    "剩余次数": ("剩余验配次数", "剩余调试次数", "剩余服务次数"),
    "计费数量": ("计价数量", "设备数量", "购买数量"),
    "计费单位": ("计价单位", "收费单位"),
    "计费单价": ("单台价格", "单只价格", "单价"),
    "听力检查费": ("听力检测费", "听力筛查费", "检查费"),
    "验配费": ("助听器验配费", "选配费", "验配服务费"),
    "左耳设备费": ("左耳助听器费", "左耳机价格", "左耳设备款"),
    "右耳设备费": ("右耳助听器费", "右耳机价格", "右耳设备款"),
    "耳模费": ("耳模制作费", "定制耳模费"),
    "调试费": ("助听器调试费", "编程调试费"),
    "维修费": ("助听器维修费", "设备维修费"),
    "复诊费": ("随访费", "复查费", "适应期复诊费"),
    "上门费": ("上门服务费", "出勤费"),
    "差旅费": ("交通费", "远程差旅费"),
    "加急费": ("加急服务费", "插队费"),
    "改期费": ("改约费", "预约改期费"),
    "平台费": ("平台服务费", "渠道费"),
    "电池费": ("助听器电池费", "充电电池费"),
    "清洁保养费": ("保养费", "助听器清洁费"),
    "质保服务费": ("延保费", "质保延长服务费"),
    "设备状态": ("拆封状态", "助听器状态"),
    "左耳设备数": ("左耳数量", "左耳购买数量"),
    "右耳设备数": ("右耳数量", "右耳购买数量"),
    "到店记录": ("到院记录", "门店签到记录"),
    "听力检查资料": ("听力图", "听力检查报告", "纯音测听资料"),
    "试戴记录": ("试机记录", "试听记录"),
    "验配确认单": ("验配方案", "验配确认书"),
    "定制确认单": ("定制单", "定制耳模确认单"),
    "耳模记录": ("耳模制作记录", "取模记录"),
    "到货记录": ("设备到货单", "到货通知"),
    "交付清单": ("设备交付单", "验配交付清单"),
    "调试记录": ("编程记录", "设备调试单"),
    "维修记录": ("助听器维修单", "返修记录"),
    "复诊记录": ("随访记录", "适应期复诊单"),
    "设备照片": ("助听器照片", "设备序列号照片"),
    "耳模照片": ("定制耳模照片",),
    "套餐明细": ("会员卡明细", "验配卡明细", "次卡明细"),
    "服务协议": ("助听器购买合同", "验配服务协议", "服务购买协议"),
    "质保凭证": ("保修卡", "质保卡", "延保凭证"),
    "旧机回收凭证": ("以旧换新凭证", "旧助听器回收单"),
    "旧机抵扣": ("旧机折价", "以旧换新抵扣"),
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
            if len(cells) >= 2 and norm(cells[0]) not in ("---", "项目", "字段", "费用项目", "节点", "证据", "设备项目"):
                key = re.sub(r"^\d+[.、)]\s*", "", cells[0])
                if (filled(cells[1]) or norm(cells[1]) in ("不适用", "无需")) and norm(cells[1]) not in ("内容", "填写", "金额", "日期", "状态", "数量"):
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
    for label, words in (("儿童助听器", ("儿童", "小孩", "未成年人")), ("老人助听器", ("老人", "老年", "长辈")),
                         ("耳背式助听器", ("耳背", "ric", "耳后")), ("耳内式助听器", ("耳内", "耳道", "定制机")),
                         ("助听器套餐", ("套餐", "次卡", "会员卡")), ("助听器", ("助听", "听力设备"))):
        if any(word in text for word in words):
            return label
    return "助听器/其他听力辅助服务"


def order_state(value):
    text = norm(value)
    for label, words in (("已取消", ("取消", "退订")), ("已退款/待核对", ("已退款", "退款完成")), ("已预约/待到店", ("预约", "待到店")),
                         ("已到店/待检查", ("到店", "待检查")), ("已检查/待试戴", ("已检查", "听力检查", "待试戴")), ("已试戴/待验配", ("试戴", "待验配")),
                         ("已验配/待定制", ("已验配", "验配确认", "待定制")), ("定制中", ("定制中", "制作中")), ("已到货/待交付", ("到货", "待交付")),
                         ("已交付/适应中", ("交付", "适应中", "已安装")), ("已复诊/质保中", ("复诊", "质保中", "已完成"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("听力", "身体不适", "耳痛", "头晕", "健康", "医疗")):
        return "听力/健康争议"
    if any(word in text for word in ("质量", "效果", "不合适", "听不清", "噪音", "损坏", "故障", "耳模")):
        return "设备质量/效果争议"
    if any(word in text for word in ("收费", "加价", "额外", "重复扣", "套餐", "会员卡", "左右耳")):
        return "收费争议/额外扣款"
    if any(word in text for word in ("延期", "逾期", "未到店", "爽约", "未交付")):
        return "延期交付"
    if any(word in text for word in ("取消", "退订", "改期", "不要了")):
        return "取消退订/改期"
    return "未明确"


def rule_kinds(value):
    text = norm(value)
    rules = []
    for clause in re.split(r"[；;。\n]+", text):
        label = rule_kind(clause)
        if label != "需核对原文" and label not in rules:
            rules.append(label)
    return rules or [rule_kind(text)]


def rule_kind(value):
    text = norm(value)
    if "全退" in text or "全额退" in text:
        for label, words in (("未拆封全退", ("未拆封", "不影响二次销售")), ("未验配全退", ("未验配", "验配前")),
                             ("未交付全退", ("未交付", "交付前")), ("未使用全退", ("未使用", "使用前"))):
            if any(word in text for word in words):
                return label
    if ("余额" in text or "剩余次数" in text) and any(word in text for word in ("卡", "次卡", "会员")):
        return "会员卡余额退"
    for label, words in (("按已发生费用结算", ("已发生费用", "实际发生费用", "实际费用", "按进度")),
                         ("适应期免费退换", ("适应期", "免费退换", "试用退")),
                         ("质保免费维修/调试", ("质保", "保修", "免费维修", "免费调试")),
                         ("服务不符返修/退款", ("返修", "服务不符", "效果不符")),
                         ("有条件/协商扣款", ("协商", "扣款", "违约金", "定金", "折旧", "不退"))):
        if any(word in text for word in words):
            return label
    return "需核对原文"


def evidence_state(value):
    text = norm(value)
    if not text or text in ("不适用", "无需"):
        return None
    return False if text.startswith("待") or any(word in text for word in NEG_WORDS) else True


def empty_result():
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确", "适用规则": [],
            "待补正": [], "重大问题": [], "风险": [], "日期": {}, "金额": {}, "费用": {}, "设备": {}, "证据": {}}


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
    rule_text = get_text(fields, "退费规则") or get_text(fields, "页面退货规则")
    result["退费规则"] = rule_kind(rule_text)
    result["适用规则"] = rule_kinds(rule_text)
    rules = result["适用规则"]
    amounts = {}
    for name in ("已付款", "已退款", "定金已付", "机构扣款", "规则扣款", "页面显示应退", "卡面金额", "卡余额", "计费单价", "旧机抵扣") + COST_FIELDS + EXTRA_COSTS:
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
    devices = {}
    for name in DEVICE_FIELDS:
        raw = get_text(fields, name)
        value = parse_count(raw) if raw else None
        if raw and (value is None or value < 0 or int(value) != value):
            invalid.append(name)
        devices[name] = value
    dates = {}
    for name in DATE_FIELDS:
        raw = get_text(fields, name)
        value = parse_date(raw) if raw else None
        if raw and value is None:
            invalid.append(name)
        dates[name] = value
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
    count_gap = abs(round(quantity - used - remaining, 2)) if quantity is not None and used is not None and remaining is not None and norm(get_text(fields, "计费单位")) in ("次", "回") else None
    estimate = round(quantity * amounts["计费单价"], 2) if quantity is not None and amounts["计费单价"] is not None else None
    cost_total = round(sum(amounts[name] or 0.0 for name in COST_FIELDS), 2)
    device_total = sum(value for value in devices.values() if value is not None)
    device_gap = abs(round(quantity - device_total, 2)) if quantity is not None and all(value is not None for value in devices.values()) and norm(get_text(fields, "计费单位")) in ("台", "只", "个") else None
    result["金额"] = {"已付款": paid, "已退款": refunded, "现金未退": unreturned, "定金已付": amounts["定金已付"], "机构扣款": claimed,
                      "规则扣款": amounts["规则扣款"], "按机构方案尚待退": pending, "页面显示应退": amounts["页面显示应退"],
                      "卡面金额": amounts["卡面金额"], "卡余额": amounts["卡余额"], "旧机抵扣": amounts["旧机抵扣"],
                      "规则扣款差额": rule_gap, "页面应退差额": display_gap, "扣款超费用参考": max(0.0, round(claimed - cost_total, 2)) if claimed is not None else None}
    result["费用"] = {name: amounts[name] for name in COST_FIELDS + EXTRA_COSTS}
    result["费用"].update({"八项费用参考合计": cost_total, "报价测算": estimate, "计费数量": quantity, "计费单价": amounts["计费单价"],
                           "已用次数": used, "剩余次数": remaining, "赠送次数": counts["赠送次数"], "次数差额": count_gap, "设备数量差额": device_gap})
    result["日期"] = {name: value.isoformat() if value else None for name, value in dates.items()}
    result["设备"] = devices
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
    cost_over = result["金额"]["扣款超费用参考"]
    if cost_over:
        risks.append("机构扣款高于已填八项费用参考 %.2f 元" % cost_over)
    if count_gap:
        risks.append("次数台账与计费次数相差 %g 次，需核对赠送次数、冻结和有效期" % count_gap)
    if device_gap:
        risks.append("设备计费数量与左右耳填报数量相差 %g 台，需核对订单和交付清单" % device_gap)
    if amounts["左耳设备费"] and not devices["左耳设备数"]:
        risks.append("已填左耳设备费但无左耳设备数，需核对左右耳分项价格与数量")
    if amounts["右耳设备费"] and not devices["右耳设备数"]:
        risks.append("已填右耳设备费但无右耳设备数，需核对左右耳分项价格与数量")
    if amounts["定金已付"]:
        risks.append("定金属于累计已付款的组成部分，不额外加计")
    if amounts["卡余额"]:
        risks.append("卡余额不直接加计现金，需另按套餐明细核对退卡或结转规则")
    if amounts["旧机抵扣"]:
        risks.append("旧机抵扣独立列示，需核对回收凭证、设备归属和实际折价，不直接冲减现金退款")
    if counts["赠送次数"]:
        risks.append("赠送次数不自动折算现金，需核对套餐与有效期")
    for name in EXTRA_COSTS:
        if amounts[name]:
            risks.append("已填%s，需核对收费依据、实际服务、授权与扣款路径" % name)
    for name, date_name in (("听力检查费", "听力检查日"), ("验配费", "验配确认日"), ("左耳设备费", "交付日"), ("右耳设备费", "交付日"),
                            ("耳模费", "耳模制作日"), ("调试费", "调试日"), ("维修费", "维修日"), ("复诊费", "复诊日")):
        if amounts[name] and not dates[date_name]:
            risks.append("已填%s但无%s，需核对实际发生与套餐归属" % (name, date_name))
    if "质保免费维修/调试" in rules and (amounts["维修费"] or amounts["调试费"]):
        major.append("质保免费维修或调试规则与已填维修费 %.2f 元、调试费 %.2f 元存在冲突，需核对质保范围和重复收费" % (amounts["维修费"] or 0.0, amounts["调试费"] or 0.0))
    nodes = {name: bool(dates[name]) for name in DATE_FIELDS if name not in ("下单日", "取消申请日", "承诺退款日", "实际退款日")}
    state = result["订单状态"]
    if state == "定制中":
        for name in ("到店日", "听力检查日", "试戴日", "验配确认日", "定制日"):
            nodes[name] = True
    elif state == "已到货/待交付":
        for name in ("到店日", "听力检查日", "试戴日", "验配确认日", "定制日", "到货日"):
            nodes[name] = True
    elif state == "已交付/适应中":
        for name in ("到店日", "听力检查日", "试戴日", "验配确认日", "定制日", "到货日", "交付日"):
            nodes[name] = True
    elif state == "已复诊/质保中":
        for name in ("到店日", "听力检查日", "试戴日", "验配确认日", "定制日", "到货日", "交付日", "复诊日"):
            nodes[name] = True
    elif state == "已验配/待定制":
        for name in ("到店日", "听力检查日", "试戴日", "验配确认日"):
            nodes[name] = True
    elif state == "已试戴/待验配":
        for name in ("到店日", "听力检查日", "试戴日"):
            nodes[name] = True
    elif state == "已检查/待试戴":
        nodes["到店日"] = nodes["听力检查日"] = True
    elif state == "已到店/待检查":
        nodes["到店日"] = True
    elif state == "已预约/待到店":
        nodes["预约日"] = True
    stages = {
        "未验配全退": (nodes["验配确认日"] or nodes["定制日"] or nodes["交付日"], "未验配全退遇已验配确认、定制或交付，需拆分听力检查、试戴、验配与未发生服务"),
        "未交付全退": (nodes["交付日"] or nodes["调试日"] or nodes["复诊日"], "未交付全退遇已交付、调试或复诊，需拆分设备、耳模、验配和后续服务"),
        "未使用全退": (nodes["调试日"] or nodes["复诊日"] or norm(get_text(fields, "设备状态")).startswith("已使用"), "未使用全退遇已调试、复诊或明确已使用，需核对实际使用和适应期事实"),
        "未拆封全退": (norm(get_text(fields, "设备状态")).startswith("已拆封") or nodes["交付日"], "未拆封全退遇已拆封或交付，需核对设备状态、序列号和二次销售影响，不自动认定全扣"),
        "适应期免费退换": (False, "适应期免费退换需核对约定期限、验配和调试记录、设备状态及不适反馈，不承诺必然退换"),
        "质保免费维修/调试": (False, "质保免费维修或调试需核对质保凭证、故障、维修范围、配件和反复调试记录"),
    }
    for applicable_rule in rules:
        if applicable_rule in stages:
            conflict, message = stages[applicable_rule]
            if conflict:
                major.append(message)
            elif any(nodes.values()):
                risks.append(message)
        elif applicable_rule == "需核对原文":
            risks.append("退费规则需有完整原文，遇已发生服务只拆分，不直接推定全退或全扣")
    if state == "已取消" and any(nodes.values()):
        risks.append("订单已取消但存在预约、到店、检查、试戴、验配、交付或复诊节点，需核对取消生效时间和追加授权")
    cancel = dates["取消申请日"]
    service_dates = [dates[name] for name in DATE_FIELDS if name not in ("下单日", "取消申请日", "承诺退款日", "实际退款日") and dates[name]]
    if cancel and service_dates and cancel > max(service_dates):
        risks.append("取消申请晚于全部已记录服务节点，需核对取消是否生效及追加授权")
    for before, after in (("预约日", "到店日"), ("到店日", "听力检查日"), ("听力检查日", "试戴日"), ("试戴日", "验配确认日"),
                          ("验配确认日", "定制日"), ("定制日", "耳模制作日"), ("耳模制作日", "到货日"), ("到货日", "交付日"),
                          ("交付日", "调试日"), ("调试日", "复诊日"), ("维修日", "复诊日"), ("下单日", "预约日")):
        if dates[before] and dates[after] and dates[after] < dates[before]:
            major.append("日期矛盾：%s早于%s" % (after, before))
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    result["证据"] = evidence
    required = ["服务订单", "服务协议", "付款流水"]
    if unreturned > 0:
        required.append("退费方案")
    if refunded > 0:
        required.append("退款流水")
    for node_name, evidence_name in (("预约日", "预约记录"), ("到店日", "到店记录"), ("听力检查日", "听力检查资料"), ("试戴日", "试戴记录"),
                                     ("验配确认日", "验配确认单"), ("定制日", "定制确认单"), ("耳模制作日", "耳模记录"), ("到货日", "到货记录"),
                                     ("交付日", "交付清单"), ("调试日", "调试记录"), ("维修日", "维修记录"), ("复诊日", "复诊记录")):
        if nodes[node_name]:
            required.append(evidence_name)
    if amounts["左耳设备费"] or amounts["右耳设备费"]:
        required.append("设备照片")
    if amounts["耳模费"]:
        required.append("耳模照片")
    if "质保免费维修/调试" in rules:
        required.append("质保凭证")
    if amounts["旧机抵扣"]:
        required.append("旧机回收凭证")
    if result["退订原因"] != "未明确":
        required.append("沟通记录")
    if result["退订原因"] == "设备质量/效果争议":
        required.extend(("设备照片", "维修记录", "调试记录"))
    if result["退订原因"] == "听力/健康争议":
        required.extend(("听力检查资料", "沟通记录"))
    missing = list(dict.fromkeys([name for name in required if evidence.get(name) is not True] + [name for name, status in evidence.items() if status is False]))
    result["缺失证据"] = missing
    if missing:
        risks.append("关键证据缺失或状态待确认：%s" % "、".join(missing))
    if result["退订原因"] == "听力/健康争议":
        risks.append("听力或健康争议只核对听力检查资料、验配、调试、复诊和就医事实，不自行诊断、归责或承诺改善；突发听力下降、明显耳痛、流液或持续眩晕应及时就医，紧急时联系急救")
    result["重大异常"] = major
    result["结论"] = "不通过" if major else ("有风险" if risks or missing else "通过")
    return result


def render_report(result, fields, base_date):
    amounts, fees, dates = result["金额"], result["费用"], result["日期"]
    for name in ("已付款", "已退款", "现金未退", "定金已付", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "卡面金额", "卡余额", "旧机抵扣", "规则扣款差额", "页面应退差额", "扣款超费用参考"):
        amounts.setdefault(name, None)
    for name in COST_FIELDS + EXTRA_COSTS + ("八项费用参考合计", "报价测算", "计费数量", "计费单价", "已用次数", "剩余次数", "赠送次数", "次数差额", "设备数量差额"):
        fees.setdefault(name, None)
    for name in DATE_FIELDS:
        dates.setdefault(name, None)
    institution = get_text(fields, "机构") or "（未填机构）"
    rule_label = "；".join(result.get("适用规则") or [result["退费规则"]])
    lines = ["# 助听器退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"],
             "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % rule_label]
    for label, key in (("已付款", "已付款"), ("已退款", "已退款"), ("现金未退", "现金未退"), ("机构扣款", "机构扣款"), ("按机构方案尚待退", "按机构方案尚待退"), ("规则约定扣款", "规则扣款"), ("页面显示应退", "页面显示应退")):
        lines.append("- %s：%s" % (label, money(amounts[key])))
    for label, value in (("规则约定扣款差额", amounts["规则扣款差额"]), ("页面应退差额", amounts["页面应退差额"]),
                         ("八项费用参考合计", fees["八项费用参考合计"]), ("报价测算", fees["报价测算"]), ("卡余额", amounts["卡余额"]), ("旧机抵扣", amounts["旧机抵扣"])):
        lines.append("- %s：%s" % (label, money(value)))
    lines.append("- 次数差额：%s" % ("未计算" if fees["次数差额"] is None else "%g次" % fees["次数差额"]))
    lines.append("- 设备数量差额：%s" % ("未计算" if fees["设备数量差额"] is None else "%g台" % fees["设备数量差额"]))
    if fees["报价测算"] is not None:
        lines.append("- 计费数量 %g × 单价 %s = %s" % (fees["计费数量"], money(fees["计费单价"]), money(fees["报价测算"])))
    lines += ["- 左耳、右耳设备与耳模、验配、调试、维修、复诊分别核对；定金不重复加计，卡余额、赠送次数和旧机抵扣不直接折现",
              "- 八项费用参考合计不自动等于可扣款"]
    lines += ["- 重大问题：%s" % item for item in result.get("重大问题", [])]
    lines += ["- 风险：%s" % item for item in result.get("风险", [])]
    lines += ["", "## 二、订单与服务时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % institution,
              "| 订单号（脱敏） | %s |" % mask_order(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, dates[name] or "未填"))
    lines += ["", "| 设备项目 | 数量 |", "| --- | --- |"]
    for name in DEVICE_FIELDS:
        lines.append("| %s | %s |" % (name, "未填" if result["设备"].get(name) is None else "%g台" % result["设备"][name]))
    lines += ["", "预约不反推到店，到店不反推听力检查，检查不反推试戴，试戴不反推验配确认，验配确认不反推定制或耳模制作，到货不反推交付，交付不反推调试、维修或复诊。", "",
              "## 三、付款、退款、卡余额与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |"]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退"):
        lines.append("| %s | %s |" % (label, money(amounts[label])))
    lines += ["", "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。定金不重复加计，旧机抵扣需核对回收凭证，不直接冲减现金；卡余额不直接加计现金，赠送次数不自动折算现金。", "",
              "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS + EXTRA_COSTS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与套餐归属 |" % (name, money(fees[name])))
    lines += ["| 报价测算 | %s | 数量乘单价仅作报价参考 |" % money(fees["报价测算"]),
              "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % money(fees["八项费用参考合计"]),
              "| 卡面金额 | %s | 核对有效期与退卡规则 |" % money(amounts["卡面金额"]), "| 卡余额 | %s | 不直接加计现金 |" % money(amounts["卡余额"]), "",
              "## 四、服务节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result["服务类型"], result["订单状态"]),
              "- 退订原因：%s；退费规则：%s" % (result["退订原因"], rule_label)]
    lines += ["- %s" % item for item in result.get("重大问题", []) + result.get("风险", [])]
    lines += ["", "全退规则须有完整原文；遇到已检查、试戴、验配、定制、交付、调试、维修或复诊事实只提示拆分，不直接认定全部扣款错误。适应期和质保只按约定期限、范围及服务事实核对，不预设统一期限或改善效果。", "",
              "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name, value in result["证据"].items():
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "不适用" if value is None else "已填" if value else "待补"))
    lines += ["", "保留原始订单、助听器购买合同、付款流水、预约、到店、听力检查资料、试戴、验配确认、定制、耳模、到货、交付、调试、维修、复诊、设备照片、套餐明细、退费方案、质保凭证和退款凭证。",
              "姓名、电话、详细住址、听力图、健康资料和设备序列号应单独脱敏；仅向处理争议的必要方提供必要范围，不上传完整原始听力资料或支付信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % money(amounts["按机构方案尚待退"]), "",
              "该金额不等于法定应退金额；八项费用、附加收费、卡余额、旧机抵扣、设备数量、左右耳分项与不同服务节点应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s办理%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，现金未退%s；机构扣款%s，按机构方案尚待退%s。请提供服务订单、助听器购买合同、付款流水、预约、到店、听力检查资料、试戴、验配确认、定制、耳模、到货、交付、调试、维修、复诊、设备照片、套餐明细、质保凭证和扣款依据，分别说明听力检查、验配、左右耳设备、耳模、调试、维修、复诊及附加费用如何适用，并确认设备数量、交付序列号、退款到账日期。" % (institution, result["服务类型"], mask_order(get_text(fields, "订单号")), result["订单状态"], result["退订原因"], money(amounts["已付款"]), money(amounts["已退款"]), money(amounts["现金未退"]), money(amounts["机构扣款"]), money(amounts["按机构方案尚待退"])), "",
              "## 七、机构、平台与投诉路径", "",
              "1. 向验配机构或商家提交书面核查申请，要求列明预约、到店、检查、试戴、验配、定制、耳模、到货、交付、调试、维修、复诊和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水；验配套餐或次卡应同时核对套餐明细、消费扣次和余额。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；听力健康或就医争议可向属地卫生健康行政部门反映，具体受理口径以当地规定为准。",
              "4. 设备质量、验配、耳模、维修或效果争议应固定购买合同、听力检查资料、验配确认、交付序列号、调试、维修、复诊、照片和沟通资料，由有资质的专业机构和人员判断，不自行诊断、调试或归责。",
              "5. 突发听力下降、明显耳痛、耳内流液或持续眩晕应及时就医，紧急时联系急救。本工具不提供听力诊断、设备编程调试、耳模修改、拆机清洁、用药或居家处置指导。", "",
              "## 八、待办补正动作", "", "- 对机构扣款超过规则约定扣款的差额提交书面异议",
              "- 核对计费次数、已用次数、剩余次数、赠送次数、冻结和有效期", "- 核对左耳、右耳设备数量、分项价格、交付序列号和设备数量差额"]
    lines += ["- 补充%s" % name for name in result.get("缺失证据", [])]
    lines += ["- 按机构方案尚待退金额申请退款，并核对到账流水", "", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接验配机构、医疗平台、支付渠道或监管后台，不修改订单，不发起退款，不诊断听力状况，不判定助听效果或健康因果，不提供设备编程调试、耳模修改、拆机清洁、用药或居家处置指导。",
              "现金未退、报价测算、规则差额、页面差额、卡余额、旧机抵扣、设备数量和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、听力健康争议与安全异常分别处理。",
              "预约不反推到店，到店不反推听力检查，检查不反推试戴，试戴不反推验配确认，验配确认不反推定制或耳模制作，到货不反推交付，交付不反推调试、维修或复诊。",
              "本报告不诊断疾病、不鉴定医疗过错、不判断听力改善或因果关系、不承诺治疗效果或赔偿金额，不构成法律意见或专业医疗意见，不替代听力检测机构、医疗机构、律师、鉴定机构或有权机关。", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="助听器退订退款核查")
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
