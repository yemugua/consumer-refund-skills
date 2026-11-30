import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("中介机构", "房地产经纪机构", "经纪机构", "中介公司", "中介名称"),
    "合同号": ("居间合同号", "经纪服务合同号", "服务协议号", "协议编号"),
    "交易角色": ("客户角色", "委托方", "买方/卖方", "身份"),
    "交易类型": ("房屋交易类型", "交易场景", "房源类型"),
    "交易状态": ("成交状态", "合同状态", "过户状态", "服务状态"),
    "终止原因": ("交易终止原因", "未成交原因", "退款原因", "争议原因"),
    "退费规则": ("中介费退费规则", "服务费退还规则", "退款规定", "合同条款"),
    "已付中介费": ("已付佣金", "已付服务费", "中介费实付", "实付中介费", "已付款"),
    "已退款": ("已退中介费", "已退佣金", "退款金额"),
    "机构扣款": ("机构主张扣款", "中介主张扣款", "佣金扣款", "扣款金额"),
    "规则扣款": ("规则约定扣款", "约定扣款", "合同应扣"),
    "页面显示应退": ("结算单显示应退", "订单显示应退", "退款页面金额"),
    "房屋成交价": ("成交总价", "成交价", "合同价", "房价"),
    "费率": ("中介费率", "佣金费率", "服务费率", "费率百分比"),
    "报价中介费": ("报价佣金", "约定中介费", "应收中介费", "报价服务费"),
    "优惠减免": ("优惠金额", "佣金减免", "折扣减免", "减免金额"),
    "已开票金额": ("开票金额", "已开票服务费", "发票金额"),
    "服务开始日": ("委托日期", "服务开始时间"),
    "签约日": ("居间合同签订日", "经纪合同签订日", "签约日期"),
    "网签日": ("买卖合同网签日", "网签日期"),
    "过户日": ("完成过户日", "过户日期"),
    "交易终止日": ("交易终止日期", "未成交日期", "终止日期"),
    "退费申请日": ("申请退款日", "退费申请日期"),
    "承诺退款日": ("承诺退款日期", "退款期限", "预计退款日"),
    "实际退款日": ("退款到账日", "退款日期"),
    "问题描述": ("问题", "争议描述"),
    "居间合同": ("经纪服务合同", "中介合同", "服务合同"),
    "付款流水": ("支付流水", "支付凭证", "佣金付款凭证"),
    "收费清单": ("费用明细", "收费明细", "佣金清单"),
    "服务记录": ("带看记录", "居间服务记录", "履约记录"),
    "交易材料": ("买卖合同", "网签材料", "资金监管材料", "过户材料"),
    "退费方案": ("退费结算单", "扣款方案", "退款方案"),
    "退款流水": ("退款凭证", "退款到账流水"),
    "沟通记录": ("客服回复", "工单回复", "协商记录"),
}
CORE_FIELDS = ("问题描述", "交易角色", "交易类型", "已付中介费")
EVIDENCE_FIELDS = ("居间合同", "付款流水", "收费清单", "服务记录", "交易材料", "退费方案", "退款流水", "沟通记录")
MONEY_FIELDS = ("已付中介费", "已退款", "机构扣款", "规则扣款", "页面显示应退", "房屋成交价",
                "费率", "报价中介费", "优惠减免", "已开票金额")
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
    if value is None or filled(value) is False:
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
    text = norm(value).replace("年", "-").replace("月", "-").replace("日", "")
    text = text.replace("/", "-").replace(".", "-")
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
    if not filled(text):
        return "（未填）"
    return text[:2] + "***" if len(text) <= 6 else text[:3] + "***" + text[-3:]


def role_kind(value):
    text = norm(value)
    if any(word in text for word in ("买方", "买家", "购房人", "买受人")):
        return "买方"
    if any(word in text for word in ("卖方", "卖家", "出售人", "出卖人")):
        return "卖方"
    return "未明确"


def deal_kind(value):
    text = norm(value)
    if any(word in text for word in ("新房", "新盘", "一手房")):
        return "新房"
    if any(word in text for word in ("二手", "存量房")):
        return "二手房"
    if any(word in text for word in ("租赁", "租房", "出租")):
        return "房屋租赁（不适用）"
    return "未明确"


def deal_state(value):
    text = norm(value)
    if "已过户" in text or "交易完成" in text or "已成交" in text:
        return "已过户/交易完成"
    if "已网签" in text:
        return "已网签/未过户"
    if "已签约" in text or "买卖合同已签" in text:
        return "已签约/未网签"
    if "已带看" in text:
        return "已带看/未签约"
    if any(word in text for word in ("未带看", "未服务", "未开始")):
        return "未带看/未开始"
    if any(word in text for word in ("终止", "失败", "取消", "未成交")):
        return "交易终止/未成交"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("贷款失败", "贷款拒批", "贷款未批")):
        return "买方贷款失败"
    if any(word in text for word in ("购房资格", "限购", "资格未通过")):
        return "买方资格未通过"
    if any(word in text for word in ("产权", "查封", "抵押", "共有权人")):
        return "房屋权利障碍"
    if any(word in text for word in ("质量", "瑕疵", "货不对板")):
        return "房屋质量/描述争议"
    if any(word in text for word in ("服务不符", "未尽职", "虚假房源", "隐瞒", "中介违约")):
        return "中介服务瑕疵"
    if any(word in text for word in ("停业", "失联", "无法履约")):
        return "机构停业/无法履约"
    if any(word in text for word in ("买方", "买家", "个人原因", "不再购买")):
        return "买方个人原因"
    if any(word in text for word in ("卖方", "卖家", "反悔", "不再出售")):
        return "卖方个人原因"
    if any(word in text for word in ("完成", "成交")):
        return "交易完成"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text):
        return "未明确"
    if any(word in text for word in ("贷款失败全退", "资格未通过全退", "未成交全退", "未成交退还", "未成交退款")):
        return "未成交/特定失败全退"
    if any(word in text for word in ("一经签约", "签约后不退", "概不退款", "概不退还")):
        return "签约后不退/高额扣款"
    if any(word in text for word in ("分阶段", "阶段收费", "签约收费", "过户收费")):
        return "分阶段收费"
    if any(word in text for word in ("据实", "实际服务", "按成本", "已发生费用")):
        return "按实际服务结算"
    if any(word in text for word in ("协商", "有条件", "扣款", "违约金")):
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
    return {"结论": "待补正", "交易角色": "未明确", "交易类型": "未明确", "交易状态": "未明确",
            "终止原因": "未明确", "退费规则": "未明确", "核心信息缺失": missing, "无效字段": invalid,
            "已付中介费": None, "已退款": 0.0, "机构扣款": None, "规则扣款": None,
            "现金未退": None, "按机构主张尚待退": None, "规则扣款差额": None,
            "页面应退差额": None, "费率测算中介费": None, "优惠后报价": None,
            "实付超优惠报价": None, "费率与报价差额": None, "正常项": notes,
            "风险提示": [], "重大问题": [], "证据状态": "待补正", "证据齐全": False,
            "服务开始日": None, "签约日": None, "网签日": None, "过户日": None,
            "交易终止日": None, "退费申请日": None, "承诺退款日": None, "实际退款日": None}


def analyze(fields):
    missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    values = {name: parse_money(get_text(fields, name)) for name in MONEY_FIELDS}
    if not filled(get_text(fields, "已退款")):
        values["已退款"] = 0.0
    if not filled(get_text(fields, "优惠减免")):
        values["优惠减免"] = 0.0
    invalid = []
    if filled(get_text(fields, "已付中介费")) and (values["已付中介费"] is None or values["已付中介费"] < 0):
        invalid.append("已付中介费")
    for name in MONEY_FIELDS:
        if name == "已付中介费":
            continue
        if filled(get_text(fields, name)) and (values[name] is None or values[name] < 0):
            invalid.append(name)
    if values["费率"] is not None and values["费率"] > 100:
        invalid.append("费率")
    if missing or invalid:
        notes = (["核心字段缺失：" + "、".join(missing)] if missing else [])
        if invalid:
            notes.append("无效字段：" + "、".join(invalid))
        return empty_result(missing, invalid, notes)

    paid, refunded, claimed = values["已付中介费"], values["已退款"], values["机构扣款"]
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - values["规则扣款"], 2)) if claimed is not None and values["规则扣款"] is not None else None
    displayed = values["页面显示应退"]
    display_base = pending if pending is not None else unreturned
    display_gap = max(0.0, round(display_base - displayed, 2)) if displayed is not None else None
    house, rate, quoted, discount = values["房屋成交价"], values["费率"], values["报价中介费"], values["优惠减免"]
    rate_expected = round(house * rate / 100, 2) if house is not None and rate is not None else None
    quote_payable = max(0.0, round(quoted - discount, 2)) if quoted is not None else None
    paid_quote_gap = max(0.0, round(paid - quote_payable, 2)) if quote_payable is not None else None
    rate_quote_gap = max(0.0, round(rate_expected - quoted, 2)) if rate_expected is not None and quoted is not None else None
    started, signed = parse_date(get_text(fields, "服务开始日")), parse_date(get_text(fields, "签约日"))
    online, transferred = parse_date(get_text(fields, "网签日")), parse_date(get_text(fields, "过户日"))
    terminated, requested = parse_date(get_text(fields, "交易终止日")), parse_date(get_text(fields, "退费申请日"))
    promised, refunded_at = parse_date(get_text(fields, "承诺退款日")), parse_date(get_text(fields, "实际退款日"))
    normal, risks, critical = [], [], []
    role, kind, state = role_kind(get_text(fields, "交易角色")), deal_kind(get_text(fields, "交易类型")), deal_state(get_text(fields, "交易状态"))
    reason, rule = reason_kind(get_text(fields, "终止原因")), rule_kind(get_text(fields, "退费规则"))
    normal.extend(["交易角色：%s；交易类型：%s" % (role, kind), "交易状态：%s；终止原因：%s" % (state, reason),
                   "退费规则：%s" % rule,
                   "已付中介费 %s，已退款 %s，现金未退 %s" % (money(paid), money(refunded), money(unreturned))])
    if paid == 0:
        normal.append("中介费实付为0，按尚未支付或费用未实际交付核查，不生成现金退款余额")
    if claimed is not None:
        normal.append("机构主张扣款 %s，按机构方案尚待退 %s" % (money(claimed), money(pending)))
    elif unreturned > 0.01:
        risks.append("机构未明确扣款项目与退费方案，现金未退处理依据不足")
    if values["规则扣款"] is not None:
        normal.append("规则约定扣款 %s，机构超过规则差额 %s" %
                      (money(values["规则扣款"]), money(rule_gap) if rule_gap is not None else "待机构扣款确认"))
    elif claimed is not None and claimed > 0:
        risks.append("机构主张扣款但未填写规则约定扣款，无法核对差额")
    if displayed is not None:
        normal.append("结算单显示应退 %s，与机构方案余额差额 %s" % (money(displayed), money(display_gap)))
        if display_gap > 0.01:
            risks.append("结算单显示应退低于核算余额，需核对退费口径")
    if rate_expected is not None:
        normal.append("成交价 %s × 费率 %s%% = 费率测算 %s；仅作报价核对" %
                      (money(house), ("%g" % rate), money(rate_expected)))
    if quoted is not None:
        normal.append("报价中介费 %s，优惠减免 %s，优惠后报价 %s，实付超优惠报价 %s" %
                      (money(quoted), money(discount), money(quote_payable), money(paid_quote_gap)))
    if values["已开票金额"] is not None:
        normal.append("已开票金额 %s；开票不代表费用必然不可退，需同步核对红冲或重开" % money(values["已开票金额"]))
    if role == "未明确":
        risks.append("交易角色未明确，需区分买方与卖方委托及各自佣金")
    if kind == "未明确":
        risks.append("交易类型未明确，需区分新房与二手房")
    elif kind == "房屋租赁（不适用）":
        risks.append("房屋租赁不适用本技能，请使用租赁押金与中介费专项工具")
    if state == "未明确":
        risks.append("交易状态未明确，需核对签约、网签、过户或终止节点")
    if reason == "未明确":
        risks.append("终止原因未明确，需区分贷款、资格、房屋权利、服务瑕疵与个人原因")
    if rule == "未明确":
        risks.append("退费规则未明确，需保存居间合同完整条款")
    elif rule in ("需核对原文", "有条件/协商扣款"):
        risks.append("退费规则需核对完整原文、触发条件和扣款计算过程")
    if kind != "房屋租赁（不适用）" and kind != "未明确" and state == "已过户/交易完成" and unreturned > 0.01:
        risks.append("交易已完成但仍有中介费未退，需核对是否有独立于成交结果的退费约定")
    if refunded > paid + 0.01:
        critical.append("已退款超过已付中介费")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构主张扣款超过现金未退余额")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构主张扣款超过规则约定扣款 %s" % money(rule_gap))
    if rule == "未成交/特定失败全退" and state in ("交易终止/未成交", "已带看/未签约", "未带看/未开始"):
        if claimed is not None and claimed > 0.01:
            critical.append("已填规则约定未成交或特定失败全退，但机构仍扣款 %s" % money(claimed))
    if paid_quote_gap is not None and paid_quote_gap > 0.01:
        critical.append("实付中介费超过优惠后报价 %s" % money(paid_quote_gap))
    if rate_quote_gap is not None and rate_quote_gap > 0.01:
        risks.append("费率测算中介费高于报价 %s，需核对成交价、费率与优惠口径" % money(rate_quote_gap))
    if quoted is None and discount > 0:
        risks.append("填写优惠减免但未填写优惠前报价，无法核对实付金额")
    if values["已开票金额"] is not None and values["已开票金额"] > paid + 0.01:
        risks.append("开票金额超过实付中介费，需核对发票、优惠和付款主体")
    if signed and started and signed < started:
        critical.append("签约日早于服务开始日，时间线异常")
    if online and signed and online < signed:
        critical.append("网签日早于居间合同签约日，时间线异常")
    if transferred and online and transferred < online:
        critical.append("过户日早于网签日，时间线异常")
    if transferred and signed and not online and transferred < signed:
        critical.append("过户日早于居间合同签约日，时间线异常")
    if terminated and started and terminated < started:
        critical.append("交易终止日早于服务开始日")
    if requested and terminated and requested < terminated:
        risks.append("退费申请日早于交易终止日，需核对是否为其他事项")
    if refunded_at and requested and refunded_at < requested:
        risks.append("退款到账日早于退费申请日，需核对是否为其他交易")
    for name, value in (("服务开始日", started), ("签约日", signed), ("网签日", online), ("过户日", transferred),
                        ("交易终止日", terminated), ("退费申请日", requested), ("承诺退款日", promised)):
        if filled(get_text(fields, name)) and value is None:
            risks.append("%s格式无效" % name)
    status = norm(get_text(fields, "结算状态"))
    if any(word in status for word in ("已结清", "已退款", "处理完成")):
        status_balance = pending if pending is not None else unreturned
        if status_balance > 0.01:
            critical.append("结算状态写已处理，但对应核算余额仍未退 %s" % money(status_balance))
    elif unreturned <= 0.01:
        normal.append("已退款与已付中介费能够对应，未发现现金未退余额")

    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    if claimed is not None and claimed <= 0:
        evidence["收费清单"] = None
    if refunded <= 0:
        evidence["退款流水"] = None
    if state in ("未带看/未开始", "已带看/未签约"):
        evidence["交易材料"] = None
    if unreturned <= 0 and claimed is None:
        evidence["退费方案"] = None
    reply = norm(get_text(fields, "沟通记录"))
    if reply:
        evidence["沟通记录"] = False if reply in ("无", "没有", "否") else True
    missing_evidence = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and
               not (name == "收费清单" and claimed is not None and claimed <= 0) and
               not (name == "退款流水" and refunded <= 0) and
               not (name == "交易材料" and state in ("未带看/未开始", "已带看/未签约")) and
               not (name == "退费方案" and unreturned <= 0 and claimed is None)]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if refunded > 0 and evidence.get("退款流水") is not True:
        risks.append("已填报退款但缺少对应到账流水")
    if not filled(get_text(fields, "合同号")):
        risks.append("未填写居间合同号，机构可能无法定位委托与收费记录")
    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"),
            "交易角色": role, "交易类型": kind, "交易状态": state, "终止原因": reason, "退费规则": rule,
            "核心信息缺失": [], "无效字段": [], "已付中介费": paid, "已退款": refunded,
            "机构扣款": claimed, "规则扣款": values["规则扣款"], "现金未退": unreturned,
            "按机构主张尚待退": pending, "规则扣款差额": rule_gap, "页面应退差额": display_gap,
            "费率测算中介费": rate_expected, "优惠后报价": quote_payable, "实付超优惠报价": paid_quote_gap,
            "费率与报价差额": rate_quote_gap, "正常项": normal, "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not missing_evidence and not unknown else "不足",
            "证据齐全": not missing_evidence and not unknown, "证据": evidence,
            "服务开始日": started, "签约日": signed, "网签日": online, "过户日": transferred,
            "交易终止日": terminated, "退费申请日": requested, "承诺退款日": promised, "实际退款日": refunded_at}


def check_overdue(result, base_date):
    promised = result.get("承诺退款日")
    pending = result.get("按机构主张尚待退")
    unresolved = pending if pending is not None else result.get("现金未退")
    if unresolved is None or unresolved <= 0.01 or not promised:
        return
    if promised < base_date:
        result["重大问题"].append("超过承诺退款日期仍有未处理现金余额 %s" % money(unresolved))
        result["结论"] = "不通过"
    else:
        result["风险提示"].append("承诺退款日期尚未超过，未处理现金余额 %s；到期后再复核" % money(unresolved))
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    paid = money(result["已付中介费"]) if result.get("已付中介费") is not None else "无效"
    claimed = money(result["机构扣款"]) if result.get("机构扣款") is not None else "未填"
    pending = money(result["按机构主张尚待退"]) if result.get("按机构主张尚待退") is not None else "待机构方案确认"
    lines = ["# 房屋买卖中介费退还核查报告", "", "报告基准日：%s" % base_date.isoformat(), "",
             "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"],
             "- 交易角色：%s" % result.get("交易角色"), "- 交易类型：%s" % result.get("交易类型"),
             "- 交易状态：%s" % result.get("交易状态"), "- 终止原因：%s" % result.get("终止原因"),
             "- 退费规则：%s" % result.get("退费规则"), "- 已付中介费：%s" % paid,
             "- 已退款：%s" % money(result.get("已退款", 0)),
             "- 现金未退：%s" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
             "- 按机构主张尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、委托与交易时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 中介机构 | %s |" % (get_text(fields, "机构") or "未填"),
              "| 居间合同号（脱敏） | %s |" % mask_id(get_text(fields, "合同号")),
              "| 服务开始日 | %s |" % fmt_date(result.get("服务开始日")),
              "| 居间合同签约日 | %s |" % fmt_date(result.get("签约日")),
              "| 网签日 | %s |" % fmt_date(result.get("网签日")),
              "| 过户日 | %s |" % fmt_date(result.get("过户日")),
              "| 交易终止日 | %s |" % fmt_date(result.get("交易终止日")),
              "| 退费申请日 | %s |" % fmt_date(result.get("退费申请日")),
              "| 承诺退款日 | %s |" % fmt_date(result.get("承诺退款日")),
              "| 实际退款日 | %s |" % fmt_date(result.get("实际退款日")), "",
              "## 三、中介费、报价与退款金额对照", "", "| 项目 | 金额/状态 |", "| --- | --- |",
              "| 已付中介费 | %s |" % paid, "| 已退款 | %s |" % money(result.get("已退款", 0)),
              "| 机构主张扣款 | %s |" % claimed,
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 结算单显示应退 | %s |" % (money(parse_money(get_text(fields, "页面显示应退"))) if parse_money(get_text(fields, "页面显示应退")) is not None else "未填"),
              "| 现金未退 | %s |" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
              "| 按机构主张尚待退 | %s |" % pending,
              "| 费率测算中介费 | %s |" % (money(result["费率测算中介费"]) if result.get("费率测算中介费") is not None else "未填/无法计算"),
              "| 优惠后报价 | %s |" % (money(result["优惠后报价"]) if result.get("优惠后报价") is not None else "未填"),
              "| 实付超优惠报价 | %s |" % (money(result["实付超优惠报价"]) if result.get("实付超优惠报价") is not None else "无法计算"), "",
              "现金未退按已付中介费减已退款核算；买方和卖方佣金、优惠减免、开票金额分别核对，不互相替代。",
              "费率测算仅用于报价核对，不自动确定中介费收费标准或合同效力；机构方案余额不等于法定应退金额。", "",
              "## 四、服务履约、退费规则与费用核查", "",
              "- 交易角色：%s；交易类型：%s" % (result.get("交易角色"), result.get("交易类型")),
              "- 交易状态：%s；终止原因：%s" % (result.get("交易状态"), result.get("终止原因")),
              "- 退费规则：%s" % result.get("退费规则"),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 结算单显示应退与机构方案余额差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"), "",
              "未带看、已带看、已签约、已网签和已过户分别核对服务节点与收费触发条件；贷款失败、资格未通过、房屋权利障碍、个人原因和中介服务瑕疵分别处理。",
              "“签约后不退”等条款只作合同原文与协商线索，不自动认定有效或无效；开票不自动排除退款，需核对红冲或重开安排。",
              "现金未退、规则差额、页面差额和费率报价差额属于不同口径，不直接叠加为最终应退金额。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    if not result.get("重大问题") and not result.get("风险提示"):
        lines.append("- 按已填信息未发现明显金额、时间线或退费规则矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" %
                     (name, "已填" if state is True else ("不适用/无需" if state is None else "待补")))
    lines += ["", "截图保留机构名称、合同号、房屋信息脱敏、服务节点、金额与完整上下文；原始付款、网签和沟通凭证由用户自行保管。",
              "", "## 六、退款余额与协商文本", "", "本次填报按机构主张尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；买方与卖方佣金、报价优惠、服务扣款和开票处理应分别核对，最终以合同、服务事实和有权机关处理为准。", "",
              "协商申诉文本：", "",
              "> 居间合同 %s 由本人作为%s委托，交易类型为%s，服务开始日为 %s，当前状态为%s，终止原因为%s。已付中介费 %s、已退款 %s，机构主张扣款 %s，按机构方案尚待退 %s。请提供居间合同、收费清单、实际服务记录、签约网签或过户节点、扣款依据和退款日期。请说明退费条款如何适用于本次%s，并确认最终退款金额、开票处理与到账时间。" %
              (mask_id(get_text(fields, "合同号")), result.get("交易角色"), result.get("交易类型"),
               fmt_date(result.get("服务开始日")), result.get("交易状态"), result.get("终止原因"), paid,
               money(result.get("已退款", 0)), claimed, pending, result.get("终止原因")),
              "", "## 七、机构、支付渠道与投诉路径", "",
              "1. 向中介机构提交书面退费核查申请，要求列明服务节点、收费依据和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。",
              "3. 未解决时向属地住房和城乡建设、市场监管部门或全国12315平台投诉；可向当地房地产经纪行业协会申请调解。",
              "4. 涉及大额佣金、格式条款或服务欺诈时咨询律师，并视情况申请调解、仲裁或诉讼；涉嫌诈骗时及时报警。", "",
              "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if result.get("机构扣款") is None and (result.get("现金未退") or 0) > 0.01:
        actions.append("要求机构书面明确总扣款项目、适用退费条款和退款日期")
    if result.get("规则扣款差额") is not None and result["规则扣款差额"] > 0.01:
        actions.append("对机构扣款超过规则约定扣款的差额提交书面异议")
    if result.get("实付超优惠报价") is not None and result["实付超优惠报价"] > 0.01:
        actions.append("核对实付中介费超过优惠后报价的差额与收款主体")
    if result.get("交易状态") == "已过户/交易完成" and (result.get("现金未退") or 0) > 0.01:
        actions.append("核对交易完成后退费争议是否有独立合同约定")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if result.get("按机构主张尚待退") is not None and result["按机构主张尚待退"] > 0.01:
        actions.append("按机构方案尚待退金额提交退款申请，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、居间合同与原始流水，出现新扣款时继续按合同号核查。")
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息核算，不连接中介机构、住建部门、支付渠道或监管后台，不修改合同，不发起退款。",
              "现金未退、规则差额、页面差额和费率报价差额属于不同核对口径，不直接相加为最终应退金额；最终以合同规则、服务证据和有权机关处理为准。",
              "本报告不保证处理结果，不构成法律意见。房屋租赁争议不适用本技能。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in ("服务开始日", "签约日", "网签日", "过户日", "交易终止日", "退费申请日", "承诺退款日", "实际退款日"):
        data[key] = fmt_date(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="房屋买卖中介费退还核查")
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
