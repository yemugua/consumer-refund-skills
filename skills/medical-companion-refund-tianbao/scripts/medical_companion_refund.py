import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("陪诊机构", "服务平台", "商家", "陪诊公司"), "订单号": ("服务订单号", "合同号", "订单编号"),
    "服务类型": ("陪诊类型", "服务项目", "预约类型"), "订单状态": ("服务状态", "预约状态", "进度"),
    "退订原因": ("取消原因", "退款原因", "争议原因"), "退费规则": ("陪诊退订规则", "退款条款", "取消规则"),
    "已付款": ("已付陪诊费", "实付金额", "累计付款"), "已退款": ("已退陪诊费", "退款金额"),
    "机构扣款": ("机构主张扣款", "平台扣款", "商家扣款"), "规则扣款": ("规则约定扣款", "合同应扣", "约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额", "结算单显示应退"),
    "陪诊服务费已发生": ("已发生服务费", "陪诊服务费", "服务费"), "交通费已发生": ("已发生交通费", "交通费", "垫付交通费"),
    "改期费": ("改期费用", "变更费用"), "平台手续费": ("平台服务费", "退款手续费"),
    "下单日": ("预约日", "订单创建日"), "预约服务日": ("服务日期", "预约就诊日", "约定服务日"),
    "改期后服务日": ("变更服务日", "新预约日"), "服务完成日": ("完成服务日", "实际服务日"),
    "取消申请日": ("申请退订日", "取消订单日"), "承诺退款日": ("承诺退款日期", "预计退款日"),
    "实际退款日": ("退款到账日", "退款日期"), "问题描述": ("问题", "争议描述"),
    "服务订单": ("订单截图", "下单记录"), "陪诊服务合同": ("服务协议", "陪诊协议", "服务合同"),
    "预约记录": ("医院预约记录", "挂号记录"), "改派记录": ("改期记录", "更换陪诊员记录", "变更记录"),
    "服务记录": ("陪诊记录", "服务完成凭证"), "退订方案": ("退款方案", "取消结算单"),
    "退款流水": ("退款凭证", "退款到账流水"), "沟通记录": ("客服回复", "协商记录"),
}
CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "陪诊服务费已发生",
                "交通费已发生", "改期费", "平台手续费")
EVIDENCE_FIELDS = ("服务订单", "陪诊服务合同", "预约记录", "改派记录", "服务记录", "退订方案", "退款流水", "沟通记录")
DATE_FIELDS = ("下单日", "预约服务日", "改期后服务日", "服务完成日", "取消申请日", "承诺退款日", "实际退款日")
EMPTY_TOKENS = ("", "待填", "待补充", "待确认", "未填", "暂无", "无", "没有", "不适用", "无需", "-", "—", "n/a", "na")
NEG_WORDS = ("否", "没有", "无", "未", "不")
POS_WORDS = ("是", "有", "已", "确认", "属实", "存在")


def norm(value):
    return re.sub(r"\s+", "", "" if value is None else str(value))


def filled(value):
    return norm(value).lower() not in EMPTY_TOKENS


def get_text(fields, name):
    for key, value in fields.items():
        if norm(key) == norm(name):
            return value
    for alias in ALIASES.get(name, (name,)):
        for key, value in fields.items():
            if re.sub(r"^\d+[.、)]\s*", "", norm(key)) == norm(alias):
                return value
    return ""


def parse_input(path):
    fields = {}
    if not os.path.isfile(path):
        return fields
    with open(path, "r", encoding="utf-8-sig", errors="replace") as handle:
        for line in handle:
            text = line.strip()
            if text.startswith("|") and text.endswith("|"):
                cells = [cell.strip() for cell in text.strip("|").split("|")]
                if len(cells) >= 2 and not all(set(norm(cell)) <= set("-: ") for cell in cells):
                    fields.setdefault(cells[0], cells[1])
                continue
            match = re.match(r"^[-*]?\s*([^:：]+)[:：]\s*(.*)$", text)
            if match:
                fields.setdefault(match.group(1).strip(), match.group(2).strip())
    return fields


def cn_int(text):
    if not text:
        return 0
    if text.isdigit():
        return int(text)
    if "亿" in text:
        left, right = text.split("亿", 1)
        return cn_int(left) * 100000000 + cn_int(right)
    if "万" in text:
        left, right = text.split("万", 1)
        tail = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
                "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}.get(right, 0) * 1000 if len(right) == 1 else cn_int(right)
        return cn_int(left) * 10000 + tail
    digits = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    if not all(ch in digits or ch in "十百千" for ch in text):
        return 0
    total = number = 0
    for ch in text:
        if ch in digits:
            number = digits[ch]
        else:
            total += (number or 1) * {"十": 10, "百": 100, "千": 1000}[ch]
            number = 0
    return total + number


def parse_money(value):
    if value is None or not filled(value):
        return None
    text = str(value).strip().replace(",", "").replace("，", "")
    cn = r"[一二两三四五六七八九十百千万亿零〇\d]+"
    if re.fullmatch(cn, text) and ("万" in text or "亿" in text):
        return float(cn_int(text))
    match = re.fullmatch(r"(-?\d+(?:\.\d+)?)元(?:(\d)角?)?(?:(\d)分)?", text)
    if match:
        return float(match.group(1)) + int(match.group(2) or 0) / 10 + int(match.group(3) or 0) / 100
    match = re.search(r"(-?\d+(?:\.\d+)?)", text)
    if match:
        number = float(match.group(1))
        suffix = text[match.end():]
        return number * 10000 if "万" in suffix else (number * 1000 if "千" in suffix else number)
    if not any(word in text for word in ("元", "块", "角", "毛", "分")):
        return None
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


def parse_date(value):
    text = norm(value).replace("年", "-").replace("月", "-").replace("日", "").replace("/", "-").replace(".", "-")
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if not match:
        return None
    try:
        return date(*[int(part) for part in match.groups()])
    except ValueError:
        return None


def money(value):
    return "¥%.2f" % value


def fmt_date(value):
    return value.isoformat() if value else "（未填）"


def mask_id(value):
    text = norm(value)
    return text[:3] + "***" + text[-3:] if len(text) > 8 else (text[:2] + "***" if text else "（未填）")


def service_kind(value):
    text = norm(value)
    if any(word in text for word in ("产检", "孕期")):
        return "产检陪诊"
    if any(word in text for word in ("异地", "跨城", "转诊")):
        return "异地就医陪诊"
    if any(word in text for word in ("老人", "高龄", "父母")):
        return "老人陪诊"
    if any(word in text for word in ("院内", "门诊", "陪诊", "就医")):
        return "院内陪诊"
    return "未明确"


def order_state(value):
    text = norm(value)
    if any(word in text for word in ("已完成", "已完成服务", "服务完成")):
        return "已完成"
    if "服务中" in text:
        return "服务中"
    if any(word in text for word in ("已改期", "已变更", "改期中")):
        return "已改期"
    if "取消" in text or "退订" in text:
        return "已取消"
    if any(word in text for word in ("已预约", "待服务", "待就诊", "已下单")):
        return "已预约/待服务"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    for words, label in ((("患者未就诊", "未就诊", "挂号取消"), "患者未就诊/就诊取消"),
                        (("爽约", "未到", "陪诊员缺席"), "陪诊员未到/爽约"),
                        (("机构变更", "机构取消", "门店取消"), "机构变更/无法履约"),
                        (("服务不符", "服务不到位", "服务瑕疵"), "服务不符/质量争议"),
                        (("重复", "误下单"), "重复下单/操作失误"),
                        (("临时取消", "个人原因", "行程变更"), "临时取消/个人原因")):
        if any(word in text for word in words):
            return label
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text) or text == "未明确":
        return "未明确"
    if any(word in text for word in ("服务前全退", "预约前全退", "未服务全退", "全额退")):
        return "服务前全退"
    if any(word in text for word in ("改期免费", "免费改期")):
        return "改期免费"
    if any(word in text for word in ("据实结算", "实际发生", "扣成本", "已发生费用")):
        return "按已发生费用结算"
    if any(word in text for word in ("分阶段", "阶段收费", "按进度")):
        return "分阶段收费"
    if any(word in text for word in ("服务后不退", "一经服务不退", "开始服务不退")):
        return "开始服务后不退"
    if any(word in text for word in ("协商", "有条件", "扣款")):
        return "有条件/协商扣款"
    return "需核对原文"


def evidence_state(value):
    text = norm(value)
    if text in ("不适用", "无需"):
        return None
    if text.startswith("待"):
        return None
    if any(word in text[:4] for word in NEG_WORDS):
        return False
    if any(word in text for word in POS_WORDS):
        return True
    return True if filled(value) else None


def empty_result(missing, invalid, notes):
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确",
            "核心信息缺失": missing, "无效字段": invalid, "已付款": None, "已退款": 0.0, "机构扣款": None,
            "规则扣款": None, "现金未退": None, "按机构方案尚待退": None, "规则扣款差额": None,
            "页面应退差额": None, "已发生费用参考": None, "扣款超已发生费用参考": None,
            "正常项": notes, "风险提示": [], "重大问题": [], "证据状态": "待补正", "证据齐全": False,
            "证据": {}, **{name: None for name in DATE_FIELDS}}


def analyze(fields):
    missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    values = {name: parse_money(get_text(fields, name)) for name in MONEY_FIELDS}
    if not filled(get_text(fields, "已退款")):
        values["已退款"] = 0.0
    invalid = [name for name in MONEY_FIELDS if filled(get_text(fields, name)) and (values[name] is None or values[name] < 0)]
    if missing or invalid:
        notes = (["核心字段缺失：" + "、".join(missing)] if missing else [])
        if invalid:
            notes.append("无效字段：" + "、".join(invalid))
        return empty_result(missing, invalid, notes)
    paid, refunded, claimed = values["已付款"], values["已退款"], values["机构扣款"]
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - values["规则扣款"], 2)) if claimed is not None and values["规则扣款"] is not None else None
    displayed = values["页面显示应退"]
    display_gap = max(0.0, round((pending if pending is not None else unreturned) - displayed, 2)) if displayed is not None else None
    components = [values[name] for name in ("陪诊服务费已发生", "交通费已发生", "改期费")]
    incurred = round(sum(value for value in components if value is not None), 2) if any(value is not None for value in components) else None
    incurred_gap = max(0.0, round(claimed - incurred, 2)) if claimed is not None and incurred is not None else None
    dates = {name: parse_date(get_text(fields, name)) for name in DATE_FIELDS}
    kind, state, reason, rule = service_kind(get_text(fields, "服务类型")), order_state(get_text(fields, "订单状态")), reason_kind(get_text(fields, "退订原因")), rule_kind(get_text(fields, "退费规则"))
    normal, risks, critical = [], [], []
    normal.extend(["服务类型：%s；订单状态：%s" % (kind, state), "退订原因：%s；退费规则：%s" % (reason, rule),
                   "已付款 %s，已退款 %s，现金未退 %s" % (money(paid), money(refunded), money(unreturned))])
    if claimed is not None:
        normal.append("机构扣款 %s，按机构方案尚待退 %s" % (money(claimed), money(pending)))
    elif unreturned > 0.01:
        risks.append("机构未明确扣款项目与退订结算方案")
    if values["规则扣款"] is not None:
        normal.append("规则约定扣款 %s，机构超过规则差额 %s" % (money(values["规则扣款"]), money(rule_gap) if rule_gap is not None else "待机构扣款确认"))
    elif claimed is not None and claimed > 0:
        risks.append("机构扣款但未填写规则约定扣款，无法核对差额")
    if displayed is not None:
        normal.append("页面显示应退 %s，页面差额 %s" % (money(displayed), money(display_gap)))
        if display_gap > 0.01:
            risks.append("页面显示应退低于核算余额")
    if incurred is not None:
        normal.append("陪诊服务费、交通费和改期费已发生参考合计 %s，不自动等于法定扣款" % money(incurred))
    if values["平台手续费"] is not None:
        normal.append("平台手续费 %s 单列核对，需提供收费依据" % money(values["平台手续费"]))
        if values["平台手续费"] > 0.01:
            risks.append("已填平台手续费，需核对公示规则、退款原因与实际扣款路径")
    if kind == "未明确":
        risks.append("服务类型未明确，需区分院内、异地、老人与产检陪诊")
    if state == "未明确":
        risks.append("订单状态未明确，需核对预约、改期、服务完成与取消节点")
    if reason == "未明确":
        risks.append("退订原因未明确，需区分患者未就诊、爽约、服务不符与个人取消")
    if rule == "未明确":
        risks.append("退费规则未明确，需保存陪诊服务合同完整条款")
    elif rule in ("需核对原文", "有条件/协商扣款"):
        risks.append("退费规则需核对完整原文、触发条件与计算过程")
    if refunded > paid + 0.01:
        critical.append("已退款超过已付款")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过现金未退余额")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构扣款超过规则约定扣款 %s" % money(rule_gap))
    before_service = dates["取消申请日"] and dates["预约服务日"] and dates["取消申请日"] < dates["预约服务日"]
    if rule == "服务前全退" and state in ("已预约/待服务", "已取消") and before_service and claimed is not None and claimed > 0.01:
        critical.append("规则约定服务前全退，且取消早于预约服务日，但机构仍扣款 %s" % money(claimed))
    if rule == "改期免费" and state == "已改期" and values["改期费"] is not None and values["改期费"] > 0.01:
        critical.append("规则约定改期免费，但已填改期费 %s" % money(values["改期费"]))
    if incurred_gap is not None and incurred_gap > 0.01:
        risks.append("机构扣款高于已填服务费、交通费和改期费参考合计 %s，需核对其他依据" % money(incurred_gap))
    if values["交通费已发生"] is not None and values["交通费已发生"] > 0.01 and not dates["服务完成日"] and state != "服务中":
        risks.append("已填交通费但无服务完成记录，需核对是否实际发生")
    if values["陪诊服务费已发生"] is not None and values["陪诊服务费已发生"] > 0.01 and state == "已预约/待服务":
        risks.append("待服务订单已填陪诊服务费，需核对是否属于其他订单或已改派")
    for later, earlier in (("预约服务日", "下单日"), ("改期后服务日", "预约服务日"),
                           ("服务完成日", "预约服务日"), ("取消申请日", "下单日"), ("实际退款日", "取消申请日")):
        if dates[later] and dates[earlier] and dates[later] < dates[earlier]:
            critical.append("%s早于%s，时间线异常" % (later, earlier))
    if dates["改期后服务日"] and dates["服务完成日"] and dates["改期后服务日"] != dates["服务完成日"]:
        risks.append("改期后服务日与服务完成日不一致，需核对实际服务日期")
    if dates["承诺退款日"] and dates["取消申请日"] and dates["承诺退款日"] < dates["取消申请日"]:
        risks.append("承诺退款日早于取消申请日，需核对是否属于其他工单")
    for name, value in dates.items():
        if filled(get_text(fields, name)) and value is None:
            risks.append("%s格式无效" % name)
    status = norm(get_text(fields, "结算状态"))
    if any(word in status for word in ("已结清", "已退款", "处理完成")):
        status_balance = pending if pending is not None else unreturned
        if status_balance > 0.01:
            critical.append("结算状态写已处理，但对应核算余额仍未退 %s" % money(status_balance))
    elif unreturned <= 0.01:
        normal.append("已退款与已付款能够对应，未发现现金未退余额")
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    if state != "已改期":
        evidence["改派记录"] = None
    if state != "已完成":
        evidence["服务记录"] = None
    if refunded <= 0:
        evidence["退款流水"] = None
    if unreturned <= 0.01:
        evidence["退订方案"] = None
    missing_evidence = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and not
               (name == "改派记录" and state != "已改期") and not
               (name == "服务记录" and state != "已完成") and not
               (name == "退款流水" and refunded <= 0) and not
               (name == "退订方案" and unreturned <= 0.01)]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写陪诊服务订单号，机构可能无法定位预约与扣款记录")
    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"), "服务类型": kind,
            "订单状态": state, "退订原因": reason, "退费规则": rule, "核心信息缺失": [], "无效字段": [],
            "已付款": paid, "已退款": refunded, "机构扣款": claimed, "规则扣款": values["规则扣款"],
            "现金未退": unreturned, "按机构方案尚待退": pending, "规则扣款差额": rule_gap,
            "页面应退差额": display_gap, "已发生费用参考": incurred, "扣款超已发生费用参考": incurred_gap,
            "正常项": normal, "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not missing_evidence and not unknown else "不足",
            "证据齐全": not missing_evidence and not unknown, "证据": evidence, **dates}


def check_overdue(result, base_date):
    promised = result.get("承诺退款日")
    balance = result.get("按机构方案尚待退")
    unresolved = balance if balance is not None else result.get("现金未退")
    if not promised or unresolved is None or unresolved <= 0.01:
        return
    if promised < base_date:
        result["重大问题"].append("超过承诺退款日期仍有未处理现金余额 %s" % money(unresolved))
        result["结论"] = "不通过"
    else:
        result["风险提示"].append("承诺退款日期尚未超过，未处理现金余额 %s；到期后再复核" % money(unresolved))
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    paid = money(result["已付款"]) if result.get("已付款") is not None else "无效"
    claimed = money(result["机构扣款"]) if result.get("机构扣款") is not None else "未填"
    pending = money(result["按机构方案尚待退"]) if result.get("按机构方案尚待退") is not None else "待机构方案确认"
    lines = ["# 陪诊预约取消与服务退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result.get("服务类型"),
             "- 订单状态：%s" % result.get("订单状态"), "- 退订原因：%s" % result.get("退订原因"),
             "- 退费规则：%s" % result.get("退费规则"), "- 已付款：%s" % paid,
             "- 已退款：%s" % money(result.get("已退款", 0)),
             "- 现金未退：%s" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
             "- 按机构方案尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、预约、改期与退订时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 机构 | %s |" % (get_text(fields, "机构") or "未填"),
              "| 陪诊服务订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, fmt_date(result.get(name))))
    lines += ["", "## 三、付款、退款与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |",
              "| 已付款 | %s |" % paid, "| 已退款 | %s |" % money(result.get("已退款", 0)),
              "| 机构扣款 | %s |" % claimed,
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 现金未退 | %s |" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
              "| 按机构方案尚待退 | %s |" % pending,
              "| 页面显示应退 | %s |" % (money(parse_money(get_text(fields, "页面显示应退"))) if parse_money(get_text(fields, "页面显示应退")) is not None else "未填"), "",
              "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。",
              "陪诊服务费、交通费、改期费和平台手续费分别核对；挂号费、检查费等医疗垫付不自动并入退款。", "",
              "## 四、服务节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result.get("服务类型"), result.get("订单状态")),
              "- 退订原因：%s；退费规则：%s" % (result.get("退订原因"), result.get("退费规则")),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 扣款超已发生费用参考：%s" % (money(result["扣款超已发生费用参考"]) if result.get("扣款超已发生费用参考") is not None else "无法计算"), "",
              "服务前全退、改期免费、按已发生费用结算和开始服务后不退分别核对；同日取消不自动视为服务前取消。",
              "医疗垫付、陪诊服务费、交通费、改期费和平台手续费属于不同口径，不直接相加为最终应退金额。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    if not result.get("重大问题") and not result.get("风险提示"):
        lines.append("- 按已填信息未发现明显金额、时间线或退费规则矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/待确认" if state is None else "待补")))
    lines += ["", "截图保留机构名称、脱敏订单号、医院与科室、预约日期、陪诊员、改派节点、金额与完整上下文；原始合同、预约、付款和沟通凭证由用户自行保管。",
              "病历、检查单和身份证件含敏感信息，应单独脱敏保管，不放入公开投诉附件。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；服务费、交通费、改期费、平台手续费和医疗垫付应分别核对，最终以合同、服务事实和有权机关处理为准。", "",
              "协商申诉文本：", "",
              "> 本人通过%s预约%s，订单号 %s，当前状态为%s，退订原因为%s。累计已付款 %s、已退款 %s，机构扣款 %s，按机构方案尚待退 %s。请提供服务订单、陪诊服务合同、预约与改派记录、实际服务记录和扣款依据，逐项说明陪诊服务费、交通费、改期费及平台手续费如何适用于本次退订，并确认退款日期。" %
              (get_text(fields, "机构") or "该机构", result.get("服务类型"), mask_id(get_text(fields, "订单号")), result.get("订单状态"),
               result.get("退订原因"), paid, money(result.get("已退款", 0)), claimed, pending),
              "", "## 七、机构、平台与投诉路径", "",
              "1. 向陪诊机构或下单平台提交书面取消退款核查申请，要求列明服务节点、改派记录、扣款依据和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；涉及陪诊服务规范问题时向属地卫生健康部门咨询。",
              "4. 涉及大额服务费、格式条款、隐私泄露或服务欺诈时咨询律师；涉嫌诈骗及时报警。", "",
              "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if result.get("机构扣款") is None and (result.get("现金未退") or 0) > 0.01:
        actions.append("要求机构书面明确扣款项目、适用条款和退款日期")
    if (result.get("规则扣款差额") or 0) > 0.01:
        actions.append("对机构扣款超过规则约定扣款的差额提交书面异议")
    if (result.get("扣款超已发生费用参考") or 0) > 0.01:
        actions.append("核对机构扣款高于已填已发生费用参考的构成与凭证")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if (result.get("按机构方案尚待退") or 0) > 0.01:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、服务订单、预约改派记录与原始流水，出现新扣款时继续按订单号核查。")
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接陪诊机构、医院、支付渠道或监管后台，不修改合同，不发起退款。",
              "现金未退、规则差额、页面差额和已发生费用参考属于不同核对口径，不直接相加为最终应退金额。",
              "本报告不保证处理结果，不构成法律意见，不提供医疗建议，不替代律师意见。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in DATE_FIELDS:
        data[key] = fmt_date(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="陪诊预约取消与服务退款核查")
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
            handle.write(content)
    else:
        print(content)
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
