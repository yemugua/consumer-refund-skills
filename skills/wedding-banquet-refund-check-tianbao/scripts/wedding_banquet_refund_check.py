import argparse
import json
import os
import re
import sys
from datetime import date, datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "公司": ("酒店/宴会中心", "酒店", "宴会中心", "商家名称"),
    "订单号": ("合同号", "合同编号", "订单编号"),
    "签约时间": ("合同签署时间", "签约日期", "签订时间"),
    "婚宴日期": ("宴会日期", "举办日期", "婚宴时间"),
    "取消时间": ("取消通知时间", "通知取消时间", "退订时间", "取消时间"),
    "承诺退款时间": ("承诺退款日期", "退款期限", "约定退款时间"),
    "实际退款时间": ("最后退款时间", "退款到账时间"),
    "款项性质": ("付款性质", "定金/订金", "款项名称"),
    "合同总价": ("婚宴总价", "合同金额", "宴会总价"),
    "已付款": ("已付款总额", "已支付总额", "付款总额"),
    "定金": ("已付定金", "定金金额", "定金"),
    "其他款": ("已付订金/预付款/尾款", "已付预付款", "订金", "预付款", "尾款", "其他已付款"),
    "已退款": ("已退金额", "已退款金额", "退款金额"),
    "酒店扣款": ("酒店主张扣款", "酒店扣款", "实际扣款", "扣款金额"),
    "合同扣款": ("合同约定扣款", "合同违约金", "违约金", "约定扣款"),
    "扣款方式": ("退款规则", "违约条款", "扣款条款"),
    "减损证据": ("酒店减损证据", "转售证据", "重新预订证据"),
    "损失证据": ("酒店损失证据", "实际损失证据", "损失凭证"),
    "退订原因": ("取消原因", "退订理由"),
    "押金状态": ("退款状态", "订单状态", "处理状态"),
    "问题描述": ("问题", "争议描述"),
    "合同": ("合同证据", "婚宴合同", "合同附件"),
    "付款流水": ("支付流水", "转账流水", "付款凭证"),
    "定金收据": ("定金凭证", "收款收据"),
    "取消通知": ("退订通知", "取消记录", "取消凭证"),
    "扣款明细": ("酒店扣款明细", "扣款凭证", "扣款流水"),
    "减损凭证": ("酒店减损凭证", "转售凭证", "重新预订凭证"),
    "损失凭证": ("酒店损失凭证", "成本凭证", "实际支出凭证"),
    "退款流水": ("退款凭证", "退款到账流水"),
}
CORE_FIELDS = ("问题描述", "合同总价", "已付款")
EVIDENCE_FIELDS = ("合同", "付款流水", "定金收据", "取消通知", "扣款明细", "减损凭证", "损失凭证", "退款流水")
EMPTY_TOKENS = ("", "待填", "待补充", "未填", "暂无", "无", "没有", "不适用", "无需", "-", "—", "n/a", "na")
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
    if "亿" in text:
        left, right = text.split("亿", 1)
        return cn_int(left) * 100000000 + cn_int(right)
    if "万" in text:
        left, right = text.split("万", 1)
        tail = CN_DIGITS[right] * 1000 if len(right) == 1 and right in CN_DIGITS else cn_int(right)
        return cn_int(left) * 10000 + tail
    if not all(ch in CN_DIGITS or ch in "十百千" for ch in text):
        return 0
    total = 0
    number = 0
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
    cn = r"[一二两三四五六七八九十百千万亿零〇\d]+"
    if re.fullmatch(cn, text) and ("万" in text or "亿" in text):
        return float(cn_int(text))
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
    text = norm(value)
    has_deposit = "定金" in text
    has_advance = any(word in text for word in ("订金", "预付款", "尾款", "预交"))
    if has_deposit and has_advance:
        return "定金与其他款项混合"
    if has_deposit:
        return "定金"
    if has_advance:
        return "订金/预付款"
    return "未明确"


def deduction_method(value):
    text = norm(value)
    if not filled(text):
        return "未明确"
    if "不退" in text or "全额" in text:
        return "全额扣款/定金不退"
    if "固定" in text:
        return "固定金额"
    if "%" in text or "％" in text or "百分之" in text:
        return "比例扣款"
    if "无" in text or "不扣" in text:
        return "无扣款约定"
    return str(value).strip()[:80]


def evidence_state(value):
    text = norm(value)
    if text in ("不适用", "无需"):
        return None
    if any(word in text for word in NEG_WORDS):
        return False
    if any(word in text for word in POS_WORDS):
        return True
    return True if filled(value) else None


def empty_result(core_missing, invalid, notes):
    return {"结论": "待补正", "款项性质": "未明确", "核心信息缺失": core_missing,
            "无效字段": invalid, "合同总价": None, "已付款": None, "定金": None,
            "其他款": None, "已退款": 0.0, "酒店扣款": None, "合同扣款": None,
            "定金20%基准": None, "定金超额": None, "未退余额": None,
            "按酒店主张尚待退": None, "合同扣款差额": None, "取消提前天数": None,
            "正常项": notes, "风险提示": [], "重大问题": [], "证据状态": "待补正",
            "证据齐全": False, "签约时间": None, "婚宴日期": None, "取消时间": None,
            "承诺退款时间": None, "实际退款时间": None}


def optional_evidence(deposit, refunded, claimed, unreturned):
    return {"定金收据": deposit is not None and deposit <= 0,
            "退款流水": refunded <= 0,
            "扣款明细": claimed is not None and claimed <= 0,
            "减损凭证": claimed is not None and claimed <= 0,
            "损失凭证": claimed is not None and claimed <= 0 or unreturned <= 0}


def analyze(fields):
    core_missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    signed = parse_datetime(get_text(fields, "签约时间"))
    wedding = parse_datetime(get_text(fields, "婚宴日期"))
    cancelled = parse_datetime(get_text(fields, "取消时间"))
    promised = parse_datetime(get_text(fields, "承诺退款时间"))
    refunded_at = parse_datetime(get_text(fields, "实际退款时间"))
    contract_total = parse_money(get_text(fields, "合同总价"))
    paid = parse_money(get_text(fields, "已付款"))
    deposit = parse_money(get_text(fields, "定金"))
    other = parse_money(get_text(fields, "其他款"))
    refunded = parse_money(get_text(fields, "已退款"))
    claimed = parse_money(get_text(fields, "酒店扣款"))
    contract_deduction = parse_money(get_text(fields, "合同扣款"))
    if not filled(get_text(fields, "已退款")):
        refunded = 0.0
    invalid = []
    if filled(get_text(fields, "合同总价")) and (contract_total is None or contract_total <= 0):
        invalid.append("合同总价")
    if filled(get_text(fields, "已付款")) and (paid is None or paid < 0):
        invalid.append("已付款总额")
    if filled(get_text(fields, "定金")) and (deposit is None or deposit < 0):
        invalid.append("已付定金")
    if filled(get_text(fields, "其他款")) and (other is None or other < 0):
        invalid.append("已付订金/预付款/尾款")
    if refunded is None or refunded < 0:
        invalid.append("已退款金额")
    if filled(get_text(fields, "酒店扣款")) and (claimed is None or claimed < 0):
        invalid.append("酒店主张扣款")
    if filled(get_text(fields, "合同扣款")) and (contract_deduction is None or contract_deduction < 0):
        invalid.append("合同约定扣款")
    if core_missing or invalid:
        notes = []
        if core_missing:
            notes.append("核心字段缺失：" + "、".join(core_missing))
        if invalid:
            notes.append("无效字段：" + "、".join(invalid))
        return empty_result(core_missing, invalid, notes)

    deposit_value = deposit or 0.0
    other_value = other or 0.0
    normal, risks, critical = [], [], []
    kind = deposit_kind(get_text(fields, "款项性质"))
    if kind == "未明确":
        risks.append("款项性质不明确，需区分定金、订金与预付款")
    else:
        normal.append("款项性质：%s" % kind)
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    benchmark = round(contract_total * 0.2, 2)
    deposit_excess = max(0.0, round(deposit_value - benchmark, 2))
    contract_gap = max(0.0, round(claimed - contract_deduction, 2)) if claimed is not None and contract_deduction is not None else None
    days_before = (wedding.date() - cancelled.date()).days if wedding and cancelled else None

    normal.append("合同总价 %s，已付款总额 %s" % (money(contract_total), money(paid)))
    normal.append("已退款 %s，未退余额 %s" % (money(refunded), money(unreturned)))
    if deposit_value > 0 or other_value > 0:
        normal.append("已付定金 %s，已付其他款项 %s" % (money(deposit_value), money(other_value)))
        if abs(round(deposit_value + other_value, 2) - paid) > 0.01:
            critical.append("已付款总额与定金、其他款项分项合计不一致")
    else:
        risks.append("未填写定金及其他款项分项，无法核对款项性质与金额")
    if claimed is not None:
        normal.append("酒店主张扣款 %s，按酒店主张尚待退 %s" % (money(claimed), money(pending)))
    else:
        normal.append("酒店未明确主张扣款金额，按酒店方案尚待退金额无法计算")
        if unreturned > 0.01:
            risks.append("酒店未明确主张扣款金额与退款方案，未退余额处理依据不足")
    if contract_deduction is not None:
        normal.append("合同约定扣款 %s，扣款方式：%s" % (money(contract_deduction), deduction_method(get_text(fields, "扣款方式"))))
    normal.append("定金20%%审查基准 %s，定金超额 %s" % (money(benchmark), money(deposit_excess)))

    if deposit_excess > 0.01:
        message = "已付定金超过合同总价20%%审查基准 %s，超过部分不产生定金效力，需核对合同性质" % money(deposit_excess)
        if unreturned > 0.01:
            risks.append(message)
        else:
            normal.append(message + "；本单已无未退余额")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("酒店主张扣款超过未退余额，可能混入未付款项或其他订单")
    if claimed is not None and contract_deduction is not None and contract_gap > 0.01:
        critical.append("酒店主张扣款超过合同约定扣款 %s" % money(contract_gap))
    if claimed is not None and claimed > 0 and contract_deduction is None:
        risks.append("酒店主张扣款但未填写合同约定扣款，无法核对合同差额")
    if claimed is not None and claimed > 0 and deduction_method(get_text(fields, "扣款方式")) == "未明确":
        risks.append("未填写扣款方式，需核对定金、违约金和退款条款")
    if claimed is not None and claimed > 0 and not evidence_state(get_text(fields, "扣款明细")):
        risks.append("酒店主张扣款但缺少逐项扣款明细")
    if claimed is not None and claimed > 0 and not evidence_state(get_text(fields, "减损证据")):
        risks.append("酒店减损或重新预订证据不足，需核实是否已避免损失")
    if claimed is not None and claimed > 0 and not evidence_state(get_text(fields, "损失证据")):
        risks.append("酒店实际损失证据不足，不能仅凭单方报价认定扣款")
    if refunded > paid + 0.01:
        critical.append("已退款金额超过已付款总额")
    if wedding is None:
        risks.append("缺少有效婚宴日期，无法计算取消提前天数")
    if cancelled is None:
        risks.append("缺少有效取消通知时间，需补充书面通知")
    if days_before is not None:
        normal.append("取消提前天数：%d天" % days_before)
        if days_before < 0:
            critical.append("取消通知时间晚于婚宴日期，时间线异常")
        elif days_before <= 7 and claimed is not None and claimed > 0:
            risks.append("取消通知距婚宴不足7天，酒店可能主张准备成本，需逐项核对损失与减损")
    if signed and cancelled and cancelled < signed:
        critical.append("取消通知时间早于合同签约时间")
    if filled(get_text(fields, "承诺退款时间")) and promised is None:
        risks.append("承诺退款时间格式无效")
    if refunded_at and cancelled and refunded_at < cancelled:
        risks.append("实际退款时间早于取消通知时间，需核对是否为其他交易")
    reason = norm(get_text(fields, "退订原因"))
    if reason and any(word in reason for word in ("酒店违约", "商家违约", "酒店取消", "政府", "不可抗力", "疫情", "火灾", "停电")):
        risks.append("退订原因可能涉及酒店违约或履行障碍，不能直接套用消费者单方退订规则")
    status_text = norm(get_text(fields, "押金状态"))
    if any(word in status_text for word in ("已退款", "已处理", "处理完成", "已结清")) and unreturned > 0.01:
        critical.append("订单状态写已处理，但金额仍显示未退余额 %s" % money(unreturned))
    elif unreturned <= 0.01:
        normal.append("已退款与已付款能够对应，未发现未退余额")

    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    optional = optional_evidence(deposit_value, refunded, claimed, unreturned)
    for name, skip in optional.items():
        if skip:
            evidence[name] = None
    required_missing = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    required_unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and not optional.get(name)]
    if required_missing:
        risks.append("关键证据缺失：" + "、".join(required_missing))
    if required_unknown:
        risks.append("关键证据状态待确认：" + "、".join(required_unknown))
    if refunded > 0 and evidence.get("退款流水") is not True:
        risks.append("已填报退款但缺少对应到账流水")
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写合同号，酒店或支付机构可能无法定位交易")
    reply = norm(get_text(fields, "客服回复"))
    if reply and any(word in reply for word in ("拒绝", "不退", "无法处理", "未回复")):
        risks.append("酒店尚未解决或拒绝处理，保留工单号和完整回复")

    result = {"结论": "不通过" if critical else ("有风险" if risks else "通过"), "款项性质": kind,
              "核心信息缺失": [], "无效字段": [], "合同总价": contract_total, "已付款": paid,
              "定金": deposit_value, "其他款": other_value, "已退款": refunded, "酒店扣款": claimed,
              "合同扣款": contract_deduction, "定金20%基准": benchmark, "定金超额": deposit_excess,
              "未退余额": unreturned, "按酒店主张尚待退": pending, "合同扣款差额": contract_gap,
              "取消提前天数": days_before, "正常项": normal, "风险提示": risks, "重大问题": critical,
              "证据状态": "齐全" if not required_missing and not required_unknown else "不足",
              "证据齐全": not required_missing and not required_unknown, "证据": evidence,
              "签约时间": signed, "婚宴日期": wedding, "取消时间": cancelled,
              "承诺退款时间": promised, "实际退款时间": refunded_at}
    return result


def check_overdue(result, base_date):
    promised = result.get("承诺退款时间")
    pending = result.get("按酒店主张尚待退")
    unresolved = pending if pending is not None else result.get("未退余额")
    if unresolved is None or unresolved <= 0.01 or not promised:
        return
    if promised.date() < base_date:
        result["重大问题"].append("超过承诺退款日期仍有未处理余额 %s" % money(unresolved))
        result["结论"] = "不通过"
    else:
        result["风险提示"].append("承诺退款日期尚未超过，未处理余额 %s；到期后再复核" % money(unresolved))
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    kind = result.get("款项性质")
    lines = ["# 婚宴退订定金退还与违约金核查报告", "", "报告基准日：%s" % base_date.isoformat(), "",
             "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"], "- 款项性质：%s" % kind,
             "- 合同总价：%s" % (money(result["合同总价"]) if result.get("合同总价") is not None else "未填"),
             "- 已付款总额：%s" % (money(result["已付款"]) if result.get("已付款") is not None else "无效"),
             "- 已退款：%s" % money(result.get("已退款", 0)),
             "- 酒店主张扣款：%s" % (money(result["酒店扣款"]) if result.get("酒店扣款") is not None else "未填"),
             "- 未退余额：%s" % (money(result["未退余额"]) if result.get("未退余额") is not None else "无法计算"),
             "- 按酒店主张尚待退：%s" % (money(result["按酒店主张尚待退"]) if result.get("按酒店主张尚待退") is not None else "待酒店方案确认"), ""]
    for item in result.get("正常项", []):
        lines.append("- %s" % item)
    for item in result.get("风险提示", []):
        lines.append("- 风险：%s" % item)
    for item in result.get("重大问题", []):
        lines.append("- 重大问题：%s" % item)
    lines += ["", "## 二、合同与取消时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 酒店/宴会中心 | %s |" % (get_text(fields, "公司") or "未填"),
              "| 合同号（脱敏） | %s |" % mask_id(get_text(fields, "订单号")),
              "| 签约时间 | %s |" % fmt_dt(result.get("签约时间")),
              "| 婚宴日期 | %s |" % fmt_dt(result.get("婚宴日期")),
              "| 取消通知时间 | %s |" % fmt_dt(result.get("取消时间")),
              "| 承诺退款时间 | %s |" % fmt_dt(result.get("承诺退款时间")),
              "| 实际退款时间 | %s |" % fmt_dt(result.get("实际退款时间")),
              "| 取消提前天数 | %s |" % ("%d天" % result["取消提前天数"] if result.get("取消提前天数") is not None else "无法计算"), "",
              "## 三、款项性质与金额对照", "", "| 项目 | 金额 |", "| --- | --- |",
              "| 合同总价 | %s |" % (money(result["合同总价"]) if result.get("合同总价") is not None else "未填"),
              "| 已付款总额 | %s |" % (money(result["已付款"]) if result.get("已付款") is not None else "无效"),
              "| 已付定金 | %s |" % (money(result["定金"]) if result.get("定金") is not None else "未填"),
              "| 已付订金/预付款/尾款 | %s |" % (money(result["其他款"]) if result.get("其他款") is not None else "未填"),
              "| 已退款 | %s |" % money(result.get("已退款", 0)),
              "| 酒店主张扣款 | %s |" % (money(result["酒店扣款"]) if result.get("酒店扣款") is not None else "未填"),
              "| 未退余额 | %s |" % (money(result["未退余额"]) if result.get("未退余额") is not None else "无法计算"),
              "| 按酒店主张尚待退 | %s |" % (money(result["按酒店主张尚待退"]) if result.get("按酒店主张尚待退") is not None else "待酒店方案确认"), "",
              "## 四、定金、违约金与减损核查", "",
              "- 定金20%%审查基准：%s" % (money(result["定金20%基准"]) if result.get("定金20%基准") is not None else "无法计算"),
              "- 定金超额：%s" % (money(result["定金超额"]) if result.get("定金超额") is not None else "无法计算"),
              "- 合同约定扣款：%s" % (money(result["合同扣款"]) if result.get("合同扣款") is not None else "未填"),
              "- 酒店主张超过合同约定差额：%s" % (money(result["合同扣款差额"]) if result.get("合同扣款差额") is not None else "无法计算"),
              "- 扣款方式：%s" % deduction_method(get_text(fields, "扣款方式")),
              "- 酒店减损证据：%s" % (get_text(fields, "减损证据") or "未填"),
              "- 酒店损失证据：%s" % (get_text(fields, "损失证据") or "未填"),
              "- 退订原因：%s" % (get_text(fields, "退订原因") or "未填"), "",
              "依据《民法典》第586条，超过合同总价20%的定金部分不产生定金效力；第588条涉及定金与违约金适用。是否返还、抵扣或赔偿，须结合履约事实判断。",
              "定金超额、合同差额和酒店损失主张可能重叠，本报告不将其直接相加为最终应退金额。"]
    issues = result.get("重大问题", []) + result.get("风险提示", [])
    lines.extend("- %s" % item for item in issues)
    if not issues:
        lines.append("- 按已填信息未发现明显金额、期限或状态矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        label = "已填" if state is True else ("不适用/无需" if state is None else "待补")
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, label))
    lines += ["", "截图与流水保留合同号、时间、金额和完整上下文；原始凭证由用户自行保管。",
              "", "## 六、退款余额与协商文本", "",
              "本次填报按酒店主张尚待退：**%s**。" % (money(result["按酒店主张尚待退"]) if result.get("按酒店主张尚待退") is not None else "待酒店方案确认"), "",
              "该金额不等于法定应退金额；如酒店拒绝提供扣款方案，应先要求书面明细和退款时间。", "", "协商申诉文本：", "",
              "> 合同 %s 约定婚宴日期为 %s，本人于 %s 通知取消。已付款 %s、已退款 %s，酒店目前主张扣款 %s，按酒店方案尚待退 %s。请提供逐项扣款、合同依据、实际损失及重新预订减损材料，并对超出合同约定或定金20%%审查基准的部分书面说明。请确认退款金额与到账时间。" %
              (mask_id(get_text(fields, "订单号")), fmt_dt(result.get("婚宴日期")), fmt_dt(result.get("取消时间")),
               money(result["已付款"]) if result.get("已付款") is not None else "未填",
               money(result.get("已退款", 0)),
               money(result["酒店扣款"]) if result.get("酒店扣款") is not None else "未填",
               money(result["按酒店主张尚待退"]) if result.get("按酒店主张尚待退") is not None else "待确认"),
              "", "## 七、平台、支付机构与投诉路径", "",
              "1. 向酒店提交书面核查申请，保存工单号与完整回复。",
              "2. 通过原支付渠道发起交易咨询或争议，保留支付订单号。",
              "3. 未解决时通过全国12315平台或属地市场监管渠道投诉，附合同、收据、流水、取消通知、扣款明细和沟通记录。",
              "4. 涉及定金效力、违约金过高或酒店违约等复杂争议时咨询律师；涉嫌伪造收款或盗刷时及时止损并视情况报警。",
              "", "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if result.get("酒店扣款") is None and result.get("未退余额") is not None and result["未退余额"] > 0.01:
        actions.append("要求酒店书面明确主张扣款金额、项目和退款时间")
    if result.get("合同扣款差额") is not None and result["合同扣款差额"] > 0.01:
        actions.append("对酒店主张超过合同约定扣款的差额提交书面异议，并索取条款依据")
    if result.get("定金超额") is not None and result["定金超额"] > 0.01 and result.get("未退余额") is not None and result["未退余额"] > 0.01:
        actions.append("要求酒店说明定金超额部分的性质与处理方式，不与其他差额直接叠加")
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        if state is False:
            actions.append("补充%s" % name)
    if result.get("按酒店主张尚待退") is not None and result["按酒店主张尚待退"] > 0.01:
        actions.append("按酒店方案尚待退金额提交退款申请，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、合同与原始流水，出现新扣款时继续按合同号核查。")
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息核算，不连接酒店、支付机构或监管部门后台，不修改订单，不发起退款。",
              "定金20%审查基准、酒店合同差额和损失主张不直接相加为最终应退金额；最终以合同、证据和有权机关处理为准。",
              "本报告不保证处理结果，不构成法律意见。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in ("签约时间", "婚宴日期", "取消时间", "承诺退款时间", "实际退款时间"):
        data[key] = fmt_dt(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="婚宴退订定金退还与违约金核查")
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
            handle.write(content + ("\n" if not content.endswith("\n") else "\n"))
    else:
        print(content)
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
