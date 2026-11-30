import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("套系预付款", "预约金", "选片加片费", "精修设计费", "相册制作费", "相框制作费", "重拍服务费", "提前取件费")
EXTRA_COSTS = ("化妆造型费", "服装升级费", "底片加购费", "成品邮寄费", "平台服务费")
MONEY_FIELDS = ("套系原价", "优惠抵扣")
DATE_FIELDS = ("下单日", "预约拍摄日", "实际拍摄日", "选片日", "设计确认日", "制作完成日", "交付日", "取消申请日", "重拍预约日", "实际重拍日", "承诺退款日", "实际退款日", "套系到期日")
COUNT_FIELDS = ("拍摄场次", "已拍摄场次", "剩余场次", "赠送场次", "套餐照片数", "已交付照片数", "未交付照片数", "成品数量", "已交付成品数量")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "套系账单", "预约记录", "拍摄记录", "选片记录", "底片清单", "加片确认", "设计确认", "制作记录", "交付记录", "成品照片", "重拍记录", "退订记录", "预约金凭证", "退费方案", "退款流水", "收费明细", "平台规则", "沟通记录", "门店通知", "化妆记录", "服装记录", "邮寄记录")
NEG_WORDS = ("没有", "未", "无", "缺", "否", "不", "待", "未知")
ALIASES = {
    "机构": ("儿童摄影机构", "摄影工作室", "摄影店", "影楼", "商家", "平台", "服务商"),
    "订单号": ("摄影订单号", "套系订单号", "合同编号"),
    "服务类型": ("摄影类型", "套系类型", "拍摄项目", "套系名称"),
    "订单状态": ("摄影订单状态", "套系状态", "拍摄状态", "制作状态"),
    "退订原因": ("退费原因", "取消原因", "争议原因"),
    "退费规则": ("摄影退费条款", "套系退款条款", "退款条款原文", "退费规则（原文）"),
    "页面退货规则": ("页面退款规则", "页面退订规则"),
    "已付款": ("累计付款", "累计已付款", "实付金额", "套系实付"),
    "已退款": ("退款金额", "累计已退款"),
    "机构扣款": ("机构主张扣款", "商家扣款", "摄影扣款"),
    "规则扣款": ("约定扣款", "合同应扣", "规则约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额"),
    "套系预付款": ("套系预付款", "套系款", "套餐预付款", "预付套餐费", "拍摄预付款"),
    "预约金": ("预约金", "订金", "定金", "拍摄定金", "预约定金"),
    "选片加片费": ("选片加片费", "加片费", "加购照片费", "选片费", "超套加片费"),
    "精修设计费": ("精修设计费", "精修费", "修图费", "排版设计费", "设计费"),
    "相册制作费": ("相册制作费", "相册费", "影集制作费", "相本费"),
    "相框制作费": ("相框制作费", "相框费", "摆台制作费", "装饰画费"),
    "重拍服务费": ("重拍服务费", "重拍费", "补拍费"),
    "提前取件费": ("提前取件费", "加急取件费", "加急制作费", "提前交付费"),
    "化妆造型费": ("化妆造型费", "化妆费", "造型费"),
    "服装升级费": ("服装升级费", "服装费", "服装租赁费"),
    "底片加购费": ("底片加购费", "底片费", "原片加购费"),
    "成品邮寄费": ("成品邮寄费", "邮寄费", "快递费", "运费"),
    "平台服务费": ("平台服务费", "平台费", "技术服务费"),
    "计费单价": ("单场价格", "每场价格", "拍摄单价", "单价"),
    "套系原价": ("套餐原价", "套系原价", "原价"),
    "优惠抵扣": ("优惠抵扣", "优惠金额", "折扣金额", "减免金额"),
    "套系账单": ("套系账单", "摄影账单", "套餐账单", "账单明细"),
    "服务协议": ("摄影合同", "套系协议", "拍摄协议"),
    "拍摄记录": ("拍摄记录", "拍摄确认", "拍摄完成记录"),
    "选片记录": ("选片记录", "选片确认", "选片单"),
    "加片确认": ("加片确认", "加片签字", "加购确认", "加片单"),
    "预约金凭证": ("预约金凭证", "定金凭证", "订金凭证"),
    "拍摄场次": ("拍摄场次", "套餐场次", "总场次", "拍摄次数"),
    "已拍摄场次": ("已拍摄场次", "已拍场次", "已拍次数"),
    "剩余场次": ("剩余场次", "未拍摄场次", "剩余次数"),
}


def norm(value):
    return re.sub(r"\s+", "", str(value or "")).strip().lower()


def filled(value):
    text = norm(value).strip("（）()【】[]")
    return bool(text) and text not in ("未填", "无", "没有", "未知", "不适用", "无需", "待核对")


def field_name(value):
    return re.sub(r"[（(][^）)]*[）)]", "", re.sub(r"^\d+[.、)]\s*", "", norm(value)))


def get_text(fields, name):
    for key, value in fields.items():
        if field_name(key) == field_name(name):
            return value
    for alias in ALIASES.get(name, (name,)):
        for key, value in fields.items():
            if field_name(key) == field_name(alias):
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
            if len(cells) >= 2 and norm(cells[0]) not in ("---", "项目", "字段", "费用项目", "节点", "证据"):
                key = re.sub(r"^\d+[.、)]\s*", "", cells[0])
                if (filled(cells[1]) or norm(cells[1]) in ("不适用", "无需")) and norm(cells[1]) not in ("内容", "填写", "金额", "日期", "状态", "数量"):
                    fields[key] = cells[1]
            continue
        match = re.match(r"^([^:：]{1,30})\s*[:：]\s*(.*)$", text)
        if match:
            current = re.sub(r"^\d+[.、)]\s*", "", match.group(1).strip())
            fields[current] = match.group(2).strip()
        elif text.startswith("-") and current:
            fields[current] += "；" + text.lstrip("- ").strip()
    return fields


CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def parse_money(value):
    text = norm(value).replace(",", "").replace("，", "")
    if any(word in text for word in ("未知", "待定", "没有", "约", "左右", "年", "月", "日")):
        return None
    if any(word in text for word in ("万一", "万般")) and not any(word in text for word in ("元", "块", "人民币")):
        return None
    text = text.translate(str.maketrans({"壹": "一", "贰": "二", "叁": "三", "肆": "四", "伍": "五", "陆": "六", "柒": "七", "捌": "八", "玖": "九", "拾": "十", "佰": "百", "仟": "千"}))
    if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", text):
        return float(text)
    chinese_number = bool(re.search(r"[零〇一二两三四五六七八九十百千万亿]", text))
    match = re.search(r"([-+]?\d+(?:\.\d+)?)\s*(?:元|块|角|分)", text)
    if match and not chinese_number:
        amount = float(match.group(1))
        tail = re.search(r"(\d+)\s*[角](?:\s*(\d+)\s*分)?", text)
        if tail:
            amount = int(match.group(1)) + int(tail.group(1)) / 10 + (int(tail.group(2)) / 100 if tail.group(2) else 0)
        loose = re.search(r"\d+\s*(?:元|块)\s*([0-9])\s*$", text)
        if loose:
            amount = float(match.group(1)) + int(loose.group(1)) / 10
        return amount
    if not chinese_number:
        return None
    if not re.search(r"[万千百亿]", text) and not re.search(r"[元块角分]", text):
        return None
    negative = "-" in text or "负" in text
    compact = re.sub(r"人民币|元|块|整|圆|负|[-+]", "", text)
    compact = re.sub(r"([0-9])(?=[万千百十亿])", lambda hit: "零一二三四五六七八九"[int(hit.group(1))], compact)
    fraction = re.search(r"([零〇一二两三四五六七八九])角(?:([零〇一二两三四五六七八九])分)?", compact)
    decimal = 0.0
    if fraction:
        decimal = CN_DIGITS[fraction.group(1)] / 10 + (CN_DIGITS[fraction.group(2)] / 100 if fraction.group(2) else 0)
        compact = compact[:fraction.start()]
    match = re.search(r"[零〇一二两三四五六七八九十百千万亿]+", compact)
    if not match:
        return None
    body = match.group(0)
    total, section, number = 0.0, 0, 0
    for char in body:
        if char in CN_DIGITS:
            number = CN_DIGITS[char]
        elif char in ("十", "百", "千"):
            section += (number or 1) * (10 if char == "十" else 100 if char == "百" else 1000)
            number = 0
        elif char in ("万", "億", "亿"):
            section += number
            total += (section or 1) * (100000000 if char in ("億", "亿") else 10000)
            section, number = 0, 0
    amount = total + section + number
    if total and number and not section and len(body) >= 2 and body[-2] in ("万", "亿") and (len(body) < 3 or body[-3] not in ("零", "〇")):
        amount = total + number * 1000
    return -(amount + decimal) if negative else amount + decimal


def parse_number(value):
    text = norm(value)
    if any(word in text for word in ("未知", "待定", "约", "左右", "没有")):
        return None
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    return float(match.group(0)) if match else None


def parse_count(value):
    text = norm(value)
    number = parse_number(value)
    if number is None and text in ("十", "二十", "三十", "四十", "五十", "六十", "七十", "八十", "九十"):
        return {"十": 10, "二十": 20, "三十": 30, "四十": 40, "五十": 50, "六十": 60, "七十": 70, "八十": 80, "九十": 90}[text]
    if number is None:
        chinese = re.fullmatch(r"([零〇一二两三四五六七八九十百千万亿]+)(?:件|期|个|次|月|天|份|台|套|场|张)?", text)
        if chinese:
            number = parse_money(chinese.group(1) + "元")
    return int(number) if number is not None and float(number).is_integer() else number


def parse_date(value):
    match = re.search(r"(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", str(value or "").strip())
    if not match:
        return None
    try:
        return datetime.date(*map(int, match.groups()))
    except ValueError:
        return None




def evidence_state(value):
    text = norm(value)
    if not text or text in ("不适用", "无需"):
        return None
    return False if text.startswith("待") or any(word in text for word in NEG_WORDS) else True


def service_kind(value):
    text = norm(value)
    if any(word in text for word in ("新生儿", "百日照", "月子里")):
        return "新生儿摄影"
    if any(word in text for word in ("亲子", "全家福", "家庭照")):
        return "亲子摄影"
    if any(word in text for word in ("孕照", "孕妇照", "孕婴")):
        return "孕婴摄影"
    if any(word in text for word in ("成长", "多次", "年卡", "周岁套")):
        return "儿童成长套系"
    if any(word in text for word in ("写真", "艺术照", "外景", "跟拍")):
        return "儿童写真摄影"
    return "其他儿童摄影"


def order_state(value):
    text = norm(value)
    for label, words in (("已退款", ("已退款", "退款完成")), ("已取消", ("取消", "退订")), ("已交付", ("已交付", "已取件", "已完成")),
                         ("制作中", ("制作中", "设计中", "待制作", "排版中")), ("已选片", ("已选片", "选片完成")),
                         ("待选片", ("待选片", "未选片")), ("已拍摄", ("已拍摄", "拍完", "拍摄完成")),
                         ("待拍摄", ("待拍摄", "已预约", "预约拍摄"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("预约金", "定金", "订金", "扣款", "收费")):
        return "预约金或扣款争议"
    if any(word in text for word in ("加片", "选片", "底片", "精修")):
        return "选片加片争议"
    if any(word in text for word in ("重拍", "补拍", "拍摄质量", "不满意", "效果")):
        return "重拍或拍摄质量争议"
    if any(word in text for word in ("闭店", "停业", "搬迁", "转让")):
        return "门店停业、搬迁或转让"
    if any(word in text for word in ("改期", "迟到", "爽约", "预约")):
        return "改期或爽约争议"
    if any(word in text for word in ("交付", "制作", "相册", "相框", "成品", "邮寄")):
        return "制作或交付争议"
    if any(word in text for word in ("取消", "退订", "不拍", "退费")):
        return "取消退订"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    for label, words in (("拍摄前全退", ("拍摄前全退", "未拍摄全退", "开拍前全退")),
                         ("预约金不退", ("预约金不退", "定金不退", "订金不退")),
                         ("已拍摄场次不退", ("已拍摄不退", "已拍摄场次不退", "拍完不退")),
                         ("未选片全退", ("未选片全退", "选片前全退")),
                         ("赠送项目不退", ("赠送项目不退", "赠送不退", "赠品不退")),
                         ("重拍不收费", ("重拍不收费", "免费重拍", "重拍免费")),
                         ("门店停业余额退", ("停业余额退", "闭店退", "搬迁退", "转让余额退")),
                         ("按已发生费用结算", ("按已发生费用", "已拍摄结算", "实际发生费用")),
                         ("协商扣款", ("协商", "违约金", "手续费"))):
        if any(word in text for word in words):
            return label
    return "需核对原文"


def rule_kinds(value):
    text = norm(value)
    rules = []
    for clause in re.split(r"[；;。\n]+", text):
        label = rule_kind(clause)
        if label != "需核对原文" and label not in rules:
            rules.append(label)
    return rules or [rule_kind(text)]


def empty_result():
    return {"结论": "待补正", "服务类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确", "适用规则": [],
            "待补正": [], "重大问题": [], "风险": [], "缺失证据": [], "日期": {}, "金额": {}, "费用": {}, "证据": {}}


def money(value):
    return "未填" if value is None else "¥%.2f" % value


def mask_order(value):
    text = str(value or "").strip()
    if not text:
        return "（未填）"
    return text[:2] + "***" + text[-3:] if len(text) > 6 else text[:1] + "***" + text[-1:]


def analyze(fields, base_date):
    result = empty_result()
    for name in CORE_FIELDS:
        if not filled(get_text(fields, name)):
            result["待补正"].append(name)
    if result["待补正"]:
        return result
    result["服务类型"] = service_kind(get_text(fields, "服务类型"))
    result["订单状态"] = order_state(get_text(fields, "订单状态"))
    result["退订原因"] = reason_kind(get_text(fields, "退订原因"))
    rule_text = get_text(fields, "退费规则") or get_text(fields, "页面退货规则")
    result["退费规则"] = rule_kind(rule_text)
    result["适用规则"] = rule_kinds(rule_text)
    rules = result["适用规则"]
    amounts, invalid = {}, []
    for name in ("已付款", "已退款", "机构扣款", "规则扣款", "页面显示应退", "计费单价") + COST_FIELDS + EXTRA_COSTS + MONEY_FIELDS:
        raw = get_text(fields, name)
        uncertain = any(word in norm(raw) for word in ("未知", "待定"))
        value = None if uncertain or not raw else parse_money(raw)
        if raw and not uncertain and (value is None or value < 0):
            invalid.append(name)
        amounts[name] = value
    counts = {}
    for name in COUNT_FIELDS:
        raw = get_text(fields, name)
        uncertain = any(word in norm(raw) for word in ("未知", "待定", "待核对"))
        value = None if uncertain or not raw else parse_count(raw)
        if raw and not uncertain and (value is None or value < 0 or not float(value).is_integer()):
            invalid.append(name)
        counts[name] = value
    dates = {}
    for name in DATE_FIELDS:
        raw = get_text(fields, name)
        value = parse_date(raw) if raw else None
        if raw and value is None:
            invalid.append(name)
        dates[name] = value
    if invalid:
        result["待补正"] = sorted(set(invalid))
        return result
    if amounts["已付款"] is None or amounts["已付款"] <= 0:
        result["待补正"].append("已付款需为正数")
        return result
    paid = amounts["已付款"]
    refunded = amounts["已退款"]
    claimed = amounts["机构扣款"]
    unreturned = round(paid - refunded, 2) if refunded is not None else None
    pending = max(0.0, round(unreturned - claimed, 2)) if unreturned is not None and claimed is not None else None
    rule_gap = max(0.0, round(claimed - amounts["规则扣款"], 2)) if claimed is not None and amounts["规则扣款"] is not None else None
    page_gap = max(0.0, round(pending - amounts["页面显示应退"], 2)) if pending is not None and amounts["页面显示应退"] is not None else None
    shoot_gap = abs(counts["拍摄场次"] - counts["已拍摄场次"] - counts["剩余场次"]) if all(counts[name] is not None for name in ("拍摄场次", "已拍摄场次", "剩余场次")) else None
    photo_gap = abs(counts["套餐照片数"] - counts["已交付照片数"] - counts["未交付照片数"]) if all(counts[name] is not None for name in ("套餐照片数", "已交付照片数", "未交付照片数")) else None
    product_gap = abs(counts["成品数量"] - counts["已交付成品数量"]) if counts["成品数量"] is not None and counts["已交付成品数量"] is not None else None
    original_days = (dates["套系到期日"] - dates["下单日"]).days + 1 if dates["套系到期日"] and dates["下单日"] else None
    remaining_days = max(0, min(original_days, (dates["套系到期日"] - base_date).days + 1)) if original_days and dates["套系到期日"] else None
    prepaid_reference = round(amounts["套系预付款"] / original_days * remaining_days, 2) if amounts["套系预付款"] is not None and original_days and remaining_days is not None else None
    cost_known = any(amounts[name] is not None for name in COST_FIELDS)
    cost_total = round(sum(amounts[name] or 0.0 for name in COST_FIELDS), 2) if cost_known else None
    estimate = round(counts["拍摄场次"] * amounts["计费单价"], 2) if counts["拍摄场次"] is not None and amounts["计费单价"] is not None else None
    result["金额"] = {"已付款": paid, "已退款": refunded, "现金未退": unreturned, "机构扣款": claimed, "规则扣款": amounts["规则扣款"],
                      "按机构方案尚待退": pending, "页面显示应退": amounts["页面显示应退"], "规则扣款差额": rule_gap, "页面应退差额": page_gap,
                      "套系原价": amounts["套系原价"], "优惠抵扣": amounts["优惠抵扣"], "扣款超费用参考": max(0.0, round(claimed - cost_total, 2)) if claimed is not None and cost_total is not None else None}
    result["费用"] = {name: amounts[name] for name in COST_FIELDS + EXTRA_COSTS}
    result["费用"].update({"八项费用参考合计": cost_total, "报价测算": estimate, "计费单价": amounts["计费单价"],
                           "拍摄场次": counts["拍摄场次"], "已拍摄场次": counts["已拍摄场次"], "剩余场次": counts["剩余场次"],
                           "赠送场次": counts["赠送场次"], "场次差额": shoot_gap, "套餐照片数": counts["套餐照片数"],
                           "已交付照片数": counts["已交付照片数"], "未交付照片数": counts["未交付照片数"], "照片差额": photo_gap,
                           "成品数量": counts["成品数量"], "已交付成品数量": counts["已交付成品数量"], "成品差额": product_gap,
                           "套系有效天数": original_days, "基准日剩余天数": remaining_days, "预付款时间参考": prepaid_reference})
    result["日期"] = {name: value.isoformat() if value else None for name, value in dates.items()}
    major, risks = result["重大问题"], result["风险"]
    if refunded is None:
        risks.append("已退款未知，现金未退与机构方案余额不计算，不按零退款处理")
    elif unreturned < 0:
        major.append("已退款超过累计已付款 %.2f 元" % -unreturned)
    if claimed is not None and unreturned is not None and claimed > unreturned:
        major.append("机构扣款超过现金未退 %.2f 元" % round(claimed - unreturned, 2))
    if rule_gap:
        major.append("机构扣款超过规则约定扣款 %.2f 元" % rule_gap)
    if dates["承诺退款日"] and base_date > dates["承诺退款日"] and pending is not None and pending > 0:
        major.append("超过承诺退款日期仍有未处理现金余额 %.2f 元" % pending)
    if page_gap:
        risks.append("页面显示应退低于机构方案余额 %.2f 元" % page_gap)
    if result["金额"]["扣款超费用参考"]:
        risks.append("机构扣款高于已填八项费用参考 %.2f 元" % result["金额"]["扣款超费用参考"])
    if shoot_gap:
        risks.append("拍摄场次与已拍摄、剩余场次相差 %g 场" % shoot_gap)
    if photo_gap:
        risks.append("套餐照片数与已交付、未交付照片数相差 %g 张" % photo_gap)
    if product_gap:
        risks.append("成品数量与已交付成品数量相差 %g 件" % product_gap)
    if counts["套餐照片数"] is not None and counts["未交付照片数"] is None:
        risks.append("已填套餐照片数但未填未交付照片数，不能据此推定未交付数量")
    if amounts["预约金"]:
        risks.append("预约金单列核对，不重复加计现金，也不因预约或取消自动认定不予退还")
    if amounts["选片加片费"] and not dates["选片日"]:
        risks.append("已填选片加片费但未填选片日，需核对选片记录与加片确认")
    if amounts["选片加片费"] and dates["选片日"]:
        risks.append("选片不推定已同意加片收费，需核对加片确认、数量和单价")
    if amounts["精修设计费"] and not dates["设计确认日"]:
        risks.append("已填精修设计费但未填设计确认日，需核对设计服务与授权")
    if any(amounts[name] for name in ("相册制作费", "相框制作费")) and not dates["制作完成日"]:
        risks.append("已填相册或相框制作费但未填制作完成日，需核对制作记录")
    if dates["制作完成日"] and not dates["交付日"]:
        risks.append("制作完成不推定已交付，需核对交付记录或邮寄记录")
    if amounts["重拍服务费"] and not dates["实际重拍日"]:
        risks.append("已填重拍服务费但未填实际重拍日，重拍预约不推定已完成服务")
    if amounts["提前取件费"] and not dates["制作完成日"]:
        risks.append("已填提前取件费但未填制作完成日，需核对加急约定与实际完成")
    for name, date_name in (("选片加片费", "选片日"), ("精修设计费", "设计确认日"), ("相册制作费", "制作完成日"), ("相框制作费", "制作完成日"), ("重拍服务费", "实际重拍日"), ("提前取件费", "制作完成日"), ("化妆造型费", "实际拍摄日"), ("服装升级费", "实际拍摄日"), ("成品邮寄费", "交付日")):
        if amounts[name] and not dates[date_name]:
            risks.append("已填%s但无%s，需核对实际服务与授权" % (name, date_name))
    for name in EXTRA_COSTS:
        if amounts[name]:
            risks.append("已填%s，需核对收费依据、实际服务、授权与扣款路径" % name)
    if amounts["套系原价"] is not None and amounts["优惠抵扣"] is not None and round(amounts["套系原价"] - amounts["优惠抵扣"], 2) != paid:
        risks.append("套系原价减优惠抵扣与累计已付款不一致，需核对分期、加购或另付项目")
    if amounts["优惠抵扣"]:
        risks.append("优惠抵扣不是现金退款，不自动按原价折算余额")
    if counts["赠送场次"]:
        risks.append("赠送场次不自动折算现金，也不自动冲抵已拍摄场次")
    if original_days is not None and original_days <= 0:
        major.append("套系到期日不晚于下单日，需核对有效期口径")
    for applicable_rule in rules:
        if applicable_rule == "拍摄前全退" and (dates["实际拍摄日"] or counts["已拍摄场次"]):
            major.append("拍摄前全退遇实际拍摄或已拍摄场次，需拆分未拍摄场次、预约金与已发生费用")
        elif applicable_rule == "已拍摄场次不退" and counts["剩余场次"]:
            major.append("已拍摄场次不退规则遇剩余场次，需分别核对已拍与未拍部分")
        elif applicable_rule == "未选片全退" and dates["选片日"]:
            major.append("未选片全退遇已选片记录，需核对选片、加片与设计制作事实")
        elif applicable_rule == "赠送项目不退" and amounts["优惠抵扣"]:
            risks.append("赠送项目不退与优惠抵扣同时存在，需核对套系原价、优惠和赠送的独立口径")
        elif applicable_rule == "重拍不收费" and amounts["重拍服务费"]:
            major.append("免费重拍规则与已填重拍服务费冲突，需核对实际重拍和授权")
        elif applicable_rule == "门店停业余额退" and claimed is not None:
            major.append("门店停业余额退规则与机构扣款同时存在，需核对余额、已发生服务和扣款依据")
        elif applicable_rule == "预约金不退" and dates["实际拍摄日"]:
            risks.append("预约金不退遇实际拍摄，需核对预约金与套系预付款是否重复计收")
        elif applicable_rule == "需核对原文":
            risks.append("退费规则需保留完整原文，不直接推定全退或全扣")
    for before, after in (("下单日", "预约拍摄日"), ("预约拍摄日", "实际拍摄日"), ("实际拍摄日", "选片日"), ("选片日", "设计确认日"), ("设计确认日", "制作完成日"), ("制作完成日", "交付日"), ("实际拍摄日", "重拍预约日"), ("重拍预约日", "实际重拍日"), ("下单日", "取消申请日"), ("下单日", "套系到期日")):
        if dates[before] and dates[after] and dates[after] < dates[before]:
            major.append("日期矛盾：%s早于%s" % (after, before))
    if dates["承诺退款日"] and dates["实际退款日"] and dates["实际退款日"] > dates["承诺退款日"]:
        risks.append("实际退款日晚于承诺退款日，需保留退款流水")
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    result["证据"] = evidence
    required = ["服务订单", "服务协议", "付款流水", "套系账单"]
    if unreturned is None or unreturned > 0:
        required.append("退费方案")
    if refunded is not None and refunded > 0:
        required.append("退款流水")
    for node, name in (("预约拍摄日", "预约记录"), ("实际拍摄日", "拍摄记录"), ("选片日", "选片记录"), ("选片日", "底片清单"),
                       ("选片加片费", "加片确认"), ("设计确认日", "设计确认"), ("制作完成日", "制作记录"), ("交付日", "交付记录"),
                       ("成品数量", "成品照片"), ("实际重拍日", "重拍记录"), ("取消申请日", "退订记录"), ("预约金", "预约金凭证"),
                       ("化妆造型费", "化妆记录"), ("服装升级费", "服装记录"), ("成品邮寄费", "邮寄记录")):
        if dates.get(node) or counts.get(node) or amounts.get(node):
            required.append(name)
    if claimed is not None:
        required.append("收费明细")
    if any(amounts[name] for name in EXTRA_COSTS):
        required.append("平台规则")
    if result["退订原因"] == "门店停业、搬迁或转让":
        required.append("门店通知")
    if result["退订原因"] != "未明确":
        required.append("沟通记录")
    missing = list(dict.fromkeys([name for name in required if evidence.get(name) is not True] + [name for name, status in evidence.items() if status is False]))
    result["缺失证据"] = missing
    if missing:
        risks.append("关键证据缺失或状态待确认：%s" % "、".join(missing))
    result["重大异常"] = major
    result["结论"] = "不通过" if major else ("有风险" if risks or missing else "通过")
    return result


def render_report(result, fields, base_date):
    amounts, fees, dates = result["金额"], result["费用"], result["日期"]
    for name in ("已付款", "已退款", "现金未退", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "规则扣款差额", "页面应退差额", "套系原价", "优惠抵扣", "扣款超费用参考"):
        amounts.setdefault(name, None)
    for name in COST_FIELDS + EXTRA_COSTS + ("八项费用参考合计", "报价测算", "计费单价", "拍摄场次", "已拍摄场次", "剩余场次", "赠送场次", "场次差额", "套餐照片数", "已交付照片数", "未交付照片数", "照片差额", "成品数量", "已交付成品数量", "成品差额", "套系有效天数", "基准日剩余天数", "预付款时间参考"):
        fees.setdefault(name, None)
    for name in DATE_FIELDS:
        dates.setdefault(name, None)
    institution = get_text(fields, "机构") or "（未填机构）"
    rules = "；".join(result.get("适用规则") or [result["退费规则"]])
    lines = ["# 儿童摄影退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "", "- 综合结论：**%s**" % result["结论"],
             "- 服务类型：%s" % result["服务类型"], "- 订单状态：%s" % result["订单状态"], "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % rules]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "按机构方案尚待退", "规则扣款", "页面显示应退", "预约金", "套系原价", "优惠抵扣"):
        value = fees.get(label, amounts.get(label))
        lines.append("- %s：%s" % (label, money(value)))
    for label, key in (("规则约定扣款差额", "规则扣款差额"), ("页面应退差额", "页面应退差额"), ("八项费用参考合计", "八项费用参考合计"), ("报价测算", "报价测算"), ("预付款时间参考", "预付款时间参考")):
        value = amounts.get(key, fees.get(key))
        lines.append("- %s：%s" % (label, "未计算" if value is None else money(value)))
    for label, unit in (("场次差额", "场"), ("拍摄场次", "场"), ("已拍摄场次", "场"), ("剩余场次", "场"), ("赠送场次", "场"), ("照片差额", "张"), ("套餐照片数", "张"), ("已交付照片数", "张"), ("未交付照片数", "张"), ("成品差额", "件"), ("成品数量", "件"), ("已交付成品数量", "件"), ("套系有效天数", "天"), ("基准日剩余天数", "天")):
        value = fees[label]
        lines.append("- %s：%s" % (label, "未计算" if value is None else "%g%s" % (value, unit)))
    lines += ["- 预约拍摄不推定实际拍摄；实际拍摄不推定选片、加片授权或设计确认；制作完成不推定已交付",
              "- 现金未退、机构方案余额、规则差额、页面差额、预约金、优惠抵扣、费用参考和预付款时间参考不相加为法定应退金额"]
    lines += ["- 重大问题：%s" % item for item in result["重大问题"]]
    lines += ["- 风险：%s" % item for item in result["风险"]]
    lines += ["", "## 二、订单与摄影服务时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % institution, "| 摄影订单号（脱敏） | %s |" % mask_order(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, dates[name] or "未填"))
    lines += ["", "预约拍摄不推定实际拍摄；实际拍摄不推定选片、加片授权、设计确认、制作完成或交付；选片不推定已同意加片收费；设计确认不推定制作完成；制作完成不推定已交付；重拍预约不推定实际重拍。", "",
              "## 三、付款、退款、预约金与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |"]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "套系原价", "预约金", "优惠抵扣"):
        lines.append("| %s | %s |" % (label, money(amounts.get(label, fees.get(label)))))
    lines += ["", "现金未退按累计已付款减已退款；预约金若包含在已付款内不重复加计；优惠抵扣不是现金退款；赠送项目不自动折现。", "", "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS + EXTRA_COSTS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与套系归属 |" % (name, money(fees[name])))
    lines += ["| 报价测算 | %s | 拍摄场次乘单场价格仅作报价参考 |" % money(fees["报价测算"]), "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % money(fees["八项费用参考合计"]),
              "| 预付款时间参考 | %s | 仅以套系预付款、下单日、到期日与基准日计算 |" % money(fees["预付款时间参考"]), "",
              "## 四、摄影节点与退费核查", "- 服务类型：%s；订单状态：%s；退订原因：%s；适用规则：%s" % (result["服务类型"], result["订单状态"], result["退订原因"], rules)]
    lines += ["- %s" % item for item in result["重大问题"] + result["风险"]]
    lines += ["", "全退规则须有完整原文；遇已预约、实际拍摄、选片、设计确认、制作或交付事实时只拆分核对，不直接推定全部扣款错误或全部费用可退。预约金、套系预付款、加片、精修、相册相框、重拍、化妆服装和提前取件分别处理，不预设统一退款比例。", "",
              "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name, status in result["证据"].items():
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "不适用" if status is None else "已填" if status else "待补"))
    lines += ["", "保留原始摄影订单、合同、付款退款流水、套系账单、预约记录、拍摄记录、选片记录、底片清单、加片确认、设计确认、制作记录、交付记录、成品照片、重拍记录、退订记录、预约金凭证、退费方案、收费明细、平台规则和沟通记录。",
              "姓名、电话、详细住址、完整支付凭证和订单号按最小必要范围脱敏；不要求账号口令或儿童完整身份信息，仅记录必要的脱敏订单与套系标识。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % money(amounts["按机构方案尚待退"]), "",
              "该金额不等于法定应退金额；套系预付款、预约金、选片加片、精修设计、相册相框、重拍、化妆服装、优惠与赠送项目应分别核对。", "", "协商申诉文本：", "",
              "> 本人通过%s购买%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，现金未退%s；机构扣款%s，按机构方案尚待退%s。请提供摄影订单、合同、付款流水、套系账单、预约拍摄、实际拍摄、选片、底片清单、加片确认、设计确认、制作、交付、成品照片、重拍、预约金与扣款依据，分别说明套系预付款、预约金、选片加片费、精修设计费、相册制作费、相框制作费、重拍服务费、提前取件费、化妆造型费、服装升级费、底片加购费、邮寄费和平台服务费如何适用，并确认退款金额、方式、承诺日期与到账流水。" % (institution, result["服务类型"], mask_order(get_text(fields, "订单号")), result["订单状态"], result["退订原因"], money(amounts["已付款"]), money(amounts["已退款"]), money(amounts["现金未退"]), money(amounts["机构扣款"]), money(amounts["按机构方案尚待退"])), "",
              "## 七、机构、平台与投诉路径", "", "1. 向儿童摄影机构或平台提交书面核查申请，要求列明预约、拍摄、选片、设计、制作、交付、重拍、取消与退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水。", "3. 未解决时向属地市场监管部门或全国12315平台投诉，具体受理以当地规定为准。",
              "4. 只固定交易与服务事实，不自行认定拍摄质量、制作价值、儿童肖像授权或法律结果。", "5. 出现婴儿呼吸异常、拍摄受伤、现场冲突或其他紧急危险信号时，先停止相关操作并联系现场工作人员或急救帮助，不等待退款核查。", "",
              "## 八、待办补正动作", "- 核对现金未退、机构扣款、规则扣款和页面应退的独立口径", "- 核对预约拍摄、实际拍摄、选片、设计、制作与交付节点",
              "- 核对套系场次、照片数量、成品数量与赠送项目", "- 核对预约金、加片、精修、相册相框、重拍、化妆服装与提前取件费", "- 核对完整退费规则、优惠抵扣与承诺退款日期"]
    lines += ["- 补充%s" % name for name in result.get("缺失证据", [])]
    lines += ["- 按机构方案尚待退金额申请退款，并核对到账流水", "", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接儿童摄影机构、平台、支付渠道或监管后台，不修改订单，不发起退款，不提供新生儿护理、医疗诊断或摄影棚强光、道具操作指导，不鉴定拍摄质量、制作价值、肖像授权或法律责任，不出具法律意见。",
              "现金未退、机构方案余额、规则差额、页面差额、预约金、优惠抵扣、费用参考、报价测算、场次、照片和成品数量属于不同核对口径，不直接相加为最终应退金额。",
              "预约拍摄不推定实际拍摄；实际拍摄不推定选片、加片授权或设计确认；选片不推定已同意加片收费；设计确认不推定制作完成；制作完成不推定已交付；重拍预约不推定实际重拍；未交付照片不自动全额折现；赠送项目和优惠抵扣不冒充现金退款。",
              "不采集账号口令或儿童完整身份信息；健康、安全、肖像授权与紧急危险分别处理，由具备相应资质的专业人员和有权机关判断。", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="儿童摄影退订退款核查")
    parser.add_argument("input", nargs="?", help="信息采集表或文本文件")
    parser.add_argument("--base", default=datetime.date.today().isoformat(), help="核查基准日 YYYY-MM-DD")
    parser.add_argument("--out", help="Markdown 报告输出路径")
    parser.add_argument("--json", nargs="?", const="-", help="输出结构化 JSON；可指定 JSON 文件路径")
    args = parser.parse_args()
    try:
        base_date = datetime.date.fromisoformat(args.base)
    except ValueError:
        print("错误：--base 必须是有效的 YYYY-MM-DD", file=sys.stderr)
        return 2
    fields = parse_input(args.input)
    result = analyze(fields, base_date)
    report = render_report(result, fields, base_date)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(report)
    if args.json:
        text = json.dumps(result, ensure_ascii=False, indent=2)
        if args.json == "-":
            print(text)
        else:
            with open(args.json, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text + "\n")
    else:
        print(report)
    return 2 if result["结论"] == "待补正" else 0


if __name__ == "__main__":
    raise SystemExit(main())
