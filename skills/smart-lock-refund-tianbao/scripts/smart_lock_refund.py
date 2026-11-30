import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ALIASES = {
    "机构": ("智能门锁销售机构", "门锁销售机构", "门锁安装机构", "安装服务商", "供应商", "销售门店"),
    "订单号": ("智能门锁订单号", "门锁订单号", "安装订单号", "服务订单号", "设备订单号"),
    "服务类型": ("门锁类型", "开锁方式", "项目名称"),
    "订单状态": ("安装状态", "服务进度", "施工进度"),
    "退订原因": ("退费原因", "取消原因", "退款原因", "争议原因"),
    "退费规则": ("智能门锁退费条款", "退款条款", "退费条款原文", "取消条款"),
    "已付款": ("累计付款", "实付金额", "已付安装费"),
    "已退款": ("已退安装费", "退款金额"),
    "机构扣款": ("机构主张扣款", "商家扣款", "平台扣款"),
    "规则扣款": ("规则约定扣款", "合同应扣", "约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额", "结算单显示应退"),
    "定金已付": ("智能门锁定金", "门锁定金", "已付定金"),
    "租赁押金": ("门锁押金", "设备押金", "智能门锁设备押金"),
    "押金已退": ("已退押金", "押金退款"),
    "卡余额": ("会员卡余额", "账户余额", "预缴余额"),
    "计费数量": ("设备数量", "门锁数量", "台数", "数量"),
    "计费单位": ("计价单位", "收费单位"),
    "计费单价": ("单台价格", "每台单价", "设备单价", "单把价格"),
    "设备费": ("智能门锁设备费", "门锁设备费", "设备款", "主机费用"),
    "勘测设计费": ("上门量尺费", "现场勘测费", "勘察费", "方案设计费"),
    "基础安装费": ("安装费", "施工人工费", "基础施工费"),
    "拆旧锁费": ("旧锁拆除费", "拆旧费", "拆卸费", "旧锁拆卸费"),
    "门体改造费": ("门体改造费", "门体开槽费", "门体加工费", "改门费"),
    "开孔费": ("打孔费", "开孔费用", "锁体开孔费"),
    "安装材料费": ("材料费", "辅材费", "安装辅料费"),
    "调试联网费": ("调试费", "联网费", "配网费", "安装调试费", "调试联网费用"),
    "上门费": ("上门服务费", "上门费用", "跑空费"),
    "高空作业费": ("高空费", "登高费"),
    "加急费": ("加急服务费", "加急费用"),
    "平台手续费": ("平台服务费", "退款手续费"),
    "移机换锁费": ("门锁移机费", "移机费", "换锁服务费", "迁移安装费"),
    "旧锁回收抵扣": ("旧锁抵扣", "以旧换新抵扣", "回收补贴抵扣"),
    "下单日": ("订单创建日", "购买日"),
    "预约勘测日": ("预约上门日", "预约量尺日", "约定勘测日"),
    "实际勘测日": ("上门勘测日", "现场勘查日", "量尺日", "勘察日"),
    "物业审批日": ("物业确认日", "物业同意日"),
    "设备发货日": ("发货日", "物流发货日"),
    "设备到货日": ("到货日", "签收日", "设备签收日"),
    "旧锁拆离日": ("拆旧日", "旧锁拆除日", "旧锁拆卸日"),
    "门体改造开始日": ("改门开始日", "门体施工开始日", "门体加工日"),
    "开孔完成日": ("打孔完成日", "开孔日", "锁体开孔日"),
    "门体改造完成日": ("改门完成日", "门体施工完成日", "门体加工完成日"),
    "施工开始日": ("开工日", "安装开始日", "施工日"),
    "安装完成日": ("安装完工日", "门锁安装日", "施工完成日"),
    "联网配网日": ("联网日", "配网日", "设备入网日", "账号绑定日"),
    "调试日": ("智能门锁调试日", "安装调试日", "功能调试日", "调试完成日"),
    "管理员交接日": ("权限交接日", "管理员设置日", "使用交接日"),
    "交付日": ("设备交付日", "完工交付日"),
    "验收日": ("验收确认日", "确认验收日"),
    "设备退回日": ("退货日", "退换货日", "设备归还日", "退租归还日"),
    "取消申请日": ("取消日", "退订申请日"),
    "承诺退款日": ("承诺退款日期", "预计退款日"),
    "实际退款日": ("退款到账日", "退款日期"),
    "设备品牌型号": ("门锁品牌", "设备型号", "智能门锁型号"),
    "开锁方式": ("解锁方式", "开锁类型", "识别方式"),
    "安装位置": ("安装地址", "安装区域", "安装门位", "安装点位"),
    "购买或租赁方式": ("租赁方式", "购买方式", "交易方式"),
    "物业审批状态": ("物业审批进度", "物业确认状态"),
    "产品状态": ("设备状态", "货物状态"),
    "问题描述": ("问题", "争议描述"),
    "服务订单": ("订单截图", "门锁订单", "智能门锁订单"),
    "服务协议": ("门锁协议", "安装协议", "购销合同", "租赁合同", "退费协议"),
    "付款流水": ("付款凭证", "支付记录", "预缴凭证"),
    "预约记录": ("预约截图", "改期记录", "取消记录"),
    "勘测记录": ("勘测报告", "现场勘测记录", "量尺记录", "门体尺寸记录"),
    "物业审批文件": ("物业审批材料", "物业同意书"),
    "设备发货物流": ("发货记录", "物流记录", "发货单"),
    "到货签收单": ("签收单", "到货记录", "设备签收凭证"),
    "旧锁拆离记录": ("拆旧记录", "旧锁拆除记录", "拆卸凭证"),
    "门体改造记录": ("改门记录", "门体施工记录", "门体加工凭证"),
    "开孔施工记录": ("打孔记录", "开孔记录", "开孔施工凭证"),
    "施工记录": ("基础施工记录", "锁体施工记录", "开工记录"),
    "材料领用记录": ("材料清单", "辅材领用单", "材料用量记录"),
    "安装完工记录": ("安装完成记录", "门锁安装记录", "完工照片"),
    "联网配网记录": ("联网记录", "配网记录", "账号绑定记录"),
    "功能调试记录": ("调试记录", "门锁调试记录", "功能测试记录"),
    "管理员交接记录": ("权限交接记录", "管理员交接凭证", "使用交接记录"),
    "交付验收记录": ("交付记录", "验收记录", "设备交付单"),
    "旧锁回收凭证": ("旧锁回收单", "以旧换新凭证", "回收确认书"),
    "门体损伤记录": ("门体损坏记录", "改门损伤记录", "划痕照片"),
    "账号解绑记录": ("设备解绑记录", "账号解绑凭证", "恢复出厂记录"),
    "质保凭证": ("质保卡", "保修凭证", "设备质保凭证"),
    "退换货凭证": ("退货凭证", "退换货记录", "设备回收凭证"),
    "租赁结算单": ("租赁协议结算", "退租结算单", "押金结算单"),
    "退费方案": ("退款方案", "退订结算单"),
    "退款流水": ("退款凭证", "退款到账流水"),
    "沟通记录": ("客服回复", "协商记录"),
}

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("设备费", "勘测设计费", "基础安装费", "拆旧锁费", "门体改造费", "开孔费", "安装材料费", "调试联网费")
EXTRA_COSTS = ("上门费", "高空作业费", "加急费", "平台手续费", "移机换锁费")
MONEY_FIELDS = ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "定金已付", "租赁押金", "押金已退", "卡余额", "计费单价", "旧锁回收抵扣") + COST_FIELDS + EXTRA_COSTS
DATE_FIELDS = ("下单日", "预约勘测日", "实际勘测日", "物业审批日", "设备发货日", "设备到货日", "旧锁拆离日", "门体改造开始日", "开孔完成日", "门体改造完成日", "施工开始日", "安装完成日", "联网配网日", "调试日", "管理员交接日", "交付日", "验收日", "设备退回日", "取消申请日", "承诺退款日", "实际退款日")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "预约记录", "勘测记录", "物业审批文件", "设备发货物流", "到货签收单", "旧锁拆离记录", "门体改造记录", "开孔施工记录", "施工记录", "材料领用记录", "安装完工记录", "联网配网记录", "功能调试记录", "管理员交接记录", "交付验收记录", "旧锁回收凭证", "门体损伤记录", "账号解绑记录", "质保凭证", "退换货凭证", "租赁结算单", "退费方案", "退款流水", "沟通记录")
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
    if "人脸" in text:
        return "人脸识别智能门锁"
    if "指纹" in text:
        return "指纹智能门锁"
    if "密码" in text:
        return "密码智能门锁"
    if "租赁" in text or "以租代购" in text:
        return "智能门锁租赁"
    if "移机" in text or "换锁" in text or "迁移" in text:
        return "智能门锁移机换锁"
    if "拆旧" in text or "以旧换新" in text or "换新" in text:
        return "智能门锁拆旧换新"
    if "安装" in text:
        return "智能门锁安装"
    if "智能门锁" in text or "智能锁" in text:
        return "家用智能门锁"
    if "电子锁" in text:
        return "电子门锁"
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
    if "施工中" in text or "安装中" in text or "门体改造中" in text or "开孔中" in text:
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
                         ("已安装", ("已安装", "已固定")), ("已调试", ("已调试", "已联网", "已正常使用")),
                         ("已退回", ("已退回", "已退货", "已归还"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("电池鼓包", "电池冒烟", "电池起火", "冒烟", "起火", "燃烧")):
        return "疑似电池/消防安全异常"
    if any(word in text for word in ("无法开锁", "锁死", "被困", "进不去", "应急钥匙")):
        return "入户通行异常"
    if any(word in text for word in ("误识别", "异常开门", "陌生人开门", "识别失败", "人脸识别")):
        return "疑似识别/门禁安全异常"
    if any(word in text for word in ("门体损伤", "门体损坏", "划痕", "开孔错误", "孔位错误", "切坏")):
        return "门体损坏/施工不符"
    if any(word in text for word in ("联网失败", "配网失败", "远程无法", "无法联网", "掉线")):
        return "联网调试争议"
    if any(word in text for word in ("效果不符", "服务不符", "安装不符", "返修")):
        return "服务不符/返修重做"
    if any(word in text for word in ("收费", "加价", "额外", "重复扣")):
        return "收费争议/额外扣款"
    if "延期" in text or "逾期" in text or "未交付" in text:
        return "延期交付"
    if "未履约" in text or "未上门" in text or "机构失约" in text:
        return "预约未履约"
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
        for label, words in (("勘测前全退", ("勘测前", "量尺前", "上门前")),
                             ("设备发货前全退", ("发货前", "出库前")),
                             ("拆旧前全退", ("拆旧前", "旧锁拆除前")),
                             ("门体改造前全退", ("门体改造前", "开孔前", "打孔前", "改门前")),
                             ("施工前全退", ("施工前", "开工前")),
                             ("安装前全退", ("设备安装前", "安装前")),
                             ("联网调试前全退", ("联网前", "配网前", "调试前", "功能测试前"))):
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
            "费用参考合计": None, "扣款超费用参考": None, "定金已付": None, "租赁押金": None, "押金已退": None, "押金未退": None, "卡余额": None, "旧锁回收抵扣": None,
            "设备状态": "未明确", "开锁方式": "", "安装位置": "", "重大问题": [], "风险提示": [], "正常项": [],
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
    result["开锁方式"] = norm(get_text(fields, "开锁方式"))
    result["安装位置"] = norm(get_text(fields, "安装位置"))
    state = result["订单状态"]
    product = result["设备状态"]
    surveyed = bool(dates["实际勘测日"]) or state in ("已勘测/待审批", "已审批/待发货", "已发货/待安装", "施工中", "已安装/待调试", "已调试/待验收", "已完成/已交付")
    approved = bool(dates["物业审批日"]) or state in ("已审批/待发货", "已发货/待安装", "施工中", "已安装/待调试", "已调试/待验收", "已完成/已交付")
    shipped = bool(dates["设备发货日"]) or product in ("在途", "已签收未安装", "安装中", "已安装", "已调试") or state in ("已发货/待安装", "施工中", "已安装/待调试", "已调试/待验收", "已完成/已交付")
    arrived = bool(dates["设备到货日"]) or product in ("已签收未安装", "安装中", "已安装", "已调试") or state in ("施工中", "已安装/待调试", "已调试/待验收", "已完成/已交付")
    old_removed = bool(dates["旧锁拆离日"])
    door_started = bool(dates["门体改造开始日"])
    drilled = bool(dates["开孔完成日"])
    door_modified = bool(dates["门体改造完成日"]) or door_started or drilled
    started = bool(dates["施工开始日"]) or door_modified or state in ("施工中", "已安装/待调试", "已调试/待验收", "已完成/已交付") or product == "安装中"
    installed = bool(dates["安装完成日"]) or product in ("已安装", "已调试") or state in ("已安装/待调试", "已调试/待验收", "已完成/已交付")
    networked = bool(dates["联网配网日"])
    commissioned = bool(dates["调试日"]) or product == "已调试" or state in ("已调试/待验收", "已完成/已交付")
    handed_off = bool(dates["管理员交接日"])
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
                   "定金已付": values["定金已付"], "租赁押金": values["租赁押金"], "押金已退": values["押金已退"], "押金未退": deposit_gap, "卡余额": values["卡余额"], "旧锁回收抵扣": values["旧锁回收抵扣"], **dates})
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
    if (values["门体改造费"] or 0) > 0 and not door_modified:
        risks.append("已填门体改造费但无门体改造记录，需核对授权、范围与门体损伤")
    if (values["开孔费"] or 0) > 0 and not drilled:
        risks.append("已填开孔费但无开孔完成日，需核对孔位、授权与施工凭证")
    if (values["调试联网费"] or 0) > 0 and not commissioned:
        risks.append("已填调试联网费但无调试记录，需核对实际发生")
    if (values["旧锁回收抵扣"] or 0) > 0:
        risks.append("已填旧锁回收抵扣，需核对回收凭证、旧锁归属及是否已从设备款扣除，不重复加计")
        if values["设备费"] is not None and values["旧锁回收抵扣"] > values["设备费"] + 0.01:
            risks.append("旧锁回收抵扣超过填报设备费，需核对抵扣前后报价和实际付款")
    if (values["拆旧锁费"] or 0) > 0 and not old_removed:
        risks.append("已填拆旧锁费但无旧锁拆离日，需核对拆除范围、授权和旧锁去向")
    if (values["拆旧锁费"] or 0) > 0 and (values["旧锁回收抵扣"] or 0) > 0:
        risks.append("拆旧锁费与旧锁回收抵扣同时填报，需核对是否重复收费或抵扣口径混用")
    if returned and (installed or networked or commissioned):
        risks.append("设备已安装、联网或调试后退回，需核对账号解绑、管理员权限回收、设备归还和退款结算")

    stage_cost_map = {"设备费": ("设备发货日", shipped), "勘测设计费": ("实际勘测日", surveyed),
                      "基础安装费": ("施工开始日", started), "拆旧锁费": ("旧锁拆离日", old_removed),
                      "门体改造费": ("门体改造完成日", door_modified), "开孔费": ("开孔完成日", drilled),
                      "安装材料费": ("施工开始日", started), "调试联网费": ("调试日", commissioned)}
    for name, (node, happened) in stage_cost_map.items():
        if (values[name] or 0) > 0 and not happened:
            risks.append("已填%s但无%s，需核对实际发生与套餐归属" % (name, node))

    rule = result["退费规则"]
    if (claimed or 0) > 0.01:
        prior_services = surveyed or approved or shipped or arrived or old_removed or door_modified or started
        rule_stages = {
            "勘测前全退": (surveyed, False, "勘测", "勘测"),
            "设备发货前全退": (shipped, surveyed or approved or shipped, "设备发货", "勘测、物业审批或设备发货"),
            "拆旧前全退": (old_removed, prior_services, "旧锁拆除", "勘测、审批、发货、到货或旧锁拆除"),
            "门体改造前全退": (door_modified or drilled, prior_services, "门体改造", "勘测、审批、发货、到货、拆旧或门体施工"),
            "施工前全退": (started or old_removed or drilled, prior_services, "施工", "勘测、审批、发货、到货、拆旧或施工"),
            "安装前全退": (installed, prior_services or installed, "设备安装", "勘测、审批、发货、到货、拆旧、门体施工或设备安装"),
            "联网调试前全退": (commissioned, prior_services or networked or installed or commissioned, "联网调试", "勘测、审批、发货、到货、拆旧、门体施工、安装、联网或调试"),
        }
        if rule in rule_stages:
            happened, prior, label, prior_label = rule_stages[rule]
            if rule == "拆旧前全退" and not old_removed:
                risks.append("拆旧前全退未记录旧锁拆离，需核对条款是否适用于本次换锁、旧锁归属和扣款构成")
            elif happened or prior:
                risks.append("%s前全退遇已发生%s，需拆分已完成项目与未完成费用" % (label, prior_label))
            elif state != "未明确":
                critical.append("规则约定%s前全退，但无已发生%s记录且机构仍扣款" % (label, label))
            else:
                risks.append("订单状态未明确，无法确认%s前全退条款是否冲突" % label)
        if rule == "开始服务后退" and not started and state != "未明确":
            critical.append("规则约定开始服务后退，但无施工开始记录却扣款")
        if rule == "开始服务后退" and not started and state == "未明确":
            risks.append("订单状态未明确，无法确认开始服务后退条款是否冲突")
        if rule == "租赁剩余期限结算" and values["租赁押金"] is None:
            risks.append("租赁结算规则已填但租赁押金未填，需核对租期、租金与押金")
    if rule in ("需核对原文", "有条件/协商扣款") and (claimed or 0) > 0.01:
        risks.append("退费规则不明确或需核对原文，不自动认定扣款合法")
    if rule == "退货条件核对" and (claimed or 0) > 0.01:
        risks.append("退货条件需核对商品性质、约定原文、设备状态、账号解绑和适用规则，不自动认定可退或不可退")
    if state == "已取消" and started:
        risks.append("订单已取消但存在拆旧、门体施工或后续节点，需核对取消生效时间")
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
                    ("下单日", "旧锁拆离日", "旧锁拆离日早于下单日", critical),
                    ("预约勘测日", "实际勘测日", "实际勘测日早于预约勘测日", risks),
                    ("物业审批日", "设备发货日", "设备发货日早于物业审批日", risks),
                    ("设备发货日", "设备到货日", "设备到货日早于设备发货日", risks),
                    ("设备到货日", "施工开始日", "施工开始日早于设备到货日", risks),
                    ("旧锁拆离日", "门体改造开始日", "门体改造开始日早于旧锁拆离日", risks),
                    ("门体改造开始日", "开孔完成日", "开孔完成日早于门体改造开始日", risks),
                    ("门体改造开始日", "门体改造完成日", "门体改造完成日早于门体改造开始日", risks),
                    ("门体改造完成日", "安装完成日", "安装完成日早于门体改造完成日", risks),
                    ("安装完成日", "联网配网日", "联网配网日早于安装完成日", risks),
                    ("安装完成日", "调试日", "调试日早于安装完成日", risks),
                    ("调试日", "管理员交接日", "管理员交接日早于调试日", risks),
                    ("安装完成日", "交付日", "交付日早于安装完成日", critical),
                    ("交付日", "验收日", "验收日早于交付日", critical),
                    ("设备发货日", "设备退回日", "设备退回日早于设备发货日", risks),
                    ("取消申请日", "承诺退款日", "承诺退款日早于取消申请日", risks))
    for left, right, message, target in dated_checks:
        if dates[left] and dates[right] and dates[right] < dates[left]:
            target.append(message)
    service_dates = [dates[name] for name in ("实际勘测日", "物业审批日", "设备发货日", "设备到货日", "旧锁拆离日", "门体改造开始日", "开孔完成日", "门体改造完成日", "施工开始日", "安装完成日", "联网配网日", "调试日", "管理员交接日", "交付日") if dates[name]]
    if dates["取消申请日"] and service_dates and dates["取消申请日"] > max(service_dates):
        risks.append("取消申请晚于全部已记录服务节点，需核对取消是否生效及追加授权")

    evidence = {}
    unknown = set()
    exempt = set()
    reason = result["退订原因"]
    required_when = {"服务订单": True, "服务协议": True, "付款流水": True, "预约记录": True,
                     "勘测记录": surveyed, "物业审批文件": approved,
                     "设备发货物流": shipped, "到货签收单": arrived,
                     "旧锁拆离记录": old_removed or (values["拆旧锁费"] or 0) > 0,
                     "门体改造记录": door_modified or (values["门体改造费"] or 0) > 0,
                     "开孔施工记录": drilled or (values["开孔费"] or 0) > 0,
                     "施工记录": started,
                     "材料领用记录": started, "安装完工记录": installed,
                     "联网配网记录": networked, "功能调试记录": commissioned or (values["调试联网费"] or 0) > 0,
                     "管理员交接记录": handed_off or delivered,
                     "交付验收记录": delivered,
                     "旧锁回收凭证": old_removed or (values["旧锁回收抵扣"] or 0) > 0,
                     "门体损伤记录": reason == "门体损坏/施工不符",
                     "账号解绑记录": returned,
                     "质保凭证": commissioned or delivered, "退换货凭证": returned,
                     "租赁结算单": (values["租赁押金"] or 0) > 0,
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
    if reason == "服务不符/返修重做":
        for name in ("施工记录", "门体改造记录", "开孔施工记录", "安装完工记录", "功能调试记录", "交付验收记录"):
            if evidence.get(name) is not True:
                risks.append("服务不符需确认%s" % name)
    if reason == "门体损坏/施工不符":
        for name in ("施工记录", "门体改造记录", "开孔施工记录", "安装完工记录", "功能调试记录", "交付验收记录"):
            if evidence.get(name) is not True:
                risks.append("门体损坏或施工不符需确认%s" % name)
    if reason == "疑似电池/消防安全异常":
        for name in ("施工记录", "安装完工记录", "功能调试记录", "质保凭证", "沟通记录"):
            if evidence.get(name) is not True:
                risks.append("疑似电池或消防安全异常需确认%s" % name)
        risks.append("电池鼓包、冒烟或起火时停止使用和充电，不穿刺、不拆解、不挤压，保持人员远离并联系具备资质的专业人员；有紧急危险时联系应急部门")
    if reason == "入户通行异常":
        for name in ("安装完工记录", "功能调试记录", "管理员交接记录", "质保凭证", "沟通记录"):
            if evidence.get(name) is not True:
                risks.append("入户通行异常需确认%s" % name)
        risks.append("无法正常开锁或人员被困时，不强行拆锁、不绕过门锁、不复制他人钥匙，先联系物业、安装服务商或核验身份的锁具专业人员；有紧急危险时联系应急部门")
    if reason == "疑似识别/门禁安全异常":
        for name in ("联网配网记录", "功能调试记录", "管理员交接记录", "质保凭证", "沟通记录"):
            if evidence.get(name) is not True:
                risks.append("疑似识别或门禁安全异常需确认%s" % name)
        risks.append("出现误识别或异常开门时暂停依赖该门锁，保留脱敏记录并联系安装服务商或设备专业人员；不采集他人指纹、人脸或口令，不绕过、拆解或改装门锁")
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
    unlock = result.get("开锁方式") or "未填"
    location = result.get("安装位置") or "未填"
    returned = bool(result.get("设备退回日")) or result.get("设备状态") == "已退回" or result.get("订单状态") == "已退回/待结算"
    lines = ["# 智能门锁安装退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"],
             "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % result["退费规则"],
             "- 已付款：%s" % paid, "- 已退款：%s" % refunded, "- 现金未退：%s" % unreturned,
             "- 按机构方案尚待退：%s" % pending, "", "- 服务类型：%s；订单状态：%s" % (result["服务类型"], result["订单状态"]),
             "- 退订原因：%s；退费规则：%s" % (result["退订原因"], result["退费规则"]),
             "- 设备状态：%s；勘测、审批、发货、拆旧、门体改造、开孔、安装、联网、调试和交付分别核对" % result["设备状态"],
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
    if (result.get("旧锁回收抵扣") or 0) > 0:
        lines.append("- 旧锁回收抵扣 %s，需核对回收凭证与抵扣前后报价，不重复加计" % money(result["旧锁回收抵扣"]))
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
              "| 机构 | %s |" % md_cell(institution), "| 智能门锁订单号（脱敏） | %s |" % order_id,
              "| 设备品牌型号 | %s |" % md_cell(device), "| 开锁方式 | %s |" % md_cell(unlock),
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
              "设备、勘测设计、基础安装、拆旧锁、门体改造、开孔、安装材料和调试联网分别核对；数量乘单价只作设备报价测算，旧锁回收抵扣不重复加计。", "",
              "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与套餐归属 |" % (name, money(result[name]) if result.get(name) is not None else "未填"))
    for name in EXTRA_COSTS:
        lines.append("| %s | %s | 单列核对收费依据与扣款路径 |" % (name, money(result[name]) if result.get(name) is not None else "未填"))
    lines += ["| 设备报价测算 | %s | 仅测算，不吞并拆旧、门体改造、开孔与调试联网费用 |" % (money(result["计费测算"]) if result.get("计费测算") is not None else "无法计算"),
              "| 设备费测算差额 | %s | 填报设备费减报价测算 |" % (money(result["设备费测算差额"]) if result.get("设备费测算差额") is not None else "无法计算"),
              "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % (money(result["费用参考合计"]) if result.get("费用参考合计") is not None else "无法计算"),
              "| 旧锁回收抵扣 | %s | 核对回收凭证、旧锁归属及抵扣前后报价，不重复加计 |" % (money(result["旧锁回收抵扣"]) if result.get("旧锁回收抵扣") is not None else "未填"), "",
              "## 四、安装节点与退费核查", "", "- 服务类型：%s；订单状态：%s" % (result["服务类型"], result["订单状态"]),
              "- 退订原因：%s；退费规则：%s" % (result["退订原因"], result["退费规则"]),
              "- 机构超过规则约定扣款差额：%s" % (money(result["规则扣款差额"]) if result.get("规则扣款差额") is not None else "无法计算"),
              "- 页面应退差额：%s" % (money(result["页面应退差额"]) if result.get("页面应退差额") is not None else "无法计算"),
              "- 机构扣款高于八项费用参考的差额：%s" % (money(result["扣款超费用参考"]) if result.get("扣款超费用参考") is not None else "无法计算"), "",
              "勘测前、设备发货前、拆旧前、门体改造前、施工前、安装前和联网调试前全退，按已发生费用、开始服务后退、服务不符返修及租赁结算分别核对。",
              "预约、勘测、审批、发货、签收、旧锁拆离、门体改造、开孔、安装、联网、调试、管理员交接、验收、交付和退换货是不同节点，不互相替代。",
              "前期全退遇到已发生前序服务时，只提示拆分已发生费用与未完成项目，不直接认定全部扣款错误。"]
    lines.extend("- %s" % item for item in result.get("重大问题", []) + result.get("风险提示", []))
    lines += ["", "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    evidence = result.get("证据", {})
    for name in EVIDENCE_FIELDS:
        state = evidence.get(name)
        label = "已填" if state is True else ("不适用/待确认" if state is None else "待补")
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, label))
    lines += ["", "保留原始服务订单、购销租赁或安装协议、付款流水、勘测量尺、物业审批、物流签收、旧锁拆离、门体改造、开孔、材料领用、安装、联网调试、管理员交接、旧锁回收、门体损伤、账号解绑、交付验收、质保、退换货和退款凭证。",
              "姓名、电话、详细门牌、支付凭证、设备铭牌和现场照片可能暴露隐私，公开投诉附件应单独脱敏，不上传完整源图或原始支付信息。",
              "只记录账号解绑、权限交接和设备归还状态；不填写或索取锁具口令、管理员密码、Wi-Fi密码、指纹、人脸模板、应急钥匙位置或验证码。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % pending, "",
              "该金额不等于法定应退金额；设备、勘测、拆旧锁、门体改造、开孔、安装调试、移机换锁、旧锁回收抵扣、租赁押金和疑似门禁安全问题应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s办理%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，机构扣款%s，按机构方案尚待退%s。请提供服务订单、购销租赁或安装协议、付款流水、勘测量尺、物业审批、发货物流、到货签收、旧锁拆离、门体改造、开孔、材料领用、安装、联网调试、管理员交接、旧锁回收、门体损伤、账号解绑、交付验收、质保、退换货、租赁结算和扣款依据，逐项说明设备费、勘测设计费、基础安装费、拆旧锁费、门体改造费、开孔费、安装材料费、调试联网费、上门费、高空作业费、加急费、平台手续费及移机换锁费如何适用于本次退订，并确认各节点日期、旧锁抵扣前后报价、旧锁归属和去向、门体损伤处理、剩余材料、账号解绑、设备归还和退款到账日期；如主张服务不符或疑似门禁安全异常，请固定前后现场照片、设备铭牌、安装和调试记录。本人不会提供锁具口令、管理员密码、Wi-Fi密码、指纹、人脸模板、应急钥匙位置或验证码。" % (institution, result["服务类型"], order_id, result["订单状态"], result["退订原因"], paid, refunded, claimed, pending), "",
              "## 七、机构、平台与投诉路径", "",
              "1. 向智能门锁销售机构、安装服务商或下单平台提交书面核查申请，要求列明勘测、审批、发货、拆旧、门体改造、开孔、安装、联网、调试、管理员交接、验收和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水；以旧换新同时核对旧锁回收凭证和抵扣前后报价，租赁设备核对设备归属、账号解绑和归还验收。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；物业审批事项另行核实，不替代退费责任判断。",
              "4. 服务不符可对照协议申请返修重做并固定设备铭牌、现场照片、门体改造、开孔、安装和调试记录；疑似门禁安全异常另行联系具备相应资质的专业人员。",
              "5. 无法正常开锁或人员被困时不强行拆锁、不绕过门锁、不复制他人钥匙，先联系物业、安装服务商或核验身份的锁具专业人员；电池鼓包、冒烟或起火时停止使用和充电，不穿刺、不拆解、不挤压，保持人员远离并联系具备资质的专业人员；有紧急危险时联系应急部门。", "",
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
    if returned and (result.get("安装完成日") or result.get("联网配网日") or result.get("调试日")):
        actions.append("核对账号解绑、管理员权限回收、设备归还和退款结算，不提供任何口令或生物识别信息")
    for name in EVIDENCE_FIELDS:
        if evidence.get(name) is False:
            actions.append("补充%s" % name)
    if (result.get("押金未退") or 0) > 0.01:
        actions.append("核对租赁结算单、设备归还验收与押金到账流水")
    if (result.get("按机构方案尚待退") or 0) > 0.01:
        actions.append("按机构方案尚待退金额申请退款，并核对到账流水")
    lines.extend("- %s" % item for item in actions or ["按现有材料补充书面说明并持续跟进"])
    lines += ["", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接智能门锁销售机构、安装服务商、下单平台、支付渠道、物业或监管后台，不修改订单，不发起退款，不提供开锁、拆锁、绕过门锁、复制钥匙、接线、改装或调试门锁的指导。",
              "现金未退、设备报价测算、规则差额、页面差额、押金未退、旧锁回收抵扣和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、返修重做与疑似电池、入户通行或识别门禁异常分别处理。",
              "本报告不鉴定门锁防盗性能、识别准确性、电气安全或门体结构安全，不承诺设备质量、整改效果或赔偿金额，不构成法律意见或专业技术意见，不替代具备资质的专业人员、检测机构、律师或鉴定机构。",
              "隐私纪律：不采集、不回显、不要求提供锁具口令、管理员密码、Wi-Fi密码、指纹、人脸模板、应急钥匙位置或验证码；只记录脱敏后的解绑、权限交接和归还状态。", ""]
    return "\n".join(lines)


def json_output(result, base_date):
    data = dict(result)
    for name in DATE_FIELDS:
        data[name] = fmt_date(data.get(name))
    data["报告基准日"] = base_date.isoformat()
    return json.dumps(data, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="智能门锁安装退订退款核查（本地测算）")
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
