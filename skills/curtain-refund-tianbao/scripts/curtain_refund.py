import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("窗帘商家", "窗帘店", "布艺门店", "定制机构", "服务商", "供应商", "销售方"),
    "订单号": ("窗帘订单号", "定制订单号", "布艺订单号", "软装订单号"),
    "服务类型": ("窗帘类型", "项目名称", "定制类型"),
    "订单状态": ("制作进度", "服务进度", "订单进度"),
    "退订原因": ("退费原因", "取消原因", "退款原因", "争议原因"),
    "退费规则": ("窗帘退费条款", "退订条款", "退款条款原文", "取消条款"),
    "已付款": ("累计付款", "实付金额", "已付窗帘款"),
    "已退款": ("已退窗帘款", "退款金额"),
    "机构扣款": ("机构主张扣款", "商家扣款", "平台扣款"),
    "规则扣款": ("规则约定扣款", "合同应扣", "约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额", "结算单显示应退"),
    "定金已付": ("窗帘定金", "已付定金", "订金已付", "预付款"),
    "计费数量": ("面料数量", "计费米数", "成品数量", "套数", "数量"),
    "计费单位": ("计价单位", "收费单位"),
    "计费单价": ("每米单价", "单套价格", "面料单价", "单价"),
    "面料费": ("窗帘面料费", "布料费", "主料费", "布款"),
    "纱帘费": ("纱帘费用", "纱费", "窗纱费"),
    "辅料配件费": ("辅料费", "配件费", "绑带花边费", "挂钩费"),
    "加工制作费": ("加工费", "制作费", "缝制费", "裁褶费"),
    "轨道罗马杆费": ("轨道费", "罗马杆费", "轨道杆费", "杆费"),
    "测量复尺费": ("测量费", "复尺费", "上门量尺费", "初尺费"),
    "安装费": ("窗帘安装费", "施工人工费", "安装人工费"),
    "拆旧费": ("窗帘拆除费", "旧窗帘拆除费", "拆旧帘费", "拆卸费"),
    "上门费": ("上门服务费", "跑空费", "上门费用"),
    "加急费": ("加急服务费", "加急费用", "赶工费"),
    "改单费": ("改尺寸费", "改版费", "变更费", "重新下单费"),
    "高空作业费": ("高空费", "登高费"),
    "平台手续费": ("平台服务费", "退款手续费"),
    "成品回收抵扣": ("成品抵扣", "回收抵扣", "折价抵扣", "已用成品抵扣"),
    "预约初尺日": ("预约测量日", "初尺预约日", "预约上门日"),
    "实际初尺日": ("初尺日", "首次量尺日", "上门测量日", "量尺日"),
    "定金确认日": ("付定金日", "定金支付日", "预付款确认日"),
    "选料确认日": ("选布日", "面料确认日", "选料签字日", "布料确认日"),
    "复尺日": ("复尺日", "二次测量日", "下单复尺日"),
    "报价确认日": ("报价签字日", "方案确认日", "合同签订日", "订单确认日"),
    "下单制作日": ("工厂下单日", "制作下单日", "投产确认日", "排产日"),
    "裁剪日": ("开料日", "裁剪完成日", "裁布日"),
    "加工日": ("缝制日", "加工完成日", "缝制完成日", "制作完成日"),
    "成品检验日": ("质检日", "出厂检验日", "验货日"),
    "发货日": ("工厂发货日", "物流发货日"),
    "到货日": ("签收日", "到货签收日", "物流签收日"),
    "安装日": ("安装完成日", "安装日", "施工完成日", "挂帘日"),
    "二次验收日": ("完工验收日", "终验日", "确认验收日"),
    "尾款支付日": ("付尾款日", "尾款日", "尾款支付日期"),
    "取消申请日": ("取消日", "退订申请日", "退费申请日"),
    "承诺退款日": ("承诺退款日期", "预计退款日"),
    "实际退款日": ("退款到账日", "退款日期"),
    "下单日": ("订单创建日", "购买日"),
    "面料品牌型号": ("面料名称", "布料品牌", "面料货号", "布样型号"),
    "款式": ("窗帘款式", "制作款式", "褶皱款式"),
    "安装位置": ("安装地址", "安装区域", "窗位", "安装点位"),
    "产品状态": ("成品状态", "货物状态", "面料状态"),
    "计费口径": ("计价方式", "报价口径", "计量方式"),
    "褶皱倍数": ("褶皱比例", "褶比", "折比"),
    "窗户宽度": ("窗宽", "窗口宽度", "墙面宽度"),
    "成品宽度": ("完成面宽度", "挂帘宽度"),
    "面料用量": ("用布量", "布料用量", "总用量"),
    "实际用量": ("实测用量", "实际用布量"),
    "窗户高度": ("窗高", "落地高度", "帘高"),
    "问题描述": ("问题", "争议描述"),
    "服务订单": ("订单截图", "窗帘订单", "定制订单"),
    "服务协议": ("购销合同", "定制合同", "窗帘协议", "退费协议"),
    "付款流水": ("付款凭证", "支付记录", "定金流水", "尾款流水"),
    "预约记录": ("预约截图", "改期记录", "取消记录"),
    "初尺记录": ("初次量尺记录", "初尺单", "首次测量记录", "上门测量单"),
    "选料确认单": ("面料确认单", "选布单", "布样确认书", "选料签字单"),
    "复尺记录": ("二次测量记录", "复尺单", "下单尺寸确认单"),
    "报价确认单": ("报价单", "合同报价", "尺寸报价确认单"),
    "定金条款": ("定金约定", "订金条款", "预付款条款"),
    "下单制作单": ("生产单", "工厂下单记录", "排产单", "制作工单"),
    "裁剪记录": ("开料记录", "裁剪单", "裁布凭证"),
    "加工记录": ("缝制记录", "制作记录", "加工凭证"),
    "成品检验记录": ("质检记录", "出厂验货单", "成品照片"),
    "发货物流": ("发货记录", "物流记录", "发货单"),
    "到货签收单": ("签收单", "到货记录", "物流签收凭证"),
    "安装记录": ("安装完成记录", "施工记录", "安装照片", "轨道安装记录"),
    "二次验收记录": ("终验记录", "完工验收单", "交付验收记录"),
    "尾款流水": ("尾款支付凭证", "尾款付款记录"),
    "拆旧记录": ("旧帘拆除记录", "拆除记录", "拆卸凭证"),
    "成品处置记录": ("成品回收记录", "留存记录", "退货运单"),
    "退费方案": ("退款方案", "退订结算单", "商家退款方案"),
    "退款流水": ("退款凭证", "退款到账流水"),
    "沟通记录": ("客服回复", "协商记录"),
}

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("面料费", "纱帘费", "辅料配件费", "加工制作费", "轨道罗马杆费", "测量复尺费", "安装费", "拆旧费")
EXTRA_COSTS = ("上门费", "加急费", "改单费", "高空作业费", "平台手续费")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "定金已付", "卡余额", "计费单价", "成品回收抵扣") + COST_FIELDS + EXTRA_COSTS
DATE_FIELDS = ("下单日", "预约初尺日", "实际初尺日", "定金确认日", "选料确认日", "复尺日", "报价确认日", "下单制作日", "裁剪日", "加工日", "成品检验日", "发货日", "到货日", "安装日", "二次验收日", "尾款支付日", "取消申请日", "承诺退款日", "实际退款日")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "初尺记录", "选料确认单", "复尺记录", "报价确认单", "定金条款", "下单制作单", "裁剪记录", "加工记录", "成品检验记录", "发货物流", "到货签收单", "安装记录", "二次验收记录", "尾款流水", "拆旧记录", "成品处置记录", "退费方案", "退款流水", "沟通记录")
EMPTY_TOKENS = ("", "待填", "待补充", "待确认", "未填", "暂无", "无", "没有", "不适用", "无需", "-", "—", "n/a", "na")
NEG_WORDS = ("否", "没有", "无", "未", "不")
STAGES = ("已预约/待初尺", "已初尺/待选料", "已选料/待复尺", "已复尺/待下单", "制作中", "已发货/待安装", "已安装/待验收", "已完成/已验收", "已取消", "已退回/待结算")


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
    if text.startswith("人民币"):
        text = text[3:]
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
        number = float(match.group(0))
        suffix = text[match.end():]
        return number * 10000 if "万" in suffix else (number * 1000 if "千" in suffix else number)
    if not any(word in text for word in ("元", "块", "角", "毛", "分")):
        return None
    cleaned = text.translate(str.maketrans("壹贰叁肆伍陆柒捌玖拾佰仟", "一二三四五六七八九十百千"))
    match = re.fullmatch(r"([一二两三四五六七八九十百千万亿零〇\d]+)元(?:([一二两三四五六七八九])角)?(?:([一二两三四五六七八九])分)?", cleaned)
    if match:
        digits = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
        return float(cn_int(match.group(1))) + digits.get(match.group(2), 0) / 10 + digits.get(match.group(3), 0) / 100
    return None


def parse_number(value):
    if value is None or not filled(value):
        return None
    text = str(value).replace(",", "")
    match = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*(?:米|cm|厘米|公分|倍|米/幅|米每幅)?", text.strip(), re.I)
    return float(match.group(1)) if match else None


def parse_date(value):
    if value is None or not filled(value):
        return None
    match = re.fullmatch(r"(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?", str(value).strip())
    if not match:
        return None
    try:
        return date(*map(int, match.groups()))
    except ValueError:
        return None


def money(value):
    return "¥%.2f" % value


def fmt_date(value):
    return value.isoformat() if isinstance(value, date) else "（未填）"


def mask_id(value):
    text = norm(value)
    if not text:
        return "（未填）"
    return text[:2] + "***" + text[-3:] if len(text) >= 6 else text[:1] + "***"


def md_cell(value):
    return str(value).replace("|", "\\|")


def service_kind(value):
    text = norm(value)
    if "租赁" in text or "以租代购" in text:
        return "窗帘租赁"
    if "电动" in text or "智能" in text:
        return "电动智能窗帘"
    if "纱帘" in text:
        return "纱帘定制"
    if "罗马杆" in text:
        return "罗马杆窗帘"
    if "轨道" in text:
        return "轨道窗帘"
    if "全屋" in text or "软装" in text:
        return "全屋窗帘软装定制"
    if "窗帘" in text or "布艺" in text:
        return "布艺窗帘定制"
    return "未明确"


def order_state(value):
    text = norm(value)
    for label, words in (("已取消", ("取消", "关闭")), ("已退回/待结算", ("退回", "退货", "待结算")),
                         ("已完成/已验收", ("已完成", "已交付", "已验收")), ("已安装/待验收", ("已安装", "待验收", "待终验")),
                         ("已发货/待安装", ("已发货", "在途", "待到货", "待安装")), ("制作中", ("制作中", "加工中", "已投产", "生产中", "裁剪中")),
                         ("已复尺/待下单", ("已复尺", "待下单", "待生产")), ("已选料/待复尺", ("已选料", "选料完成", "待复尺")),
                         ("已初尺/待选料", ("已初尺", "初尺完成", "待选料")), ("已预约/待初尺", ("已预约", "待初尺", "待上门"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def product_state(value):
    text = norm(value)
    for label, words in (("未开料", ("未开料", "未裁剪", "未投产")), ("裁剪中", ("裁剪中", "已开料")),
                         ("加工中", ("加工中", "缝制中", "制作中")), ("待发货", ("待发货", "已质检", "已完工")),
                         ("在途", ("在途", "运输中")), ("已签收未安装", ("已签收", "已到货")),
                         ("已安装", ("已安装", "已挂帘")), ("已退回", ("已退回", "已退货", "已回收"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("尺寸错误", "量错", "尺寸不符", "做错", "复尺错误", "尺寸争议", "复尺争议", "复尺制作", "尺寸/复尺", "短了", "窄了", "宽了")):
        return "尺寸/复尺制作争议"
    if any(word in text for word in ("色差", "布料不符", "面料不符", "材质不符", "样品不符", "批次不符")):
        return "选料/面料不符"
    if any(word in text for word in ("安装掉落", "轨道脱落", "杆体脱落", "坠落", "掉落")):
        return "安装安全/脱落争议"
    if any(word in text for word in ("遮光不符", "效果不符", "做工", "服务不符", "返修", "褶皱不均")):
        return "成品/服务不符"
    if any(word in text for word in ("收费", "加价", "额外", "重复扣", "尺寸费", "改单费")):
        return "收费争议/额外扣款"
    if "延期" in text or "逾期" in text or "未交付" in text:
        return "延期交付"
    if "未上门" in text or "未履约" in text or "机构失约" in text:
        return "预约未履约"
    if any(word in text for word in ("租赁", "押金", "退租", "以租代购")):
        return "租赁退租/押金争议"
    if "重复下单" in text or "操作失误" in text:
        return "重复下单/操作失误"
    if any(word in text for word in ("取消", "退订", "改方案", "退货", "不要了")):
        return "取消退订/方案变更"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if "全退" in text or "全额退" in text:
        for label, words in (("初尺前全退", ("初尺前", "首次量尺前", "上门测量前")),
                             ("选料前全退", ("选料前", "确认面料前")),
                             ("复尺前全退", ("复尺前", "二次测量前")),
                             ("下单前全退", ("下单前", "投产前", "制作前", "排产前")),
                             ("裁剪前全退", ("裁剪前", "开料前")),
                             ("发货前全退", ("发货前", "出厂前")),
                             ("安装前全退", ("安装前", "挂帘前"))):
            if any(word in text for word in words):
                return label
    for label, words in (("按已发生费用结算", ("已发生费用", "实际费用", "按进度")),
                         ("定制成品不退只改", ("定制产品", "定制成品", "非质量问题不退", "只改不退")),
                         ("服务不符返修/退款", ("返修", "服务不符", "质量不符")),
                         ("退货条件核对", ("七日无理由", "七天无理由", "退货期限"))):
        if any(word in text for word in words):
            return label
    if any(word in text for word in ("协商", "扣款", "违约金", "定金", "折旧", "定金不退")):
        return "有条件/协商扣款"
    return "需核对原文"


def evidence_state(value):
    text = norm(value)
    if text.lower() in ("不适用", "无需"):
        return None
    if not text or text.startswith("待") or any(word in text for word in NEG_WORDS):
        return False
    return True


def empty_result():
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确",
            "核心信息缺失": [], "无效字段": [], "已付款": None, "已退款": 0.0, "机构扣款": None, "规则扣款": None,
            "现金未退": None, "按机构方案尚待退": None, "规则扣款差额": None, "页面显示应退": None, "页面应退差额": None,
            "计费数量": None, "计费单位": "", "计费单价": None, "计费测算": None, "面料费测算差额": None,
            "费用参考合计": None, "扣款超费用参考": None, "定金已付": None, "卡余额": None, "成品回收抵扣": None,
            "褶皱倍数": None, "窗户宽度": None, "成品宽度": None, "面料用量": None, "实际用量": None, "用量差额": None,
            "产品状态": "未明确", "款式": "", "安装位置": "", "重大问题": [], "风险提示": [], "正常项": [],
            "证据状态": "待补正", "证据齐全": False, "证据": {},
            **{name: None for name in DATE_FIELDS + COST_FIELDS + EXTRA_COSTS}}


def analyze(fields):
    result = empty_result()
    missing = [name for name in CORE_FIELDS if not filled(get_text(fields, name))]
    result["核心信息缺失"] = missing
    invalid = []
    values = {}
    for name in MONEY_FIELDS:
        raw = get_text(fields, name)
        values[name] = parse_money(raw)
        if filled(raw) and (values[name] is None or values[name] < 0):
            invalid.append(name)
        if name == "已退款" and not filled(raw):
            values[name] = 0.0
    dates = {}
    for name in DATE_FIELDS:
        raw = get_text(fields, name)
        dates[name] = parse_date(raw)
        if filled(raw) and dates[name] is None:
            invalid.append(name)
    result["无效字段"] = invalid
    if missing or invalid or values["已付款"] is None or values["已付款"] <= 0:
        return result

    result["服务类型"] = service_kind(get_text(fields, "服务类型"))
    result["订单状态"] = order_state(get_text(fields, "订单状态"))
    result["退订原因"] = reason_kind(get_text(fields, "退订原因"))
    result["退费规则"] = rule_kind(get_text(fields, "退费规则"))
    result["产品状态"] = product_state(get_text(fields, "产品状态"))
    result["款式"] = norm(get_text(fields, "款式"))
    result["安装位置"] = norm(get_text(fields, "安装位置"))
    state, product = result["订单状态"], result["产品状态"]
    initial = bool(dates["实际初尺日"])
    selected = bool(dates["选料确认日"])
    remeasured = bool(dates["复尺日"])
    quoted = bool(dates["报价确认日"])
    ordered = bool(dates["下单制作日"])
    cut = bool(dates["裁剪日"])
    made = bool(dates["加工日"])
    inspected = bool(dates["成品检验日"])
    shipped = bool(dates["发货日"]) or product in ("在途", "已签收未安装", "已安装") or state in ("已发货/待安装", "已安装/待验收", "已完成/已验收")
    arrived = bool(dates["到货日"]) or product in ("已签收未安装", "已安装") or state in ("已安装/待验收", "已完成/已验收")
    installed = bool(dates["安装日"]) or product == "已安装" or state in ("已安装/待验收", "已完成/已验收")
    accepted = bool(dates["二次验收日"]) or state == "已完成/已验收"
    removed = evidence_state(get_text(fields, "拆旧记录")) is True
    returned = product == "已退回" or state == "已退回/待结算"

    paid, refunded, claimed = values["已付款"], values["已退款"], values["机构扣款"]
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - values["规则扣款"], 2)) if claimed is not None and values["规则扣款"] is not None else None
    display_gap = max(0.0, round(pending - values["页面显示应退"], 2)) if pending is not None and values["页面显示应退"] is not None else None
    quantity, unit, price = parse_number(get_text(fields, "计费数量")), norm(get_text(fields, "计费单位")), values["计费单价"]
    quote = round(quantity * price, 2) if quantity is not None and price is not None else None
    quote_gap = max(0.0, round(values["面料费"] - quote, 2)) if quote is not None and values["面料费"] is not None else None
    entered_costs = [values[name] for name in COST_FIELDS if values[name] is not None]
    cost_reference = round(sum(entered_costs), 2) if entered_costs else None
    cost_gap = max(0.0, round(claimed - cost_reference, 2)) if claimed is not None and cost_reference is not None else None
    numbers = {name: parse_number(get_text(fields, name)) for name in ("褶皱倍数", "窗户宽度", "成品宽度", "面料用量", "实际用量")}
    usage_gap = max(0.0, round(numbers["实际用量"] - numbers["面料用量"], 2)) if numbers["实际用量"] is not None and numbers["面料用量"] is not None else None
    result.update({"已付款": paid, "已退款": refunded, "机构扣款": claimed, "规则扣款": values["规则扣款"],
                   "现金未退": unreturned, "按机构方案尚待退": pending, "规则扣款差额": rule_gap,
                   "页面显示应退": values["页面显示应退"], "页面应退差额": display_gap,
                   "计费数量": quantity, "计费单位": unit, "计费单价": price, "计费测算": quote, "面料费测算差额": quote_gap,
                   "费用参考合计": cost_reference, "扣款超费用参考": cost_gap, "定金已付": values["定金已付"], "卡余额": values["卡余额"],
                   "成品回收抵扣": values["成品回收抵扣"], **numbers, "用量差额": usage_gap, **dates})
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
    if quote is not None and not unit:
        risks.append("计费单位未明确，数量乘单价仅作参考")
    if quote_gap is not None and quote_gap > 0.01:
        risks.append("面料费高于计费数量乘单价 %s，需核对幅宽、褶皱和报价口径" % money(quote_gap))
    if filled(get_text(fields, "褶皱倍数")) and (numbers["褶皱倍数"] is None or numbers["褶皱倍数"] <= 0):
        risks.append("褶皱倍数无效，需核对原始报价")
    if filled(get_text(fields, "窗户宽度")) and numbers["窗户宽度"] is None:
        risks.append("窗户宽度无效")
    if filled(get_text(fields, "成品宽度")) and numbers["成品宽度"] is None:
        risks.append("成品宽度无效")
    if filled(get_text(fields, "面料用量")) and numbers["面料用量"] is None:
        risks.append("面料用量无效")
    if filled(get_text(fields, "实际用量")) and numbers["实际用量"] is None:
        risks.append("实际用量无效")
    if usage_gap is not None and usage_gap > 0.01:
        risks.append("实际用布量超过确认用量 %s%s，需核对复尺、幅宽和加工记录" % (round(usage_gap, 2), unit))
    for name in EXTRA_COSTS:
        if (values[name] or 0) > 0:
            risks.append("已填%s，需核对收费依据、授权与扣款路径" % name)
    if (values["成品回收抵扣"] or 0) > 0:
        risks.append("已填成品回收抵扣，需核对成品去向、回收凭证、抵扣前后报价，不重复加计")
        if (values["面料费"] or 0) + (values["纱帘费"] or 0) + (values["轨道罗马杆费"] or 0) > 0 and values["成品回收抵扣"] > paid + 0.01:
            risks.append("成品回收抵扣超过累计已付款，需核对抵扣基数")
    if (values["面料费"] or 0) > 0 and not selected:
        risks.append("已填面料费但无选料确认记录，需核对布样、货号和实际领用")
    if (values["纱帘费"] or 0) > 0 and not selected:
        risks.append("已填纱帘费但无选料确认记录，需核对纱帘是否实际制作")
    if (values["加工制作费"] or 0) > 0 and not (ordered or cut or made):
        risks.append("已填加工制作费但无下单、裁剪或加工记录，需核对实际发生")
    if (values["测量复尺费"] or 0) > 0 and not (initial or remeasured):
        risks.append("已填测量复尺费但无初尺或复尺记录，需核对实际发生")
    if (values["安装费"] or 0) > 0 and not installed:
        risks.append("已填安装费但无安装完成记录，需核对是否已挂帘")
    if (values["拆旧费"] or 0) > 0 and not removed:
        risks.append("已填拆旧费但无拆旧记录，需核对旧帘拆除范围与授权")
    if (values["改单费"] or 0) > 0:
        risks.append("改单费需核对原始确认尺寸、变更要求、重新复尺与双方授权，不把返修改错直接算成客户改单")
    if (values["轨道罗马杆费"] or 0) > 0 and not (quoted or ordered):
        risks.append("已填轨道罗马杆费但无报价确认或下单记录，需核对配件品牌数量")
    stage_cost_map = {"面料费": ("选料确认日", selected), "纱帘费": ("选料确认日", selected),
                      "辅料配件费": ("下单制作日", ordered), "加工制作费": ("加工日", made),
                      "轨道罗马杆费": ("发货日", shipped), "测量复尺费": ("实际初尺日", initial),
                      "安装费": ("安装日", installed)}
    for name, (node, happened) in stage_cost_map.items():
        if (values[name] or 0) > 0 and not happened:
            risks.append("已填%s但无%s，需核对实际发生与套餐归属" % (name, node))

    rule = result["退费规则"]
    if (claimed or 0) > 0.01:
        prior = initial or selected or remeasured or quoted or ordered or cut or made or shipped or arrived or installed
        rule_stages = {
            "初尺前全退": (initial, False, "初尺", "初尺"),
            "选料前全退": (selected, initial or selected, "选料", "初尺或选料"),
            "复尺前全退": (remeasured, initial or selected or remeasured, "复尺", "初尺、选料或复尺"),
            "下单前全退": (ordered, prior or ordered, "下单制作", "初尺、选料、复尺、报价或下单"),
            "裁剪前全退": (cut, prior or cut, "裁剪", "初尺、选料、复尺、报价、下单或裁剪"),
            "发货前全退": (shipped, prior or shipped, "发货", "初尺、选料、复尺、报价、下单、裁剪、加工或发货"),
            "安装前全退": (installed, prior or installed, "安装", "初尺、选料、复尺、报价、下单、加工、发货或安装"),
        }
        if rule in rule_stages:
            happened, had_prior, label, prior_label = rule_stages[rule]
            if happened or had_prior:
                risks.append("%s前全退遇已发生%s，需拆分已完成项目与未完成费用" % (label, prior_label))
            elif state != "未明确":
                critical.append("规则约定%s前全退，但无已发生%s记录且机构仍扣款" % (label, label))
            else:
                risks.append("订单状态未明确，无法确认%s前全退条款是否冲突" % label)
        if rule == "定制成品不退只改" and (claimed or 0) > 0.01:
            risks.append("定制成品不退只改需核对商品性质、条款提示及是否属于尺寸、面料或制作不符，不自动排除返修退款争议")
        if rule == "按已发生费用结算":
            risks.append("按已发生费用结算不等于八项填报费用均可扣款，需逐项核对实际发生、授权与未完成项目")
        if rule == "退货条件核对":
            risks.append("退货条件需核对商品性质、约定原文、成品状态和适用规则，不自动认定可退或不可退")
    if rule in ("需核对原文", "有条件/协商扣款") and (claimed or 0) > 0.01:
        risks.append("退费规则不明确或需核对原文，不自动认定扣款合法")
    if state == "已取消" and (ordered or cut or made or shipped or installed):
        risks.append("订单已取消但存在下单、裁剪、加工、发货或安装节点，需核对取消生效时间和追加授权")
    if (state == "已复尺/待下单" or product == "未开料") and not ordered:
        risks.append("复尺完成不等于已下单制作；未开料状态不反推裁剪、加工或发货")
    if product == "已退回" and not filled(get_text(fields, "成品处置记录")):
        risks.append("成品显示已退回但未填成品处置记录，需核对退货运单与回收抵扣")
    if cut and not dates["裁剪日"]:
        risks.append("产品状态显示已裁剪但裁剪日未填")
    if state == "制作中" and not ordered:
        risks.append("订单状态显示制作中但下单制作日未填")
    if state == "已发货/待安装" and not shipped:
        risks.append("订单状态显示已发货但发货日未填")
    if state == "已安装/待验收" and not installed:
        risks.append("订单状态显示已安装但安装日未填")

    inferred = {"已预约/待初尺": "预约初尺日", "已初尺/待选料": "实际初尺日", "已选料/待复尺": "选料确认日",
                "已复尺/待下单": "复尺日", "已发货/待安装": "发货日", "已安装/待验收": "安装日", "已完成/已验收": "二次验收日"}
    if state in inferred and not dates[inferred[state]]:
        risks.append("订单状态显示%s但%s未填，需补充节点日期" % (state, inferred[state]))
    dated_checks = (("下单日", "预约初尺日", "预约初尺日早于下单日", critical),
                    ("下单日", "实际初尺日", "实际初尺日早于下单日", critical),
                    ("预约初尺日", "实际初尺日", "实际初尺日早于预约初尺日", risks),
                    ("实际初尺日", "选料确认日", "选料确认日早于实际初尺日", risks),
                    ("选料确认日", "复尺日", "复尺日早于选料确认日", risks),
                    ("复尺日", "报价确认日", "报价确认日早于复尺日", risks),
                    ("报价确认日", "下单制作日", "下单制作日早于报价确认日", critical),
                    ("下单制作日", "裁剪日", "裁剪日早于下单制作日", critical),
                    ("裁剪日", "加工日", "加工日早于裁剪日", risks),
                    ("加工日", "发货日", "发货日早于加工日", risks),
                    ("发货日", "到货日", "到货日早于发货日", risks),
                    ("到货日", "安装日", "安装日早于到货日", risks),
                    ("安装日", "二次验收日", "二次验收日早于安装日", critical),
                    ("取消申请日", "承诺退款日", "承诺退款日早于取消申请日", risks))
    for left, right, message, target in dated_checks:
        if dates[left] and dates[right] and dates[right] < dates[left]:
            target.append(message)
    service_dates = [dates[name] for name in ("实际初尺日", "选料确认日", "复尺日", "报价确认日", "下单制作日", "裁剪日", "加工日", "发货日", "到货日", "安装日", "二次验收日") if dates[name]]
    if dates["取消申请日"] and service_dates and dates["取消申请日"] > max(service_dates):
        risks.append("取消申请晚于全部已记录服务节点，需核对取消是否生效及追加授权")

    reason = result["退订原因"]
    required = {"服务订单": True, "服务协议": True, "付款流水": True, "预约记录": True,
                "初尺记录": initial, "选料确认单": selected or (values["面料费"] or 0) > 0,
                "复尺记录": remeasured or reason == "尺寸/复尺制作争议", "报价确认单": quoted or ordered,
                "定金条款": dates["定金确认日"] is not None or (values["定金已付"] or 0) > 0,
                "下单制作单": ordered or state == "制作中", "裁剪记录": cut or product == "裁剪中",
                "加工记录": made, "成品检验记录": inspected, "发货物流": shipped,
                "到货签收单": arrived, "安装记录": installed or (values["安装费"] or 0) > 0,
                "二次验收记录": accepted or returned, "尾款流水": dates["尾款支付日"] is not None,
                "拆旧记录": removed or (values["拆旧费"] or 0) > 0, "成品处置记录": returned or (values["成品回收抵扣"] or 0) > 0,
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
    if reason == "尺寸/复尺制作争议":
        for name in ("初尺记录", "选料确认单", "复尺记录", "报价确认单", "下单制作单", "裁剪记录", "加工记录", "成品检验记录", "安装记录"):
            if evidence.get(name) is not True:
                risks.append("尺寸或复尺制作争议需确认%s" % name)
    if reason == "选料/面料不符":
        for name in ("选料确认单", "报价确认单", "下单制作单", "成品检验记录", "沟通记录"):
            if evidence.get(name) is not True:
                risks.append("选料或面料不符需确认%s" % name)
    if reason in ("成品/服务不符", "安装安全/脱落争议"):
        for name in ("加工记录", "成品检验记录", "安装记录", "二次验收记录", "沟通记录"):
            if evidence.get(name) is not True:
                risks.append("成品、服务或安装安全争议需确认%s" % name)
    if reason == "安装安全/脱落争议":
        risks.append("轨道、罗马杆或窗帘脱落时先让人员远离悬挂物，不登高、不自行钻孔、不强行拆卸或继续悬挂使用，联系具备相应能力的人员；有紧急危险时联系应急部门")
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


def check_overdue(result, base_date):
    promise, pending = result.get("承诺退款日"), result.get("按机构方案尚待退")
    if isinstance(promise, date) and (pending or 0) > 0.01 and base_date > promise:
        result["重大问题"].append("超过承诺退款日期仍有未处理现金余额 %s" % money(pending))
        result["结论"] = "不通过"
    elif isinstance(promise, date) and (pending or 0) > 0.01:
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
    material, style = norm(get_text(fields, "面料品牌型号")) or "未填", result.get("款式") or "未填"
    lines = ["# 窗帘定制退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"],
             "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % result["退费规则"],
             "- 已付款：%s" % paid, "- 已退款：%s" % refunded, "- 现金未退：%s" % unreturned,
             "- 按机构方案尚待退：%s" % pending, "", "- 产品状态：%s；初尺、选料、复尺、报价、下单、裁剪、加工、发货、安装和验收分别核对" % result["产品状态"],
             "- 已付款 %s，已退款 %s，现金未退 %s" % (paid, refunded, unreturned),
             "- 机构扣款 %s，按机构方案尚待退 %s" % (claimed, pending),
             "- 规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
             "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算")]
    if result.get("计费测算") is not None:
        lines.append("- 计费数量 %s%s × 单价 %s = %s" % (result["计费数量"], result["计费单位"], money(result["计费单价"]), money(result["计费测算"])))
    if result.get("费用参考合计") is not None:
        lines.append("- 八项费用参考合计 %s，不自动等于可扣款" % money(result["费用参考合计"]))
    for name in EXTRA_COSTS:
        if (result.get(name) or 0) > 0:
            lines.append("- %s %s 单列核对，需提供收费依据" % (name, money(result[name])))
    if (result.get("成品回收抵扣") or 0) > 0:
        lines.append("- 成品回收抵扣 %s，需核对成品去向与抵扣前后报价，不重复加计" % money(result["成品回收抵扣"]))
    if (result.get("定金已付") or 0) > 0:
        lines.append("- 定金已付 %s，属于累计已付款的组成部分，不额外加计" % money(result["定金已付"]))
    if (result.get("卡余额") or 0) > 0:
        lines.append("- 卡余额 %s，属于卡内结算口径，不直接加计现金" % money(result["卡余额"]))
    if result.get("核心信息缺失"):
        lines.append("- 待补正：%s" % "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        lines.append("- 无效字段：%s" % "、".join(result["无效字段"]))
    lines.extend("- 重大问题：%s" % item for item in result["重大问题"])
    lines.extend("- 风险：%s" % item for item in result["风险提示"])
    lines.extend("- 正常项：%s" % item for item in result["正常项"])
    lines += ["", "## 二、订单与定制时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 机构 | %s |" % md_cell(institution), "| 窗帘订单号（脱敏） | %s |" % order_id,
              "| 面料品牌型号 | %s |" % md_cell(material), "| 款式 | %s |" % md_cell(style),
              "| 计费口径（填报） | %s |" % md_cell(norm(get_text(fields, "计费口径")) or "未填"),
              "| 安装位置 | %s |" % md_cell(result.get("安装位置") or "未填"), "| 产品状态 | %s |" % result["产品状态"]]
    lines.extend("| %s | %s |" % (name, fmt_date(result.get(name))) for name in DATE_FIELDS)
    lines += ["", "## 三、付款、退款、定金与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |",
              "| 已付款 | %s |" % paid, "| 已退款 | %s |" % refunded, "| 现金未退 | %s |" % unreturned,
              "| 机构扣款 | %s |" % claimed, "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 按机构方案尚待退 | %s |" % pending,
              "| 页面显示应退 | %s |" % (money(result["页面显示应退"]) if result.get("页面显示应退") is not None else "未填"), "",
              "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。定金不重复加计现金，卡余额不直接加计现金，成品回收抵扣不重复冲减。",
              "面料、纱帘、配件、加工、轨道杆、测量复尺、安装和拆旧分别核对；数量乘单价仅作报价测算，幅宽、褶皱、窗宽、成品宽与用布量须回看原报价口径。", "",
              "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与套餐归属 |" % (name, money(result[name]) if result.get(name) is not None else "未填"))
    for name in EXTRA_COSTS:
        lines.append("| %s | %s | 单列核对收费依据与扣款路径 |" % (name, money(result[name]) if result.get(name) is not None else "未填"))
    lines += ["| 面料报价测算 | %s | 仅测算，不吞并纱帘、加工、轨道杆与安装费用 |" % (money(result["计费测算"]) if result.get("计费测算") is not None else "无法计算"),
              "| 面料费测算差额 | %s | 填报面料费减报价测算 |" % (money(result["面料费测算差额"]) if result.get("面料费测算差额") is not None else "无法计算"),
              "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % (money(result["费用参考合计"]) if result.get("费用参考合计") is not None else "无法计算"),
              "| 成品回收抵扣 | %s | 核对成品去向、回收凭证和抵扣前后报价，不重复加计 |" % (money(result["成品回收抵扣"]) if result.get("成品回收抵扣") is not None else "未填"), "",
              "## 四、定制节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result["服务类型"], result["订单状态"]),
              "- 退订原因：%s；退费规则：%s" % (result["退订原因"], result["退费规则"]),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 机构扣款高于八项费用参考的差额：%s" % (money(result["扣款超费用参考"]) if result.get("扣款超费用参考") is not None else "无法计算"), "",
              "初尺、选料、复尺、报价、下单、裁剪、加工、质检、发货、到货、安装、终验和尾款是不同节点，不互相替代。",
              "初尺、选料、复尺、下单、裁剪、发货和安装前全退，须有全退或全额退原文；遇到已发生前序服务只提示拆分，不直接认定全部扣款错误。",
              "复尺不等于投产，未开料不反推裁剪，已裁剪不反推加工完成，已加工不反推发货，发货不反推安装，安装不反推终验或尾款支付。"]
    lines.extend("- %s" % item for item in result["重大问题"] + result["风险提示"])
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name in EVIDENCE_FIELDS:
        state = result["证据"].get(name)
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "已填" if state is True else ("不适用/待确认" if state is None else "待补")))
    lines += ["", "保留原始服务订单、定制合同、付款流水、预约改期、初尺、选料签字、复尺、报价、定金条款、工厂下单、裁剪、加工、质检、物流签收、安装、终验、尾款、拆旧、成品处置、退费方案和退款凭证。",
              "姓名、电话、详细门牌、支付凭证、住址照片和现场照片可能暴露隐私，公开投诉附件应单独脱敏，不上传完整源图或原始支付信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；面料、纱帘、配件、加工、轨道杆、测量复尺、安装、拆旧、改单和成品抵扣应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s办理%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，机构扣款%s，按机构方案尚待退%s。请提供服务订单、定制合同、付款流水、预约改期、初尺、选料确认、复尺、报价确认、定金条款、工厂下单、裁剪、加工、质检、发货签收、安装、终验、尾款、拆旧、成品处置和扣款依据，逐项说明面料费、纱帘费、辅料配件费、加工制作费、轨道罗马杆费、测量复尺费、安装费、拆旧费、上门费、加急费、改单费、高空作业费和平台手续费如何适用于本次退订，并确认各节点日期、原始窗宽与成品宽、褶皱倍数、报价幅宽与用布量、改单授权、成品去向、回收抵扣和退款到账日期；如主张尺寸、面料、制作或安装不符，请保留前后照片、布样、尺寸单和工单。" % (institution, result["服务类型"], order_id, result["订单状态"], result["退订原因"], paid, refunded, claimed, pending), "",
              "## 七、机构、平台与投诉路径", "",
              "1. 向窗帘销售机构、制作方或下单平台提交书面核查申请，要求列明初尺、选料、复尺、报价、投产、裁剪、加工、发货、安装、终验和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水；定制成品已回收时同时核对成品去向、抵扣前后报价和回收凭证。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；物业或装修现场管理事项另行核实，不替代退费责任判断。",
              "4. 尺寸、面料、制作或安装不符可对照协议申请返修重做，固定初尺复尺、选料签字、生产裁剪、质检、物流和安装前后记录。",
              "5. 轨道、杆体或窗帘脱落时先让人员远离悬挂物，不登高、不自行钻孔、不强行拆卸或继续悬挂使用，联系具备相应能力的人员；有紧急危险时联系应急部门。", "",
              "## 八、待办补正动作", ""]
    actions = []
    if result["核心信息缺失"]:
        actions.append("补正核心信息：%s" % "、".join(result["核心信息缺失"]))
    if result["无效字段"]:
        actions.append("补正无效金额、日期或尺寸：%s" % "、".join(result["无效字段"]))
    if result.get("机构扣款") is None and (result.get("现金未退") or 0) > 0.01:
        actions.append("要求机构书面明确扣款项目、适用条款和退款日期")
    if (result.get("规则扣款差额") or 0) > 0.01:
        actions.append("对机构扣款超过规则约定扣款的差额提交书面异议")
    if (result.get("扣款超费用参考") or 0) > 0.01:
        actions.append("核对机构扣款高于已填费用参考的构成与凭证")
    if (result.get("用量差额") or 0) > 0.01:
        actions.append("核对实际用量与确认用量的差异，补充幅宽、褶皱、复尺和加工记录")
    for name in EVIDENCE_FIELDS:
        if result["证据"].get(name) is False:
            actions.append("补充%s" % name)
    if (result.get("按机构方案尚待退") or 0) > 0.01:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    lines.extend("- %s" % item for item in actions or ["按现有材料补充书面说明并持续跟进"])
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接窗帘商家、制作方、下单平台、支付渠道或监管后台，不修改订单，不发起退款，不提供登高、钻孔、轨道安装或窗帘拆卸指导。",
              "现金未退、面料报价测算、规则差额、页面差额、成品回收抵扣和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、返修重做与安装安全异常分别处理。",
              "窗宽、成品宽与褶皱倍数是不同概念，数量乘单价须回看幅宽、褶皱和用布量；复尺不等于投产，未开料不反推裁剪，发货不反推安装，安装不反推终验。",
              "本报告不鉴定面料成分、遮光率、色牢度、阻燃性能、轨道承载或安装结构安全，不承诺质量、整改效果或赔偿金额，不构成法律意见或专业技术意见，不替代具备相应能力的人员、检测机构、律师或鉴定机构。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for name in DATE_FIELDS:
        data[name] = fmt_date(data.get(name))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="窗帘定制退订退款核查（本地测算）")
    parser.add_argument("input", nargs="?", help="信息采集表 Markdown 路径")
    parser.add_argument("--base", default=date.today().isoformat(), help="报告基准日 YYYY-MM-DD")
    parser.add_argument("--out", help="报告输出路径")
    parser.add_argument("--json", action="store_true", help="输出结构化 JSON")
    args = parser.parse_args()
    try:
        base_date = parse_date(args.base)
        if base_date is None:
            raise ValueError("基准日格式无效")
        fields = parse_input(args.input) if args.input else {}
        result = analyze(fields)
        check_overdue(result, base_date)
        if args.json:
            print(json_output(result, base_date))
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
