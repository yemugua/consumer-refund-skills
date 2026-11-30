import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("口腔机构", "口腔医院", "牙科诊所", "门诊"), "订单号": ("种植牙订单号", "治疗订单号", "就诊卡号", "病历号", "治疗单号"),
    "服务类型": ("种植项目", "项目名称"), "订单状态": ("治疗状态", "进度", "就诊状态"),
    "退订原因": ("退费原因", "取消原因", "退款原因", "争议原因"), "退费规则": ("种植牙退费条款", "退款条款", "退费条款原文", "取消条款"),
    "已付款": ("累计付款", "实付金额", "已付治疗费"), "已退款": ("已退治疗费", "退款金额"),
    "机构扣款": ("机构主张扣款", "平台扣款", "商家扣款"), "规则扣款": ("规则约定扣款", "合同应扣", "约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额", "结算单显示应退"), "定金已付": ("种植牙定金", "已付定金"),
    "卡余额": ("诊疗卡余额", "账户余额", "预缴余额"), "计费数量": ("种植数量", "颗数", "数量"),
    "计费单位": ("计价单位", "收费单位"), "计费单价": ("单颗种植价", "每颗单价", "种植单价"),
    "初诊检查费": ("挂号费", "检查费", "初诊费"), "影像检查费": ("CBCT费", "牙片费", "全景片费", "CT费"),
    "拔牙费": ("拔除患牙费", "拔牙手术费"), "植骨费": ("骨粉费", "植骨手术费", "GBR费"),
    "膜处理费": ("屏障膜费", "膜费", "引导膜费用"), "种植体植入费": ("种植体费", "种植手术费", "植入费"),
    "愈合基台费": ("基台费", "愈合基台费用"), "牙冠修复费": ("牙冠费", "冠修复费", "全瓷冠费"),
    "麻醉费": ("局麻费", "麻醉费用"), "药费": ("医药费", "药费材料费"),
    "加急费": ("加急服务费", "加急费用"), "平台手续费": ("平台服务费", "退款手续费"),
    "下单日": ("预约日", "订单创建日"), "预约到诊日": ("预约就诊日", "约定到诊日"),
    "实际到诊日": ("初诊日", "到诊日", "就诊日"), "方案确认日": ("治疗方案确认日", "项目确认日"),
    "初诊检查日": ("初诊完成日", "检查完成日"), "影像检查日": ("拍片日", "CBCT检查日", "影像完成日"),
    "拔牙日": ("患牙拔除日", "拔牙手术日"), "植骨日": ("植骨手术日", "骨粉植入日"),
    "膜处理日": ("屏障膜处理日", "膜处理手术日", "引导膜处理日"),
    "植入日": ("种植体植入日", "种植手术日", "种牙日"), "愈合基台日": ("基台安装日", "愈合基台安装日"),
    "牙冠日": ("牙冠戴牙日", "戴牙日", "牙冠完成日"), "复查日": ("术后复查日", "复诊日"),
    "治疗完成日": ("治疗结束日", "项目完工日"), "交付日": ("牙冠交付日", "最终交付日"),
    "验收日": ("患者确认日", "确认验收日", "最终确认日"), "取消申请日": ("取消日", "退订申请日"),
    "承诺退款日": ("承诺退款日期", "预计退款日"), "实际退款日": ("退款到账日", "退款日期"),
    "牙位信息": ("缺牙位置", "缺牙牙位", "种植牙位"), "治疗阶段": ("当前阶段", "治疗进度"),
    "问题描述": ("问题", "争议描述"), "服务订单": ("订单截图", "种植牙订单"), "服务协议": ("治疗协议", "治疗合同", "种植牙协议", "知情同意书", "退费协议"),
    "付款流水": ("付款凭证", "支付记录", "预缴凭证"), "预约记录": ("预约截图", "改期记录", "取消记录"),
    "病历记录": ("门诊病历", "电子病历", "病史记录"), "初诊检查记录": ("检查记录", "初诊记录"),
    "影像记录": ("CBCT报告", "牙片记录", "影像资料"), "治疗方案": ("治疗方案确认单", "种植方案", "项目确认单"),
    "拔牙记录": ("拔牙手术记录", "拔除记录"), "植骨记录": ("植骨手术记录", "骨粉使用记录"),
    "膜处理记录": ("屏障膜记录", "膜处理手术记录", "引导膜记录"),
    "植入记录": ("种植手术记录", "种植体记录", "植体登记信息"), "基台记录": ("基台安装记录", "愈合基台记录"),
    "牙冠记录": ("牙冠修复记录", "戴牙记录"), "复查记录": ("复诊记录", "术后复查记录"),
    "交付验收记录": ("交付记录", "验收记录", "戴牙确认单"), "退费方案": ("退款方案", "退订结算单"),
    "退款流水": ("退款凭证", "退款到账流水"), "沟通记录": ("客服回复", "协商记录"),
}
CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("初诊检查费", "影像检查费", "拔牙费", "植骨费", "膜处理费", "种植体植入费", "愈合基台费", "牙冠修复费")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "定金已付", "卡余额", "计费单价") + COST_FIELDS + ("麻醉费", "药费", "加急费", "平台手续费")
DATE_FIELDS = ("下单日", "预约到诊日", "实际到诊日", "方案确认日", "初诊检查日", "影像检查日", "拔牙日", "植骨日", "膜处理日", "植入日", "愈合基台日", "牙冠日", "复查日", "治疗完成日", "交付日", "验收日", "取消申请日", "承诺退款日", "实际退款日")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "病历记录", "初诊检查记录", "影像记录", "治疗方案", "拔牙记录", "植骨记录", "膜处理记录", "植入记录", "基台记录", "牙冠记录", "复查记录", "交付验收记录", "退费方案", "退款流水", "沟通记录")
EMPTY_TOKENS = ("", "待填", "待补充", "待确认", "未填", "暂无", "无", "没有", "不适用", "无需", "-", "—", "n/a", "na")
NEG_WORDS = ("否", "没有", "无", "未", "不")
POS_WORDS = ("是", "有", "已", "确认", "属实", "存在")
STAGE_FIELDS = ("初诊检查日", "影像检查日", "拔牙日", "植骨日", "膜处理日", "植入日", "愈合基台日", "牙冠日", "复查日")
STAGE_EVIDENCE = ("初诊检查记录", "影像记录", "拔牙记录", "植骨记录", "膜处理记录", "植入记录", "基台记录", "牙冠记录", "复查记录")
STAGE_COSTS = COST_FIELDS + (None,)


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
    text = text.translate(str.maketrans("壹贰叁肆伍陆柒捌玖拾佰仟", "一二三四五六七八九十百千"))
    if text.isdigit():
        return int(text)
    if "亿" in text:
        left, right = text.split("亿", 1)
        return cn_int(left) * 100000000 + cn_int(right)
    if "万" in text:
        left, right = text.split("万", 1)
        tail = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}.get(right, 0) * 1000 if len(right) == 1 else cn_int(right)
        return cn_int(left) * 10000 + tail
    digits = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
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
    if text.startswith("负"):
        return -parse_money(text[1:])
    cn = r"[壹贰叁肆伍陆柒捌玖拾佰仟一二两三四五六七八九十百千万亿零〇\d]+"
    if re.fullmatch(cn, text) and ("万" in text or "亿" in text):
        return float(cn_int(text))
    match = re.fullmatch(r"(-?\d+(?:\.\d+)?)元(?:(\d)角?)?(?:(\d)分)?", text)
    if match:
        return float(match.group(1)) + int(match.group(2) or 0) / 10 + int(match.group(3) or 0) / 100
    match = re.fullmatch(r"(-?\d+(?:\.\d+)?)元(\d)", text)
    if match:
        return float(match.group(1)) + int(match.group(2)) / 10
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
    return float(yuan + jiao + fen)


def parse_number(value):
    return parse_money(value)


def parse_date(value):
    text = norm(value)
    if not filled(text):
        return None
    text = text.replace("年", "-").replace("月", "-").replace("日", "").replace("/", "-").replace(".", "-")
    match = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def money(value):
    return "待确认" if value is None else "¥%.2f" % value


def fmt_date(value):
    return value.isoformat() if value else "（未填）"


def mask_id(value):
    text = norm(value)
    return text if len(text) <= 4 else text[:2] + "***" + text[-3:]


def service_kind(value):
    text = norm(value)
    if any(word in text for word in ("全口", "半口", "all-on", "all-on-4")):
        return "全口半口种植"
    if any(word in text for word in ("即刻", "即拔即种")):
        return "即刻种植"
    if "多颗" in text or "多颗种植" in text or "多颗" in text.replace("数颗", "多颗"):
        return "多颗种植"
    if any(word in text for word in ("基台", "牙冠", "冠修复")):
        return "种植基台牙冠"
    if any(word in text for word in ("种植", "种牙", "植牙", "植入")):
        return "单颗种植"
    return "未明确"


def order_state(value):
    text = norm(value)
    if "取消" in text or "退订" in text:
        return "已取消"
    if any(word in text for word in ("已验收", "已交付", "已完成治疗")):
        return "已完成/已交付"
    if any(word in text for word in ("已戴牙冠", "待复查", "牙冠修复中")):
        return "已戴牙冠/待复查"
    if any(word in text for word in ("已植入", "待基台", "愈合中")):
        return "已植入/待基台"
    if "治疗中" in text or "手术中" in text:
        return "治疗中"
    if any(word in text for word in ("已确认方案", "待手术", "待治疗")):
        return "已确认方案/待手术"
    if any(word in text for word in ("已检查", "已初诊", "待方案", "待影像")):
        return "已检查/待方案"
    if any(word in text for word in ("已到诊", "待检查", "初诊中")):
        return "已到诊/待检查"
    if any(word in text for word in ("已预约", "待到诊", "已下单")):
        return "已预约/待初诊"
    return "未明确"


def reason_kind(value):
    text = norm(value)
    for words, label in ((("治疗前取消", "预约取消", "改期", "需求变更", "方案变更", "换机构"), "治疗前取消/方案变更"),
                        (("效果不符", "服务不符", "返修", "重做", "修复失败", "牙冠不符"), "服务不符/返修重做"),
                        (("额外收费", "乱扣费", "坐地起价", "加项争议", "升级争议", "重复收费"), "收费争议/额外扣款"),
                        (("延期", "超期", "延迟交付", "愈合超期"), "延期交付"),
                        (("机构失联", "未到诊", "未履约", "未手术"), "预约未履约"),
                        (("感染", "疼痛", "神经损伤", "松动", "医疗损害", "疑似损伤"), "疑似医疗损害"),
                        (("重复下单", "误下单"), "重复下单/操作失误")):
        if any(word in text for word in words):
            return label
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if not filled(text) or text == "未明确":
        return "未明确"
    for words, label in ((("初诊前全退", "就诊前全退", "到诊前全退"), "初诊前全退"),
                         (("检查前全退", "拍片前全退"), "检查前全退"),
                         (("拔牙前全退", "拔除前全退"), "拔牙前全退"),
                         (("植骨前全退", "骨粉前全退"), "植骨前全退"),
                         (("植入前全退", "种植前全退", "手术前全退"), "植入前全退"),
                         (("牙冠前全退", "戴牙前全退", "修复前全退"), "牙冠前全退"),
                         (("按已发生费用", "按实际费用", "已发生费用结算"), "按已发生费用结算"),
                         (("开始治疗后退", "治疗后不退", "已治疗不退", "手术后退"), "开始治疗后退"),
                         (("服务不符", "重做退款", "返修退款", "修复失败退款"), "服务不符返修/退款"),
                         (("协商", "有条件", "扣款"), "有条件/协商扣款")):
        if any(word in text for word in words):
            return label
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
            "核心信息缺失": missing, "无效字段": invalid, "已付款": None, "已退款": 0.0, "机构扣款": None, "规则扣款": None,
            "现金未退": None, "按机构方案尚待退": None, "规则扣款差额": None, "页面应退差额": None,
            "计费数量": None, "计费单价": None, "计费测算": None, "种植体植入费测算差额": None, "费用参考合计": None,
            "扣款超费用参考": None, "定金已付": None, "卡余额": None, "治疗阶段": "未填", "正常项": notes,
            "风险提示": [], "重大问题": [], "证据状态": "待补正", "证据齐全": False, "证据": {},
            **{name: None for name in DATE_FIELDS}}


def analyze(fields):
    missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    values = {name: parse_money(get_text(fields, name)) for name in MONEY_FIELDS}
    if not filled(get_text(fields, "已退款")):
        values["已退款"] = 0.0
    invalid = [name for name in MONEY_FIELDS if filled(get_text(fields, name)) and (values[name] is None or values[name] < 0)]
    if values["已付款"] is not None and values["已付款"] <= 0:
        invalid.append("已付款")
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
    quantity = parse_number(get_text(fields, "计费数量"))
    unit = norm(get_text(fields, "计费单位")) or "未填"
    quote = round(quantity * values["计费单价"], 2) if quantity is not None and values["计费单价"] is not None else None
    quote_gap = max(0.0, round((values["种植体植入费"] or 0) - quote, 2)) if quote is not None and filled(get_text(fields, "种植体植入费")) else None
    costs = [values[name] for name in COST_FIELDS]
    cost_reference = round(sum(value for value in costs if value is not None), 2) if any(value is not None for value in costs) else None
    cost_gap = max(0.0, round(claimed - cost_reference, 2)) if claimed is not None and cost_reference is not None else None
    dates = {name: parse_date(get_text(fields, name)) for name in DATE_FIELDS}
    kind, state = service_kind(get_text(fields, "服务类型")), order_state(get_text(fields, "订单状态"))
    reason, rule = reason_kind(get_text(fields, "退订原因")), rule_kind(get_text(fields, "退费规则"))
    received = bool(dates["实际到诊日"]) or state not in ("已预约/待初诊", "已取消", "未明确")
    examined = bool(dates["初诊检查日"]) or state in ("已检查/待方案", "治疗中", "已戴牙冠/待复查", "已完成/已交付")
    imaged = bool(dates["影像检查日"])
    extracted = bool(dates["拔牙日"])
    grafted = bool(dates["植骨日"])
    membraned = bool(dates["膜处理日"])
    implanted = bool(dates["植入日"]) or state in ("已植入/待基台", "已戴牙冠/待复查", "已完成/已交付")
    abutmented = bool(dates["愈合基台日"])
    crowned = bool(dates["牙冠日"]) or state in ("已戴牙冠/待复查", "已完成/已交付")
    reviewed = bool(dates["复查日"])
    completed = bool(dates["治疗完成日"]) or state == "已完成/已交付"
    delivered = bool(dates["交付日"] or dates["验收日"]) or state == "已完成/已交付"
    treatment_started = examined or extracted or grafted or membraned or implanted or abutmented or crowned
    stage_happened = (examined, imaged, extracted, grafted, membraned, implanted, abutmented, crowned, reviewed)
    normal, risks, critical = [], [], []
    normal.extend(["服务类型：%s；订单状态：%s" % (kind, state), "退订原因：%s；退费规则：%s" % (reason, rule),
                   "治疗阶段：%s；方案确认不自动等于检查、拔牙、植骨、植入或戴牙开始" % (norm(get_text(fields, "治疗阶段")) or "未填"),
                   "已付款 %s，已退款 %s，现金未退 %s" % (money(paid), money(refunded), money(unreturned))])
    if claimed is not None:
        normal.append("机构扣款 %s，按机构方案尚待退 %s" % (money(claimed), money(pending)))
    elif unreturned > 0.01:
        risks.append("机构未明确扣款项目与退费结算方案")
    if values["规则扣款"] is not None:
        normal.append("规则约定扣款 %s，机构超过规则差额 %s" % (money(values["规则扣款"]), money(rule_gap) if rule_gap is not None else "待机构扣款确认"))
    elif claimed is not None and claimed > 0:
        risks.append("机构扣款但未填写规则约定扣款，无法核对差额")
    if displayed is not None:
        normal.append("页面显示应退 %s，页面差额 %s" % (money(displayed), money(display_gap)))
        if display_gap > 0.01:
            risks.append("页面显示应退低于核算余额")
    if quote is not None:
        normal.append("种植体植入计费数量 %s%s × 单颗单价 %s = %s" % (quantity, unit, money(values["计费单价"]), money(quote)))
        if quote_gap is not None and quote_gap > 0.01:
            risks.append("种植体植入费高于数量乘单价测算 %s，需核对植体品牌、数量与追加授权" % money(quote_gap))
    elif filled(get_text(fields, "计费数量")) or filled(get_text(fields, "计费单价")):
        risks.append("计费数量或单价缺失，无法复算种植体植入费")
    if cost_reference is not None:
        normal.append("初诊检查、影像、拔牙、植骨、膜处理、种植体植入、愈合基台和牙冠修复费参考合计 %s，不自动等于可扣款" % money(cost_reference))
    for name in ("麻醉费", "药费", "加急费", "平台手续费"):
        if values[name] is not None and values[name] > 0.01:
            normal.append("%s %s 单列核对，需提供收费依据" % (name, money(values[name])))
            risks.append("已填%s，需核对公示规则、治疗记录与实际扣款路径" % name)
    if values["定金已付"] is not None:
        normal.append("定金已付 %s，属于累计已付款的组成部分，不额外加计" % money(values["定金已付"]))
        if values["定金已付"] > paid + 0.01:
            critical.append("定金已付超过累计已付款，需核对付款口径与流水")
    if values["卡余额"] is not None:
        normal.append("卡余额 %s，属于卡内结算口径，不直接加计现金" % money(values["卡余额"]))
    if kind == "未明确":
        risks.append("服务类型未明确，需区分单颗、多颗、全口半口、即刻种植与基台牙冠")
    if state == "未明确":
        risks.append("订单状态未明确，需核对初诊、影像、方案、手术、植入、基台、牙冠和复查节点")
    if reason == "未明确":
        risks.append("退订原因未明确，需区分治疗前取消、服务不符、收费、延期和疑似医疗损害")
    if rule == "未明确":
        risks.append("退费规则未明确，需保存治疗协议完整条款")
    elif rule in ("需核对原文", "有条件/协商扣款", "按已发生费用结算"):
        risks.append("退费与费用规则需核对完整原文、治疗状态和已发生费用凭证")
    if not filled(get_text(fields, "牙位信息")):
        risks.append("未填写牙位信息，需补充缺牙位置与种植颗数并避免公开身份信息")
    if not filled(get_text(fields, "治疗阶段")):
        risks.append("未填写治疗阶段，需以病历和手术记录核对实际进度")
    if refunded > paid + 0.01:
        critical.append("已退款超过已付款")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过现金未退余额")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构扣款超过规则约定扣款 %s" % money(rule_gap))
    rule_stages = {"初诊前全退": (received, "初诊", "初诊"), "检查前全退": (examined, "检查", "初诊检查"),
                   "拔牙前全退": (examined or imaged, "拔牙", "检查或影像"),
                   "植骨前全退": (examined or imaged or extracted, "植骨", "检查、影像或拔牙"),
                   "植入前全退": (examined or imaged or extracted or grafted or membraned or implanted, "植入", "检查、影像、拔牙、植骨、膜处理或植入"),
                   "牙冠前全退": (implanted or abutmented or crowned, "牙冠", "植入、基台或牙冠")}
    if rule in rule_stages and claimed is not None and claimed > 0.01:
        happened, label, prior_label = rule_stages[rule]
        if not happened and state == "未明确":
            risks.append("订单状态未明确，无法确认%s前全退条款是否冲突" % label)
        elif not happened:
            critical.append("规则约定%s前全退，且无对应前期治疗记录，但机构仍扣款 %s" % (label, money(claimed)))
        else:
            risks.append("%s前全退遇已发生%s，需拆分未完成项目与已发生费用" % (label, prior_label))
    if rule == "开始治疗后退" and not treatment_started and claimed is not None and claimed > 0.01:
        critical.append("规则约定开始治疗后退，但无检查或治疗开始记录却扣款 %s" % money(claimed))
    for stage_date, stage_evidence, stage_cost, happened in zip(STAGE_FIELDS, STAGE_EVIDENCE, STAGE_COSTS, stage_happened):
        if dates[stage_date] and evidence_state(get_text(fields, stage_evidence)) is not True:
            risks.append("已填%s但未确认%s" % (stage_date, stage_evidence))
        if happened and not dates[stage_date]:
            risks.append("订单状态显示已发生%s但日期未填，需核对%s" % (stage_date, stage_evidence))
        if stage_cost is not None and values[stage_cost] is not None and values[stage_cost] > 0.01 and not happened:
            risks.append("已填%s但无%s，需核对实际发生与套餐归属" % (stage_cost, stage_date))
    if dates["方案确认日"] and evidence_state(get_text(fields, "治疗方案")) is not True:
        risks.append("已确认治疗方案但未确认治疗方案文件")
    if values["植骨费"] and values["植骨费"] > 0.01 and not dates["植骨日"]:
        risks.append("植骨费需核对骨粉、屏障膜、手术记录与材料使用，不将植骨费直接当作植入费")
    if reason == "服务不符/返修重做":
        for name in ("病历记录", "治疗方案", "交付验收记录"):
            if evidence_state(get_text(fields, name)) is not True:
                risks.append("主张服务不符但未确认%s" % name)
        risks.append("服务不符的退费与返修重做分别列明，不自行判断种植失败或医疗过错")
    if reason == "疑似医疗损害":
        risks.append("疑似医疗损害应及时就医并保全病历、影像、沟通和费用凭证，退款核查不替代诊疗、鉴定或过错认定")
        if evidence_state(get_text(fields, "病历记录")) is not True:
            risks.append("主张疑似医疗损害但未确认病历记录")
    if state == "已完成/已交付" and not delivered:
        risks.append("订单写已完成交付但无交付或验收日期")
    if delivered and evidence_state(get_text(fields, "交付验收记录")) is not True:
        risks.append("交付已发生但未确认交付验收记录")
    if cost_gap is not None and cost_gap > 0.01:
        risks.append("机构扣款高于已填费用参考合计 %s，需核对其他依据" % money(cost_gap))
    if filled(get_text(fields, "计费数量")) and (quantity is None or quantity <= 0):
        risks.append("计费数量无效，应填写正数并注明颗、项或其他单位")
    if quantity is not None and not filled(get_text(fields, "计费单位")):
        risks.append("计费单位未明确，需注明颗、项、单颌或其他单位")
    for later, earlier in (("预约到诊日", "下单日"), ("实际到诊日", "下单日"), ("方案确认日", "实际到诊日"),
                           ("初诊检查日", "实际到诊日"), ("影像检查日", "初诊检查日"), ("拔牙日", "影像检查日"),
                           ("膜处理日", "植骨日"), ("植入日", "初诊检查日"), ("愈合基台日", "植入日"), ("牙冠日", "愈合基台日"),
                           ("治疗完成日", "牙冠日"), ("交付日", "治疗完成日"), ("验收日", "交付日"), ("实际退款日", "取消申请日")):
        if dates[later] and dates[earlier] and dates[later] < dates[earlier]:
            message = "%s早于%s，时间线异常" % (later, earlier)
            if (later, earlier) in (("预约到诊日", "下单日"), ("实际到诊日", "下单日"), ("方案确认日", "实际到诊日"),
                                    ("初诊检查日", "实际到诊日"), ("交付日", "治疗完成日"), ("验收日", "交付日")):
                critical.append(message)
            else:
                risks.append(message + "；治疗节点需结合完整方案与病历核对")
    treatment_dates = [dates[name] for name in ("初诊检查日", "影像检查日", "拔牙日", "植骨日", "膜处理日", "植入日", "愈合基台日", "牙冠日") if dates[name]]
    if dates["取消申请日"] and treatment_dates and dates["取消申请日"] > max(treatment_dates):
        risks.append("取消申请晚于全部已记录治疗节点，需核对取消是否生效及追加授权")
    if dates["承诺退款日"] and dates["取消申请日"] and dates["承诺退款日"] < dates["取消申请日"]:
        risks.append("承诺退款日早于取消申请日，需核对是否属于其他工单")
    for name, value in dates.items():
        if filled(get_text(fields, name)) and value is None:
            risks.append("%s格式无效" % name)
    status = norm(get_text(fields, "结算状态"))
    balance = pending if pending is not None else unreturned
    if any(word in status for word in ("已结清", "已退款", "处理完成")) and balance > 0.01:
        critical.append("结算状态写已处理，但对应核算余额仍未退 %s" % money(balance))
    elif unreturned <= 0.01:
        normal.append("已退款与已付款能够对应，未发现现金未退余额")
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    exempted = set()
    for stage_date, name, happened in zip(STAGE_FIELDS, STAGE_EVIDENCE, stage_happened):
        if not happened:
            evidence[name] = None
            exempted.add(name)
    if not received and not examined:
        for name in ("病历记录", "初诊检查记录"):
            evidence[name] = None
            exempted.add(name)
    if received:
        for name in ("病历记录", "初诊检查记录"):
            evidence[name] = evidence_state(get_text(fields, name))
            exempted.discard(name)
    if not imaged:
        evidence["影像记录"] = None
        exempted.add("影像记录")
    if not dates["方案确认日"]:
        evidence["治疗方案"] = None
        exempted.add("治疗方案")
    if not delivered:
        evidence["交付验收记录"] = None
        exempted.add("交付验收记录")
    if refunded <= 0:
        evidence["退款流水"] = None
        exempted.add("退款流水")
    if unreturned <= 0.01:
        evidence["退费方案"] = None
        exempted.add("退费方案")
    if state == "已取消" and not received:
        evidence["预约记录"] = evidence_state(get_text(fields, "预约记录"))
    missing_evidence = [name for name in EVIDENCE_FIELDS if evidence.get(name) is False]
    unknown = [name for name in EVIDENCE_FIELDS if evidence.get(name) is None and name not in exempted]
    if missing_evidence:
        risks.append("关键证据缺失：" + "、".join(missing_evidence))
    if unknown:
        risks.append("关键证据状态待确认：" + "、".join(unknown))
    if not filled(get_text(fields, "订单号")):
        risks.append("未填写治疗订单号，机构可能无法定位病历与扣款记录")
    return {"结论": "不通过" if critical else ("有风险" if risks else "通过"), "服务类型": kind, "订单状态": state,
            "退订原因": reason, "退费规则": rule, "核心信息缺失": [], "无效字段": [], "已付款": paid, "已退款": refunded,
            "机构扣款": claimed, "规则扣款": values["规则扣款"], "现金未退": unreturned, "按机构方案尚待退": pending,
            "规则扣款差额": rule_gap, "页面应退差额": display_gap, "计费数量": quantity, "计费单位": unit,
            "计费单价": values["计费单价"], "计费测算": quote, "种植体植入费测算差额": quote_gap, "费用参考合计": cost_reference,
            "扣款超费用参考": cost_gap, "定金已付": values["定金已付"], "卡余额": values["卡余额"],
            "治疗阶段": norm(get_text(fields, "治疗阶段")) or "未填", "正常项": normal, "风险提示": risks, "重大问题": critical,
            "证据状态": "齐全" if not missing_evidence and not unknown else "不足", "证据齐全": not missing_evidence and not unknown,
            "证据": evidence, **{name: values[name] for name in COST_FIELDS + ("麻醉费", "药费", "加急费", "平台手续费")}, **dates}


def check_overdue(result, base_date):
    promised = result.get("承诺退款日")
    unresolved = result.get("按机构方案尚待退")
    balance = unresolved if unresolved is not None else result.get("现金未退")
    if not promised or balance is None or balance <= 0.01:
        return
    if promised < base_date:
        result["重大问题"].append("超过承诺退款日期仍有未处理现金余额 %s" % money(balance))
        result["结论"] = "不通过"
    else:
        result["风险提示"].append("承诺退款日期尚未超过，未处理现金余额 %s；到期后再复核" % money(balance))
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    paid = money(result["已付款"]) if result.get("已付款") is not None else "无效"
    claimed = money(result["机构扣款"]) if result.get("机构扣款") is not None else "未填"
    pending = money(result["按机构方案尚待退"]) if result.get("按机构方案尚待退") is not None else "待机构方案确认"
    lines = ["# 种植牙退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result.get("服务类型"), "- 订单状态：%s" % result.get("订单状态"),
             "- 退订原因：%s" % result.get("退订原因"), "- 退费规则：%s" % result.get("退费规则"), "- 已付款：%s" % paid,
             "- 已退款：%s" % money(result.get("已退款", 0)), "- 现金未退：%s" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
             "- 按机构方案尚待退：%s" % pending, ""]
    lines.extend("- %s" % item for item in result.get("正常项", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines += ["", "## 二、预约、检查、治疗与交付时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 机构 | %s |" % (get_text(fields, "机构") or "未填"), "| 治疗订单号（脱敏） | %s |" % mask_id(get_text(fields, "订单号")),
              "| 牙位信息（填报） | %s |" % (get_text(fields, "牙位信息") or "未填"), "| 治疗阶段 | %s |" % result.get("治疗阶段")]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, fmt_date(result.get(name))))
    displayed = parse_money(get_text(fields, "页面显示应退"))
    lines += ["", "## 三、付款、退款与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |", "| 已付款 | %s |" % paid,
              "| 已退款 | %s |" % money(result.get("已退款", 0)), "| 机构扣款 | %s |" % claimed,
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 现金未退 | %s |" % (money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"),
              "| 按机构方案尚待退 | %s |" % pending, "| 页面显示应退 | %s |" % (money(displayed) if displayed is not None else "未填"), "",
              "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。",
              "定金属于累计已付款的组成部分，不额外加计；卡余额属于卡内结算口径，不直接加计现金。",
              "初诊检查、影像、拔牙、植骨、膜处理、种植体植入、愈合基台、牙冠修复、麻醉、药费、加急和平台费用分别核对；数量乘单价只作种植体植入报价测算。", "",
              "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS:
        lines.append("| %s | %s | 核对治疗记录、计价单位、授权与套餐归属 |" % (name, money(result.get(name)) if result.get(name) is not None else "未填"))
    for name in ("麻醉费", "药费", "加急费", "平台手续费"):
        lines.append("| %s | %s | 单列核对收费依据与扣款路径 |" % (name, money(result.get(name)) if result.get(name) is not None else "未填"))
    lines += ["| 种植体植入报价测算 | %s | 仅测算，不吞并拔牙、植骨或牙冠费用 |" % (money(result["计费测算"]) if result.get("计费测算") is not None else "无法测算"),
              "| 种植体植入费差额 | %s | 填报植入费减报价测算 |" % (money(result["种植体植入费测算差额"]) if result.get("种植体植入费测算差额") is not None else "无法计算"),
              "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % (money(result["费用参考合计"]) if result.get("费用参考合计") is not None else "未填"), "",
              "## 四、治疗节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result.get("服务类型"), result.get("订单状态")),
              "- 退订原因：%s；退费规则：%s" % (result.get("退订原因"), result.get("退费规则")),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 机构扣款高于八项费用参考的差额：%s" % (money(result["扣款超费用参考"]) if result.get("扣款超费用参考") is not None else "无法计算"), "",
              "初诊前、检查前、拔牙前、植骨前、植入前、牙冠前全退，按已发生费用、开始治疗后退和服务不符返修退款分别核对；方案确认不等于任何治疗已经发生。",
              "拔牙、植骨、膜处理和种植体植入不是同一项目；愈合基台与最终牙冠分别核对；即刻种植等方案分支以完整病历为准，不凭费用名称推定治疗顺序。",
              "现金未退、植入报价测算、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；服务退费、返修重做与疑似医疗损害分别核查。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    if not result.get("重大问题") and not result.get("风险提示"):
        lines.append("- 按已填信息未发现明显金额、时间线或退费规则矛盾。")
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/待确认" if state is None else "待补")))
    lines += ["", "保留原始治疗协议、订单、病历、初诊检查记录、CBCT等影像、治疗方案、拔牙植骨植入基台牙冠记录、复查记录、交付验收、付款与退款凭证。截图保留机构名称、脱敏订单号、牙位、项目、金额和完整上下文。",
              "病历、影像、面部照片、姓名、电话、住址和支付凭证可能暴露隐私，公开投诉附件应单独脱敏，不上传完整源图或原始支付信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；定金、卡余额、初诊检查、影像、拔牙、植骨、膜处理、种植体植入、愈合基台、牙冠修复、麻醉、药费、加急、平台手续费和疑似医疗损害应分别核对，最终以协议、治疗事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s接受%s治疗，订单号 %s，当前状态为%s，退订原因为%s。累计已付款 %s、已退款 %s，机构扣款 %s，按机构方案尚待退 %s。请提供服务订单、治疗协议、病历、初诊检查记录、影像记录、治疗方案、拔牙记录、植骨记录、植入记录、基台记录、牙冠记录、复查记录、交付验收记录和扣款依据，逐项说明初诊检查费、影像检查费、拔牙费、植骨费、膜处理费、种植体植入费、愈合基台费、牙冠修复费、麻醉费、药费、加急费及平台手续费如何适用于本次退订，并确认各治疗节点、套餐内或赠送项目、材料使用、退款日期；如主张服务不符或疑似医疗损害，请核对治疗前后病历、影像、沟通和返修记录。" %
              (get_text(fields, "机构") or "该机构", result.get("服务类型"), mask_id(get_text(fields, "订单号")), result.get("订单状态"), result.get("退订原因"), paid,
               money(result.get("已退款", 0)), claimed, pending), "", "## 七、机构、平台与投诉路径", "",
              "1. 向口腔机构或下单平台提交书面退订退款核查申请，要求列明初诊、影像、方案、拔牙、植骨、植入、基台、牙冠、复查、交付节点和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；涉及医疗服务质量时向属地卫生健康主管部门咨询或反映，涉及复杂责任和时效时咨询律师。",
              "4. 服务不符可对照治疗协议申请返修重做并固定前后病历和影像；疑似医疗损害应及时就医，涉嫌诈骗或重大财物损失时保全证据并报警。", "", "## 八、待办补正动作", ""]
    actions = []
    if result.get("核心信息缺失"):
        actions.append("补齐：" + "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        actions.append("更正无效字段：" + "、".join(result["无效字段"]))
    if result.get("机构扣款") is None and (result.get("现金未退") or 0) > 0.01:
        actions.append("要求机构书面明确扣款项目、适用条款和退款日期")
    if (result.get("规则扣款差额") or 0) > 0.01:
        actions.append("对机构扣款超过规则约定扣款的差额提交书面异议")
    if (result.get("扣款超费用参考") or 0) > 0.01:
        actions.append("核对机构扣款高于已填费用参考的构成与凭证")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if (result.get("按机构方案尚待退") or 0) > 0.01:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    lines.extend("- %s" % item for item in actions)
    if not actions:
        lines.append("- 保存报告、治疗协议、病历、各治疗节点记录、交付验收和原始流水，出现新扣款时继续按订单号核查。")
    lines += ["", "## 九、边界与纪律", "", "本报告按填报信息本地核算，不连接口腔机构、下单平台、支付渠道或监管后台，不修改订单，不发起退款，不诊断疾病、推荐治疗方案、判断种植失败或认定医疗过错。",
              "现金未退、种植体植入报价测算、规则差额、页面差额和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、返修重做与疑似医疗损害分别处理。",
              "本报告不保证处理结果，不构成法律意见或医疗意见，不替代医生、律师或鉴定机构；不承诺疗效、无并发症或赔偿金额。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for key in DATE_FIELDS:
        data[key] = fmt_date(data.get(key))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="种植牙退订退款核查")
    parser.add_argument("input", nargs="?", default="信息采集表.md")
    parser.add_argument("--base", default=date.today().isoformat())
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--out")
    args = parser.parse_args()
    try:
        base_date = date.fromisoformat(args.base)
    except ValueError:
        print("报告基准日无效，请使用 YYYY-MM-DD")
        return 2
    fields = parse_input(args.input)
    result = analyze(fields)
    check_overdue(result, base_date)
    output = json_output(result, base_date) if args.json else render_report(fields, result, base_date)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(output + ("" if output.endswith("\n") else "\n"))
    else:
        print(output)
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
