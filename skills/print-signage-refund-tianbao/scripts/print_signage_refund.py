import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("制作机构", "广告公司", "印刷厂", "图文店", "商家"), "订单号": ("制作订单号", "合同号", "订单编号"),
    "制作类型": ("项目类型", "制作项目", "标牌类型", "印刷类型"), "订单状态": ("制作状态", "生产状态", "进度"),
    "退订原因": ("取消原因", "退款原因", "争议原因"), "退费规则": ("制作退订规则", "退款条款", "取消规则"),
    "已付款": ("已付制作费", "实付金额", "累计付款"), "已退款": ("已退制作费", "退款金额"),
    "机构扣款": ("机构主张扣款", "平台扣款", "商家扣款"), "规则扣款": ("规则约定扣款", "合同应扣", "约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额", "结算单显示应退"),
    "设计费已发生": ("已发生设计费", "设计费"), "制版费已发生": ("已发生制版费", "制版费", "打版费"),
    "材料费已发生": ("已发生材料费", "材料费"), "制作安装费已发生": ("已发生制作安装费", "制作费", "安装费", "加工费"),
    "运输费已发生": ("已发生运输费", "运输费", "运费"), "改单费": ("改稿费", "变更费用"),
    "平台手续费": ("平台服务费", "退款手续费"), "下单日": ("订单创建日", "付款日"),
    "定稿确认日": ("设计定稿日", "文件确认日", "确认日"), "开单生产日": ("开单日", "投产日", "生产开始日"),
    "计划交付日": ("约定交付日", "交付日期", "预计交付日"), "实际交付日": ("交付日", "安装完成日", "完成日"),
    "取消申请日": ("申请退订日", "取消订单日"), "承诺退款日": ("承诺退款日期", "预计退款日"),
    "实际退款日": ("退款到账日", "退款日期"), "问题描述": ("问题", "争议描述"),
    "制作订单": ("订单截图", "下单记录"), "制作合同": ("制作协议", "服务合同", "加工合同"),
    "报价单": ("报价明细", "费用清单"), "定稿确认": ("定稿记录", "设计确认", "客户确认"),
    "打样记录": ("打样凭证", "样品确认"), "生产记录": ("制作记录", "开料记录", "生产凭证"),
    "交付安装记录": ("交付记录", "安装记录", "签收单"), "退订方案": ("退款方案", "取消结算单"),
    "退款流水": ("退款凭证", "退款到账流水"), "沟通记录": ("客服回复", "协商记录"),
}
CORE_FIELDS = ("问题描述", "制作类型", "订单状态", "已付款")
COST_FIELDS = ("设计费已发生", "制版费已发生", "材料费已发生", "制作安装费已发生", "运输费已发生")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退") + COST_FIELDS + ("改单费", "平台手续费")
EVIDENCE_FIELDS = ("制作订单", "制作合同", "报价单", "定稿确认", "打样记录", "生产记录", "交付安装记录", "退订方案", "退款流水", "沟通记录")
DATE_FIELDS = ("下单日", "定稿确认日", "开单生产日", "计划交付日", "实际交付日", "取消申请日", "承诺退款日", "实际退款日")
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
    if any(word in text for word in ("标牌", "标识", "灯箱", "发光字", "广告牌")):
        return "标识标牌"
    if any(word in text for word in ("喷绘", "写真", "展架", "易拉宝", "海报")):
        return "喷绘写真"
    if any(word in text for word in ("包装", "纸盒", "彩盒")):
        return "包装印刷"
    if any(word in text for word in ("印刷", "宣传单", "手册", "不干胶", "画册", "折页")):
        return "印刷宣传品"
    if any(word in text for word in ("打印", "装订", "图文", "名片")):
        return "图文打印装订"
    return "未明确"


def order_state(value):
    text = norm(value)
    if "取消" in text or "退订" in text:
        return "已取消"
    if any(word in text for word in ("已交付", "已安装", "已签收", "已收货")):
        return "已交付/已安装"
    if any(word in text for word in ("制作完成", "已完成", "待交付", "待安装")):
        return "制作完成/待交付"
    if any(word in text for word in ("制作中", "已开单", "生产中", "已投产", "已加工")):
        return "已开单/制作中"
    if any(word in text for word in ("已打样", "待定稿", "打样中")):
        return "已打样/待定稿"
    if any(word in text for word in ("已付定金", "待设计", "设计中", "已下单")):
        return "已付定金/待设计"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    for words, label in ((("设计不符", "设计不满意", "多次修改"), "设计不符/多次修改"),
                        (("延期", "逾期", "未按约定交付"), "延期交付"),
                        (("质量", "瑕疵", "尺寸错误", "色差", "安装不符"), "质量瑕疵/尺寸错误"),
                        (("无法履约", "机构取消", "门店停业"), "机构无法履约"),
                        (("重复", "误下单"), "重复下单/操作失误"),
                        (("需求变更", "客户取消", "临时取消", "个人原因"), "客户取消/需求变更")):
        if any(word in text for word in words):
            return label
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text) or text == "未明确":
        return "未明确"
    if any(word in text for word in ("定稿前全退", "未定稿全退", "设计前全退", "全额退")):
        return "定稿前全退"
    if any(word in text for word in ("打样后", "分阶段", "阶段收费", "按进度")):
        return "分阶段收费"
    if any(word in text for word in ("据实结算", "实际发生", "扣成本", "已发生费用", "成本结算")):
        return "按已发生费用结算"
    if any(word in text for word in ("制作后不退", "开始制作不退", "制作开始后不退", "开单后不退", "一经生产不退")):
        return "制作开始后不退"
    if any(word in text for word in ("质量不符", "重做", "瑕疵退款")):
        return "质量不符重做/退款"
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


def evidence_exempt(name, state, refunded, unreturned, has_costs):
    if name == "交付安装记录":
        return state != "已交付/已安装"
    if name == "生产记录":
        return state in ("已付定金/待设计", "已打样/待定稿", "已取消")
    if name == "打样记录":
        return not has_costs and state in ("已付定金/待设计", "已取消")
    if name == "定稿确认":
        return state in ("已付定金/待设计", "已取消")
    if name == "退款流水":
        return refunded <= 0
    if name == "退订方案":
        return unreturned <= 0.01
    return False


def empty_result(missing, invalid, notes):
    return {"结论": "待补正", "制作类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确",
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
    has_costs = any(values[name] is not None and values[name] > 0.01 for name in COST_FIELDS)
    incurred = round(sum(values[name] for name in COST_FIELDS if values[name] is not None), 2) if any(values[name] is not None for name in COST_FIELDS) else None
    incurred_gap = max(0.0, round(claimed - incurred, 2)) if claimed is not None and incurred is not None else None
    dates = {name: parse_date(get_text(fields, name)) for name in DATE_FIELDS}
    kind = service_kind(get_text(fields, "制作类型"))
    state = order_state(get_text(fields, "订单状态"))
    reason = reason_kind(get_text(fields, "退订原因"))
    rule = rule_kind(get_text(fields, "退费规则"))
    normal, risks, critical = [], [], []
    normal.extend(["制作类型：%s；订单状态：%s" % (kind, state), "退订原因：%s；退费规则：%s" % (reason, rule),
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
        normal.append("设计、制版、材料、制作安装和运输费已发生参考合计 %s，不自动等于可扣款" % money(incurred))
    for name in COST_FIELDS:
        if values[name] is not None:
            normal.append("%s %s" % (name, money(values[name])))
    if values["改单费"] is not None:
        normal.append("改单费 %s，需核对修改次数、确认记录与收费依据" % money(values["改单费"]))
    if values["平台手续费"] is not None:
        normal.append("平台手续费 %s 单列核对，需提供收费依据" % money(values["平台手续费"]))
        if values["平台手续费"] > 0.01:
            risks.append("已填平台手续费，需核对公示规则、退款原因与实际扣款路径")
    if kind == "未明确":
        risks.append("制作类型未明确，需区分标牌、印刷、喷绘、图文打印与包装")
    if state == "未明确":
        risks.append("订单状态未明确，需核对设计、定稿、开单、生产、交付与安装节点")
    if reason == "未明确":
        risks.append("退订原因未明确，需区分需求变更、设计不符、延期、质量瑕疵与无法履约")
    if rule == "未明确":
        risks.append("退费规则未明确，需保存制作合同完整条款")
    elif rule in ("需核对原文", "有条件/协商扣款", "分阶段收费"):
        risks.append("退费规则需核对完整原文、触发条件、阶段比例与计算过程")
    if refunded > paid + 0.01:
        critical.append("已退款超过已付款")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过现金未退余额")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构扣款超过规则约定扣款 %s" % money(rule_gap))
    if rule == "定稿前全退" and claimed is not None and claimed > 0.01:
        if not dates["定稿确认日"] and not dates["开单生产日"]:
            critical.append("规则约定定稿前全退，但未填定稿或开单依据，机构仍扣款 %s" % money(claimed))
        elif dates["定稿确认日"] and dates["取消申请日"] and dates["定稿确认日"] > dates["取消申请日"]:
            critical.append("取消早于定稿确认，机构仍按定稿后规则扣款 %s" % money(claimed))
    if rule == "制作开始后不退" and state in ("已付定金/待设计", "已打样/待定稿", "已取消"):
        risks.append("制作尚未见开单记录却适用制作开始后不退，需核对完整条款与实际生产")
    if rule == "质量不符重做/退款" and reason != "质量瑕疵/尺寸错误":
        risks.append("适用质量不符规则但退订原因不是质量瑕疵，需核对触发条件")
    if values["改单费"] is not None and values["改单费"] > 0.01:
        if not dates["定稿确认日"]:
            risks.append("已填改单费但无定稿确认日，需核对是否属于设计修改或重复收费")
        if rule == "定稿前全退":
            critical.append("规则约定定稿前全退，但另收改单费 %s" % money(values["改单费"]))
    early_state = state in ("已付定金/待设计", "已打样/待定稿", "已取消")
    if early_state and not dates["开单生产日"] and any(values[name] is not None and values[name] > 0.01 for name in ("制版费已发生", "材料费已发生", "制作安装费已发生")):
        risks.append("未见开单生产却填制版、材料或制作安装费用，需核对是否属于本订单")
    if values["设计费已发生"] is not None and values["设计费已发生"] > 0.01 and state == "已付定金/待设计":
        risks.append("待设计状态已填设计费，需核对设计成果与确认记录")
    if values["运输费已发生"] is not None and values["运输费已发生"] > 0.01 and not dates["实际交付日"]:
        risks.append("已填运输费但无实际交付日，需核对运输任务与签收记录")
    if incurred_gap is not None and incurred_gap > 0.01:
        risks.append("机构扣款高于已填五项费用参考合计 %s，需核对其他依据" % money(incurred_gap))
    for later, earlier in (("定稿确认日", "下单日"), ("开单生产日", "下单日"), ("实际交付日", "下单日"),
                           ("取消申请日", "下单日"), ("实际退款日", "取消申请日")):
        if dates[later] and dates[earlier] and dates[later] < dates[earlier]:
            critical.append("%s早于%s，时间线异常" % (later, earlier))
    if dates["开单生产日"] and dates["定稿确认日"] and dates["开单生产日"] < dates["定稿确认日"]:
        critical.append("开单生产日早于定稿确认日，需核对是否未经确认先行制作")
    if dates["实际交付日"] and dates["计划交付日"] and dates["实际交付日"] > dates["计划交付日"]:
        critical.append("实际交付晚于计划交付日，存在延期交付")
    if dates["开单生产日"] and dates["取消申请日"] and dates["开单生产日"] > dates["取消申请日"]:
        risks.append("取消申请后仍有开单生产记录，需核对取消是否生效及追加授权")
    if dates["实际交付日"] and dates["取消申请日"] and dates["实际交付日"] > dates["取消申请日"]:
        risks.append("取消申请后仍有实际交付记录，需核对取消是否生效及追加授权")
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
    exempted = set()
    for name in EVIDENCE_FIELDS:
        if evidence_exempt(name, state, refunded, unreturned, has_costs):
            evidence[name] = None
            exempted.add(name)
    if dates["定稿确认日"]:
        evidence["定稿确认"] = evidence_state(get_text(fields, "定稿确认"))
        exempted.discard("定稿确认")
    production_costs = any(values[name] is not None and values[name] > 0.01 for name in ("制版费已发生", "材料费已发生", "制作安装费已发生"))
    if dates["开单生产日"] or production_costs:
        evidence["生产记录"] = evidence_state(get_text(fields, "生产记录"))
        exempted.discard("生产记录")
    if dates["实际交付日"]:
        evidence["交付安装记录"] = evidence_state(get_text(fields, "交付安装记录"))
        exempted.discard("交付安装记录")
    missing_evidence = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and name not in exempted]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if dates["定稿确认日"] and evidence.get("定稿确认") is not True:
        risks.append("已填定稿确认日但定稿确认证据未齐全")
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写制作订单号，机构可能无法定位设计、生产与扣款记录")
    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"), "制作类型": kind,
            "订单状态": state, "退订原因": reason, "退费规则": rule, "核心信息缺失": [], "无效字段": [],
            "已付款": paid, "已退款": refunded, "机构扣款": claimed, "规则扣款": values["规则扣款"],
            "现金未退": unreturned, "按机构方案尚待退": pending, "规则扣款差额": rule_gap,
            "页面应退差额": display_gap, "已发生费用参考": incurred, "扣款超已发生费用参考": incurred_gap,
            "正常项": normal, "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not missing_evidence and not unknown else "不足",
            "证据齐全": not missing_evidence and not unknown, "证据": evidence,
            **{name: values[name] for name in COST_FIELDS + ("改单费", "平台手续费")}, **dates}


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
    lines = ["# 标牌印刷制作退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 制作类型：%s" % result.get("制作类型"),
             "- 订单状态：%s" % result.get("订单状态"), "- 退订原因：%s" % result.get("退订原因"),
             "- 退费规则：%s" % result.get("退费规则"), "- 已付款：%s" % paid,
             "- 已退款：%s" % money(result.get("已退款", 0)),
             "- 现金未退：%s" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
             "- 按机构方案尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、设计、生产与退订时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 机构 | %s |" % (get_text(fields, "机构") or "未填"),
              "| 制作订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号"))]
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
              "设计、制版、材料、制作安装、运输、改单和平台费用分别核对；税费、加急费与第三方代垫不自动并入可扣款。", "",
              "## 四、制作节点与退费核查", "", "- 制作类型：%s；订单状态：%s" % (result.get("制作类型"), result.get("订单状态")),
              "- 退订原因：%s；退费规则：%s" % (result.get("退订原因"), result.get("退费规则")),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 扣款超已发生费用参考：%s" % (money(result["扣款超已发生费用参考"]) if result.get("扣款超已发生费用参考") is not None else "无法计算"), "",
              "定稿前全退、分阶段收费、按已发生费用结算和制作开始后不退分别核对；未填定稿或开单依据时不默认费用已经发生。",
              "设计费、制版费、材料费、制作安装费、运输费、改单费和平台手续费属于不同口径，不直接相加为最终应退金额。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    if not result.get("重大问题") and not result.get("风险提示"):
        lines.append("- 按已填信息未发现明显金额、时间线或退费规则矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/待确认" if state is None else "待补")))
    lines += ["", "截图保留机构名称、脱敏订单号、制作内容、尺寸材质、定稿版本、金额与完整上下文；原始合同、报价、打样、生产、交付和沟通凭证由用户自行保管。",
              "客户源文件、商标、二维码、联系人和支付信息含敏感内容，应单独脱敏保管，不放入公开投诉附件。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；设计、制版、材料、制作安装、运输、改单、平台手续费和第三方代垫应分别核对，最终以合同、制作事实和有权机关处理为准。", "",
              "协商申诉文本：", "",
              "> 本人通过%s委托制作%s，订单号 %s，当前状态为%s，退订原因为%s。累计已付款 %s、已退款 %s，机构扣款 %s，按机构方案尚待退 %s。请提供制作订单、制作合同、报价单、定稿确认、打样与生产记录、交付安装记录和扣款依据，逐项说明设计费、制版费、材料费、制作安装费、运输费、改单费及平台手续费如何适用于本次退订，并确认退款日期。" %
              (get_text(fields, "机构") or "该机构", result.get("制作类型"), mask_id(get_text(fields, "订单号")), result.get("订单状态"),
               result.get("退订原因"), paid, money(result.get("已退款", 0)), claimed, pending),
              "", "## 七、机构、平台与投诉路径", "",
              "1. 向制作机构或下单平台提交书面退订退款核查申请，要求列明定稿、开单、生产、交付节点、费用依据和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；涉及广告设施设置、消防验收或施工安全时另向主管部门咨询。",
              "4. 涉及大额制作费、格式条款、隐私泄露或服务欺诈时咨询律师；涉嫌诈骗及时报警。", "",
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
        actions.append("核对机构扣款高于已填五项费用参考的构成与凭证")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if (result.get("按机构方案尚待退") or 0) > 0.01:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、制作订单、定稿与生产记录、交付凭证和原始流水，出现新扣款时继续按订单号核查。")
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接制作机构、下单平台、支付渠道或监管后台，不修改源文件，不发起退款。",
              "现金未退、规则差额、页面差额和已发生费用参考属于不同核对口径，不直接相加为最终应退金额。",
              "本报告不保证处理结果，不构成法律意见，不替代律师意见；不评价设计作品艺术价值，不指导违法广告内容制作。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in DATE_FIELDS:
        data[key] = fmt_date(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="标牌印刷制作退订退款核查")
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
