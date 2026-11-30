#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""租车押金、预授权解冻与扣款订单核查。"""
import argparse
import json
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
    "公司": ("租车公司", "公司/平台", "租车公司/平台", "平台名称", "商家名称"),
    "订单号": ("订单号", "订单编号"),
    "取车时间": ("取车时间", "起租时间"),
    "还车时间": ("实际还车时间", "还车时间", "还车日期"),
    "押金类型": ("押金类型", "押金方式", "预授权类型"),
    "合同押金": ("合同押金", "约定押金", "押金标准"),
    "冻结金额": ("押金支付/冻结金额", "押金支付或冻结金额", "实际冻结金额", "冻结金额", "押金支付金额"),
    "扣款金额": ("押金扣款金额", "押金扣款", "扣款金额"),
    "扣款说明": ("扣款项目/说明", "扣款项目", "扣款说明", "扣款依据"),
    "已释放": ("已退/解冻金额", "已退金额", "已解冻金额", "已释放金额"),
    "承诺时间": ("承诺解冻/退款时间", "承诺解冻时间", "承诺退款时间", "应解冻时间", "应退款时间"),
    "实际处理时间": ("实际解冻/退款时间", "解冻时间", "退款到账时间"),
    "押金状态": ("押金状态", "解冻状态", "退款状态"),
    "问题描述": ("问题描述", "投诉内容"),
    "诉求": ("诉求", "要求"),
    "客服回复": ("客服回复", "平台答复"),
    "所在地": ("所在地", "省市"),
    "订单截图": ("订单截图", "订单详情截图"),
    "合同条款": ("合同/押金条款", "合同条款", "押金条款"),
    "交接单": ("取还车交接单", "交接单", "还车验车单"),
    "支付流水": ("支付/冻结流水", "支付流水", "冻结流水", "押金流水"),
    "扣款明细": ("扣款明细", "扣款凭证", "扣款流水"),
    "释放流水": ("退款/解冻流水", "退款流水", "解冻流水", "释放流水"),
}
CORE_FIELDS = ("问题描述", "取车时间", "押金类型", "冻结金额")
EVIDENCE_FIELDS = ("订单截图", "合同条款", "交接单", "支付流水", "扣款明细", "释放流水")
NEG_WORDS = ("否", "没有", "无", "未", "不")
POS_WORDS = ("是", "有", "已", "确认", "属实", "存在")
CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
             "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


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
    for key, value in fields.items():
        if norm(key) == norm(name):
            return value
    for alias in ALIASES.get(name, (name,)):
        for key, value in fields.items():
            if re.sub(r"^\d+[.、)]\s*", "", norm(key)) == norm(alias):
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
    try:
        return datetime(*[int(part or 0) for part in match.groups()])
    except ValueError:
        return None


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
            total += (number or 1) * {"十": 10, "百": 100, "千": 1000}[ch]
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
        suffix = text[match.end():]
        if "万" in suffix:
            number *= 10000
        elif "千" in suffix:
            number *= 1000
        return number
    if not any(word in text for word in ("元", "块", "角", "毛", "分")):
        return None
    cn = r"[一二两三四五六七八九十百千零〇\d]+"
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


def money(value):
    return "¥%.2f" % value


def fmt_dt(value):
    return value.strftime("%Y-%m-%d %H:%M") if value else "（未填或无效）"


def mask_id(value):
    text = norm(value)
    if not filled(text):
        return "（未填）"
    return text[:2] + "***" if len(text) <= 6 else text[:3] + "***" + text[-3:]


def deposit_kind(value):
    text = norm(value).lower()
    if any(word in text for word in ("信用卡", "预授权", "冻结", "额度", "花呗", "支付宝", "芝麻", "免押")):
        return "预授权/额度冻结"
    if any(word in text for word in ("现金", "转账", "微信", "银行卡", "借记卡", "储值卡", "实付")):
        return "实付押金"
    return "未明确"


def evidence_state(value):
    if norm(value) in ("不适用", "无需"):
        return None
    state = yesno(value)
    if state is False:
        return False
    return True if state is True or filled(value) else None


def empty_result(core_missing, invalid, notes):
    return {"结论": "待补正", "押金类型": "未明确", "核心信息缺失": core_missing,
            "无效字段": invalid, "合同押金": None, "冻结金额": None, "扣款金额": None,
            "已释放": 0.0, "应释放基数": None, "尚待处理": None, "正常项": notes,
            "风险提示": [], "重大问题": [], "证据状态": "待补正", "证据齐全": False,
            "取车时间": None, "还车时间": None, "承诺时间": None, "实际处理时间": None}


def analyze(fields):
    core_missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    pickup = parse_datetime(get_text(fields, "取车时间"))
    returned = parse_datetime(get_text(fields, "还车时间"))
    promised = parse_datetime(get_text(fields, "承诺时间"))
    processed = parse_datetime(get_text(fields, "实际处理时间"))
    contract = parse_money(get_text(fields, "合同押金"))
    frozen = parse_money(get_text(fields, "冻结金额"))
    deducted = parse_money(get_text(fields, "扣款金额"))
    released = parse_money(get_text(fields, "已释放"))
    if not filled(get_text(fields, "已释放")):
        released = 0.0
    invalid = []
    if filled(get_text(fields, "取车时间")) and pickup is None:
        invalid.append("取车时间")
    if filled(get_text(fields, "还车时间")) and returned is None:
        invalid.append("还车时间")
    if frozen is None or frozen < 0:
        invalid.append("押金支付/冻结金额")
    if deducted is not None and deducted < 0:
        invalid.append("押金扣款金额")
    if released is None or released < 0:
        invalid.append("已退/解冻金额")
    if contract is not None and contract < 0:
        invalid.append("合同押金")
    if pickup and returned and returned < pickup:
        invalid.append("还车时间早于取车时间")
    if core_missing or invalid:
        notes = []
        if core_missing:
            notes.append("核心字段缺失：" + "、".join(core_missing))
        if invalid:
            notes.append("无效字段：" + "、".join(invalid))
        return empty_result(core_missing, invalid, notes)

    kind = deposit_kind(get_text(fields, "押金类型"))
    normal, risks, critical = [], [], []
    if kind == "未明确":
        risks.append("押金类型不明确，需区分实付退款与预授权解冻")
    else:
        normal.append("押金类型：%s" % kind)
    base_amount = round(frozen - deducted, 2) if deducted is not None else None
    remaining = max(0.0, round(base_amount - released, 2)) if base_amount is not None else None
    at_least = max(0.0, round(frozen - released, 2)) if deducted is None else None
    if contract is not None:
        normal.append("合同押金 %s，实际支付或冻结 %s" % (money(contract), money(frozen)))
        if frozen > contract + 0.01:
            if remaining is not None and remaining > 0.01:
                critical.append("实际支付或冻结高于合同押金 %s，且尚有未处理金额" % money(frozen - contract))
            else:
                normal.append("曾出现超额冻结 %s，需保留解冻或退款流水" % money(frozen - contract))
        elif frozen < contract - 0.01:
            normal.append("实际支付或冻结低于合同押金，可能适用免押、优惠或分项冻结，需核对合同")
    else:
        risks.append("未填写合同押金，无法核对约定标准")
    if deducted is None:
        risks.append("未填写押金扣款金额，不能计算精确应释放基数")
        normal.append("尚待核实下限为 %s（未扣减未知项目）" % money(at_least))
    else:
        normal.append("已确认押金扣款 %s，应释放基数 %s" % (money(deducted), money(base_amount)))
        if deducted > frozen + 0.01:
            critical.append("押金扣款超过实际支付或冻结金额")
        if deducted > 0 and (not filled(get_text(fields, "扣款说明")) or not evidence_state(get_text(fields, "扣款明细"))):
            risks.append("存在押金扣款但项目说明或扣款明细不足")
    if base_amount is not None and released > base_amount + 0.01:
        risks.append("已退或已解冻金额大于应释放基数，需核对是否混入其他款项")
    if remaining is not None:
        normal.append("已退或已解冻 %s，尚待处理 %s" % (money(released), money(remaining)))
    else:
        normal.append("已退或已解冻 %s，精确尚待处理金额待扣款确认后计算" % money(released))
    if returned is None:
        risks.append("缺少实际还车时间，需补交接单确认押金处理起点")
    if filled(get_text(fields, "承诺时间")) and promised is None:
        risks.append("承诺解冻或退款时间格式无效")
    if remaining is not None and remaining > 0.01:
        if promised is None:
            risks.append("尚有未处理金额但未填写承诺处理时间")
        else:
            normal.append("承诺处理时间：%s" % fmt_dt(promised))
    status_text = norm(get_text(fields, "押金状态"))
    resolved_words = ("已退款", "已解冻", "已释放", "已处理", "处理完成")
    if any(word in status_text for word in resolved_words):
        if remaining is not None and remaining > 0.01:
            critical.append("订单状态写已处理，但金额仍显示尚待处理 %s" % money(remaining))
        else:
            normal.append("订单状态写已处理，仍需以退款或解冻流水核对")
    if processed and returned and processed < returned:
        risks.append("实际退款或解冻时间早于还车时间，需核对是否为其他订单")
    if kind == "预授权/额度冻结":
        normal.append("预授权按额度释放核算，不把冻结额度直接记为消费扣款")
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    if deducted == 0:
        evidence["扣款明细"] = None
    if released == 0:
        evidence["释放流水"] = None
    required_missing = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    required_unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None
                        and not (name == "扣款明细" and deducted == 0)
                        and not (name == "释放流水" and released == 0)]
    if required_missing:
        risks.append("关键证据缺失：" + "、".join(required_missing))
    if required_unknown:
        risks.append("关键证据状态待确认：" + "、".join(required_unknown))
    if released > 0 and evidence.get("释放流水") is not True:
        risks.append("已填报退款或解冻但缺少对应流水")
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写订单号，平台或银行可能无法定位交易")
    if filled(get_text(fields, "客服回复")) and any(word in norm(get_text(fields, "客服回复"))
                                                   for word in ("拒绝", "不退", "无法处理", "未回复")):
        risks.append("平台尚未解决或拒绝处理，保留工单号和完整回复")
    status = "不通过" if critical else ("有风险" if risks else "通过")
    return {"结论": status, "押金类型": kind, "核心信息缺失": [], "无效字段": [],
            "合同押金": contract, "冻结金额": frozen, "扣款金额": deducted, "已释放": released,
            "应释放基数": base_amount, "尚待处理": remaining, "正常项": normal,
            "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not required_missing and not required_unknown else "不足",
            "证据齐全": not required_missing and not required_unknown, "证据": evidence,
            "取车时间": pickup, "还车时间": returned, "承诺时间": promised,
            "实际处理时间": processed}


def check_overdue(result, base_date):
    remaining = result.get("尚待处理")
    promised = result.get("承诺时间")
    if remaining is None or remaining <= 0.01 or not promised:
        return
    if promised.date() < base_date:
        result["重大问题"].append("超过承诺处理日期仍有尚待处理 %s" % money(remaining))
        result["结论"] = "不通过"
    else:
        result["风险提示"].append("承诺处理日期尚未超过，尚待处理 %s；到期后再复核" % money(remaining))
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    kind = result.get("押金类型")
    unit_label = "尚待解冻/释放" if kind == "预授权/额度冻结" else "尚待退还"
    remaining = result.get("尚待处理")
    lines = ["# 租车押金退还与预授权解冻核查报告", "", "报告基准日：%s" % base_date.isoformat(), "",
             "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"],
             "- 押金类型：%s" % kind,
             "- 合同押金：%s" % (money(result["合同押金"]) if result.get("合同押金") is not None else "未填"),
             "- 实际支付或冻结：%s" % (money(result["冻结金额"]) if result.get("冻结金额") is not None else "无效"),
             "- 已确认押金扣款：%s" % (money(result["扣款金额"]) if result.get("扣款金额") is not None else "未填"),
             "- 已退或已解冻：%s" % money(result.get("已释放", 0)),
             "- 应释放基数：%s" % (money(result["应释放基数"]) if result.get("应释放基数") is not None else "待扣款确认"),
             "- %s：%s" % (unit_label, money(remaining) if remaining is not None else "无法精确计算"), ""]
    for item in result.get("正常项", []):
        lines.append("- %s" % item)
    for item in result.get("风险提示", []):
        lines.append("- 风险：%s" % item)
    for item in result.get("重大问题", []):
        lines.append("- 重大问题：%s" % item)
    lines += ["", "## 二、订单与时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 租车公司/平台 | %s |" % (get_text(fields, "公司") or "未填"),
              "| 订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号")),
              "| 取车时间 | %s |" % fmt_dt(result.get("取车时间")),
              "| 实际还车时间 | %s |" % fmt_dt(result.get("还车时间")),
              "| 承诺处理时间 | %s |" % fmt_dt(result.get("承诺时间")),
              "| 实际处理时间 | %s |" % fmt_dt(result.get("实际处理时间")), "",
              "## 三、押金类型与金额对照", "", "| 项目 | 金额 |", "| --- | --- |",
              "| 合同押金 | %s |" % (money(result["合同押金"]) if result.get("合同押金") is not None else "未填"),
              "| 实际支付或冻结 | %s |" % (money(result["冻结金额"]) if result.get("冻结金额") is not None else "无效"),
              "| 已确认押金扣款 | %s |" % (money(result["扣款金额"]) if result.get("扣款金额") is not None else "未填"),
              "| 应释放基数 | %s |" % (money(result["应释放基数"]) if result.get("应释放基数") is not None else "待扣款确认"),
              "| 已退或已解冻 | %s |" % money(result.get("已释放", 0)),
              "| 尚待处理 | %s |" % (money(remaining) if remaining is not None else "无法精确计算"), "",
              "预授权按额度释放核算；实付押金按退款到账核算，两类流水不能混用。",
              "", "## 四、扣款、期限与状态异常", ""]
    issues = result.get("重大问题", []) + result.get("风险提示", [])
    lines.extend("- %s" % item for item in issues)
    if not issues:
        lines.append("- 按已填信息未发现扣款、期限或状态矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        label = "已填" if state is True else ("不适用/无需" if state is None else "待补")
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, label))
    lines += ["", "截图保留订单号、时间、金额与完整上下文；原始凭证由用户自行保管。",
              "", "## 六、追讨金额与申诉文本", "",
              "本次填报%s：**%s**。" % (unit_label, money(remaining) if remaining is not None else "待核实"), "",
              "申诉文本：", "",
              "> 订单 %s 于 %s 取车、%s 还车，押金类型为%s，合同押金%s，实际支付或冻结%s，已确认扣款%s，已退或已解冻%s。请提供本单支付/冻结、扣款、退款/解冻三类流水及扣款依据，并按订单约定处理尚待金额%s。" %
              (mask_id(get_text(fields, "订单号")), fmt_dt(result.get("取车时间")), fmt_dt(result.get("还车时间")),
               kind, money(result["合同押金"]) if result.get("合同押金") is not None else "未填",
               money(result["冻结金额"]) if result.get("冻结金额") is not None else "未填",
               money(result["扣款金额"]) if result.get("扣款金额") is not None else "未填",
               money(result.get("已释放", 0)), money(remaining) if remaining is not None else "待核实"),
              "", "## 七、平台、支付机构与投诉路径", "",
              "1. 在租车订单详情提交押金核查申请，保存工单号。",
              "2. 预授权问题同步联系发卡行或支付机构，确认完成、撤销与额度释放状态。",
              "3. 未解决时通过全国12315平台或属地市场监管渠道投诉，附合同、交接单与资金流水。",
              "4. 涉嫌盗刷或伪造扣款时先联系支付机构止损并视情况报警；一般押金争议不当然等于诈骗。",
              "", "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if result.get("扣款金额") is None and not result.get("核心信息缺失"):
        actions.append("确认押金扣款金额与项目，无扣款应明确填0")
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        if state is False:
            actions.append("补充%s" % name)
    if remaining is not None and remaining > 0.01:
        actions.append("按尚待处理金额提交订单级申请，并核对退款或解冻到账")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告与原始流水，出现新扣款时按订单和交易号继续核查。")
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报流水核算，不连接租车平台或银行后台，不修改订单，不发起退款或解冻。",
              "预授权释放、退款及扣款以合同、订单流水和支付机构处理为准；超过承诺期限不当然产生法定赔偿。",
              "本报告不保证处理结果，不构成法律意见。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in ("取车时间", "还车时间", "承诺时间", "实际处理时间"):
        data[key] = fmt_dt(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="租车押金退还与预授权解冻核查")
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
    if fields:
        result = analyze(fields)
        check_overdue(result, base)
    else:
        result = empty_result(list(CORE_FIELDS), [], ["采集表不存在或未识别到字段"])
    content = json_output(result, base) if args.json else render_report(fields, result, base)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(content + ("\n" if not content.endswith("\n") else ""))
    else:
        print(content)
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
