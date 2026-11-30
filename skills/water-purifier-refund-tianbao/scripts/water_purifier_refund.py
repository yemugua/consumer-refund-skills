import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("净水器销售机构", "净水器安装机构", "安装服务商", "供应商", "销售门店"),
    "订单号": ("净水器订单号", "安装订单号", "服务订单号", "设备订单号"),
    "服务类型": ("净水器类型", "净水方案", "项目名称"),
    "订单状态": ("安装状态", "服务进度", "施工进度"),
    "退订原因": ("退费原因", "取消原因", "退款原因", "争议原因"),
    "退费规则": ("净水器退费条款", "退款条款", "退费条款原文", "取消条款"),
    "已付款": ("累计付款", "实付金额", "已付安装费"),
    "已退款": ("已退安装费", "退款金额"),
    "机构扣款": ("机构主张扣款", "商家扣款", "平台扣款"),
    "规则扣款": ("规则约定扣款", "合同应扣", "约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额", "结算单显示应退"),
    "定金已付": ("净水器定金", "已付定金"),
    "租赁押金": ("净水器押金", "设备押金", "净水设备押金"),
    "押金已退": ("已退押金", "押金退款"),
    "卡余额": ("会员卡余额", "账户余额", "预缴余额"),
    "计费数量": ("设备数量", "台数", "数量"),
    "计费单位": ("计价单位", "收费单位"),
    "计费单价": ("单台价格", "每台单价", "设备单价"),
    "设备费": ("净水器设备费", "设备款", "主机费用"),
    "勘测设计费": ("现场勘测费", "勘察费", "方案设计费"),
    "基础安装费": ("安装费", "施工人工费", "基础施工费"),
    "管路改造费": ("管路费", "水路改造费", "管道改造费"),
    "上门费": ("上门服务费", "出勤费"),
    "调试费": ("净水器调试费", "安装调试费", "调试费用"),
    "首次滤芯费": ("滤芯费", "首年滤芯费", "滤芯套餐费"),
    "保养服务费": ("保养费", "维护费", "年度保养费"),
    "拆机费": ("净水器拆机费", "移机费", "退租拆机费"),
    "安装材料费": ("材料费", "辅材费", "安装辅料费"),
    "加急费": ("加急服务费", "加急费用"),
    "平台手续费": ("平台服务费", "退款手续费"),
    "下单日": ("订单创建日", "购买日"),
    "预约勘测日": ("预约上门日", "预约勘察日", "约定勘测日"),
    "实际勘测日": ("上门勘测日", "现场勘查日", "勘察日"),
    "物业审批日": ("物业确认日", "物业同意日"),
    "设备发货日": ("发货日", "物流发货日"),
    "设备到货日": ("到货日", "签收日", "设备签收日"),
    "施工开始日": ("开工日", "安装开始日", "施工日"),
    "管路完成日": ("管路改造完成日", "水路完工日", "管道完成日"),
    "安装完成日": ("安装完工日", "设备安装日", "施工完成日"),
    "调试日": ("净水器调试日", "安装调试日", "调试完成日"),
    "交付日": ("设备交付日", "完工交付日"),
    "验收日": ("验收确认日", "确认验收日"),
    "首次保养日": ("保养日", "首次维护日"),
    "设备退回日": ("退货日", "退换货日", "设备归还日", "退租归还日"),
    "取消申请日": ("取消日", "退订申请日"),
    "承诺退款日": ("承诺退款日期", "预计退款日"),
    "实际退款日": ("退款到账日", "退款日期"),
    "设备品牌型号": ("净水器品牌", "设备型号", "净水器型号"),
    "设备通量": ("净水器通量", "通量", "额定通量"),
    "安装位置": ("安装地址", "安装区域", "安装点位"),
    "购买或租赁方式": ("租赁方式", "购买方式", "交易方式"),
    "物业审批状态": ("物业审批进度", "物业确认状态"),
    "产品状态": ("设备状态", "货物状态"),
    "问题描述": ("问题", "争议描述"),
    "服务订单": ("订单截图", "净水器订单"),
    "服务协议": ("净水器协议", "安装协议", "购销合同", "租赁合同", "退费协议"),
    "付款流水": ("付款凭证", "支付记录", "预缴凭证"),
    "预约记录": ("预约截图", "改期记录", "取消记录"),
    "勘测记录": ("勘测报告", "现场勘测记录", "勘察记录", "管路方案"),
    "物业审批文件": ("物业审批材料", "物业同意书"),
    "设备发货物流": ("发货记录", "物流记录", "发货单"),
    "到货签收单": ("签收单", "到货记录", "设备签收凭证"),
    "施工记录": ("管路施工记录", "安装施工记录", "施工日志"),
    "管路改造记录": ("水路改造记录", "管路改造凭证", "管道施工记录"),
    "材料领用记录": ("材料清单", "辅材领用单", "材料用量记录"),
    "安装完工记录": ("安装完成记录", "设备安装记录", "完工照片"),
    "调试记录": ("安装调试记录", "净水器调试记录", "调试凭证"),
    "交付验收记录": ("交付记录", "验收记录", "设备交付单"),
    "水质检测报告": ("水质报告", "检测报告", "水质检测凭证"),
    "质保凭证": ("质保卡", "保修凭证", "设备质保凭证"),
    "滤芯购买记录": ("滤芯订单", "滤芯发票", "滤芯购买凭证"),
    "保养服务记录": ("保养记录", "维护记录", "滤芯更换记录"),
    "退换货凭证": ("退货凭证", "退换货记录", "设备回收凭证"),
    "租赁结算单": ("租赁协议结算", "退租结算单", "押金结算单"),
    "退费方案": ("退款方案", "退订结算单"),
    "退款流水": ("退款凭证", "退款到账流水"),
    "沟通记录": ("客服回复", "协商记录"),
}

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("设备费", "勘测设计费", "基础安装费", "管路改造费", "上门费", "调试费", "首次滤芯费", "保养服务费")
EXTRA_COSTS = ("拆机费", "安装材料费", "加急费", "平台手续费")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "定金已付", "租赁押金", "押金已退", "卡余额", "计费单价") + COST_FIELDS + EXTRA_COSTS
DATE_FIELDS = ("下单日", "预约勘测日", "实际勘测日", "物业审批日", "设备发货日", "设备到货日", "施工开始日", "管路完成日", "安装完成日", "调试日", "交付日", "验收日", "首次保养日", "设备退回日", "取消申请日", "承诺退款日", "实际退款日")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "勘测记录", "物业审批文件", "设备发货物流", "到货签收单", "施工记录", "管路改造记录", "材料领用记录", "安装完工记录", "调试记录", "交付验收记录", "水质检测报告", "质保凭证", "滤芯购买记录", "保养服务记录", "退换货凭证", "租赁结算单", "退费方案", "退款流水", "沟通记录")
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
        number = float(match.group(1))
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
    match = re.search(r"-?\d+(?:\.\d+)?", str(value))
    return float(match.group(0)) if match else None


def parse_date(value):
    if value is None or not filled(value):
        return None
    text = str(value).strip()
    match = re.fullmatch(r"(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?", text)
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
    if "全屋" in text:
        return "全屋净水"
    if "租赁" in text or "以租代购" in text:
        return "净水器租赁"
    if "拆机" in text or "退租" in text or "移机" in text:
        return "净水器拆机退租"
    if "滤芯" in text:
        return "净水器滤芯更换"
    if "安装" in text:
        return "净水器安装"
    if "净水" in text or "纯水" in text:
        return "家用净水器"
    return "未明确"


def order_state(value):
    text = norm(value)
    if "取消" in text or "关闭" in text:
        return "已取消"
    if "已退回" in text or "退租" in text or "待结算" in text:
        return "已退回/待结算"
    if "已交付" in text or "已验收" in text or "已完成" in text:
        return "已完成/已交付"
    if "已调试" in text or "待验收" in text:
        return "已调试/待验收"
    if "已安装" in text or "待调试" in text:
        return "已安装/待调试"
    if "施工中" in text or "安装中" in text or "管路中" in text:
        return "施工中"
    if "已发货" in text or "在途" in text or "待安装" in text:
        return "已发货/待安装"
    if "已审批" in text or "待发货" in text:
        return "已审批/待发货"
    if "已勘测" in text or "待审批" in text:
        return "已勘测/待审批"
    if "已预约" in text or "待勘测" in text:
        return "已预约/待勘测"
    return "未明确"


def product_state(value):
    text = norm(value)
    for label, words in (("未发货", ("未发货", "未出库")), ("在途", ("在途", "运输中")),
                         ("已签收未安装", ("已签收", "已到货")), ("安装中", ("安装中", "施工中")),
                         ("已安装", ("已安装", "已固定")), ("已调试", ("已调试", "已出水")),
                         ("已退回", ("已退回", "已退货", "已归还"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("水质", "TDS", "检测结果", "饮用")):
        return "水质争议/检测核对"
    if any(word in text for word in ("效果不符", "服务不符", "安装不符", "返修")):
        return "服务不符/返修重做"
    if any(word in text for word in ("收费", "加价", "额外", "重复扣")):
        return "收费争议/额外扣款"
    if "延期" in text or "逾期" in text or "未交付" in text:
        return "延期交付"
    if "未履约" in text or "未上门" in text or "机构失约" in text:
        return "预约未履约"
    if any(word in text for word in ("安全", "漏水", "漏电", "破裂", "异常发热", "质量问题")):
        return "疑似安全/质量异常"
    if any(word in text for word in ("租赁", "押金", "退租", "以租代购")):
        return "租赁退租/押金争议"
    if "重复下单" in text or "操作失误" in text:
        return "重复下单/操作失误"
    if any(word in text for word in ("取消", "退订", "改方案", "退货", "不装了")):
        return "取消退订/方案变更"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if "全退" in text or "全额退" in text:
        for label, words in (("勘测前全退", ("勘测前", "勘察前", "上门前")),
                             ("设备发货前全退", ("发货前", "出库前")),
                             ("施工前全退", ("施工前", "开工前", "管路施工前")),
                             ("安装前全退", ("设备安装前", "安装前")),
                             ("调试前全退", ("调试前", "出水前"))):
            if any(word in text for word in words):
                return label
    for label, words in (("按已发生费用结算", ("已发生费用", "实际费用", "按进度")),
                         ("租赁剩余期限结算", ("租赁剩余期限", "租赁结算", "剩余租期", "退租结算", "押金结算")),
                         ("开始服务后退", ("开始服务后", "开工后不退", "安装后不退")),
                         ("服务不符返修/退款", ("返修", "服务不符", "质量不符")),
                         ("退货条件核对", ("七天无理由", "退货期限", "七日无理由"))):
        if any(word in text for word in words):
            return label
    if any(word in text for word in ("协商", "扣款", "违约金", "定金", "折旧", "拆封不退")):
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
            "计费数量": None, "计费单位": "", "计费单价": None, "计费测算": None, "设备费测算差额": None,
            "费用参考合计": None, "扣款超费用参考": None, "定金已付": None, "租赁押金": None, "押金已退": None, "押金未退": None, "卡余额": None,
            "设备状态": "未明确", "设备通量": "", "安装位置": "", "重大问题": [], "风险提示": [], "正常项": [],
            "证据状态": "待补正", "证据齐全": False, "证据": {}, **{name: None for name in DATE_FIELDS + COST_FIELDS + EXTRA_COSTS}}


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
    result["设备状态"] = product_state(get_text(fields, "产品状态"))
    result["设备通量"] = norm(get_text(fields, "设备通量"))
    result["安装位置"] = norm(get_text(fields, "安装位置"))
    state = result["订单状态"]
    product = result["设备状态"]
    surveyed = bool(dates["实际勘测日"]) or state in ("已勘测/待审批", "已审批/待发货", "已发货/待安装", "施工中", "已安装/待调试", "已调试/待验收", "已完成/已交付")
    approved = bool(dates["物业审批日"]) or state in ("已审批/待发货", "已发货/待安装", "施工中", "已安装/待调试", "已调试/待验收", "已完成/已交付")
    shipped = bool(dates["设备发货日"]) or product in ("在途", "已签收未安装", "安装中", "已安装", "已调试") or state in ("已发货/待安装", "施工中", "已安装/待调试", "已调试/待验收", "已完成/已交付")
    arrived = bool(dates["设备到货日"]) or product in ("已签收未安装", "安装中", "已安装", "已调试") or state in ("施工中", "已安装/待调试", "已调试/待验收", "已完成/已交付")
    started = bool(dates["施工开始日"]) or product == "安装中" or state in ("施工中", "已安装/待调试", "已调试/待验收", "已完成/已交付")
    installed = bool(dates["安装完成日"]) or product in ("已安装", "已调试") or state in ("已安装/待调试", "已调试/待验收", "已完成/已交付")
    commissioned = bool(dates["调试日"]) or product == "已调试" or state in ("已调试/待验收", "已完成/已交付")
    delivered = bool(dates["交付日"]) or bool(dates["验收日"]) or state == "已完成/已交付"
    returned = bool(dates["设备退回日"]) or product == "已退回" or state == "已退回/待结算"

    paid = values["已付款"]
    refunded = values["已退款"]
    claimed = values["机构扣款"]
    unreturned = max(0.0, round(paid - refunded, 2))
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - values["规则扣款"], 2)) if claimed is not None and values["规则扣款"] is not None else None
    display_gap = max(0.0, round(pending - values["页面显示应退"], 2)) if pending is not None and values["页面显示应退"] is not None else None
    deposit_gap = max(0.0, round(values["租赁押金"] - values["押金已退"], 2)) if values["租赁押金"] is not None and values["押金已退"] is not None else None
    raw_quantity = get_text(fields, "计费数量")
    quantity = parse_number(raw_quantity)
    quote = round(quantity * values["计费单价"], 2) if quantity is not None and values["计费单价"] is not None else None
    quote_gap = max(0.0, round(values["设备费"] - quote, 2)) if quote is not None and values["设备费"] is not None else None
    entered_costs = [values[name] for name in COST_FIELDS if values[name] is not None]
    cost_reference = round(sum(entered_costs), 2) if entered_costs else None
    cost_gap = max(0.0, round(claimed - cost_reference, 2)) if claimed is not None and cost_reference is not None else None

    result.update({"已付款": paid, "已退款": refunded, "机构扣款": claimed, "规则扣款": values["规则扣款"],
                   "现金未退": unreturned, "按机构方案尚待退": pending, "规则扣款差额": rule_gap, "页面显示应退": values["页面显示应退"], "页面应退差额": display_gap,
                   "计费数量": quantity, "计费单位": norm(get_text(fields, "计费单位")), "计费单价": values["计费单价"],
                   "计费测算": quote, "设备费测算差额": quote_gap, "费用参考合计": cost_reference, "扣款超费用参考": cost_gap,
                   "定金已付": values["定金已付"], "租赁押金": values["租赁押金"], "押金已退": values["押金已退"], "押金未退": deposit_gap, "卡余额": values["卡余额"], **dates})
    result.update({name: values[name] for name in COST_FIELDS + EXTRA_COSTS})
    critical = result["重大问题"]
    risks = result["风险提示"]
    normal = result["正常项"]

    if refunded > paid + 0.01:
        critical.append("已退款超过累计已付款")
    if claimed is not None and claimed > unreturned + 0.01:
        critical.append("机构扣款超过现金未退余额")
    if values["规则扣款"] is not None and values["规则扣款"] > unreturned + 0.01:
        critical.append("规则约定扣款超过现金未退余额")
    if values["定金已付"] is not None and values["定金已付"] > paid + 0.01:
        critical.append("定金已付超过累计已付款")
    if values["租赁押金"] is not None and values["租赁押金"] > paid + 0.01:
        critical.append("租赁押金超过累计已付款，需核对是否漏记付款")
    if values["押金已退"] is not None and values["押金已退"] > (values["租赁押金"] or 0) + 0.01:
        critical.append("押金已退超过填报租赁押金")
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
    if deposit_gap is not None and deposit_gap > 0.01:
        risks.append("租赁押金尚未退清 %s，需另行核对租赁结算与归还验收" % money(deposit_gap))
    if (values["租赁押金"] or 0) > 0 and values["押金已退"] is None:
        risks.append("押金已退金额未填，无法核算押金未退余额")

    if filled(raw_quantity) and (quantity is None or quantity <= 0):
        risks.append("计费数量无效，应填写正整数")
    if filled(raw_quantity) and values["计费单价"] is None:
        risks.append("计费单价缺失，无法完成设备报价测算")
    if quote is not None and not result["计费单位"]:
        risks.append("计费单位未明确，数量乘单价仅作参考")
    if quote_gap is not None and quote_gap > 0.01:
        risks.append("设备费高于数量乘单台单价 %s" % money(quote_gap))
    for name in EXTRA_COSTS:
        if (values[name] or 0) > 0:
            risks.append("已填%s，需核对收费依据、授权与扣款路径" % name)
    if (values["设备费"] or 0) > 0 and not shipped:
        risks.append("已填设备费但无设备发货或到货记录，需核对设备归属")
    if (values["安装材料费"] or 0) > 0 and not started:
        risks.append("已填安装材料费但无施工开始记录，需核对领用与剩余材料")
    if (values["调试费"] or 0) > 0 and not commissioned:
        risks.append("已填调试费但无调试记录，需核对实际发生")
    if (values["首次滤芯费"] or 0) > 0 and not delivered:
        risks.append("已填首次滤芯费但无交付记录，需核对购买、赠送与领用")
    if (values["保养服务费"] or 0) > 0 and not dates["首次保养日"]:
        risks.append("已填保养服务费但无首次保养日，需核对剩余次数与套餐归属")

    stage_cost_map = {"设备费": ("设备发货日", shipped), "勘测设计费": ("实际勘测日", surveyed),
                      "基础安装费": ("施工开始日", started), "管路改造费": ("管路完成日", bool(dates["管路完成日"])),
                      "上门费": ("实际勘测日", surveyed), "调试费": ("调试日", commissioned),
                      "首次滤芯费": ("交付日", delivered), "保养服务费": ("首次保养日", bool(dates["首次保养日"]))}
    for name, (node, happened) in stage_cost_map.items():
        if (values[name] or 0) > 0 and not happened:
            risks.append("已填%s但无%s，需核对实际发生与套餐归属" % (name, node))

    rule = result["退费规则"]
    if (claimed or 0) > 0.01:
        rule_stages = {
            "勘测前全退": (surveyed, "勘测", "勘测"),
            "设备发货前全退": (surveyed or approved or shipped, "设备发货", "勘测、物业审批或设备发货"),
            "施工前全退": (surveyed or approved or shipped or arrived or started, "施工", "勘测、审批、发货、到货或施工"),
            "安装前全退": (surveyed or approved or shipped or arrived or started or installed, "设备安装", "勘测、审批、发货、到货、施工或设备安装"),
            "调试前全退": (surveyed or approved or shipped or arrived or started or installed or commissioned, "调试", "勘测、审批、发货、到货、施工、设备安装或调试"),
        }
        if rule in rule_stages:
            happened, label, prior_label = rule_stages[rule]
            if not happened and state != "未明确":
                critical.append("规则约定%s前全退，但无已发生%s记录且机构仍扣款" % (label, label))
            elif not happened:
                risks.append("订单状态未明确，无法确认%s前全退条款是否冲突" % label)
            else:
                risks.append("%s前全退遇已发生%s，需拆分已完成项目与未完成费用" % (label, prior_label))
        if rule == "开始服务后退" and not started and state != "未明确":
            critical.append("规则约定开始服务后退，但无施工开始记录却扣款")
        if rule == "开始服务后退" and not started and state == "未明确":
            risks.append("订单状态未明确，无法确认开始服务后退条款是否冲突")
        if rule == "租赁剩余期限结算" and values["租赁押金"] is None:
            risks.append("租赁结算规则已填但租赁押金未填，需核对租期、租金与押金")
    if rule in ("需核对原文", "有条件/协商扣款") and (claimed or 0) > 0.01:
        risks.append("退费规则不明确或需核对原文，不自动认定扣款合法")
    if rule == "退货条件核对" and (claimed or 0) > 0.01:
        risks.append("退货条件需核对商品性质、约定原文、设备状态和适用规则，不自动认定可退或不可退")
    if state == "已取消" and started:
        risks.append("订单已取消但存在施工开始或后续节点，需核对取消生效时间")
    if (product == "已退回" or state == "已退回/待结算") and not dates["设备退回日"]:
        risks.append("设备状态显示已退回但设备退回日未填，需补充退换货凭证")
    if dates["设备退回日"] and product not in ("已退回", "未明确"):
        risks.append("设备退回日与产品状态口径不一致，需核对设备是否已回收")

    inferred_nodes = (("已勘测/待审批", "实际勘测日"), ("已审批/待发货", "物业审批日"),
                      ("已发货/待安装", "设备发货日"), ("施工中", "施工开始日"),
                      ("已安装/待调试", "安装完成日"), ("已调试/待验收", "调试日"),
                      ("已完成/已交付", "交付日"))
    stage_order = ("已预约/待勘测", "已勘测/待审批", "已审批/待发货", "已发货/待安装", "施工中", "已安装/待调试", "已调试/待验收", "已完成/已交付")
    if state in stage_order:
        for inferred_state, node in inferred_nodes:
            if stage_order.index(inferred_state) <= stage_order.index(state) and not dates[node]:
                risks.append("订单状态显示%s但%s未填，需补充节点日期" % (inferred_state, node))

    dated_checks = (("下单日", "预约勘测日", "预约勘测日早于下单日", critical),
                    ("下单日", "实际勘测日", "实际勘测日早于下单日", critical),
                    ("预约勘测日", "实际勘测日", "实际勘测日早于预约勘测日", risks),
                    ("物业审批日", "设备发货日", "设备发货日早于物业审批日", risks),
                    ("设备发货日", "设备到货日", "设备到货日早于设备发货日", risks),
                    ("设备到货日", "施工开始日", "施工开始日早于设备到货日", risks),
                    ("施工开始日", "管路完成日", "管路完成日早于施工开始日", risks),
                    ("管路完成日", "安装完成日", "安装完成日早于管路完成日", risks),
                    ("安装完成日", "调试日", "调试日早于安装完成日", risks),
                    ("安装完成日", "交付日", "交付日早于安装完成日", critical),
                    ("交付日", "验收日", "验收日早于交付日", critical),
                    ("设备发货日", "设备退回日", "设备退回日早于设备发货日", risks),
                    ("取消申请日", "承诺退款日", "承诺退款日早于取消申请日", risks))
    for left, right, message, target in dated_checks:
        if dates[left] and dates[right] and dates[right] < dates[left]:
            target.append(message)
    service_dates = [dates[name] for name in ("实际勘测日", "物业审批日", "设备发货日", "设备到货日", "施工开始日", "管路完成日", "安装完成日", "调试日", "交付日", "首次保养日") if dates[name]]
    if dates["取消申请日"] and service_dates and dates["取消申请日"] > max(service_dates):
        risks.append("取消申请晚于全部已记录服务节点，需核对取消是否生效及追加授权")

    evidence = {}
    unknown = set()
    exempt = set()
    required_when = {"服务订单": True, "服务协议": True, "付款流水": True, "预约记录": True,
                     "勘测记录": surveyed, "物业审批文件": approved,
                     "设备发货物流": shipped, "到货签收单": arrived, "施工记录": started,
                     "管路改造记录": bool(dates["管路完成日"]) or (values["管路改造费"] or 0) > 0,
                     "材料领用记录": started, "安装完工记录": installed, "调试记录": commissioned,
                     "交付验收记录": delivered,
                     "水质检测报告": result["退订原因"] in ("水质争议/检测核对", "疑似安全/质量异常"),
                     "质保凭证": commissioned or delivered,
                     "滤芯购买记录": (values["首次滤芯费"] or 0) > 0,
                     "保养服务记录": bool(dates["首次保养日"]) or (values["保养服务费"] or 0) > 0,
                     "退换货凭证": returned, "租赁结算单": (values["租赁押金"] or 0) > 0,
                     "退费方案": unreturned > 0.01, "退款流水": refunded > 0.01, "沟通记录": True}
    for name in EVIDENCE_FIELDS:
        raw = get_text(fields, name)
        evidence[name] = evidence_state(raw)
        if norm(raw).startswith("待"):
            unknown.add(name)
        if name in required_when and not required_when[name]:
            evidence[name] = None
            exempt.add(name)
    unknown -= exempt
    for name in EVIDENCE_FIELDS:
        if required_when.get(name) and evidence.get(name) is False:
            risks.append("未确认%s" % name)
        if required_when.get(name) and evidence.get(name) is None:
            risks.append("节点或事项已发生但%s填写为不适用，需补充对应凭证" % name)
    if result["退订原因"] == "服务不符/返修重做":
        for name in ("施工记录", "安装完工记录", "交付验收记录"):
            if evidence.get(name) is not True:
                risks.append("服务不符需确认%s" % name)
    if result["退订原因"] == "水质争议/检测核对":
        for name in ("水质检测报告", "沟通记录"):
            if evidence.get(name) is not True:
                risks.append("水质争议需确认%s" % name)
        risks.append("不依据TDS数值、口感、颜色或单一指标判断饮用水安全，需由具备相应资质的机构按适用标准检测")
    if result["退订原因"] == "疑似安全/质量异常":
        for name in ("施工记录", "调试记录", "水质检测报告", "质保凭证", "沟通记录"):
            if evidence.get(name) is not True:
                risks.append("疑似安全或质量异常需确认%s" % name)
        risks.append("出现漏水、漏电、壳体破裂或异常发热时停止继续使用，不自行拆机、接管或通电，联系具备资质的专业人员；有紧急危险时远离现场并联系应急部门")
    missing_evidence = [name for name in EVIDENCE_FIELDS if name not in exempt and evidence.get(name) is not True]
    if missing_evidence:
        risks.append("关键证据缺失或状态待确认：%s" % "、".join(missing_evidence))
    result["证据"] = evidence
    result["证据状态"] = "齐全" if not missing_evidence and not unknown else "不足"
    result["证据齐全"] = not missing_evidence and not unknown
    if unreturned <= 0.01:
        normal.append("未发现现金未退余额")
    if critical:
        result["结论"] = "不通过"
    elif risks or missing_evidence or unknown:
        result["结论"] = "有风险"
    else:
        result["结论"] = "通过"
    return result


def check_overdue(result, base_date):
    promise = result.get("承诺退款日")
    pending = result.get("按机构方案尚待退")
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
    institution = norm(get_text(fields, "机构")) or "未填机构"
    order_id = mask_id(get_text(fields, "订单号"))
    device = norm(get_text(fields, "设备品牌型号")) or "未填"
    flow = result.get("设备通量") or "未填"
    location = result.get("安装位置") or "未填"
    lines = ["# 净水器安装退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"],
             "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % result["退费规则"],
             "- 已付款：%s" % paid, "- 已退款：%s" % refunded, "- 现金未退：%s" % unreturned,
             "- 按机构方案尚待退：%s" % pending, "", "- 服务类型：%s；订单状态：%s" % (result["服务类型"], result["订单状态"]),
             "- 退订原因：%s；退费规则：%s" % (result["退订原因"], result["退费规则"]),
             "- 设备状态：%s；勘测、审批、发货、施工、安装和调试分别核对" % result["设备状态"],
             "- 已付款 %s，已退款 %s，现金未退 %s" % (paid, refunded, unreturned),
             "- 机构扣款 %s，按机构方案尚待退 %s" % (claimed, pending),
             "- 规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
             "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算")]
    if result.get("计费测算") is not None:
        lines.append("- 设备计费数量 %s%s × 单台单价 %s = %s" % (result["计费数量"], result["计费单位"], money(result["计费单价"]), money(result["计费测算"])))
    if result.get("费用参考合计") is not None:
        lines.append("- 八项费用参考合计 %s，不自动等于可扣款" % money(result["费用参考合计"]))
    for name in EXTRA_COSTS:
        if (result.get(name) or 0) > 0:
            lines.append("- %s %s 单列核对，需提供收费依据" % (name, money(result[name])))
    if (result.get("定金已付") or 0) > 0:
        lines.append("- 定金已付 %s，属于累计已付款的组成部分，不额外加计" % money(result["定金已付"]))
    if (result.get("租赁押金") or 0) > 0:
        lines.append("- 租赁押金 %s，押金已退 %s，押金未退 %s；不重复加计现金" % (money(result["租赁押金"]), money(result["押金已退"]) if result.get("押金已退") is not None else "未填", money(result["押金未退"]) if result.get("押金未退") is not None else "无法计算"))
    if (result.get("卡余额") or 0) > 0:
        lines.append("- 卡余额 %s，属于卡内结算口径，不直接加计现金" % money(result["卡余额"]))
    if result.get("核心信息缺失"):
        lines.append("- 待补正：%s" % "、".join(result["核心信息缺失"]))
    if result.get("无效字段"):
        lines.append("- 无效字段：%s" % "、".join(result["无效字段"]))
    lines.extend("- 重大问题：%s" % item for item in result.get("重大问题", []))
    lines.extend("- 风险：%s" % item for item in result.get("风险提示", []))
    lines.extend("- 正常项：%s" % item for item in result.get("正常项", []))

    lines += ["", "## 二、订单与安装时间线", "", "| 项目 | 内容 |", "| --- | --- |",
              "| 机构 | %s |" % md_cell(institution), "| 净水器订单号（脱敏） | %s |" % order_id,
              "| 设备品牌型号 | %s |" % md_cell(device), "| 设备通量 | %s |" % md_cell(flow),
              "| 购买或租赁方式（填报） | %s |" % md_cell(norm(get_text(fields, "购买或租赁方式")) or "未填"),
              "| 安装位置 | %s |" % md_cell(location), "| 设备状态 | %s |" % result["设备状态"]]
    lines.extend("| %s | %s |" % (name, fmt_date(result.get(name))) for name in DATE_FIELDS)
    lines += ["", "## 三、付款、退款、押金与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |",
              "| 已付款 | %s |" % paid, "| 已退款 | %s |" % refunded, "| 现金未退 | %s |" % unreturned,
              "| 机构扣款 | %s |" % claimed, "| 规则约定扣款 | %s |" % (money(result["规则扣款"]) if result.get("规则扣款") is not None else "未填"),
              "| 按机构方案尚待退 | %s |" % pending,
              "| 页面显示应退 | %s |" % (money(result["页面显示应退"]) if result.get("页面显示应退") is not None else "未填"),
              "| 租赁押金 | %s |" % (money(result["租赁押金"]) if result.get("租赁押金") is not None else "未填"),
              "| 押金已退 | %s |" % (money(result["押金已退"]) if result.get("押金已退") is not None else "未填"),
              "| 押金未退 | %s |" % (money(result["押金未退"]) if result.get("押金未退") is not None else "无法计算"), "",
              "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。定金与租赁押金不重复加计现金，押金未退单独核对，卡余额不直接加计现金。",
              "设备、勘测设计、基础安装、管路改造、上门、调试、首次滤芯和保养服务分别核对；数量乘单价只作设备报价测算。", "",
              "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与套餐归属 |" % (name, money(result[name]) if result.get(name) is not None else "未填"))
    for name in EXTRA_COSTS:
        lines.append("| %s | %s | 单列核对收费依据与扣款路径 |" % (name, money(result[name]) if result.get(name) is not None else "未填"))
    lines += ["| 设备报价测算 | %s | 仅测算，不吞并施工、滤芯与保养费用 |" % (money(result["计费测算"]) if result.get("计费测算") is not None else "无法计算"),
              "| 设备费测算差额 | %s | 填报设备费减报价测算 |" % (money(result["设备费测算差额"]) if result.get("设备费测算差额") is not None else "无法计算"),
              "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % (money(result["费用参考合计"]) if result.get("费用参考合计") is not None else "无法计算"), "",
              "## 四、安装节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result["服务类型"], result["订单状态"]),
              "- 退订原因：%s；退费规则：%s" % (result["退订原因"], result["退费规则"]),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 机构扣款高于八项费用参考的差额：%s" % (money(result["扣款超费用参考"]) if result.get("扣款超费用参考") is not None else "无法计算"), "",
              "勘测前、设备发货前、施工前、安装前和调试前全退，按已发生费用、开始服务后退、服务不符返修及租赁结算分别核对。",
              "预约、勘测、审批、发货、签收、施工、管路改造、安装、调试、验收、交付、保养和退换货是不同节点，不互相替代。",
              "前期全退遇到已发生前序服务时，只提示拆分已发生费用与未完成项目，不直接认定全部扣款错误。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        label = "已填" if state is True else ("不适用/待确认" if state is None else "待补")
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, label))
    lines += ["", "保留原始服务订单、购销租赁或安装协议、付款流水、勘测方案、物流签收、施工管路、材料滤芯、安装调试、水质检测、交付验收、质保、退换货和退款凭证。",
              "姓名、电话、详细安装地址、支付凭证、检测报告和现场照片可能暴露隐私，公开投诉附件应单独脱敏，不上传完整源图或原始支付信息。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；设备、勘测、施工、管路、滤芯、保养、租赁押金和疑似安全质量问题应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s办理%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，机构扣款%s，按机构方案尚待退%s。请提供服务订单、购销租赁或安装协议、付款流水、勘测方案、物业审批文件、发货物流、到货签收、施工管路、材料领用、安装调试、滤芯购买、保养、交付验收、质保、退换货、租赁结算、水质检测和扣款依据，逐项说明设备费、勘测设计费、基础安装费、管路改造费、上门费、调试费、首次滤芯费、保养服务费、拆机费、安装材料费、加急费及平台手续费如何适用于本次退订，并确认各节点日期、套餐内或赠送项目、剩余材料、未开封滤芯、设备归还和退款到账日期；如主张服务不符或疑似安全质量异常，请固定前后现场照片、设备型号、施工和调试记录。" % (institution, result["服务类型"], order_id, result["订单状态"], result["退订原因"], paid, refunded, claimed, pending), "",
              "## 七、机构、平台与投诉路径", "",
              "1. 向净水器销售机构、安装服务商或下单平台提交书面核查申请，要求列明勘测、审批、发货、施工、安装、调试、验收、保养和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水；租赁设备同时核对设备归属和归还验收。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；物业审批事项另行核实，不替代退费责任判断。",
              "4. 服务不符可对照协议申请返修重做并固定设备型号、现场照片和施工调试记录；水质争议交由具备相应资质的机构按适用标准检测。",
              "5. 出现漏水、漏电、壳体破裂或异常发热时停止继续使用，不自行拆机、接管或通电，联系具备资质的专业人员；有紧急危险时远离现场并联系应急部门。", "",
              "## 八、待办补正动作", ""]
    if result.get("核心信息缺失"):
        actions = ["补正核心信息：%s" % "、".join(result["核心信息缺失"])]
    else:
        actions = []
    if result.get("无效字段"):
        actions.append("补正无效金额或日期：%s" % "、".join(result["无效字段"]))
    if result.get("机构扣款") is None and (result.get("现金未退") or 0) > 0.01:
        actions.append("要求机构书面明确扣款项目、适用条款和退款日期")
    if (result.get("规则扣款差额") or 0) > 0.01:
        actions.append("对机构扣款超过规则约定扣款的差额提交书面异议")
    if (result.get("扣款超费用参考") or 0) > 0.01:
        actions.append("核对机构扣款高于已填费用参考的构成与凭证")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if (result.get("押金未退") or 0) > 0.01:
        actions.append("核对租赁结算单、设备归还验收与押金到账流水")
    if (result.get("按机构方案尚待退") or 0) > 0.01:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    lines.extend("- %s" % item for item in actions or ["按现有材料补充书面说明并持续跟进"])
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接净水器销售机构、安装服务商、下单平台、支付渠道、检测机构或监管后台，不修改订单，不发起退款，不提供拆机、接管、带电操作或水质检测操作指导。",
              "现金未退、设备报价测算、规则差额、页面差额、押金未退和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、返修重做、水质检测争议与疑似安全质量问题分别处理。",
              "本报告不依据TDS数值、口感、颜色或单一指标判断饮用水安全，不承诺净水效果或健康结果，不构成法律意见、水质意见或电气安全意见，不替代具备资质的专业人员、检测机构、律师或鉴定机构；不承诺设备质量、整改效果或赔偿金额。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for name in DATE_FIELDS:
        data[name] = fmt_date(data.get(name))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="净水器安装退订退款核查（本地测算）")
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
