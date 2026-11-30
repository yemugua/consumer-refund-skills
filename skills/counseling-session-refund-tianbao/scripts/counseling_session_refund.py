import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("首次评估费", "个体咨询费", "伴侣家庭咨询费", "团体咨询费", "心理测评费", "记录报告费", "转介服务费", "加时服务费")
EXTRA_COSTS = ("平台服务费", "改期费", "爽约费", "迟到费", "取消费", "材料费", "远程服务费", "代约服务费")
DATE_FIELDS = ("下单日", "预约日", "首次接触日", "首次评估日", "知情同意日", "首次咨询日", "加时日", "改期确认日", "爽约日", "迟到日", "复访日", "暂停转介日", "服务结束日", "取消申请日", "承诺退款日", "实际退款日")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "首次接触记录", "评估记录", "知情同意书", "咨询服务记录", "加时确认", "改期确认", "爽约记录", "迟到记录", "复访记录", "暂停转介记录", "结束确认", "服务时长记录", "测评购买记录", "套餐明细", "退费方案", "退款流水", "沟通记录", "收费明细", "平台规则", "转介记录")
NEG_WORDS = ("没有", "未", "无", "缺", "否", "不", "待", "未知")
ALIASES = {
    "机构": ("咨询机构", "心理咨询机构", "咨询中心", "咨询师", "平台", "商家", "服务商"),
    "订单号": ("咨询订单号", "套餐订单号"),
    "服务类型": ("项目名称", "咨询类型", "服务项目"),
    "订单状态": ("服务进度", "订单进度", "咨询进度"),
    "退订原因": ("退费原因", "取消原因", "争议原因"),
    "退费规则": ("心理咨询退费条款", "咨询退费条款", "退订条款", "退款条款原文", "取消条款", "退费规则（原文）"),
    "页面退货规则": ("退款规则原文", "页面退费规则"),
    "已付款": ("累计付款", "累计已付款", "实付金额", "已付款（累计）"),
    "已退款": ("退款金额", "已退咨询费"),
    "机构扣款": ("机构主张扣款", "商家扣款", "咨询机构扣款"),
    "规则扣款": ("约定扣款", "合同应扣", "规则约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额"),
    "定金已付": ("咨询定金", "已付定金", "订金已付", "预付款"),
    "卡面金额": ("会员卡金额", "咨询卡面值", "套餐卡面值"),
    "卡余额": ("咨询卡余额", "次卡余额", "会员卡余额"),
    "已用次数": ("已消费次数", "已使用次数", "已完成次数"),
    "剩余次数": ("剩余咨询次数", "剩余服务次数", "剩余分钟"),
    "计费数量": ("计价数量", "购买次数", "套餐次数", "购买分钟"),
    "计费单位": ("计价单位", "收费单位"),
    "计费单价": ("单次价格", "每分钟价格", "单价"),
    "首次评估费": ("初次评估费", "首次访谈费", "初诊评估费"),
    "个体咨询费": ("个人咨询费", "一对一咨询费", "单次咨询费"),
    "伴侣家庭咨询费": ("家庭咨询费", "伴侣咨询费", "婚姻咨询费"),
    "团体咨询费": ("小组咨询费", "团体辅导费"),
    "心理测评费": ("心理测量费", "测评费", "量表购买费"),
    "记录报告费": ("报告整理费", "记录整理费"),
    "转介服务费": ("转诊服务费", "转介费"),
    "加时服务费": ("加时费", "延长咨询费"),
    "平台服务费": ("平台费", "渠道费", "技术服务费"),
    "改期费": ("改约费", "预约改期费"),
    "爽约费": ("未到诊扣款", "缺席扣款"),
    "迟到费": ("迟到扣款", "超时等待费"),
    "取消费": ("取消手续费", "退订手续费"),
    "材料费": ("资料费", "教材费"),
    "远程服务费": ("视频服务费", "网络服务费"),
    "代约服务费": ("代预约费", "挂号协助费"),
    "首次接触记录": ("首次联络记录", "接入记录"),
    "评估记录": ("首次评估记录", "初访记录"),
    "咨询服务记录": ("咨询服务凭证", "咨询完成记录"),
    "服务时长记录": ("服务时长凭证", "计时记录"),
    "暂停转介记录": ("暂停记录", "暂停转介凭证"),
    "结束确认": ("服务结束确认", "结案确认"),
    "套餐明细": ("会员卡明细", "咨询次卡明细", "套餐规则"),
    "服务协议": ("咨询服务协议", "咨询购买协议", "服务合同"),
    "收费明细": ("扣款明细", "收费清单"),
    "转介记录": ("转介凭证", "危机转介记录"),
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
    for label, words in (("伴侣家庭咨询", ("伴侣", "家庭", "婚姻")), ("团体心理咨询", ("团体", "小组")),
                         ("心理评估与测评", ("评估", "测评", "量表", "测量")), ("网络心理咨询", ("网络", "视频", "线上", "远程")),
                         ("心理支持辅导", ("支持", "辅导", "陪伴")), ("心理咨询套餐", ("套餐", "次卡", "会员卡")),
                         ("个体心理咨询", ("个体", "一对一", "个人"))):
        if any(word in text for word in words):
            return label
    return "心理咨询/其他心理支持服务"


def order_state(value):
    text = norm(value)
    for label, words in (("已取消", ("取消", "退订")), ("已退款/待核对", ("已退款", "退款完成")), ("已结束/待核对", ("已结束", "结案", "服务结束")),
                         ("已暂停/待转介", ("暂停", "待转介")), ("已同意/待首次咨询", ("已同意", "待首次咨询", "待咨询")),
                         ("咨询进行中", ("进行中", "已首次咨询", "复访", "咨询中")), ("已评估/待同意", ("已评估", "待同意", "待授权")),
                         ("已首次接触/待评估", ("首次接触", "待评估", "初访")), ("已预约/待首次接触", ("预约", "待首次接触"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("收费", "加价", "额外", "重复扣", "套餐", "会员卡", "扣次")):
        return "收费争议/额外扣款"
    if any(word in text for word in ("爽约", "迟到", "改期", "预约取消", "取消")):
        return "预约取消/爽约"
    if any(word in text for word in ("咨询师变更", "更换", "暂停", "转介", "服务不符", "争议")):
        return "咨询师变更/服务争议"
    if any(word in text for word in ("健康", "安全", "就医", "不适", "担心")):
        return "健康或安全顾虑"
    if any(word in text for word in ("退订", "不要了", "退费")):
        return "取消退订/改期"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if "全退" in text or "全额退" in text:
        for label, words in (("首次咨询前全退", ("首次咨询前", "首次咨询开始前", "初诊前", "第一次咨询前")),
                             ("未使用全退", ("未使用", "使用前")), ("未开展全退", ("未开展", "开展前", "未开始"))):
            if any(word in text for word in words):
                return label
    if ("余额" in text or "剩余次数" in text or "剩余时长" in text) and any(word in text for word in ("卡", "次卡", "会员", "套餐")):
        return "会员卡余额退"
    for label, words in (("提前取消免费退", ("提前取消", "提前退", "24小时前", "24小时", "开始前取消", "免费退")),
                         ("爽约扣款", ("爽约", "未到", "缺席扣")),
                         ("按已发生费用结算", ("已发生费用", "实际发生费用", "实际费用", "已消费", "按进度")),
                         ("套餐到期结转", ("到期", "结转", "有效期")),
                         ("有条件/协商扣款", ("协商", "扣款", "违约金", "定金", "开始后不退", "手续费"))):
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


def evidence_state(value):
    text = norm(value)
    if not text or text in ("不适用", "无需"):
        return None
    return False if text.startswith("待") or any(word in text for word in NEG_WORDS) else True


def empty_result():
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确", "适用规则": [],
            "待补正": [], "重大问题": [], "风险": [], "日期": {}, "金额": {}, "费用": {}, "证据": {}}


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
    for name in ("已付款", "已退款", "定金已付", "机构扣款", "规则扣款", "页面显示应退", "卡面金额", "卡余额", "计费单价") + COST_FIELDS + EXTRA_COSTS:
        raw, value = get_text(fields, name), None
        uncertain = any(word in norm(raw) for word in ("未知", "待定"))
        if raw and not uncertain:
            value = parse_money(raw)
            if value is None or value < 0:
                invalid.append(name)
        amounts[name] = None if uncertain else value
    counts = {}
    for name in ("计费数量", "已用次数", "剩余次数", "赠送次数"):
        raw = get_text(fields, name)
        uncertain = any(word in norm(raw) for word in ("未知", "待定", "待核对"))
        value = parse_count(raw) if raw else None
        if raw and not uncertain and (value is None or value < 0):
            invalid.append(name)
        if raw and not uncertain and value is not None and norm(get_text(fields, "计费单位")) in ("次", "回") and not float(value).is_integer():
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
    unit = norm(get_text(fields, "计费单位"))
    if unit == "小时" and all(value is not None for value in (quantity, used, remaining)):
        quantity, used, remaining = quantity * 60, used * 60, remaining * 60
    count_gap = abs(round(quantity - used - remaining, 2)) if unit in ("次", "回") and all(value is not None for value in (quantity, used, remaining)) else None
    minute_gap = abs(round(quantity - used - remaining, 2)) if unit in ("分钟", "小时") and all(value is not None for value in (quantity, used, remaining)) else None
    estimate = round((quantity if unit not in ("分钟", "小时") else quantity / 60 if unit == "小时" else quantity) * amounts["计费单价"], 2) if quantity is not None and amounts["计费单价"] is not None else None
    cost_total = round(sum(amounts[name] or 0.0 for name in COST_FIELDS), 2)
    result["金额"] = {"已付款": paid, "已退款": refunded, "现金未退": unreturned, "定金已付": amounts["定金已付"], "机构扣款": claimed,
                      "规则扣款": amounts["规则扣款"], "按机构方案尚待退": pending, "页面显示应退": amounts["页面显示应退"],
                      "卡面金额": amounts["卡面金额"], "卡余额": amounts["卡余额"], "规则扣款差额": rule_gap,
                      "页面应退差额": display_gap, "扣款超费用参考": max(0.0, round(claimed - cost_total, 2)) if claimed is not None else None}
    result["费用"] = {name: amounts[name] for name in COST_FIELDS + EXTRA_COSTS}
    result["费用"].update({"八项费用参考合计": cost_total, "报价测算": estimate, "计费数量": quantity, "计费单价": amounts["计费单价"],
                           "已用次数": used, "剩余次数": remaining, "赠送次数": counts["赠送次数"], "次数差额": count_gap,
                           "时长差额": minute_gap, "计费单位": get_text(fields, "计费单位") or "未填"})
    result["日期"] = {name: value.isoformat() if value else None for name, value in dates.items()}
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
    if minute_gap:
        risks.append("时长台账与计费时长相差 %g 分钟，需核对加时、实际服务时长、赠送和有效期" % minute_gap)
    if amounts["定金已付"]:
        risks.append("定金属于累计已付款的组成部分，不额外加计")
    if amounts["卡余额"]:
        risks.append("卡余额不直接加计现金，需另按套餐明细核对退卡或结转规则")
    if counts["赠送次数"]:
        risks.append("赠送次数不自动折算现金，需核对套餐与有效期")
    for name in EXTRA_COSTS:
        if amounts[name]:
            risks.append("已填%s，需核对收费依据、实际服务、授权与扣款路径" % name)
    for name, date_name in (("首次评估费", "首次评估日"), ("个体咨询费", "首次咨询日"), ("伴侣家庭咨询费", "首次咨询日"),
                            ("团体咨询费", "首次咨询日"), ("心理测评费", "首次评估日"), ("记录报告费", "服务结束日"),
                            ("转介服务费", "暂停转介日"), ("加时服务费", "加时日"), ("改期费", "改期确认日"), ("爽约费", "爽约日"),
                            ("迟到费", "迟到日")):
        if amounts[name] and not dates[date_name]:
            risks.append("已填%s但无%s，需核对实际发生与套餐归属" % (name, date_name))
    if amounts["爽约费"] and not dates["爽约日"]:
        major.append("已填爽约费但无爽约日或爽约记录，需核对是否实际缺席及收费授权")
    nodes = {name: bool(dates[name]) for name in DATE_FIELDS if name not in ("下单日", "取消申请日", "承诺退款日", "实际退款日")}
    state = result["订单状态"]
    if state == "已首次接触/待评估":
        nodes["首次接触日"] = True
    elif state == "已评估/待同意":
        nodes["首次接触日"] = nodes["首次评估日"] = True
    elif state == "已同意/待首次咨询":
        nodes["首次接触日"] = nodes["首次评估日"] = nodes["知情同意日"] = True
    elif state == "咨询进行中":
        nodes["首次接触日"] = nodes["首次评估日"] = nodes["知情同意日"] = nodes["首次咨询日"] = True
    elif state == "已暂停/待转介":
        nodes["首次接触日"] = nodes["首次评估日"] = nodes["知情同意日"] = nodes["首次咨询日"] = nodes["暂停转介日"] = True
    elif state == "已结束/待核对":
        nodes["首次接触日"] = nodes["首次评估日"] = nodes["知情同意日"] = nodes["首次咨询日"] = nodes["服务结束日"] = True
    stages = {
        "首次咨询前全退": (nodes["首次咨询日"], "首次咨询前全退遇已首次咨询，需拆分评估、知情同意、首次咨询与未发生次数"),
        "未使用全退": (nodes["首次咨询日"] or (used or 0) > 0 or (remaining is not None and remaining < (quantity or 0)), "未使用全退遇已咨询、已用次数或剩余时长减少，需核对实际使用与服务事实"),
        "未开展全退": (any(nodes[name] for name in ("首次接触日", "首次评估日", "知情同意日", "首次咨询日")), "未开展全退遇已接触、评估、同意或咨询，需拆分已发生服务与未发生服务"),
        "提前取消免费退": (False, "提前取消免费退需核对取消时点、预约开始时间、改期与爽约规则"),
        "爽约扣款": (False, "爽约扣款需核对爽约记录、预约时间、提醒通知、改期和实际服务"),
        "会员卡余额退": (False, "会员卡余额退需核对套餐明细、有效期、冻结、赠送次数和退卡规则"),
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
    cancel = dates["取消申请日"]
    if "提前取消免费退" in rules and (amounts["取消费"] or amounts["爽约费"] or amounts["改期费"]) and not nodes["首次咨询日"]:
        major.append("提前取消免费退规则与已填取消费、爽约费或改期费存在冲突，需核对取消时点和收费授权")
    if "爽约扣款" in rules and amounts["爽约费"] and not nodes["爽约日"]:
        major.append("爽约扣款规则与已填爽约费缺少爽约事实，需核对预约、提醒和实际服务")
    if state == "已取消" and any(nodes.values()):
        risks.append("订单已取消但存在预约、接触、评估、同意、咨询或复访节点，需核对取消生效时间和追加授权")
    service_dates = [dates[name] for name in DATE_FIELDS if name not in ("下单日", "取消申请日", "承诺退款日", "实际退款日") and dates[name]]
    if cancel and service_dates and cancel > max(service_dates):
        risks.append("取消申请晚于全部已记录服务节点，需核对取消是否生效及追加授权")
    for before, after in (("预约日", "首次接触日"), ("首次接触日", "首次评估日"), ("首次评估日", "知情同意日"), ("知情同意日", "首次咨询日"),
                          ("首次咨询日", "复访日"), ("复访日", "服务结束日"), ("下单日", "预约日")):
        if dates[before] and dates[after] and dates[after] < dates[before]:
            major.append("日期矛盾：%s早于%s" % (after, before))
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    result["证据"] = evidence
    required = ["服务订单", "服务协议", "付款流水"]
    if unreturned > 0:
        required.append("退费方案")
    if refunded > 0:
        required.append("退款流水")
    for node_name, evidence_name in (("预约日", "预约记录"), ("首次接触日", "首次接触记录"), ("首次评估日", "评估记录"),
                                     ("知情同意日", "知情同意书"), ("首次咨询日", "咨询服务记录"), ("加时日", "加时确认"),
                                     ("改期确认日", "改期确认"), ("爽约日", "爽约记录"), ("迟到日", "迟到记录"),
                                     ("复访日", "复访记录"), ("暂停转介日", "暂停转介记录"), ("服务结束日", "结束确认")):
        if nodes[node_name]:
            required.append(evidence_name)
    if amounts["心理测评费"]:
        required.append("测评购买记录")
    if count_gap or minute_gap or amounts["卡余额"] or "会员卡余额退" in rules:
        required.extend(("套餐明细", "服务时长记录"))
    if claimed is not None:
        required.append("收费明细")
    if any(amounts[name] for name in EXTRA_COSTS):
        required.append("平台规则")
    if result["退订原因"] != "未明确":
        required.append("沟通记录")
    if result["退订原因"] == "健康或安全顾虑":
        risks.append("健康或安全顾虑只核对预约、服务、暂停转介和就医事实，不自行诊断、提供治疗方案或判断咨询效果；紧急危险时离开当前环境并及时联系急救或当地危机干预渠道")
        required.append("转介记录")
    missing = list(dict.fromkeys([name for name in required if evidence.get(name) is not True] + [name for name, status in evidence.items() if status is False]))
    result["缺失证据"] = missing
    if missing:
        risks.append("关键证据缺失或状态待确认：%s" % "、".join(missing))
    result["重大异常"] = major
    result["结论"] = "不通过" if major else ("有风险" if risks or missing else "通过")
    return result


def render_report(result, fields, base_date):
    amounts, fees, dates = result["金额"], result["费用"], result["日期"]
    for name in ("已付款", "已退款", "现金未退", "定金已付", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "卡面金额", "卡余额", "规则扣款差额", "页面应退差额", "扣款超费用参考"):
        amounts.setdefault(name, None)
    for name in COST_FIELDS + EXTRA_COSTS + ("八项费用参考合计", "报价测算", "计费数量", "计费单价", "已用次数", "剩余次数", "赠送次数", "次数差额", "时长差额"):
        fees.setdefault(name, None)
    for name in DATE_FIELDS:
        dates.setdefault(name, None)
    institution = get_text(fields, "机构") or "（未填机构）"
    rule_label = "；".join(result.get("适用规则") or [result["退费规则"]])
    lines = ["# 心理咨询退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"],
             "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % rule_label]
    for label, key in (("已付款", "已付款"), ("已退款", "已退款"), ("现金未退", "现金未退"), ("机构扣款", "机构扣款"), ("按机构方案尚待退", "按机构方案尚待退"), ("规则约定扣款", "规则扣款"), ("页面显示应退", "页面显示应退")):
        lines.append("- %s：%s" % (label, money(amounts[key])))
    for label, value in (("规则约定扣款差额", amounts["规则扣款差额"]), ("页面应退差额", amounts["页面应退差额"]),
                         ("八项费用参考合计", fees["八项费用参考合计"]), ("报价测算", fees["报价测算"]), ("卡余额", amounts["卡余额"])):
        lines.append("- %s：%s" % (label, money(value)))
    lines.append("- 次数差额：%s" % ("未计算" if fees["次数差额"] is None else "%g次" % fees["次数差额"]))
    lines.append("- 时长差额：%s" % ("未计算" if fees["时长差额"] is None else "%g分钟" % fees["时长差额"]))
    if fees["报价测算"] is not None:
        lines.append("- 计费数量 %g%s × 单价 %s = %s" % (fees["计费数量"], fees["计费单位"], money(fees["计费单价"]), money(fees["报价测算"])))
    lines += ["- 首次评估、个体咨询、伴侣家庭咨询、团体咨询、测评、报告、转介和加时分别核对；次数与时长分开，定金不重复加计，卡余额和赠送次数不直接折现",
              "- 八项费用参考合计不自动等于可扣款"]
    lines += ["- 重大问题：%s" % item for item in result.get("重大问题", [])]
    lines += ["- 风险：%s" % item for item in result.get("风险", [])]
    lines += ["", "## 二、订单与服务时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % institution,
              "| 订单号（脱敏） | %s |" % mask_order(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, dates[name] or "未填"))
    lines += ["", "预约不反推首次接触，首次接触不反推评估，评估不反推知情同意，知情同意不反推首次咨询；首次咨询不反推复访、暂停转介或服务结束。爽约、迟到和改期分别取证。", "",
              "## 三、付款、退款、卡余额与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |"]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退"):
        lines.append("| %s | %s |" % (label, money(amounts[label])))
    lines += ["", "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。定金不重复加计；卡余额和赠送次数不直接折现；按次计费与按分钟计费分开核对。", "",
              "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS + EXTRA_COSTS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与套餐归属 |" % (name, money(fees[name])))
    lines += ["| 报价测算 | %s | 数量乘单价仅作报价参考 |" % money(fees["报价测算"]),
              "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % money(fees["八项费用参考合计"]),
              "| 卡面金额 | %s | 核对有效期与退卡规则 |" % money(amounts["卡面金额"]), "| 卡余额 | %s | 不直接加计现金 |" % money(amounts["卡余额"]), "",
              "## 四、服务节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result["服务类型"], result["订单状态"]),
              "- 退订原因：%s；退费规则：%s" % (result["退订原因"], rule_label)]
    lines += ["- %s" % item for item in result.get("重大问题", []) + result.get("风险", [])]
    lines += ["", "全退规则须有完整原文；遇到已接触、评估、知情同意、咨询、复访或暂停转介事实只提示拆分，不直接认定全部扣款错误。爽约、迟到、改期和加时均须核对时间、记录、授权与套餐规则，不预设统一收费标准或咨询效果。", "",
              "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name, value in result["证据"].items():
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "不适用" if value is None else "已填" if value else "待补"))
    lines += ["", "保留原始服务订单、咨询服务协议、付款流水、预约、首次接触、评估、知情同意、咨询服务、加时、改期、爽约、迟到、复访、暂停转介、结束确认、服务时长、测评购买、套餐明细、退费方案、收费明细和退款凭证。",
              "姓名、电话、详细住址、咨询过程细节、个案笔记、诊断、量表结果和健康资料应按最小必要范围脱敏；本采集表不要求填写咨询细节，仅向处理费用争议的必要方提供交易与服务事实。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % money(amounts["按机构方案尚待退"]), "",
              "该金额不等于法定应退金额；八项费用、附加收费、卡余额、赠送次数、次数、时长与不同服务节点应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s办理%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，现金未退%s；机构扣款%s，按机构方案尚待退%s。请提供服务订单、咨询服务协议、付款流水、预约、首次接触、评估、知情同意、咨询、加时、改期、爽约、迟到、复访、暂停转介、结束确认、服务时长、套餐明细、收费明细和扣款依据，分别说明首次评估、个体咨询、伴侣家庭咨询、团体咨询、心理测评、记录报告、转介、加时及附加费用如何适用，并确认计费次数或时长、已用次数或时长、剩余次数或时长、赠送、有效期和退款到账日期。" % (institution, result["服务类型"], mask_order(get_text(fields, "订单号")), result["订单状态"], result["退订原因"], money(amounts["已付款"]), money(amounts["已退款"]), money(amounts["现金未退"]), money(amounts["机构扣款"]), money(amounts["按机构方案尚待退"])), "",
              "## 七、机构、平台与投诉路径", "",
              "1. 向咨询机构、咨询师或平台提交书面核查申请，要求列明预约、首次接触、评估、知情同意、咨询、加时、改期、爽约、迟到、复访、暂停转介、结束和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水；次卡或套餐应同时核对套餐明细、扣次或扣时、赠送和有效期。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；涉及医疗服务资质、诊疗活动或就医争议，可按当地规定向卫生健康行政部门反映，具体受理口径以当地规定为准。",
              "4. 服务争议只固定交易和服务事实，由具备相应资质的专业机构和人员判断；本工具不自行诊断、归责、承诺咨询效果或赔偿。",
              "5. 出现自伤、他伤或其他紧急危险信号时，不等待退款核查，应联系当地急救、危机干预渠道或可信任的现场人员，紧急时联系急救。本工具不提供心理治疗、用药或居家干预指导。", "",
              "## 八、待办补正动作", "", "- 对机构扣款超过规则约定扣款的差额提交书面异议",
              "- 核对计费次数或时长、已用、剩余、赠送、冻结和有效期", "- 核对爽约、迟到、改期、加时与取消费的记录、时间和授权"]
    lines += ["- 补充%s" % name for name in result.get("缺失证据", [])]
    lines += ["- 按机构方案尚待退金额申请退款，并核对到账流水", "", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接咨询机构、医疗平台、支付渠道或监管后台，不修改订单，不发起退款，不提供心理咨询、诊断、测评解释、治疗、用药或居家干预指导，不判断服务效果、安全状态或健康因果。",
              "现金未退、报价测算、规则差额、页面差额、卡余额、赠送次数、次数、时长和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、健康争议与安全异常分别处理。",
              "预约不反推首次接触，首次接触不反推评估，评估不反推知情同意，知情同意不反推首次咨询，首次咨询不反推复访、暂停转介或结束。",
              "不采集或输出咨询过程细节、个案笔记、诊断和量表结果；本报告不构成法律意见或专业医疗意见，不替代具备资质的专业人员、律师、鉴定机构或有权机关。", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="心理咨询退订退款核查")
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
