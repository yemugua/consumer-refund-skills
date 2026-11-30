import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("柜体费", "门板费", "五金配件费", "台面费", "定制加工费", "测量设计费", "旧柜拆除费", "安装收口费")
EXTRA_COSTS = ("运输上楼费", "非标费", "防水基层费", "改单费", "平台手续费")
DATE_FIELDS = ("下单日", "预约初尺日", "实际初尺日", "方案确认日", "报价确认日", "定金确认日", "下单制作日", "板材开料日", "柜体加工日", "封边打孔日", "门板加工日", "台面加工日", "成品检验日", "发货日", "到货日", "旧柜拆除日", "安装日", "收口安装日", "功能调试日", "二次验收日", "尾款支付日", "取消申请日", "承诺退款日", "实际退款日")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "初尺记录", "方案确认单", "报价确认单", "定金条款", "下单制作单", "板材开料记录", "柜体加工记录", "封边打孔记录", "门板加工记录", "台面加工记录", "成品检验记录", "发货物流", "到货签收单", "旧柜拆除记录", "安装记录", "收口安装记录", "功能调试记录", "二次验收记录", "尾款流水", "成品处置记录", "退费方案", "退款流水", "沟通记录")
NEG_WORDS = ("没有", "未", "无", "缺", "否", "不", "待", "未知")
ALIASES = {
    "机构": ("定制柜商家", "全屋定制商家", "橱柜店", "衣柜店", "木作商家", "服务商"),
    "订单号": ("定制柜订单号", "全屋定制订单号", "橱柜订单号", "衣柜订单号"),
    "服务类型": ("定制柜类型", "项目名称", "定制类型"),
    "订单状态": ("制作进度", "服务进度", "项目进度"),
    "退订原因": ("退费原因", "取消原因", "争议原因"),
    "退费规则": ("定制柜退费条款", "退订条款", "退款条款原文", "取消条款", "退费规则（原文）"),
    "已付款": ("累计付款", "累计已付款", "实付金额", "已付定制柜款", "已付款（累计）"),
    "已退款": ("退款金额", "已退定制柜款"),
    "机构扣款": ("商家扣款", "平台扣款", "机构主张扣款"),
    "规则扣款": ("约定扣款", "合同应扣", "规则约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额"),
    "定金已付": ("定制柜定金", "全屋定制定金", "已付定金", "订金已付", "预付款"),
    "计费数量": ("延米", "柜体数量", "计价数量"),
    "计费单位": ("计价单位", "面积单位"),
    "计费单价": ("每平方米单价", "每延米单价", "单价"),
    "柜体费": ("柜体板材费", "板材费", "箱体费", "柜体费用"),
    "门板费": ("门板费用", "吸塑门板费", "PET门板费", "烤漆门板费"),
    "五金配件费": ("五金费", "配件费", "铰链滑轨费"),
    "台面费": ("台面费用", "石英石费", "岩板台面费"),
    "定制加工费": ("加工费", "制作费", "封边打孔费"),
    "测量设计费": ("初尺费", "复尺费", "设计费"),
    "旧柜拆除费": ("拆旧费", "旧柜清运费", "拆除费"),
    "安装收口费": ("安装费", "收口费", "踢脚线安装费"),
    "运输上楼费": ("运输费", "搬运费", "送货上楼费"),
    "非标费": ("非标加工费", "异形加工费"),
    "防水基层费": ("防水费", "填缝费", "美缝费"),
    "改单费": ("改柜费", "改方案费"),
    "平台手续费": ("平台费", "物业费", "管理费"),
    "初始宽度": ("原始宽度", "现场宽度", "墙体宽度"),
    "初始高度": ("原始高度", "现场高度", "墙体高度"),
    "柜体宽度": ("成品宽度", "柜体实际宽度"),
    "柜体高度": ("成品高度", "柜体实际高度"),
    "柜体深度": ("成品深度", "柜体实际深度"),
    "投影面积": ("正投影面积", "见光面积"),
    "展开面积": ("板材展开面积", "拆板面积"),
    "实际展开面积": ("实际用板面积", "实际板材面积"),
    "板材用量": ("用板量", "板材数量"),
    "方案确认单": ("定制柜方案单", "布局方案单", "效果图确认单", "收纳分格单"),
    "初尺记录": ("测量记录", "复尺记录", "初尺单"),
    "板材开料记录": ("开料单", "裁板记录"),
    "封边打孔记录": ("封边记录", "打孔记录"),
    "门板加工记录": ("门板生产记录", "吸塑记录"),
    "台面加工记录": ("台面切割记录", "台面打磨记录"),
    "安装记录": ("定制柜安装单", "装柜记录"),
    "二次验收记录": ("终验记录", "完工验收单"),
    "成品处置记录": ("旧柜处置记录", "旧柜回收记录"),
    "服务协议": ("定制合同", "购销合同"),
}


def norm(value):
    return re.sub(r"\s+", "", str(value or "")).strip().lower()


def filled(value):
    text = norm(value).strip("（）()【】[]")
    return bool(text) and text not in ("未填", "无", "没有", "未知", "不适用", "无需")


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
    if not path or not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8-sig", errors="replace") as handle:
        lines = handle.read().splitlines()
    fields, current = {}, None
    for line in lines:
        text = line.strip()
        if text.startswith("|") and text.endswith("|"):
            cells = [item.strip() for item in text.strip("|").split("|")]
            if len(cells) >= 2 and norm(cells[0]) not in ("---", "项目", "字段"):
                key = re.sub(r"^\d+[.、)]\s*", "", cells[0])
                if filled(cells[1]) and norm(cells[1]) not in ("内容", "填写"):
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


def cn_section(text):
    total, number = 0, 0
    units = {"十": 10, "拾": 10, "百": 100, "佰": 100, "千": 1000, "仟": 1000}
    for char in text:
        if char in CN_DIGITS:
            number = CN_DIGITS[char]
        elif char in units:
            total += (number or 1) * units[char]
            number = 0
    return total + number


def parse_money(value):
    text = norm(value).replace(",", "").replace("，", "")
    if any(word in text for word in ("未知", "待定", "没有", "约", "左右")):
        return None
    match = re.search(r"([-+]?\d+(?:\.\d+)?)\s*(?:元|块|角|分)?", text)
    if match and not re.search(r"[零〇一二两三四五六七八九十百千万亿]", text):
        amount = float(match.group(1))
        if "角" in text or "分" in text:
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
    match = re.search(r"([零〇一二两三四五六七八九十百千万亿]+)", compact)
    if not match:
        return None
    body = match.group(1)
    total, section, number = 0.0, 0, 0
    for char in body:
        if char in CN_DIGITS:
            number = CN_DIGITS[char]
        elif char in ("十", "拾", "百", "佰", "千", "仟"):
            section += (number or 1) * (10 if char in ("十", "拾") else 100 if char in ("百", "佰") else 1000)
            number = 0
        elif char in ("万", "億", "亿"):
            section += number
            unit = 100000000 if char in ("億", "亿") else 10000
            total += (section or 1) * unit
            section, number = 0, 0
    amount = total + section + number
    if total and number and not section and len(body) >= 2 and body[-2] in ("万", "亿") and (len(body) < 3 or body[-3] not in ("零", "〇")):
        amount = total + number * 1000
    tail = re.search(r"([一二两三四五六七八九])角", compact)
    if tail:
        amount += CN_DIGITS[tail.group(1)] / 10
    return -amount if negative else amount


def parse_number(value):
    text = norm(value)
    if any(word in text for word in ("未知", "待定", "约", "左右", "没有")):
        return None
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    return float(match.group(0)) if match else None


def parse_measure(value):
    text = norm(value)
    number = parse_number(text)
    if number is None:
        return None
    if "毫米" in text or "公厘" in text or "mm" in text:
        return round(number / 1000, 6)
    if "厘米" in text or "公分" in text or "cm" in text:
        return round(number / 100, 6)
    return number


def parse_date(value):
    text = str(value or "").strip()
    match = re.search(r"(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", text)
    if not match:
        return None
    try:
        return datetime.date(*map(int, match.groups()))
    except ValueError:
        return None


def service_kind(value):
    text = norm(value)
    for label, words in (("全屋定制柜", ("全屋", "定制柜", "定制家具")), ("橱柜", ("橱柜", "厨房柜")), ("衣柜", ("衣柜", "衣帽间")), ("木作", ("木作", "木饰面")), ("台面", ("台面", "岩板", "石英石"))):
        if any(word in text for word in words):
            return label
    return "定制柜/其他定制"


def order_state(value):
    text = norm(value)
    for label, words in (("已预约/待初尺", ("预约", "待初尺")), ("已初尺/待方案", ("已初尺", "待方案")), ("已方案/待报价", ("待报价", "已方案")), ("已报价/待下单", ("待下单", "已报价")), ("制作中", ("制作", "加工", "切割", "生产中")), ("已发货/待安装", ("发货", "待安装")), ("已安装/待验收", ("安装", "待验收")), ("已完成/已验收", ("完成", "终验", "已验收")), ("已退回/待结算", ("退回", "待结算")), ("已取消", ("取消", "退订"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def product_state(value):
    text = norm(value)
    for label, words in (("未下单", ("未下单", "未投产")), ("开料中", ("切割", "开料")), ("加工中", ("加工", "组装", "生产中")), ("待发货", ("待发货", "已完工")), ("在途", ("在途", "运输中")), ("已签收未安装", ("签收", "待安装")), ("已安装", ("安装", "已装")), ("已退回", ("退回", "回收"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("尺寸", "量错", "做错", "开料错误", "复尺", "尺寸不符", "柜门关不上")):
        return "尺寸/初尺制作争议"
    if any(word in text for word in ("门板", "开裂", "破损", "爆裂", "划伤", "变形", "板材")):
        return "门板板材质量/破损争议"
    if any(word in text for word in ("倒塌", "倾倒", "坠落", "掉落", "柜体松动", "脱落")):
        return "安装稳固/脱落争议"
    if any(word in text for word in ("五金", "台面", "配件", "以次充好", "材质不符", "色差", "环保")):
        return "材料配件不符"
    if any(word in text for word in ("收费", "加价", "额外", "重复扣", "改单费")):
        return "收费争议/额外扣款"
    if "延期" in text or "逾期" in text or "未交付" in text:
        return "延期交付"
    if "未上门" in text or "未履约" in text or "失约" in text:
        return "预约未履约"
    if any(word in text for word in ("取消", "退订", "改方案", "不要了")):
        return "取消退订/方案变更"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if "全退" in text or "全额退" in text:
        for label, words in (("初尺前全退", ("初尺前", "测量前")), ("报价前全退", ("报价前", "方案前")), ("下单前全退", ("下单前", "投产前", "制作前")), ("开料前全退", ("开料前", "裁板前")), ("发货前全退", ("发货前", "出厂前")), ("安装前全退", ("安装前", "施工前"))):
            if any(word in text for word in words):
                return label
    for label, words in (("按已发生费用结算", ("已发生费用", "实际费用", "按进度")), ("定制成品不退只改", ("定制产品", "定制成品", "非质量问题不退", "只改不退")), ("服务不符返修/退款", ("返修", "服务不符", "质量不符")), ("退货条件核对", ("七日无理由", "七天无理由", "退货期限"))):
        if any(word in text for word in words):
            return label
    if any(word in text for word in ("协商", "扣款", "违约金", "定金", "折旧", "不退")):
        return "有条件/协商扣款"
    return "需核对原文"


def evidence_state(value):
    text = norm(value)
    if text in ("不适用", "无需"):
        return None
    if not text or text.startswith("待") or any(word in text for word in NEG_WORDS):
        return False
    return True


def empty_result():
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确",
            "核心信息缺失": [], "无效字段": [], "已付款": None, "已退款": 0.0, "机构扣款": None, "规则扣款": None,
            "现金未退": None, "按机构方案尚待退": None, "规则扣款差额": None, "页面显示应退": None, "页面应退差额": None,
            "计费数量": None, "计费单位": "", "计费单价": None, "计费测算": None, "初始宽度": None, "初始高度": None,
            "柜体宽度": None, "柜体高度": None, "柜体深度": None, "投影面积": None, "展开面积": None, "实际展开面积": None,
            "板材用量": None, "初始空间参考面积": None, "展开面积差额": None,
            "费用参考合计": None, "扣款超费用参考": None, "定金已付": None, "卡余额": None, "旧柜回收抵扣": None,
            "产品状态": "未明确", "重大问题": [], "风险提示": [], "正常项": [], "证据状态": "待补正", "证据齐全": False, "证据": {},
            **{name: None for name in DATE_FIELDS + COST_FIELDS + EXTRA_COSTS}}


def analyze(fields):
    result = empty_result()
    missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    result["核心信息缺失"] = missing
    invalid, values, dates = [], {}, {}
    money_fields = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "定金已付", "卡余额", "旧柜回收抵扣", "计费单价") + COST_FIELDS + EXTRA_COSTS
    for name in money_fields:
        raw = get_text(fields, name)
        values[name] = parse_money(raw)
        if filled(raw) and (values[name] is None or values[name] < 0):
            invalid.append(name)
        if name == "已退款" and not filled(raw):
            values[name] = 0.0
    for name in DATE_FIELDS:
        raw = get_text(fields, name)
        dates[name] = parse_date(raw)
        if filled(raw) and dates[name] is None:
            invalid.append(name)
    result["无效字段"] = invalid
    if missing or invalid or values["已付款"] is None or values["已付款"] <= 0:
        return result
    result.update({"服务类型": service_kind(get_text(fields, "服务类型")), "订单状态": order_state(get_text(fields, "订单状态")),
                   "退订原因": reason_kind(get_text(fields, "退订原因")), "退费规则": rule_kind(get_text(fields, "退费规则")),
                   "产品状态": product_state(get_text(fields, "产品状态"))})
    state, product = result["订单状态"], result["产品状态"]
    measured, planned, quoted, ordered = (bool(dates[name]) for name in ("实际初尺日", "方案确认日", "报价确认日", "下单制作日"))
    cut, assembled, edged, door_made, countertop_made, inspected = ((bool(dates[name]) or product == "开料中") if name == "板材开料日" else bool(dates[name]) for name in ("板材开料日", "柜体加工日", "封边打孔日", "门板加工日", "台面加工日", "成品检验日"))
    shipped = bool(dates["发货日"]) or product in ("在途", "已签收未安装", "已安装") or state in ("已发货/待安装", "已安装/待验收", "已完成/已验收")
    arrived = bool(dates["到货日"]) or product in ("已签收未安装", "已安装") or state in ("已安装/待验收", "已完成/已验收")
    installed = bool(dates["安装日"]) or product == "已安装" or state in ("已安装/待验收", "已完成/已验收")
    sealed = bool(dates["收口安装日"])
    tested = bool(dates["功能调试日"])
    accepted = bool(dates["二次验收日"]) or state == "已完成/已验收"
    removed = bool(dates["旧柜拆除日"]) or evidence_state(get_text(fields, "旧柜拆除记录")) is True
    returned = product == "已退回" or state == "已退回/待结算"
    paid, refunded, claimed = values["已付款"], values["已退款"], values["机构扣款"]
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - values["规则扣款"], 2)) if claimed is not None and values["规则扣款"] is not None else None
    display_gap = max(0.0, round(pending - values["页面显示应退"], 2)) if pending is not None and values["页面显示应退"] is not None else None
    quantity, price = parse_number(get_text(fields, "计费数量")), values["计费单价"]
    unit = norm(get_text(fields, "计费单位"))
    area_quantity = None
    if quantity is None:
        if "投影" in unit:
            area_quantity = parse_number(get_text(fields, "投影面积"))
        elif "展开" in unit:
            area_quantity = parse_number(get_text(fields, "展开面积"))
        quantity = area_quantity
    quote = round(quantity * price, 2) if quantity is not None and price is not None else None
    entered = [values[name] for name in COST_FIELDS if values[name] is not None]
    cost_reference = round(sum(entered), 2) if entered else None
    cost_gap = max(0.0, round(claimed - cost_reference, 2)) if claimed is not None and cost_reference is not None else None
    numbers = {name: parse_measure(get_text(fields, name)) for name in ("初始宽度", "初始高度", "柜体宽度", "柜体高度", "柜体深度")}
    areas = {name: parse_number(get_text(fields, name)) for name in ("投影面积", "展开面积", "实际展开面积", "板材用量")}
    opening_area = round(numbers["初始宽度"] * numbers["初始高度"], 4) if numbers["初始宽度"] and numbers["初始高度"] else None
    area_gap = max(0.0, round(areas["实际展开面积"] - areas["展开面积"], 4)) if areas["实际展开面积"] is not None and areas["展开面积"] is not None else None
    result.update({"已付款": paid, "已退款": refunded, "机构扣款": claimed, "规则扣款": values["规则扣款"], "现金未退": unreturned,
                   "按机构方案尚待退": pending, "规则扣款差额": rule_gap, "页面显示应退": values["页面显示应退"], "页面应退差额": display_gap,
                   "计费数量": quantity, "计费单位": unit, "计费单价": price, "计费测算": quote,
                   "初始空间参考面积": opening_area, "展开面积差额": area_gap, **numbers, **areas, "费用参考合计": cost_reference, "扣款超费用参考": cost_gap,
                   "定金已付": values["定金已付"], "卡余额": values["卡余额"], "旧柜回收抵扣": values["旧柜回收抵扣"], **dates})
    result.update({name: values[name] for name in COST_FIELDS + EXTRA_COSTS})
    critical, risks, normal = result["重大问题"], result["风险提示"], result["正常项"]
    if refunded > paid + 0.01:
        critical.append("已退款超过累计已付款")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过现金未退余额")
    if values["规则扣款"] is not None and values["规则扣款"] > unreturned + 0.01:
        critical.append("规则约定扣款超过现金未退余额")
    if values["定金已付"] is not None and values["定金已付"] > paid + 0.01:
        critical.append("定金已付超过累计已付款")
    if values["页面显示应退"] is not None and pending is not None and values["页面显示应退"] > pending + 0.01:
        risks.append("页面显示应退高于按机构方案核算余额")
    if norm(get_text(fields, "结算状态")) in ("已结清", "已完成", "退款完成") and unreturned > 0.01:
        critical.append("结算状态与现金未退余额矛盾")
    if claimed is None and unreturned > 0.01:
        risks.append("未明确机构扣款，无法计算按机构方案尚待退")
    if rule_gap is not None and rule_gap > 0.01:
        critical.append("机构扣款超过规则约定扣款 %s" % money(rule_gap))
    if display_gap is not None and display_gap > 0.01:
        risks.append("页面显示应退低于按机构方案核算余额 %s" % money(display_gap))
    if cost_gap is not None and cost_gap > 0.01:
        risks.append("机构扣款高于已填八项费用参考 %s" % money(cost_gap))
    if filled(get_text(fields, "计费数量")) and (quantity is None or quantity <= 0):
        risks.append("计费数量无效，应填写正数")
    if filled(get_text(fields, "计费数量")) and price is None:
        risks.append("计费单价缺失，无法完成报价测算")
    if quote is not None and not result["计费单位"]:
        risks.append("计费单位未明确，面积或数量乘单价仅作参考")
    for name in tuple(numbers) + tuple(areas):
        if filled(get_text(fields, name)) and ((numbers.get(name) if name in numbers else areas.get(name)) is None or (numbers.get(name) if name in numbers else areas.get(name)) < 0):
            risks.append(name + "无效或单位不明确")
    if opening_area is not None:
        risks.append("初始空间宽高乘积仅作几何参考，不替代投影面积、展开面积或合同报价")
    if area_gap is not None and area_gap > 0.001:
        risks.append("实际展开面积超过确认展开面积 %s平方米，需核对开料、封边打孔、方案变更和授权" % round(area_gap, 4))
    for name in EXTRA_COSTS:
        if (values[name] or 0) > 0:
            risks.append("已填%s，需核对收费依据、授权与扣款路径" % name)
    if (values["旧柜回收抵扣"] or 0) > 0:
        risks.append("已填旧柜回收抵扣，需核对旧柜去向、回收凭证和抵扣前后报价，不重复加计")
        if values["旧柜回收抵扣"] > paid + 0.01:
            risks.append("旧柜回收抵扣超过累计已付款，需核对抵扣基数")
    stage_map = {"柜体费": ("方案确认日", planned), "门板费": ("门板加工日", door_made), "五金配件费": ("下单制作日", ordered),
                 "台面费": ("台面加工日", countertop_made), "定制加工费": ("柜体加工日", assembled), "测量设计费": ("实际初尺日", measured),
                 "旧柜拆除费": ("旧柜拆除日", removed), "安装收口费": ("安装日", installed)}
    for name, (node, happened) in stage_map.items():
        if (values[name] or 0) > 0 and not happened:
            risks.append("已填%s但无%s，需核对实际发生与套餐归属" % (name, node))
    if (values["柜体费"] or 0) > 0 and not planned:
        risks.append("已填柜体费但无方案确认记录，需核对板材、柜体结构和分格")
    if (values["门板费"] or 0) > 0 and not door_made:
        risks.append("已填门板费但无门板加工记录，需核对门板材质与实际领用")
    if (values["台面费"] or 0) > 0 and not countertop_made:
        risks.append("已填台面费但无台面加工记录，需核对台面材质与加工范围")
    if (values["旧柜拆除费"] or 0) > 0 and not removed:
        risks.append("已填旧柜拆除费但无旧柜拆除记录，需核对拆除范围与授权")
    if (values["安装收口费"] or 0) > 0 and not sealed:
        risks.append("已填安装收口费但无收口安装记录，需核对实际安装与收口范围")
    if (values["改单费"] or 0) > 0:
        risks.append("改单费需核对原始初始空间尺寸、方案变更、重新初尺和双方授权，不把返修改错直接算成客户改单")
    rule = result["退费规则"]
    if (claimed or 0) > 0.01:
        prior = measured or planned or quoted or ordered or cut or assembled or edged or door_made or countertop_made or inspected or shipped or arrived or installed
        stages = {"初尺前全退": (measured, False, "初尺", "初尺"), "报价前全退": (quoted, measured or planned or quoted, "报价", "初尺、方案或报价"),
                  "下单前全退": (ordered, prior or ordered, "下单制作", "初尺、方案、报价或下单"),
                  "开料前全退": (cut, prior or cut, "开料", "初尺、方案、报价、下单或开料"),
                  "发货前全退": (shipped, prior or shipped, "发货", "初尺、方案、报价、下单、加工或发货"),
                  "安装前全退": (installed, prior or installed, "安装", "初尺、方案、报价、加工、发货或安装")}
        if rule in stages:
            happened, had_prior, label, prior_label = stages[rule]
            if happened or had_prior:
                risks.append("%s前全退遇已发生%s，需拆分已完成项目与未完成费用" % (label, prior_label))
            elif state != "未明确":
                critical.append("规则约定%s前全退，但无已发生%s记录且机构仍扣款" % (label, label))
            else:
                risks.append("订单状态未明确，无法确认%s前全退条款是否冲突" % label)
        if rule == "定制成品不退只改":
            risks.append("定制成品不退只改需核对商品性质、条款提示及争议类型，不自动排除尺寸、门板、材料、制作或安装不符的返修退款争议")
        if rule == "按已发生费用结算":
            risks.append("按已发生费用结算不等于八项填报费用均可扣款，需逐项核对实际发生、授权与未完成项目")
        if rule == "退货条件核对":
            risks.append("退货条件需核对商品性质、约定原文、成品状态和适用规则，不自动认定可退或不可退")
    if rule in ("需核对原文", "有条件/协商扣款") and (claimed or 0) > 0.01:
        risks.append("退费规则不明确或需核对原文，不自动认定扣款合法")
    if state == "已取消" and (ordered or cut or assembled or shipped or installed):
        risks.append("订单已取消但存在下单、开料、加工、发货或安装节点，需核对取消生效时间和追加授权")
    if (state == "已初尺/待方案" or product == "未下单") and not ordered:
        risks.append("初尺或方案确认不等于已下单制作；未投产状态不反推开料、加工或发货")
    if cut and not dates["板材开料日"]:
        risks.append("产品状态显示开料中但板材开料日未填")
    if product == "已退回" and not filled(get_text(fields, "成品处置记录")):
        risks.append("成品显示已退回但未填成品处置记录，需核对退货运单与回收抵扣")
    inferred = {"已预约/待初尺": "预约初尺日", "已初尺/待方案": "实际初尺日", "已方案/待报价": "方案确认日", "已报价/待下单": "报价确认日",
                "已发货/待安装": "发货日", "已安装/待验收": "安装日", "已完成/已验收": "二次验收日"}
    if state in inferred and not dates[inferred[state]]:
        risks.append("订单状态显示%s但%s未填，需补充节点日期" % (state, inferred[state]))
    date_checks = (("下单日", "实际初尺日", "实际初尺日早于下单日", critical), ("实际初尺日", "方案确认日", "方案确认日早于实际初尺日", risks),
                   ("方案确认日", "报价确认日", "报价确认日早于方案确认日", risks), ("报价确认日", "下单制作日", "下单制作日早于报价确认日", critical),
                   ("下单制作日", "板材开料日", "板材开料日早于下单制作日", critical), ("板材开料日", "柜体加工日", "柜体加工日早于板材开料日", risks),
                   ("柜体加工日", "封边打孔日", "封边打孔日早于柜体加工日", risks), ("下单制作日", "台面加工日", "台面加工日早于下单制作日", critical),
                   ("柜体加工日", "发货日", "发货日早于柜体加工日", risks), ("发货日", "到货日", "到货日早于发货日", risks),
                   ("旧柜拆除日", "安装日", "安装日早于旧柜拆除日", risks), ("到货日", "安装日", "安装日早于到货日", risks),
                   ("安装日", "收口安装日", "收口安装日早于安装日", risks), ("安装日", "二次验收日", "二次验收日早于安装日", critical),
                   ("取消申请日", "承诺退款日", "承诺退款日早于取消申请日", risks))
    for left, right, message, target in date_checks:
        if dates[left] and dates[right] and dates[right] < dates[left]:
            target.append(message)
    service_dates = [dates[name] for name in ("实际初尺日", "方案确认日", "报价确认日", "下单制作日", "板材开料日", "柜体加工日", "封边打孔日", "门板加工日", "台面加工日", "发货日", "安装日", "二次验收日") if dates[name]]
    if dates["取消申请日"] and service_dates and dates["取消申请日"] > max(service_dates):
        risks.append("取消申请晚于全部已记录服务节点，需核对取消是否生效及追加授权")
    reason = result["退订原因"]
    required = {"服务订单": True, "服务协议": True, "付款流水": True, "预约记录": True, "初尺记录": measured or reason == "尺寸/初尺制作争议",
                "方案确认单": planned, "报价确认单": quoted or ordered, "定金条款": bool(dates["定金确认日"]) or (values["定金已付"] or 0) > 0,
                "下单制作单": ordered or state == "制作中", "板材开料记录": cut, "柜体加工记录": assembled,
                "封边打孔记录": edged, "门板加工记录": door_made or (values["门板费"] or 0) > 0,
                "台面加工记录": countertop_made or (values["台面费"] or 0) > 0, "成品检验记录": inspected, "发货物流": shipped,
                "到货签收单": arrived, "旧柜拆除记录": removed or (values["旧柜拆除费"] or 0) > 0, "安装记录": installed or (values["安装收口费"] or 0) > 0,
                "收口安装记录": sealed or (values["安装收口费"] or 0) > 0, "功能调试记录": tested, "二次验收记录": accepted or returned or installed,
                "尾款流水": bool(dates["尾款支付日"]), "成品处置记录": returned or (values["旧柜回收抵扣"] or 0) > 0,
                "退费方案": unreturned > 0.01, "退款流水": refunded > 0.01, "沟通记录": True}
    evidence, unknown, exempt = {}, set(), set()
    for name in EVIDENCE_FIELDS:
        raw = get_text(fields, name)
        evidence[name] = evidence_state(raw)
        if norm(raw).startswith("待"):
            unknown.add(name)
        if not required.get(name):
            evidence[name] = None
            exempt.add(name)
    unknown -= exempt
    for name in EVIDENCE_FIELDS:
        if required.get(name) and evidence.get(name) is False:
            risks.append("未确认%s" % name)
        if required.get(name) and evidence.get(name) is None:
            risks.append("节点或事项已发生但%s填写为不适用，需补充对应凭证" % name)
    if reason == "尺寸/初尺制作争议":
        for name in ("初尺记录", "方案确认单", "报价确认单", "下单制作单", "板材开料记录", "柜体加工记录", "成品检验记录", "安装记录"):
            if evidence.get(name) is not True:
                risks.append("尺寸或初尺制作争议需确认%s" % name)
    if reason == "材料配件不符":
        for name in ("方案确认单", "报价确认单", "下单制作单", "成品检验记录", "沟通记录"):
            if evidence.get(name) is not True:
                risks.append("材料或配件不符需确认%s" % name)
    if reason in ("安装稳固/脱落争议", "门板板材质量/破损争议"):
        for name in ("初尺记录", "方案确认单", "柜体加工记录", "封边打孔记录", "门板加工记录", "成品检验记录", "安装记录", "收口安装记录", "二次验收记录", "沟通记录"):
            if evidence.get(name) is not True:
                risks.append("安装稳固或门板板材争议需确认%s" % name)
        risks.append("柜体倾倒、脱落或门板破损时先让人员远离，不触碰碎片、不攀高、不强行拆卸或继续使用，联系具备相应能力的人员；有紧急危险时联系应急部门")
    missing_evidence = [name for name in EVIDENCE_FIELDS if name not in exempt and evidence.get(name) is not True]
    if missing_evidence:
        risks.append("关键证据缺失或状态待确认：%s" % "、".join(missing_evidence))
    result["证据"] = evidence
    result["证据状态"] = "齐全" if not missing_evidence and not unknown else "不足"
    result["证据齐全"] = not missing_evidence and not unknown
    if unreturned <= 0.01:
        normal.append("未发现现金未退余额")
    result["结论"] = "不通过" if critical else ("有风险" if risks or missing_evidence or unknown else "通过")
    return result


def money(value):
    return "¥%.2f" % value


def fmt_date(value):
    return value.isoformat() if isinstance(value, datetime.date) else "（未填）"


def mask_id(value):
    text = str(value or "").strip()
    if not text:
        return "未填"
    return text[:2] + "***" + text[-3:] if len(text) >= 6 else text[:1] + "***"


def md_cell(value):
    return str(value).replace("|", "｜").replace("\n", " ")


def check_overdue(result, base_date):
    promise, pending = result.get("承诺退款日"), result.get("按机构方案尚待退")
    if isinstance(promise, datetime.date) and (pending or 0) > 0.01 and base_date > promise:
        result["重大问题"].append("超过承诺退款日期仍有未处理现金余额 %s" % money(pending))
        result["结论"] = "不通过"
    elif isinstance(promise, datetime.date) and (pending or 0) > 0.01:
        result["风险提示"].append("尚未超过承诺退款日期，保留约定与沟通记录")
        if result["结论"] == "通过":
            result["结论"] = "有风险"


def render_report(fields, result, base_date):
    paid = money(result["已付款"]) if result.get("已付款") is not None else "无效"
    refunded = money(result["已退款"]) if result.get("已退款") is not None else "未填"
    unreturned = money(result["现金未退"]) if result.get("现金未退") is not None else "无法计算"
    claimed = money(result["机构扣款"]) if result.get("机构扣款") is not None else "未填"
    pending = money(result["按机构方案尚待退"]) if result.get("按机构方案尚待退") is not None else "待机构方案确认"
    institution, order_id = norm(get_text(fields, "机构")) or "未填机构", mask_id(get_text(fields, "订单号"))
    lines = ["# 全屋定制柜退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"],
             "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % result["退费规则"], "- 已付款：%s" % paid, "- 已退款：%s" % refunded,
             "- 现金未退：%s" % unreturned, "- 按机构方案尚待退：%s" % pending, "- 产品状态：%s" % result["产品状态"],
             "- 机构扣款 %s，按机构方案尚待退 %s" % (claimed, pending),
             "- 规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
             "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算")]
    if result.get("计费测算") is not None:
        lines.append("- 计费数量 %s%s × 单价 %s = %s" % (result["计费数量"], result["计费单位"], money(result["计费单价"]), money(result["计费测算"])))
    if result.get("费用参考合计") is not None:
        lines.append("- 八项费用参考合计 %s，不自动等于可扣款" % money(result["费用参考合计"]))
    if (result.get("旧柜回收抵扣") or 0) > 0:
        lines.append("- 旧柜回收抵扣 %s，需核对旧柜去向、回收凭证和抵扣前后报价，不重复加计" % money(result["旧柜回收抵扣"]))
    if (result.get("定金已付") or 0) > 0:
        lines.append("- 定金已付 %s，属于累计已付款的组成部分，不额外加计" % money(result["定金已付"]))
    if (result.get("卡余额") or 0) > 0:
        lines.append("- 卡余额 %s，不直接加计现金" % money(result["卡余额"]))
    if result.get("核心信息缺失"):
        lines.append("- 待补正：%s" % "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        lines.append("- 无效字段：%s" % "、".join(result["无效字段"]))
    lines.extend("- 重大问题：%s" % item for item in result["重大问题"])
    lines.extend("- 风险：%s" % item for item in result["风险提示"])
    lines.extend("- 正常项：%s" % item for item in result["正常项"])
    lines += ["", "## 二、订单与定制时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % md_cell(institution),
              "| 定制柜订单号（脱敏） | %s |" % order_id, "| 产品状态 | %s |" % result["产品状态"]]
    lines.extend("| %s | %s |" % (name, fmt_date(result.get(name))) for name in DATE_FIELDS)
    lines += ["", "| 尺寸/面积项目 | 填报或换算结果 |", "| --- | --- |",
              "| 初始空间宽度（米） | %s |" % (result["初始宽度"] if result["初始宽度"] is not None else "未填"),
              "| 初始空间高度（米） | %s |" % (result["初始高度"] if result["初始高度"] is not None else "未填"),
              "| 柜体宽度（米） | %s |" % (result["柜体宽度"] if result["柜体宽度"] is not None else "未填"),
              "| 柜体高度（米） | %s |" % (result["柜体高度"] if result["柜体高度"] is not None else "未填"),
              "| 柜体深度（米） | %s |" % (result["柜体深度"] if result["柜体深度"] is not None else "未填"),
              "| 初始空间宽高参考面积（平方米） | %s |" % (result["初始空间参考面积"] if result["初始空间参考面积"] is not None else "无法计算"),
              "| 投影面积（平方米） | %s |" % (result["投影面积"] if result["投影面积"] is not None else "未填"),
              "| 确认展开面积（平方米） | %s |" % (result["展开面积"] if result["展开面积"] is not None else "未填"),
              "| 实际展开面积（平方米） | %s |" % (result["实际展开面积"] if result["实际展开面积"] is not None else "未填"),
              "| 实际展开面积高于确认面积（平方米） | %s |" % (result["展开面积差额"] if result["展开面积差额"] is not None else "无法计算"),
              "| 板材用量（张/块，按填报口径） | %s |" % (result["板材用量"] if result["板材用量"] is not None else "未填"),
              "", "初始空间宽高乘积只作几何参考，不替代投影面积、展开面积、延米或合同报价；初始空间尺寸、柜体尺寸和计价面积分别核对。"]
    lines += ["", "## 三、付款、退款、定金与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |", "| 已付款 | %s |" % paid,
              "| 已退款 | %s |" % refunded, "| 现金未退 | %s |" % unreturned, "| 机构扣款 | %s |" % claimed,
              "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 按机构方案尚待退 | %s |" % pending, "| 页面显示应退 | %s |" % (money(result["页面显示应退"]) if result.get("页面显示应退") is not None else "未填"), "",
              "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。定金不重复加计，卡余额不直接加计现金，旧柜回收抵扣不重复冲减。",
              "初始空间宽高、柜体宽高深、投影面积、展开面积、延米和板材用量是不同口径；报价测算不替代合同约定和实际发生费用。", "",
              "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS + EXTRA_COSTS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与套餐归属 |" % (name, money(result[name]) if result.get(name) is not None else "未填"))
    lines += ["| 定制柜报价测算 | %s | 数量或面积乘单价仅作报价参考 |" % (money(result["计费测算"]) if result.get("计费测算") is not None else "无法计算"),
              "| 初始空间宽高参考面积 | %s | 仅几何参考，不替代投影面积、展开面积、延米或合同报价 |" % ("%.4f平方米" % result["初始空间参考面积"] if result.get("初始空间参考面积") is not None else "无法计算"),
              "| 投影面积 | %s | 按填报单位核对，不换算为展开面积 |" % (("%s平方米" % result["投影面积"]) if result.get("投影面积") is not None else "未填"),
              "| 确认展开面积 | %s | 与开料单、方案和报价核对 |" % (("%s平方米" % result["展开面积"]) if result.get("展开面积") is not None else "未填"),
              "| 实际展开面积 | %s | 与开料、封边打孔和变更授权核对 |" % (("%s平方米" % result["实际展开面积"]) if result.get("实际展开面积") is not None else "未填"),
              "| 展开面积差额 | %s | 实际展开面积减确认展开面积，不直接等于应补或应退金额 |" % (("%s平方米" % result["展开面积差额"]) if result.get("展开面积差额") is not None else "无法计算"),
              "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % (money(result["费用参考合计"]) if result.get("费用参考合计") is not None else "无法计算"),
              "| 旧柜回收抵扣 | %s | 核对去向、回收凭证和抵扣前后报价，不重复加计 |" % (money(result["旧柜回收抵扣"]) if result.get("旧柜回收抵扣") is not None else "未填"), "",
              "## 四、定制节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result["服务类型"], result["订单状态"]),
              "- 退订原因：%s；退费规则：%s" % (result["退订原因"], result["退费规则"]),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 机构扣款高于八项费用参考的差额：%s" % (money(result["扣款超费用参考"]) if result.get("扣款超费用参考") is not None else "无法计算"), "",
              "初尺、方案、报价、下单、开料、柜体加工、封边打孔、门板加工、台面加工、质检、发货、旧柜拆除、安装、收口、调试和终验是不同节点，不互相替代。",
              "前期全退须有全退或全额退原文；遇到已发生前序服务只提示拆分，不直接认定全部扣款错误。",
              "初尺不等于投产，未投产不反推开料，已开料不反推加工完成，发货不反推安装，安装不反推收口、调试或终验。"]
    lines.extend("- %s" % item for item in result["重大问题"] + result["风险提示"])
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name in EVIDENCE_FIELDS:
        state = result["证据"].get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/待确认" if state is None else "待补")))
    lines += ["", "保留原始服务订单、定制合同、付款流水、初尺、方案、报价、定金条款、工厂下单、开料、柜体加工、封边打孔、门板加工、台面加工、质检、物流、旧柜拆除、安装、收口、调试、终验、成品处置和退款凭证。",
              "姓名、电话、详细门牌、付款凭证、住址照片和现场照片应单独脱敏，不上传完整源图或原始支付信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；八项费用、附加收费、旧柜回收抵扣与不同生产节点应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s办理%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，机构扣款%s，按机构方案尚待退%s。请提供服务订单、定制合同、付款流水、初尺、方案、报价、定金条款、下单、开料、柜体加工、封边打孔、门板加工、台面加工、质检、发货签收、旧柜拆除、安装、收口、调试、终验和扣款依据，逐项说明柜体费、门板费、五金配件费、台面费、定制加工费、测量设计费、旧柜拆除费、安装收口费及附加费用如何适用，并确认初始空间与柜体尺寸、投影面积、确认及实际展开面积、板材用量、方案变更、改单授权、旧柜去向、回收抵扣和退款到账日期；如主张尺寸、门板、材料、制作或安装不符，请保留前后照片、初尺单、方案单和工单。" % (institution, result["服务类型"], order_id, result["订单状态"], result["退订原因"], paid, refunded, claimed, pending), "",
              "## 七、机构、平台与投诉路径", "",
              "1. 向定制柜销售、制作或安装机构提交书面核查申请，要求列明初尺、方案、报价、投产、开料、加工、封边打孔、门板及台面加工、发货、旧柜拆除、安装、收口、调试、终验和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水；旧柜已回收时同时核对去向、抵扣前后报价和回收凭证。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；物业现场管理事项另行核实，不替代退费责任判断。",
              "4. 尺寸、门板、材料、制作或安装不符可对照协议申请返修重做，固定初尺、方案、生产、质检、物流和安装前后记录。",
              "5. 柜体倾倒、脱落或门板破损时先让人员远离，不触碰碎片、不攀高、不强行拆卸或继续使用，联系具备相应能力的人员；有紧急危险时联系应急部门。", "",
              "## 八、待办补正动作", ""]
    actions = []
    if result["核心信息缺失"]:
        actions.append("补正核心信息：%s" % "、".join(result["核心信息缺失"]))
    if result["无效字段"]:
        actions.append("补正无效金额、日期或尺寸：%s" % "、".join(result["无效字段"]))
    if (result.get("规则扣款差额") or 0) > 0.01:
        actions.append("对机构扣款超过规则约定扣款的差额提交书面异议")
    if (result.get("扣款超费用参考") or 0) > 0.01:
        actions.append("核对机构扣款高于已填费用参考的构成与凭证")
    if (result.get("展开面积差额") or 0) > 0.001:
        actions.append("核对实际展开面积与确认展开面积的差异，补充开料单、封边打孔记录、复尺、方案变更和授权")
    actions.extend("补充%s" % name for name in EVIDENCE_FIELDS if result["证据"].get(name) is False)
    if (result.get("按机构方案尚待退") or 0) > 0.01:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    lines.extend("- %s" % item for item in actions or ["按现有材料补充书面说明并持续跟进"])
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接定制柜商家、工厂、安装方、物业、平台、支付渠道或监管后台，不修改订单，不发起退款，不提供定制柜拆卸、门板更换、登高、钻孔、开料、封边、打孔或安装收口指导。",
              "现金未退、报价测算、规则差额、页面差额、旧柜回收抵扣和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、返修重做与安全异常分别处理。",
              "初始空间尺寸、柜体尺寸、投影面积、展开面积、延米和板材用量不互相替代；初尺不等于投产，发货不反推安装，安装不反推收口、调试或终验。",
              "本报告不鉴定板材环保等级、五金质量、台面性能、柜体承载、防火防盗性能或安装结构安全，不承诺质量、整改效果或赔偿金额，不构成法律意见或专业技术意见，不替代具备相应能力的人员、检测机构、律师或鉴定机构。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for name in DATE_FIELDS:
        data[name] = fmt_date(data.get(name))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="全屋定制柜退订退款核查（本地测算）")
    parser.add_argument("input", nargs="?", help="信息采集表 Markdown 路径")
    parser.add_argument("--base", default=datetime.date.today().isoformat(), help="报告基准日 YYYY-MM-DD")
    parser.add_argument("--out", help="报告输出路径")
    parser.add_argument("--json", nargs="?", const="-", help="输出结构化 JSON；可指定 JSON 文件路径")
    args = parser.parse_args()
    try:
        base_date = parse_date(args.base)
        if base_date is None:
            raise ValueError("基准日格式无效")
        fields = parse_input(args.input) if args.input else {}
        result = analyze(fields)
        check_overdue(result, base_date)
        if args.json:
            payload = json_output(result, base_date)
            if args.json == "-":
                print(payload)
            else:
                with open(args.json, "w", encoding="utf-8") as handle:
                    handle.write(payload)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as handle:
                handle.write(render_report(fields, result, base_date))
        elif not args.json:
            print(render_report(fields, result, base_date))
    except (OSError, ValueError) as exc:
        print("错误：%s" % exc, file=sys.stderr)
        return 2
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
