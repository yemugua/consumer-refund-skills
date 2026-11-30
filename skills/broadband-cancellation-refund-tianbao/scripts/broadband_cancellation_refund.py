import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("运营商", "服务商", "通信公司", "办理机构"),
    "业务号码": ("宽带账号", "手机号", "号码", "账号"),
    "合同号": ("服务协议号", "协议号", "订单号"),
    "服务类型": ("业务类型", "宽带类型", "套餐类型"),
    "销户状态": ("办理状态", "业务状态", "销户进度"),
    "销户原因": ("终止原因", "退费原因", "取消原因"),
    "退费规则": ("销户退费规则", "余额退还规则", "退费条款"),
    "预收费用": ("预交费用", "预存款", "预收宽带费", "已付费用"),
    "已退款": ("已退预收费用", "预收费用已退", "已退金额"),
    "机构扣款": ("机构主张扣款", "销户扣款", "扣款金额"),
    "规则扣款": ("规则约定扣款", "约定扣款", "合同应扣"),
    "页面显示应退": ("页面应退", "结算单显示应退", "退款页面金额"),
    "设备押金": ("设备保证金", "光猫押金", "押金"),
    "已退设备押金": ("已退押金", "押金已退", "押金退款"),
    "已领设备数量": ("设备数量", "领取设备数", "光猫数量"),
    "已还设备数量": ("归还设备数", "已归还数量", "退还设备数"),
    "设备赔偿主张": ("机构设备赔偿", "设备赔偿金额", "设备扣款"),
    "设备规则赔偿": ("设备约定赔偿", "设备赔偿标准", "设备应赔"),
    "优惠回收主张": ("机构优惠回收", "优惠扣款", "赠品回收金额"),
    "优惠规则可回收": ("优惠可回收金额", "可回收优惠", "优惠约定回收"),
    "安装费": ("宽带安装费", "初装费"),
    "移机费": ("宽带移机费", "迁移费"),
    "开通日": ("业务开通日", "安装日", "装机日期"),
    "套餐到期日": ("合约到期日", "协议到期日", "到期日"),
    "销户申请日": ("申请销户日", "销户申请日期"),
    "实际销户日": ("销户完成日", "拆机日", "完成销户日"),
    "设备归还日": ("设备退还日", "归还日期"),
    "承诺退款日": ("承诺退款日期", "退款期限", "预计退款日"),
    "实际退款日": ("退款到账日", "退款日期"),
    "结算状态": ("退款状态", "处理状态"),
    "问题描述": ("问题", "争议描述"),
    "服务协议": ("宽带协议", "入网协议", "业务合同"),
    "账单": ("通信账单", "费用明细", "收费清单"),
    "销户工单": ("销户记录", "拆机工单", "取消工单"),
    "设备清单": ("设备领取单", "光猫领取记录", "设备出库单"),
    "设备归还凭证": ("设备归还记录", "退还凭证", "归还验收单"),
    "退费方案": ("销户结算单", "退款方案", "扣款方案"),
    "退款流水": ("退款凭证", "退款到账流水"),
    "沟通记录": ("客服回复", "工单回复", "协商记录"),
}
CORE_FIELDS = ("问题描述", "服务类型", "销户状态", "预收费用")
MONEY_FIELDS = ("预收费用", "已退款", "机构扣款", "规则扣款", "页面显示应退", "设备押金",
                "已退设备押金", "设备赔偿主张", "设备规则赔偿", "优惠回收主张", "优惠规则可回收", "安装费", "移机费")
COUNT_FIELDS = ("已领设备数量", "已还设备数量")
EVIDENCE_FIELDS = ("服务协议", "账单", "付款流水", "销户工单", "设备清单", "设备归还凭证", "退费方案", "退款流水", "沟通记录")
EMPTY_TOKENS = ("", "待填", "待补充", "未填", "暂无", "无", "没有", "不适用", "无需", "-", "—", "n/a", "na")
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


def parse_count(value):
    if not filled(value):
        return None
    text = norm(value)
    if text.isdigit():
        return int(text)
    if all(ch in "零〇一二两三四五六七八九十百千" for ch in text):
        return cn_int(text)
    return None


def money(value):
    return "¥%.2f" % value


def fmt_date(value):
    return value.isoformat() if value else "（未填）"


def mask_id(value):
    text = norm(value)
    if not filled(text):
        return "（未填）"
    return text[:3] + "***" + text[-3:] if len(text) > 8 else text[:2] + "***"


def service_kind(value):
    text = norm(value)
    if any(word in text for word in ("融合套餐", "手机宽带", "号码融合", "全家享")):
        return "融合套餐"
    if any(word in text for word in ("家庭宽带", "纯宽带", "光纤", "宽带", "ftth")):
        return "家庭宽带"
    if any(word in text for word in ("企业宽带", "专线", "商铺宽带")):
        return "企业/专线（不适用）"
    return "未明确"


def cancel_state(value):
    text = norm(value)
    if any(word in text for word in ("已结清", "已退款", "处理完成")):
        return "已结清"
    if any(word in text for word in ("已销户", "已拆机", "销户完成")):
        return "已销户/已拆机"
    if any(word in text for word in ("已申请", "办理中", "待销户", "待拆机")):
        return "已申请/办理中"
    if any(word in text for word in ("未申请", "未销户", "未办理")):
        return "未申请"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    for words, label in (("搬家", "迁址"), ("到期", "套餐到期"), ("资费", "资费争议"),
                         ("网速", "网络质量"), ("卡顿", "网络质量"), ("携号", "携号转网"),
                         ("停业", "机构停业/无法服务"), ("失联", "机构停业/无法服务")):
        if any(word in text for word in words):
            return label
    if "个人" in text:
        return "个人原因"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text):
        return "未明确"
    if any(word in text for word in ("全额退", "剩余全退", "余额全退")):
        return "余额全退"
    if any(word in text for word in ("据实", "实际发生", "按成本")):
        return "按实际发生费用结算"
    if any(word in text for word in ("按日退", "按天退", "剩余月费", "未使用退", "未使用天数", "按未使用", "剩余退还", "余额退")):
        return "余额/剩余费用退还"
    if any(word in text for word in ("押金", "设备归还")):
        return "设备押金归还后退"
    if any(word in text for word in ("合约期", "违约金", "一次性扣", "优惠不退")):
        return "合约/优惠扣款"
    if any(word in text for word in ("协商", "有条件", "扣款")):
        return "有条件/协商扣款"
    return "需核对原文"


def evidence_state(value):
    text = norm(value)
    if text in ("不适用", "无需"):
        return None
    if any(word in text for word in NEG_WORDS):
        return False
    if any(word in text for word in POS_WORDS):
        return True
    return True if filled(value) else None


def empty_result(missing, invalid, notes):
    return {"结论": "待补正", "服务类型": "未明确", "销户状态": "未明确", "销户原因": "未明确", "退费规则": "未明确",
            "核心信息缺失": missing, "无效字段": invalid, "预收费用": None, "已退款": 0.0, "机构扣款": None,
            "规则扣款": None, "预收费用现金未退": None, "按机构方案尚待退": None, "规则扣款差额": None,
            "页面应退差额": None, "设备押金": None, "已退设备押金": 0.0, "设备押金未退": None,
            "已领设备数量": None, "已还设备数量": None, "未还设备数量": None, "设备赔偿主张": None,
            "设备规则赔偿": None, "设备赔偿差额": None, "优惠回收主张": None, "优惠规则可回收": None,
            "优惠回收差额": None, "正常项": notes, "风险提示": [], "重大问题": [], "证据状态": "待补正",
            "证据齐全": False, "证据": {}, "开通日": None, "套餐到期日": None, "销户申请日": None,
            "实际销户日": None, "设备归还日": None, "承诺退款日": None, "实际退款日": None}


def analyze(fields):
    missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    values = {name: parse_money(get_text(fields, name)) for name in MONEY_FIELDS}
    counts = {name: parse_count(get_text(fields, name)) for name in COUNT_FIELDS}
    for name in ("已退款", "已退设备押金"):
        if not filled(get_text(fields, name)):
            values[name] = 0.0
    invalid = []
    for name in MONEY_FIELDS:
        if filled(get_text(fields, name)) and (values[name] is None or values[name] < 0):
            invalid.append(name)
    for name in COUNT_FIELDS:
        if filled(get_text(fields, name)) and counts[name] is None:
            invalid.append(name)
    if missing or invalid:
        notes = (["核心字段缺失：" + "、".join(missing)] if missing else [])
        if invalid:
            notes.append("无效字段：" + "、".join(invalid))
        return empty_result(missing, invalid, notes)

    paid, refunded, claimed = values["预收费用"], values["已退款"], values["机构扣款"]
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - values["规则扣款"], 2)) if claimed is not None and values["规则扣款"] is not None else None
    displayed = values["页面显示应退"]
    display_base = pending if pending is not None else unreturned
    display_gap = max(0.0, round(display_base - displayed, 2)) if displayed is not None else None
    deposit, deposit_refunded = values["设备押金"], values["已退设备押金"]
    deposit_balance = max(0.0, round(deposit - deposit_refunded, 2)) if deposit is not None else None
    owned, returned = counts["已领设备数量"], counts["已还设备数量"]
    device_missing = max(owned - returned, 0) if owned is not None and returned is not None else None
    device_gap = max(0.0, round(values["设备赔偿主张"] - values["设备规则赔偿"], 2)) if values["设备赔偿主张"] is not None and values["设备规则赔偿"] is not None else None
    discount_gap = max(0.0, round(values["优惠回收主张"] - values["优惠规则可回收"], 2)) if values["优惠回收主张"] is not None and values["优惠规则可回收"] is not None else None
    dates = {name: parse_date(get_text(fields, name)) for name in
             ("开通日", "套餐到期日", "销户申请日", "实际销户日", "设备归还日", "承诺退款日", "实际退款日")}
    kind, state, reason, rule = service_kind(get_text(fields, "服务类型")), cancel_state(get_text(fields, "销户状态")), reason_kind(get_text(fields, "销户原因")), rule_kind(get_text(fields, "退费规则"))
    normal, risks, critical = [], [], []
    normal.extend(["服务类型：%s；销户状态：%s" % (kind, state), "销户原因：%s；退费规则：%s" % (reason, rule),
                   "预收费用 %s，已退款 %s，预收费用现金未退 %s" % (money(paid), money(refunded), money(unreturned))])
    if claimed is not None:
        normal.append("机构扣款 %s，按机构方案尚待退 %s（预收费用口径）" % (money(claimed), money(pending)))
    elif unreturned > 0.01:
        risks.append("机构未明确预收费用扣款与销户结算方案")
    if values["规则扣款"] is not None:
        normal.append("规则约定扣款 %s，机构超过规则差额 %s" % (money(values["规则扣款"]), money(rule_gap) if rule_gap is not None else "待机构扣款确认"))
    elif claimed is not None and claimed > 0:
        risks.append("机构扣款但未填写规则约定扣款，无法核对差额")
    if displayed is not None:
        normal.append("页面显示应退 %s，预收费用口径差额 %s" % (money(displayed), money(display_gap)))
        if display_gap > 0.01:
            risks.append("页面显示应退低于预收费用核算余额")
    if deposit is not None:
        normal.append("设备押金 %s，已退设备押金 %s，押金未退 %s；押金与预收费用分项核对" % (money(deposit), money(deposit_refunded), money(deposit_balance)))
    if device_missing is not None:
        normal.append("已领设备 %d 台，已还设备 %d 台，未还数量 %d 台" % (owned, returned, device_missing))
    if values["设备赔偿主张"] is not None:
        normal.append("设备赔偿主张 %s，规则赔偿 %s，赔偿差额 %s" % (money(values["设备赔偿主张"]), money(values["设备规则赔偿"]) if values["设备规则赔偿"] is not None else "未填", money(device_gap) if device_gap is not None else "无法计算"))
    if values["优惠回收主张"] is not None:
        normal.append("优惠回收主张 %s，规则可回收 %s，回收差额 %s" % (money(values["优惠回收主张"]), money(values["优惠规则可回收"]) if values["优惠规则可回收"] is not None else "未填", money(discount_gap) if discount_gap is not None else "无法计算"))
    for name, label in (("安装费", "安装费"), ("移机费", "移机费")):
        if values[name] is not None:
            normal.append("%s %s 单列核对，不自动并入预收费用退款" % (label, money(values[name])))
    if kind == "未明确":
        risks.append("服务类型未明确，需区分家庭宽带、融合套餐和企业专线")
    elif kind == "企业/专线（不适用）":
        risks.append("企业宽带或专线不适用本个人消费核查技能")
    if state == "未明确":
        risks.append("销户状态未明确，需核对是否已受理和完成拆机")
    if reason == "未明确":
        risks.append("销户原因未明确，需区分迁址、到期、质量、资费与个人原因")
    if rule == "未明确":
        risks.append("退费规则未明确，需保存服务协议完整条款")
    elif rule in ("需核对原文", "有条件/协商扣款"):
        risks.append("退费规则需核对完整原文、触发条件与计算过程")
    if refunded > paid + 0.01:
        critical.append("预收费用已退款超过预收费用")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过预收费用现金未退余额")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构扣款超过规则约定扣款 %s" % money(rule_gap))
    if rule in ("余额全退", "余额/剩余费用退还") and claimed is not None and claimed > 0.01 and reason not in ("个人原因",):
        risks.append("已填余额退还规则但机构仍扣款 %s，需核对服务期与实际发生费用" % money(claimed))
    if deposit_refunded > (deposit or 0) + 0.01:
        critical.append("已退设备押金超过已收设备押金")
    if owned is not None and returned is not None and returned > owned:
        critical.append("已还设备数量超过已领设备数量")
    if device_gap is not None and device_gap > 0.01:
        critical.append("设备赔偿主张超过设备规则赔偿 %s" % money(device_gap))
    if values["设备赔偿主张"] is not None and values["设备赔偿主张"] > (deposit or 0) + 0.01:
        risks.append("设备赔偿主张超过设备押金，需核对独立赔偿依据")
    if values["设备赔偿主张"] is not None and values["设备赔偿主张"] > 0.01 and device_missing == 0:
        critical.append("设备数量显示已全部归还，但仍主张设备赔偿")
    if discount_gap is not None and discount_gap > 0.01:
        critical.append("优惠回收主张超过规则可回收金额 %s" % money(discount_gap))
    if claimed is not None and values["优惠回收主张"] is not None and values["优惠回收主张"] > claimed:
        critical.append("优惠回收金额超过机构总扣款，需核对扣款构成")
    if dates["套餐到期日"] and dates["开通日"] and dates["套餐到期日"] < dates["开通日"]:
        critical.append("套餐到期日早于开通日")
    if dates["实际销户日"] and dates["销户申请日"] and dates["实际销户日"] < dates["销户申请日"]:
        critical.append("实际销户日早于销户申请日")
    if dates["销户申请日"] and dates["开通日"] and dates["销户申请日"] < dates["开通日"]:
        critical.append("销户申请日早于业务开通日")
    if dates["承诺退款日"] and dates["销户申请日"] and dates["承诺退款日"] < dates["销户申请日"]:
        risks.append("承诺退款日早于销户申请日，需核对是否为其他工单")
    if dates["实际退款日"] and dates["销户申请日"] and dates["实际退款日"] < dates["销户申请日"]:
        risks.append("实际退款日早于销户申请日，需核对是否为其他交易")
    for name, value in dates.items():
        if filled(get_text(fields, name)) and value is None:
            risks.append("%s格式无效" % name)
    status = norm(get_text(fields, "结算状态"))
    if state == "已结清" and (unreturned > 0.01 or (deposit_balance or 0) > 0.01):
        critical.append("结算状态写已处理，但仍有预收费用 %s 或设备押金 %s 未退" % (money(unreturned), money(deposit_balance or 0)))
    elif unreturned <= 0.01 and (deposit_balance or 0) <= 0.01:
        normal.append("预收费用与设备押金未发现现金未退余额")

    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    if refunded <= 0 and deposit_refunded <= 0:
        evidence["退款流水"] = None
    if not deposit and not owned:
        evidence["设备清单"] = None
        evidence["设备归还凭证"] = None
    elif (returned or 0) > 0 or deposit_refunded > 0:
        evidence["设备归还凭证"] = evidence_state(get_text(fields, "设备归还凭证"))
    if state == "未申请":
        evidence["销户工单"] = None
    if unreturned <= 0.01 and (deposit_balance or 0) <= 0.01:
        evidence["退费方案"] = None
    missing_evidence = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and not
               (name == "退款流水" and refunded <= 0 and deposit_refunded <= 0) and not
               (name in ("设备清单", "设备归还凭证") and not deposit and not owned) and not
               (name == "销户工单" and state == "未申请") and not
               (name == "退费方案" and unreturned <= 0.01 and (deposit_balance or 0) <= 0.01)]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if not filled(get_text(fields, "业务号码")):
        risks.append("未填写业务号码，机构可能无法定位销户工单")
    if not filled(get_text(fields, "合同号")):
        risks.append("未填写服务协议号，退费规则与业务对应关系不足")
    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"), "服务类型": kind,
            "销户状态": state, "销户原因": reason, "退费规则": rule, "核心信息缺失": [], "无效字段": [],
            "预收费用": paid, "已退款": refunded, "机构扣款": claimed, "规则扣款": values["规则扣款"],
            "预收费用现金未退": unreturned, "按机构方案尚待退": pending, "规则扣款差额": rule_gap,
            "页面应退差额": display_gap, "设备押金": deposit, "已退设备押金": deposit_refunded,
            "设备押金未退": deposit_balance, "已领设备数量": owned, "已还设备数量": returned,
            "未还设备数量": device_missing, "设备赔偿主张": values["设备赔偿主张"],
            "设备规则赔偿": values["设备规则赔偿"], "设备赔偿差额": device_gap,
            "优惠回收主张": values["优惠回收主张"], "优惠规则可回收": values["优惠规则可回收"],
            "优惠回收差额": discount_gap, "正常项": normal, "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not missing_evidence and not unknown else "不足",
            "证据齐全": not missing_evidence and not unknown, "证据": evidence, **dates}


def check_overdue(result, base_date):
    promised = result.get("承诺退款日")
    fee_balance = result.get("按机构方案尚待退")
    fee_unresolved = fee_balance if fee_balance is not None else result.get("预收费用现金未退")
    deposit = result.get("设备押金未退")
    if not promised or ((fee_unresolved or 0) <= 0.01 and (deposit or 0) <= 0.01):
        return
    messages = []
    if (fee_unresolved or 0) > 0.01:
        messages.append("预收费用口径 %s" % money(fee_unresolved))
    if (deposit or 0) > 0.01:
        messages.append("设备押金 %s" % money(deposit))
    text = "、".join(messages)
    if promised < base_date:
        result["重大问题"].append("超过承诺退款日期仍有未退余额：%s" % text)
        result["结论"] = "不通过"
    else:
        result["风险提示"].append("承诺退款日期尚未超过，未退余额：%s；到期后再复核" % text)
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    paid = money(result["预收费用"]) if result.get("预收费用") is not None else "无效"
    claimed = money(result["机构扣款"]) if result.get("机构扣款") is not None else "未填"
    pending = money(result["按机构方案尚待退"]) if result.get("按机构方案尚待退") is not None else "待机构方案确认"
    lines = ["# 宽带销户退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result.get("服务类型"),
             "- 销户状态：%s" % result.get("销户状态"), "- 销户原因：%s" % result.get("销户原因"),
             "- 退费规则：%s" % result.get("退费规则"), "- 预收费用：%s" % paid,
             "- 已退款：%s" % money(result.get("已退款", 0)),
             "- 预收费用现金未退：%s" % (money(result["预收费用现金未退"]) if result.get("预收费用现金未退") is not None else "无法计算"),
             "- 按机构方案尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、业务与销户时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 机构 | %s |" % (get_text(fields, "机构") or "未填"),
              "| 业务号码（脱敏） | %s |" % mask_id(get_text(fields, "业务号码")),
              "| 服务协议号（脱敏） | %s |" % mask_id(get_text(fields, "合同号")),
              "| 套餐名称 | %s |" % (get_text(fields, "套餐名称") or "未填")]
    for name, label in (("开通日", "开通日"), ("套餐到期日", "套餐到期日"), ("销户申请日", "销户申请日"),
                        ("实际销户日", "实际销户日"), ("设备归还日", "设备归还日"),
                        ("承诺退款日", "承诺退款日"), ("实际退款日", "实际退款日")):
        lines.append("| %s | %s |" % (label, fmt_date(result.get(name))))
    lines += ["", "## 三、预收费用、押金与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |",
              "| 预收费用 | %s |" % paid, "| 已退款 | %s |" % money(result.get("已退款", 0)),
              "| 机构扣款 | %s |" % claimed,
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 预收费用现金未退 | %s |" % (money(result["预收费用现金未退"]) if result.get("预收费用现金未退") is not None else "无法计算"),
              "| 按机构方案尚待退 | %s |" % pending,
              "| 设备押金 | %s |" % (money(result["设备押金"]) if result.get("设备押金") is not None else "未填"),
              "| 已退设备押金 | %s |" % money(result.get("已退设备押金", 0)),
              "| 设备押金未退 | %s |" % (money(result["设备押金未退"]) if result.get("设备押金未退") is not None else "未填/无法计算"),
              "| 页面显示应退 | %s |" % (money(parse_money(get_text(fields, "页面显示应退"))) if parse_money(get_text(fields, "页面显示应退")) is not None else "未填"), "",
              "预收费用现金未退 = 预收费用减已退款；按机构方案尚待退 = 预收费用现金未退减机构扣款，均不含设备押金。",
              "设备押金、未还设备赔偿、优惠回收、安装费和移机费分别核对，不直接相加为最终应退金额。", "",
              "## 四、销户规则与分项差额核查", "", "- 服务类型：%s；销户状态：%s" % (result.get("服务类型"), result.get("销户状态")),
              "- 销户原因：%s；退费规则：%s" % (result.get("销户原因"), result.get("退费规则")),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 设备赔偿差额：%s" % (money(result["设备赔偿差额"]) if result.get("设备赔偿差额") is not None else "无法计算"),
              "- 优惠回收差额：%s" % (money(result["优惠回收差额"]) if result.get("优惠回收差额") is not None else "无法计算"), "",
              "“合约期扣款”“优惠不退”等条款只作合同原文与协商线索，不自动认定有效或无效。余额退还比例、设备赔偿和优惠回收应以服务协议、账单和销户工单为准。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    if not result.get("重大问题") and not result.get("风险提示"):
        lines.append("- 按已填信息未发现明显金额、时间线或退费规则矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/无需" if state is None else "待补")))
    lines += ["", "截图保留机构名称、脱敏号码、工单号、销户节点、设备序列号尾号和金额；原始协议、账单、设备与沟通凭证由用户自行保管。",
              "", "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**（预收费用口径）。" % pending, "",
              "该金额不等于法定应退金额；设备押金、设备赔偿、优惠回收、安装费和移机费另行核对，最终以服务协议、服务事实和有权机关处理为准。", "",
              "协商申诉文本：", "",
              "> 本人办理%s，业务号码 %s，销户原因为%s，当前状态为%s。预收费用 %s、已退款 %s，机构扣款 %s，按机构方案尚待退 %s；设备押金未退 %s。请提供服务协议、账单、销户工单、设备领取与归还记录、扣款依据和退款日期，逐项说明预收余额、设备押金、设备赔偿及优惠回收的核算过程。" %
              (result.get("服务类型"), mask_id(get_text(fields, "业务号码")), result.get("销户原因"), result.get("销户状态"), paid,
               money(result.get("已退款", 0)), claimed, pending, money(result.get("设备押金未退") or 0)),
              "", "## 七、机构、支付渠道与投诉路径", "",
              "1. 向运营商提交书面销户退费核查申请，要求列明预收余额、设备押金、扣款项目和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。",
              "3. 未解决时向属地通信管理局、市场监管部门或全国12315平台投诉；涉及携号转网时按运营商及监管流程提交。",
              "4. 涉及大额预收款、格式条款或服务欺诈时咨询律师，并视情况申请调解、仲裁或诉讼；涉嫌诈骗及时报警。", "",
              "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if result.get("机构扣款") is None and (result.get("预收费用现金未退") or 0) > 0.01:
        actions.append("要求机构书面明确预收费用扣款项目与退款日期")
    for key, label in (("规则扣款差额", "预收费用扣款"), ("设备赔偿差额", "设备赔偿"), ("优惠回收差额", "优惠回收")):
        if result.get(key) is not None and result[key] > 0.01:
            actions.append("对%s超过规则金额的差额提交书面异议" % label)
    if (result.get("设备押金未退") or 0) > 0.01:
        actions.append("核对设备归还验收并要求退还设备押金")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if (result.get("按机构方案尚待退") or 0) > 0.01:
        actions.append("按机构方案预收费用余额申请退款，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、服务协议、销户工单与原始流水，出现新扣款时继续按业务号码核查。")
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接运营商、通信管理局、支付渠道或监管后台，不修改合同，不发起退款。",
              "预收费用余额、设备押金、设备赔偿、优惠回收、安装费和移机费属于不同口径，不直接相加为最终应退金额。",
              "本报告不保证处理结果，不构成法律意见。企业宽带或专线争议不适用本技能。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in ("开通日", "套餐到期日", "销户申请日", "实际销户日", "设备归还日", "承诺退款日", "实际退款日"):
        data[key] = fmt_date(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="宽带销户退款核查")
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
