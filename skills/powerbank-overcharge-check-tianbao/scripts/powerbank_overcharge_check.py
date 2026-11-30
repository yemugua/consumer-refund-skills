#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""共享充电宝订单计费复算与退款材料整理。"""
import argparse
import json
import math
import os
import re
import sys
from datetime import date, datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

EMPTY_TOKENS = ("", "-", "--", "/", "|", "未知", "不详", "待填", "待补", "待确认",
                "不清楚", "不知道", "没填", "未填写", "空", "暂无", "n/a", "na",
                "null", "none", "？", "?")
ALIASES = {
    "品牌": ("品牌", "品牌/平台", "平台名称", "共享充电宝品牌", "商家名称"),
    "订单号": ("订单号", "订单编号"),
    "借用地点": ("借用地点", "柜机地点", "地点"),
    "借用时间": ("借用时间", "借出时间", "开始时间"),
    "归还时间": ("实际归还时间", "归还时间", "还机时间"),
    "扣费时间": ("扣费时间", "支付时间"),
    "实际扣费": ("实际扣费", "扣费金额", "实扣金额"),
    "已退金额": ("已退金额", "退款到账金额", "已退款金额"),
    "免费时长": ("免费时长", "免费分钟", "前免费时长"),
    "基础价": ("基础价", "起步价", "基础计费"),
    "计费周期": ("计费周期", "收费周期"),
    "超时单价": ("超时单价", "计费单价", "周期单价"),
    "封顶价": ("24小时封顶", "24小时封顶价", "单日封顶", "每日封顶", "封顶价"),
    "页面规则": ("页面计费规则", "借用页面计费规则", "计费规则", "页面显示"),
    "免密支付": ("免密支付", "自动扣费", "自动续费"),
    "订单状态": ("订单状态", "归还状态"),
    "异常情况": ("异常情况", "异常描述"),
    "客服回复": ("平台客服回复", "客服回复", "平台答复"),
    "问题描述": ("问题描述", "投诉内容"),
    "诉求": ("诉求", "要求"),
    "订单截图": ("订单截图", "订单详情截图"),
    "归还记录": ("归还记录", "归还截图"),
    "扣费凭证": ("扣费凭证", "支付流水", "扣费流水"),
    "规则截图": ("计费规则截图", "规则截图", "页面规则截图"),
    "退款流水": ("退款流水", "退款凭证"),
    "所在地": ("所在地", "省市"),
}
CORE_FIELDS = ("问题描述", "借用时间", "实际扣费")
EVIDENCE_FIELDS = ("订单截图", "归还记录", "扣费凭证", "规则截图")
NEG_WORDS = ("否", "没有", "无", "未", "不", "否认", "不知情")
POS_WORDS = ("是", "有", "已", "开通", "承认", "确认", "属实", "存在")


def norm(value):
    return re.sub(r"\s+", "", str(value or ""))


def filled(value):
    return norm(value).lower() not in EMPTY_TOKENS


def yesno(value):
    if not filled(value):
        return None
    text = norm(value)
    if any(word in text for word in NEG_WORDS):
        return False
    if any(word in text for word in POS_WORDS):
        return True
    return None


def parse_input(path):
    fields = {}
    if not os.path.isfile(path):
        return fields
    with open(path, "r", encoding="utf-8-sig", errors="replace") as handle:
        for line in handle:
            text = line.strip()
            if not text:
                continue
            if text.startswith("|") and text.endswith("|"):
                cells = [cell.strip() for cell in text.strip("|").split("|")]
                if len(cells) >= 2 and not all(set(norm(cell)) <= set("-: ") for cell in cells):
                    fields.setdefault(cells[0], cells[1])
                continue
            match = re.match(r"^[-*]?\s*([^:：]+)[:：]\s*(.*)$", text)
            if match:
                fields.setdefault(match.group(1).strip(), match.group(2).strip())
    return fields


def get_text(fields, name):
    target = norm(name)
    for key, value in fields.items():
        if norm(key) == target:
            return value
    for alias in ALIASES.get(name, (name,)):
        for key, value in fields.items():
            clean = re.sub(r"^\d+[.、)]\s*", "", norm(key))
            if clean == norm(alias):
                return value
    return ""


def parse_date(value):
    text = norm(value).replace("年", "-").replace("月", "-").replace("日", "")
    text = text.replace("/", "-").replace(".", "-")
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if not match:
        return None
    try:
        return date(*[int(part) for part in match.groups()])
    except ValueError:
        return None


def parse_datetime(value):
    text = str(value or "").strip()
    text = re.sub(r"日\s*(?=\d)", "日 ", text)
    text = text.replace("年", "-").replace("月", "-").replace("日", "")
    text = text.replace("/", "-").replace(".", "-")
    text = text.replace("时", ":").replace("点", ":")
    text = re.sub(r"分(?=\d)", ":", text).replace("分", "").replace("秒", "")
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})[ T](\d{1,2}):(\d{1,2})(?::(\d{1,2}))?", text)
    if not match:
        return None
    parts = [int(part or 0) for part in match.groups()]
    try:
        return datetime(*parts)
    except ValueError:
        return None


def fmt_dt(value):
    return value.strftime("%Y-%m-%d %H:%M") if value else "（未填或无效）"


CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def cn_int(text):
    if not text:
        return 0
    if text.isdigit():
        return int(text)
    if not all(ch in CN_DIGITS or ch in "十百千" for ch in text):
        raise ValueError(text)
    total = number = 0
    for ch in text:
        if ch in CN_DIGITS:
            number = CN_DIGITS[ch]
        else:
            unit = {"十": 10, "百": 100, "千": 1000}[ch]
            total += (number or 1) * unit
            number = 0
    return total + number


def parse_money(value):
    if value is None or filled(value) is False:
        return None
    text = str(value).strip().replace(",", "").replace("，", "")
    numeric_parts = re.fullmatch(r"(-?\d+(?:\.\d+)?)元(?:(\d)角?)?(?:(\d)分)?", text)
    if numeric_parts:
        return float(numeric_parts.group(1)) + int(numeric_parts.group(2) or 0) / 10 + int(numeric_parts.group(3) or 0) / 100
    match = re.search(r"(-?\d+(?:\.\d+)?)", text)
    if match:
        number = float(match.group(1))
        if "万" in text[match.end():]:
            number *= 10000
        return number
    if not any(word in text for word in ("元", "块", "角", "毛", "分")):
        return None
    cn = r"[一二两三四五六七八九十百千零〇\d]+"
    yuan_match = re.search(r"(%s)(?:元|块)" % cn, text)
    jiao_match = re.search(r"(%s)(?:角|毛)" % cn, text)
    fen_match = re.search(r"(%s)分" % cn, text)
    yuan = cn_int(yuan_match.group(1)) if yuan_match else 0
    jiao = 0.0
    fen = cn_int(fen_match.group(1)) / 100 if fen_match else 0.0
    if jiao_match:
        jiao = cn_int(jiao_match.group(1)) / 10
    elif yuan_match:
        tail = re.search(r"(?:元|块)(%s)$" % cn, text)
        if tail and tail.group(1):
            jiao = cn_int(tail.group(1)) / 10
    else:
        clean = re.sub(r"[人民币¥￥]", "", text)
        clean = re.sub(r"(?:角|毛|分).*$", "", clean)
        implicit = re.fullmatch(r"(%s)([一二两三四五六七八九零〇])" % cn, clean)
        if implicit:
            yuan = cn_int(implicit.group(1))
            jiao = cn_int(implicit.group(2)) / 10
    return round(yuan + jiao + fen, 2)


def parse_minutes(value):
    if value is None:
        return None
    text = str(value).strip().replace(",", "").replace("，", "")
    if filled(value) is False:
        return None
    match = re.search(r"(-?\d+(?:\.\d+)?)", text)
    if match:
        number = float(match.group(1))
        if "天" in text:
            number *= 1440
        elif "小时" in text or "时" in text:
            number *= 60
        return number
    if "半小时" in text:
        return 30.0
    if "一小时" in text or "一个钟头" in text:
        return 60.0
    if "一刻钟" in text:
        return 15.0
    match = re.fullmatch(r"([零〇一二两三四五六七八九十百千]+)(分钟|小时|天)", text)
    if match:
        number = cn_int(match.group(1))
        if match.group(2) == "小时":
            number *= 60
        elif match.group(2) == "天":
            number *= 1440
        return float(number)
    return None


def money(value):
    return "¥%.2f" % value


def mask_id(value):
    text = norm(value)
    if not filled(text):
        return "（未填）"
    if len(text) <= 6:
        return text[:2] + "***"
    return text[:3] + "***" + text[-3:]


def infer_rate(fields):
    raw = get_text(fields, "超时单价")
    match = re.search(r"(-?\d+(?:\.\d+)?)\s*元?\s*/\s*(?:(\d+(?:\.\d+)?)\s*)?(分钟|小时|天)", raw)
    if not match:
        return
    if not filled(get_text(fields, "计费周期")):
        fields["计费周期"] = (match.group(2) or "1") + match.group(3)
    if not filled(get_text(fields, "超时单价")):
        fields["超时单价"] = match.group(1)


def partial_fee(minutes, free, base, period, unit):
    if minutes <= free:
        return 0.0
    periods = math.ceil((minutes - free) / period - 1e-10)
    return base + periods * unit


def calculate_expected(minutes, free, base, period, unit, cap):
    if None in (minutes, free, base, period, unit):
        return None
    if period <= 0 or minutes < 0 or min(free, base, unit) < 0:
        return None
    first = partial_fee(min(minutes, 1440), free, base, period, unit)
    if cap is not None and cap < 0:
        return None
    if cap is not None:
        first = min(first, cap)
    expected = first
    remaining = max(0, minutes - 1440)
    if cap is None:
        if remaining > 0:
            expected += partial_fee(remaining, 0, base, period, unit)
    else:
        full_days = int(remaining // 1440)
        expected += full_days * min(partial_fee(1440, 0, base, period, unit), cap)
        tail = remaining - full_days * 1440
        if tail > 0:
            expected += min(partial_fee(tail, 0, base, period, unit), cap)
    return round(expected + 1e-9, 2)


def evidence_state(value):
    state = yesno(value)
    if state is True or (state is None and filled(value)):
        return True
    return False


def analyze(fields):
    infer_rate(fields)
    core_missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    start = parse_datetime(get_text(fields, "借用时间"))
    end = parse_datetime(get_text(fields, "归还时间"))
    charge_time = parse_datetime(get_text(fields, "扣费时间"))
    actual = parse_money(get_text(fields, "实际扣费"))
    refunded = parse_money(get_text(fields, "已退金额"))
    if not filled(get_text(fields, "已退金额")):
        refunded = 0.0
    invalid = []
    if filled(get_text(fields, "借用时间")) and start is None:
        invalid.append("借用时间")
    if filled(get_text(fields, "归还时间")) and end is None:
        invalid.append("归还时间")
    if filled(get_text(fields, "扣费时间")) and charge_time is None:
        invalid.append("扣费时间")
    if actual is None or actual < 0:
        invalid.append("实际扣费")
    if refunded is None or refunded < 0:
        invalid.append("已退金额")
    if start and end and end < start:
        invalid.append("归还时间早于借用时间")
    if core_missing or invalid:
        status = "待补正"
        notes = []
        if core_missing:
            notes.append("核心字段缺失：" + "、".join(core_missing))
        if invalid:
            notes.append("无效字段：" + "、".join(invalid))
        return {"结论": status, "计费状态": "待补正", "证据状态": "待补正",
                "核心信息缺失": core_missing, "无效字段": invalid, "多收金额": 0.0,
                "已退金额": refunded or 0.0, "尚可追讨": 0.0, "正常项": notes,
                "风险提示": [], "重大问题": [], "实收": actual, "应收": None,
                "借用分钟": None, "归还时间": end, "扣费时间": charge_time,
                "证据齐全": False}

    minutes = (end - start).total_seconds() / 60 if end else None
    free = parse_minutes(get_text(fields, "免费时长"))
    base = parse_money(get_text(fields, "基础价"))
    period = parse_minutes(get_text(fields, "计费周期"))
    unit = parse_money(get_text(fields, "超时单价"))
    cap = parse_money(get_text(fields, "封顶价"))
    expected = calculate_expected(minutes, free, base, period, unit, cap) if minutes is not None else None
    overcharge = max(0.0, round(actual - expected, 2)) if expected is not None else 0.0
    if expected is None and cap is not None and cap >= 0 and minutes is not None:
        if minutes <= 1440 and actual > cap + 0.01:
            overcharge = round(actual - cap, 2)
        elif minutes > 1440 and actual > math.floor(minutes / 1440) * cap + 0.01:
            overcharge = round(actual - math.floor(minutes / 1440) * cap, 2)
    payable = max(0.0, round(overcharge - refunded, 2))
    normal, risks, critical = [], [], []
    if expected is not None:
        normal.append("按已填规则复算应收 %s，实际扣费 %s" % (money(expected), money(actual)))
        if actual < expected - 0.01:
            normal.append("实扣低于复算金额，未发现按本组参数计算的多收")
    elif overcharge > 0.01:
        normal.append("仅按已填封顶价作下限比较，多收至少 %s" % money(overcharge))
    else:
        risks.append("计费规则不完整，不能完成精确复算")
    if cap is not None and cap < 0:
        risks.append("封顶价为负数或格式无效")
    if cap is not None and expected is not None and minutes > 1440:
        normal.append("跨日订单按首个24小时加后续完整24小时和尾段复算")
    if payable > 0.01:
        critical.append("多收 %s，已退 %s，尚可追讨 %s" %
                        (money(overcharge), money(refunded), money(payable)))
    elif overcharge > 0.01:
        normal.append("曾多收 %s，填报已退 %s；需核对退款是否真实到账" %
                      (money(overcharge), money(refunded)))
    if refunded > overcharge + 0.01:
        risks.append("已退金额大于本次复算多收金额，需核对是否含其他订单退款")
    if minutes is None:
        risks.append("缺少实际归还时间，无法锁定计费终点")
    if charge_time and end and charge_time > end.replace(second=0, microsecond=0):
        risks.append("扣费时间晚于归还时间，需核对订单是否延迟结算或仍在计费")
    blob = norm(get_text(fields, "异常情况")) + norm(get_text(fields, "问题描述"))
    if "重复" in blob and ("扣" in blob or "收费" in blob):
        risks.append("涉及重复扣费：逐笔列出交易号、金额和时间，避免只提交合计")
    if any(word in blob for word in ("无法归还", "未结束", "还在计费", "柜机满", "未关订单")):
        risks.append("归还或订单状态异常：优先固定柜机提示和订单状态变更记录")
    if yesno(get_text(fields, "免密支付")) is True:
        normal.append("已开通免密支付或自动扣费，保存代扣协议并核对交易主体")
    if not filled(get_text(fields, "页面规则")) or not filled(get_text(fields, "规则截图")):
        risks.append("本单页面计费规则或规则截图不足，不能跨门店套用标准")
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    missing_evidence = [name for name, present in evidence.items() if not present]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if refunded > 0 and not evidence_state(get_text(fields, "退款流水")):
        risks.append("已填报退款但缺少退款流水，需核对是否真实到账")
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写订单号，平台可能无法定位交易")
    if filled(get_text(fields, "客服回复")) and any(word in norm(get_text(fields, "客服回复"))
                                                   for word in ("拒绝", "不退", "无法处理", "未回复")):
        risks.append("平台尚未解决或拒绝处理，保留工单号和完整回复")
    status = "不通过" if critical else ("有风险" if risks else "通过")
    return {"结论": status, "计费状态": status, "证据状态": "齐全" if not missing_evidence else "不足",
            "核心信息缺失": [], "无效字段": [], "多收金额": overcharge, "已退金额": refunded,
            "尚可追讨": payable, "正常项": normal, "风险提示": risks, "重大问题": critical,
            "实收": actual, "应收": expected, "借用分钟": minutes, "归还时间": end,
            "扣费时间": charge_time, "证据齐全": not missing_evidence, "证据": evidence}


def render_report(fields, result, base_date):
    start = parse_datetime(get_text(fields, "借用时间"))
    expected = result.get("应收")
    minutes = result.get("借用分钟")
    lines = ["# 共享充电宝乱扣费核查报告", "", "报告基准日：%s" % base_date.isoformat(), "",
             "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"],
             "- 计费状态：%s" % result["计费状态"], "- 证据状态：%s" % result["证据状态"],
             "- 实际扣费：%s" % money(result.get("实收") or 0),
             "- 按已填规则应收：%s" % (money(expected) if expected is not None else "无法复算"),
             "- 多收金额：%s" % money(result.get("多收金额", 0)),
             "- 已退金额：%s" % money(result.get("已退金额", 0)),
             "- 尚可追讨：%s" % money(result.get("尚可追讨", 0)), ""]
    for item in result.get("正常项", []):
        lines.append("- %s" % item)
    for item in result.get("风险提示", []):
        lines.append("- 风险：%s" % item)
    for item in result.get("重大问题", []):
        lines.append("- 重大问题：%s" % item)
    lines += ["", "## 二、订单与时间线", "",
              "| 项目 | 内容 |", "| --- | --- |",
              "| 品牌/平台 | %s |" % (get_text(fields, "品牌") or "未填"),
              "| 订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号")),
              "| 借用时间 | %s |" % fmt_dt(start),
              "| 实际归还时间 | %s |" % fmt_dt(result.get("归还时间")),
              "| 扣费时间 | %s |" % fmt_dt(result.get("扣费时间")),
              "| 实际借用时长 | %s |" % (("%.0f分钟" % minutes) if minutes is not None else "无法计算"),
              "", "## 三、计费规则复算", "",
              "| 规则 | 本单填报 |", "| --- | --- |"]
    for label, name in (("免费时长", "免费时长"), ("基础价", "基础价"), ("计费周期", "计费周期"),
                        ("超时单价", "超时单价"), ("24小时封顶价", "封顶价")):
        lines.append("| %s | %s |" % (label, get_text(fields, name) or "未填"))
    lines += ["", "复算口径：超过免费时长后按周期向上取整；跨日订单每个24小时受本单封顶价约束。"]
    if expected is None:
        lines.append("当前规则不完整或缺少实际归还时间，只形成封顶下限比较或补证提示。")
    else:
        lines.append("按本组已填参数复算，应收 %s；与实扣差额为 %s。" %
                     (money(expected), money(result.get("多收金额", 0))))
    lines += ["", "## 四、封顶与异常扣费", ""]
    issues = result.get("重大问题", []) + result.get("风险提示", [])
    lines.extend("- %s" % item for item in issues)
    if not issues:
        lines.append("- 按已填信息未发现封顶超收或订单异常。")
    lines += ["", "## 五、证据清单与固定", "",
              "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        present = evidence.get(name, False)
        lines.append("| %s | %s | %s |" % (name, "已填" if present else "待补",
                                           "保留原件与完整上下文" if present else "补充订单对应截图或流水"))
    refund_evidence = "已填" if evidence_state(get_text(fields, "退款流水")) else ("待补" if result.get("已退金额", 0) > 0 else "未填报退款")
    lines += ["| 退款流水 | %s | 已退金额需以到账流水为准 |" % refund_evidence,
              "", "截图应保留订单号、时间、金额和页面上下文；原始凭证由用户自行保管。",
              "", "## 六、退款金额与追讨", "",
              "本次填报尚可追讨：**%s**。" % money(result.get("尚可追讨", 0)), "",
              "客服申诉文本：", "",
              "> 订单 %s 于 %s 借用、%s 归还。借用页面规则为 %s；实际扣费 %s，按该单规则复算应收 %s。请说明本单计费明细，并退还差额 %s。若已退款，请提供退款交易号与到账时间。" %
              (mask_id(get_text(fields, "订单号")), fmt_dt(start), fmt_dt(result.get("归还时间")),
               get_text(fields, "页面规则") or "见附件截图", money(result.get("实收") or 0),
               money(expected) if expected is not None else "待平台说明", money(result.get("尚可追讨", 0))),
              "", "## 七、平台与投诉路径", "",
              "1. 在订单详情提交退款申请，保存工单号。",
              "2. 未解决时通过微信、支付宝等支付渠道对应订单发起交易咨询或争议。",
              "3. 通过全国12315平台或属地市场监管渠道投诉，附订单、规则、流水与沟通记录。",
              "4. 怀疑盗刷时先关闭免密支付或代扣协议并联系支付机构；一般计费争议不当然等于诈骗。",
              "", "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if expected is None and not result.get("核心信息缺失"):
        actions.append("补齐免费时长、基础价、计费周期、超时单价和实际归还时间后再精确复算")
    for name in EVIDENCE_FIELDS:
        if not evidence.get(name, False):
            actions.append("补充%s" % name)
    if result.get("尚可追讨", 0) > 0.01:
        actions.append("按尚可追讨金额提交订单级退款申请，并核对退款到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存本报告及原始凭证，后续如出现新扣费继续按订单分别核查。")
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报规则复算，不连接平台后台，不修改订单，不发起退款；页面封顶价是本单交易规则，不当然等于法定赔偿标准。",
              "退款申请不保证成功，最终以本单规则、平台账单和支付机构或监管部门处理为准；本报告不构成法律意见。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in ("归还时间", "扣费时间"):
        data[key] = fmt_dt(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="共享充电宝乱扣费核查与退款追讨")
    parser.add_argument("input", help="信息采集表 Markdown 路径")
    parser.add_argument("--base", default=date.today().isoformat(), help="报告基准日 YYYY-MM-DD")
    parser.add_argument("--out", help="报告输出路径")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args()
    base = parse_date(args.base)
    if base is None:
        error = "基准日期无效，应为 YYYY-MM-DD"
        if args.json:
            error = json.dumps({"错误": error}, ensure_ascii=False)
        print(error)
        return 2
    fields = parse_input(args.input)
    if not fields:
        result = {"结论": "待补正", "计费状态": "待补正", "证据状态": "待补正",
                  "核心信息缺失": list(CORE_FIELDS), "无效字段": [], "多收金额": 0.0,
                  "已退金额": 0.0, "尚可追讨": 0.0, "正常项": ["采集表不存在或未识别到字段"],
                  "风险提示": [], "重大问题": [], "实收": None, "应收": None,
                  "借用分钟": None, "归还时间": None, "扣费时间": None, "证据齐全": False}
    else:
        result = analyze(fields)
    content = json_output(result, base) if args.json else render_report(fields, result, base)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(content + ("\n" if not content.endswith("\n") else ""))
    else:
        print(content)
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
