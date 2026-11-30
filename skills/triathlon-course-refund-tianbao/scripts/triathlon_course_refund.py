import argparse
import datetime
import json
import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

CORE_FIELDS = ("问题描述", "服务类型", "订单状态", "已付款")
COST_FIELDS = ("入会费", "铁人三项测评费", "铁人三项课费", "集训课费", "小班课费", "一对一费", "讲义费", "器材使用费")
EXTRA_COSTS = ("预约爽约费", "迟到费", "取消手续费", "升级费", "补差价", "停课费", "转班费", "铁人三项装备押金", "讲义补差价", "运动护具使用费", "铁人三项馆使用费", "器材维护费", "平台服务费")
DATE_FIELDS = ("下单日", "预约日", "入班评估日", "铁人三项测评日", "开卡日", "首次铁人三项课日", "首次集训课日", "首次小班课日", "首次一对一课日", "首次综合训练日", "首次综合考核日", "首次游泳训练日", "首次游泳考核日", "首次骑行训练日", "首次骑行考核日", "首次跑步训练日", "首次跑步考核日", "器材领用日", "铁人三项装备领用日", "运动护具领用日", "讲义领取日", "铁人三项装备归还日", "运动护具归还日", "退课申请日", "铁人三项赛事活动日", "停课申请日", "停课生效日", "转班申请日", "转班生效日", "复课日", "到期日", "取消申请日", "承诺退款日", "实际退款日")
CLASS_DATES = ("首次铁人三项课日", "首次集训课日", "首次小班课日", "首次一对一课日")
COUNT_FIELDS = ("计费数量", "已用次数", "剩余次数", "赠送次数", "停课期间到课次数", "停课天数", "实际停课天数", "延期天数", "请假次数", "补课次数", "综合训练次数", "已参加综合考核次数", "游泳训练次数", "已参加游泳考核次数", "骑行训练次数", "已参加骑行考核次数", "跑步训练次数", "已参加跑步考核次数", "讲义数量", "已退讲义数量", "退课次数")
EVIDENCE_FIELDS = ("服务订单", "服务协议", "付款流水", "会员卡明细", "预约记录", "到馆记录", "入班评估记录", "铁人三项测评记录", "铁人三项课签到", "集训课签到", "小班签到", "一对一确认", "综合训练记录", "综合考核记录", "游泳训练记录", "游泳考核记录", "骑行训练记录", "骑行考核记录", "跑步训练记录", "跑步考核记录", "器材领用记录", "铁人三项装备领用记录", "运动护具领用记录", "讲义记录", "铁人三项装备归还记录", "运动护具归还记录", "退课记录", "铁人三项赛事报名记录", "铁人三项赛事活动确认", "停课申请", "停课确认", "转班申请", "转班确认", "复课记录", "停课期间签到", "退费方案", "退款流水", "沟通记录", "收费明细", "平台规则", "押金凭证", "课程表", "门店通知", "请假记录", "补课记录")
NEG_WORDS = ("没有", "未", "无", "缺", "否", "不", "待", "未知")
ALIASES = {
    "机构": ("铁人三项培训机构", "铁人三项俱乐部", "铁三俱乐部", "铁人三项训练基地", "铁人三项训练营", "培训中心", "门店", "平台", "商家", "服务商"),
    "订单号": ("会员卡号", "课程订单号", "合同编号"),
    "服务类型": ("课程类型", "培训类型", "项目名称", "服务项目"),
    "订单状态": ("会员卡状态", "课程进度", "服务进度"),
    "卡类型": ("会员卡类型", "课程卡类型", "套餐类型"),
    "退订原因": ("退费原因", "取消原因", "争议原因"),
    "退费规则": ("课程退费条款", "会员卡退费条款", "退卡条款", "退款条款原文", "退费规则（原文）"),
    "页面退货规则": ("退款规则原文", "页面退费规则"),
    "已付款": ("累计付款", "累计已付款", "实付金额", "已付款（累计）"),
    "已退款": ("退款金额", "已退课程费"),
    "机构扣款": ("机构主张扣款", "商家扣款", "场馆扣款"),
    "规则扣款": ("约定扣款", "合同应扣", "规则约定扣款"),
    "页面显示应退": ("页面应退", "退款页面金额"),
    "定金已付": ("课程定金", "已付定金", "订金已付", "预付款"),
    "卡面金额": ("会员卡金额", "课程卡面值"),
    "卡余额": ("会员卡余额", "次卡余额"),
    "已用次数": ("已消费次数", "已使用次数", "已完成次数", "已上课次数"),
    "剩余次数": ("剩余课程次数", "剩余课时"),
    "计费数量": ("计价数量", "购买次数", "套餐次数", "总课时"),
    "计费单位": ("计价单位", "收费单位"),
    "计费单价": ("单次价格", "课时单价", "单价"),
    "入会费": ("入籍费", "注册费"),
    "铁人三项测评费": ("铁人三项测评费", "铁三测评费", "入班测试费", "水平测试费", "测评费", "试听测评费", "铁人三项能力测评费", "铁人三项技能测试费"),
    "铁人三项课费": ("铁人三项课程费", "铁人三项课费", "铁人三项费", "铁人三项培训费", "铁三课费", "铁三培训费", "铁人三项游泳课费", "铁人三项骑行课费", "铁人三项跑步课费", "游泳课费", "骑行课费", "跑步课费", "初级铁人三项课费", "进阶铁人三项课费", "少儿铁人三项课费", "成人铁人三项课费", "亲子铁人三项课费", "铁人三项基础课费"),
    "集训课费": ("集训课程费", "铁人三项集训费", "集训费"),
    "小班课费": ("小班培训费", "精品课费"),
    "一对一费": ("一对一课费", "一对一课程费"),
    "讲义费": ("讲义费", "讲义款", "课本费", "讲义费", "铁人三项讲义费"),
    "运动护具使用费": ("运动护具使用费", "护具使用费", "运动护具费", "铁人三项护具费", "铁人三项运动护具费", "护膝使用费", "护腕使用费", "护肘使用费"),
    "器材使用费": ("器材使用费", "器材费", "铁人三项器材费", "铁三器材费", "自行车使用费", "骑行台使用费", "泳池器材费", "跑步装备使用费", "器材租赁费", "租装备费", "器材包费", "铁人三项耗材费", "铁三耗材费"),
    "停课费": ("停课费", "冻结费"),
    "转班费": ("转班费", "转组费", "转培训班费"),
    "补差价": ("升级补差价", "转课补差价", "以旧换新补差价"),
    "预约爽约费": ("爽约费", "缺席扣款", "未到馆扣款"),
    "迟到费": ("迟到扣款", "超时等待费"),
    "取消手续费": ("取消费", "退订手续费"),
    "升级费": ("课程升级费", "升卡费"),
    "押金": ("会员卡押金", "课程押金", "铁人三项装备押金", "运动护具押金"),
    "铁人三项装备押金": ("铁人三项装备押金", "铁人三项装备保证金", "铁人三项装备借用押金", "铁人三项装备租赁押金", "铁三装备押金", "铁人三项押金", "自行车押金", "骑行装备押金", "骑行装备租赁押金", "游泳装备押金", "跑步装备押金", "铁人三项自行车押金", "铁人三项租赁押金", "租装备押金"),
    "铁人三项馆使用费": ("铁人三项馆使用费", "铁人三项俱乐部使用费", "铁人三项训练基地使用费", "铁三训练场使用费", "场地使用费", "场地费", "铁人三项场使用费", "泳池使用费", "骑行场地使用费", "田径场使用费", "综合训练场使用费", "室内场地费"),
    "器材维护费": ("器材维护费", "器材维护服务费", "铁人三项装备维护费", "铁人三项维护费", "自行车维护费", "骑行装备维护费", "器材保管费"),
    "讲义补差价": ("讲义补差价", "退课手续费", "讲义退课手续费", "讲义退课服务费"),
    "平台服务费": ("平台费", "渠道费", "技术服务费"),
    "停课期间到课次数": ("停课到课次数", "冻结期间上课次数"),
    "停课天数": ("申请停课天数", "冻结天数"),
    "实际停课天数": ("实际冻结天数", "实际停课天数"),
    "延期天数": ("顺延天数", "有效期延长天数"),
    "请假次数": ("请假扣次", "请假次数"),
    "补课次数": ("补课安排次数", "补课次数"),
    "综合训练次数": ("综合训练次数", "铁人三项综合训练次数", "铁人三项训练次数", "铁三综合训练次数", "课堂综合训练次数", "综合训练课时"),
    "已参加综合考核次数": ("已参加综合考核次数", "已参加铁人三项综合考核次数", "课堂已参加考核次数", "课堂已参加综合考核次数", "综合考核参加次数", "已参加综合测评次数"),
    "游泳训练次数": ("游泳训练次数", "铁人三项游泳训练次数", "铁三游泳训练次数", "游泳训练课时"),
    "已参加游泳考核次数": ("已参加游泳考核次数", "铁人三项游泳考核次数", "游泳考核参加次数", "已参加游泳测评次数"),
    "游泳训练记录": ("游泳训练记录", "铁人三项游泳训练记录", "铁三游泳训练确认", "游泳训练签到"),
    "游泳考核记录": ("游泳考核记录", "铁人三项游泳考核记录", "游泳考核确认", "游泳测评记录"),
    "讲义数量": ("讲义数量", "讲义份数", "课本数量", "讲义份数"),
    "已退讲义数量": ("已退未拆封讲义数量", "退回讲义数量", "已退讲义数量"),
    "退课次数": ("讲义退课次数", "退课次数"),
    "会员卡明细": ("次卡明细", "期限卡明细", "课程卡明细"),
    "入班评估记录": ("入班评估", "能力评估记录"),
    "铁人三项测评记录": ("铁人三项测评", "铁三测评", "水平测试记录", "测评记录", "铁人三项能力测评记录"),
    "铁人三项课签到": ("铁人三项出勤", "铁人三项课程签到", "铁三签到", "少儿铁人三项签到", "成人铁人三项签到"),
    "集训课签到": ("集训出勤", "铁人三项集训签到", "集训课程签到"),
    "小班签到": ("小班出勤", "小班课记录"),
    "一对一确认": ("一对一预约确认", "一对一服务记录"),
    "综合训练记录": ("综合训练记录", "铁人三项综合训练记录", "铁三综合训练确认", "综合训练签到"),
    "综合考核记录": ("综合考核记录", "铁人三项综合考核记录", "铁人三项考核单", "综合考核确认", "综合测评记录"),
    "停课申请": ("停课申请记录", "冻结申请"),
    "停课确认": ("停课确认记录", "冻结确认"),
    "转班申请": ("转班申请记录", "转组申请"),
    "转班确认": ("转班确认记录", "转组确认"),
    "停课期间签到": ("冻结期间出勤", "停课期间出勤记录"),
    "器材领用记录": ("器材领用记录", "器材领用协议", "器材领用合同", "器材领用单", "器材包领取单", "铁人三项器材领取单", "铁人三项器材领用记录", "器材借用单", "铁人三项装备领取记录"),
    "铁人三项装备领用记录": ("铁人三项装备领用记录", "铁人三项装备领用单", "铁人三项借用单", "铁三装备领用记录", "铁人三项装备借用单", "铁人三项装备租赁记录", "铁人三项领用记录", "铁人三项领用单", "自行车领用记录", "骑行装备领用记录", "租装备记录"),
    "运动护具领用记录": ("运动护具领用记录", "运动护具领用单", "运动护具借用单", "铁人三项运动护具领用记录"),
    "铁人三项装备归还记录": ("铁人三项装备归还单", "铁人三项装备归还记录", "铁人三项装备退回记录", "铁人三项装备租赁归还记录", "铁人三项归还记录", "铁人三项归还单", "铁三装备归还记录", "自行车归还记录", "骑行装备归还记录", "租装备归还记录"),
    "运动护具归还记录": ("运动护具归还单", "运动护具归还记录", "运动护具退回记录", "铁人三项运动护具归还记录"),
    "讲义记录": ("讲义记录", "讲义订单", "讲义领取单", "课本领取记录"),
    "退课记录": ("讲义退课记录", "退课申请单", "讲义退回单"),
    "铁人三项赛事报名记录": ("铁人三项赛事报名记录", "铁三赛事报名记录", "铁人三项赛事确认", "铁人三项赛事缴费记录", "比赛报名记录"),
    "铁人三项赛事活动确认": ("铁人三项赛事活动记录", "铁人三项赛事确认", "铁三赛事活动确认", "比赛确认", "活动确认"),
    "押金凭证": ("押金收据", "押金退还记录"),
    "门店通知": ("闭店通知", "搬迁通知", "停业通知"),
    "服务协议": ("课程服务协议", "会员卡协议", "服务合同"),
    "收费明细": ("扣款明细", "收费清单"),
    "首次跑步考核日": ("首次铁人三项跑步考核日", "首次跑步测评日"),
    "首次跑步训练日": ("首次铁人三项跑步训练日", "首次铁三跑步训练日"),
    "首次骑行考核日": ("首次自行车考核日", "首次铁人三项骑行考核日", "首次骑行测评日"),
    "首次骑行训练日": ("首次自行车训练日", "首次铁人三项骑行训练日", "首次铁三骑行训练日"),
    "首次游泳考核日": ("首次铁人三项游泳考核日", "首次游泳测评日"),
    "首次游泳训练日": ("首次铁人三项游泳训练日", "首次铁三游泳训练日"),
    "首次综合考核日": ("首次铁人三项综合考核日", "首次综合测评日"),
    "首次综合训练日": ("首次铁人三项综合训练日", "首次铁三综合训练日"),
    "跑步考核记录": ("跑步考核记录", "铁人三项跑步考核记录", "跑步考核确认", "跑步测评记录"),
    "跑步训练记录": ("跑步训练记录", "铁人三项跑步训练记录", "铁三跑步训练确认", "跑步训练签到"),
    "骑行考核记录": ("骑行考核记录", "自行车考核记录", "铁人三项骑行考核记录", "骑行考核确认", "骑行测评记录"),
    "骑行训练记录": ("骑行训练记录", "自行车训练记录", "铁人三项骑行训练记录", "铁三骑行训练确认", "骑行训练签到"),
    "已参加跑步考核次数": ("已参加跑步考核次数", "铁人三项跑步考核次数", "跑步考核参加次数", "已参加跑步测评次数"),
    "跑步训练次数": ("跑步训练次数", "跑步训练课时", "铁人三项跑步训练次数", "铁三跑步训练次数"),
    "已参加骑行考核次数": ("已参加骑行考核次数", "自行车考核次数", "铁人三项骑行考核次数", "骑行考核参加次数", "已参加骑行测评次数"),
    "骑行训练次数": ("骑行训练次数", "自行车训练次数", "铁人三项骑行训练次数", "铁三骑行训练次数", "骑行训练课时"),
}

ALIASES = {name: tuple(dict.fromkeys(values)) for name, values in ALIASES.items()}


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
    if number is None and re.search(r"[零〇一二两三四五六七八九十百千万亿]", text):
        number = parse_money(value)
    return int(number) if number is not None and float(number).is_integer() else number


def parse_date(value):
    match = re.search(r"(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", str(value or "").strip())
    if not match:
        return None
    try:
        return datetime.date(*map(int, match.groups()))
    except ValueError:
        return None


def service_kind(value):
    text = norm(value)
    if any(word in text for word in ("混合", "组合", "综合")):
        return "铁人三项混合课程"
    if "游泳" in text:
        return "铁人三项游泳课"
    if "骑行" in text or "自行车" in text:
        return "铁人三项骑行课"
    if "跑步" in text or "田径" in text:
        return "铁人三项跑步课"
    if any(word in text for word in ("集训", "集训课")):
        return "铁人三项集训课程"
    if "一对一" in text:
        return "铁人三项一对一课程"
    if "小班" in text:
        return "铁人三项小班课"
    if "室内" in text:
        return "室内铁人三项课程"
    if any(word in text for word in ("铁人三项启蒙", "铁人三项体验", "铁人三项馆体验", "体验", "试课")):
        return "铁人三项体验课"
    if any(word in text for word in ("铁人三项馆", "铁人三项店", "铁人三项营地", "铁人三项基地", "铁人三项中心", "铁人三项俱乐部", "训练基地", "练习场")):
        return "铁人三项馆课程"
    if "少儿" in text or "儿童" in text or "青少年" in text or "亲子" in text:
        return "少儿铁人三项课"
    if "成人" in text:
        return "成人铁人三项课"
    return "其他铁人三项课程"


def card_kind(value):
    text = norm(value)
    for label, words in (("一对一包", ("一对一包", "一对一次卡")), ("期限卡", ("期限卡", "年卡", "月卡", "季卡", "有效期")),
                         ("次卡", ("次卡", "课时卡", "次数卡")), ("体验课", ("体验", "试课", "单次体验")),
                         ("家庭卡", ("家庭卡", "亲子卡", "亲子套餐"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def order_state(value):
    text = norm(value)
    for label, words in (("已取消", ("取消", "退订")), ("已退款/待核对", ("已退款", "退款完成")), ("已结束", ("已结束", "到期", "结课")),
                         ("已停课", ("停课", "停课", "冻结")), ("已转班", ("转班", "转组", "已转让")), ("已开卡", ("已开卡", "使用中", "生效")),
                         ("已预约/待开卡", ("预约", "待开卡", "未开卡"))):
        if any(word in text for word in words):
            return label
    return "未明确"


def reason_kind(value):
    text = norm(value)
    if any(word in text for word in ("收费", "扣款", "差价", "升级", "续卡", "押金")):
        return "收费争议/额外扣款"
    if any(word in text for word in ("爽约", "迟到", "改期", "预约取消", "取消")):
        return "预约取消/爽约"
    if any(word in text for word in ("教练", "老师", "更换", "转让", "转班")):
        return "教练变更/转班争议"
    if any(word in text for word in ("健康", "安全", "受伤", "疼痛", "不适")):
        return "健康或安全顾虑"
    if any(word in text for word in ("闭店", "停业", "跑路", "搬迁")):
        return "门店停业/搬迁"
    if any(word in text for word in ("退订", "退卡", "不要了", "退费")):
        return "取消退订/转班"
    return "未明确"


def rule_kind(value):
    text = norm(value)
    if "全退" in text or "全额退" in text:
        for label, words in (("未开卡全退", ("未开卡", "开卡前", "开卡前全退")), ("未使用全退", ("未使用", "未上课", "使用前"))):
            if any(word in text for word in words):
                return label
    for label, words in (("剩余次数退", ("剩余次数", "剩余课时", "按次退")), ("有效期卡按剩余天数退", ("剩余天数", "按天退", "有效期折算")),
                         ("停课期间不扣次", ("停课期间不扣", "冻结期间不扣", "停课不扣次")), ("请假不扣次", ("请假不扣次", "请假不扣课时", "请假顺延")),
                         ("提前取消免费退", ("提前取消", "开始前取消", "免费退")),
                         ("爽约扣款", ("爽约", "未到馆", "缺席扣")), ("转班手续费", ("转班手续费", "转组手续费", "转让手续费")),
                         ("按已发生费用结算", ("已发生费用", "实际费用", "已上课", "按进度")), ("门店停业余额退", ("闭店", "停业", "搬迁退")),
                         ("协商扣款", ("协商", "扣款", "违约金", "手续费"))):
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


def evidence_state(value):
    text = norm(value)
    if not text or text in ("不适用", "无需"):
        return None
    return False if text.startswith("待") or any(word in text for word in NEG_WORDS) else True


def empty_result():
    return {"结论": "待补正", "服务类型": "未明确", "卡类型": "未明确", "订单状态": "未明确", "退订原因": "未明确", "退费规则": "未明确", "适用规则": [],
            "待补正": [], "重大问题": [], "风险": [], "日期": {}, "金额": {}, "费用": {}, "证据": {}}


def money(value):
    return "未填" if value is None else "¥%.2f" % value


def mask_order(value):
    text = str(value or "").strip()
    if not text:
        return "（未填）"
    return text[:2] + "***" + text[-3:] if len(text) > 6 else text[:1] + "***" + text[-1:]


def analyze(fields, base_date):
    result = empty_result()
    invalid = []
    for name in CORE_FIELDS:
        if not filled(get_text(fields, name)):
            result["待补正"].append(name)
    if result["待补正"]:
        return result
    result["服务类型"] = service_kind(get_text(fields, "服务类型"))
    result["卡类型"] = card_kind(get_text(fields, "卡类型"))
    result["订单状态"] = order_state(get_text(fields, "订单状态"))
    result["退订原因"] = reason_kind(get_text(fields, "退订原因"))
    rule_text = get_text(fields, "退费规则") or get_text(fields, "页面退货规则")
    result["退费规则"] = rule_kind(rule_text)
    result["适用规则"] = rule_kinds(rule_text)
    rules = result["适用规则"]
    amounts = {}
    for name in ("已付款", "已退款", "定金已付", "机构扣款", "规则扣款", "页面显示应退", "卡面金额", "卡余额", "计费单价") + COST_FIELDS + EXTRA_COSTS:
        raw, value = get_text(fields, name), None
        uncertain = any(word in norm(raw) for word in ("未知", "待定"))
        if raw and not uncertain:
            value = parse_money(raw)
            if value is None or value < 0:
                invalid.append(name)
        amounts[name] = None if uncertain else value
    counts = {}
    for name in COUNT_FIELDS:
        raw = get_text(fields, name)
        uncertain = any(word in norm(raw) for word in ("未知", "待定", "待核对"))
        value = parse_count(raw) if raw else None
        if raw and not uncertain and (value is None or value < 0):
            invalid.append(name)
        if raw and not uncertain and value is not None and name in ("计费数量", "已用次数", "剩余次数", "赠送次数", "停课期间到课次数", "综合训练次数", "已参加综合考核次数", "游泳训练次数", "已参加游泳考核次数", "骑行训练次数", "已参加骑行考核次数", "跑步训练次数", "已参加跑步考核次数", "讲义数量", "已退讲义数量") and not float(value).is_integer():
            invalid.append(name)
        counts[name] = None if uncertain else value
    dates = {}
    for name in DATE_FIELDS:
        raw = get_text(fields, name)
        value = parse_date(raw) if raw else None
        if raw and value is None:
            invalid.append(name)
        dates[name] = value
    if invalid:
        result["待补正"] = sorted(set(result["待补正"] + invalid))
        return result
    if amounts["已付款"] is None or amounts["已付款"] <= 0:
        result["待补正"].append("已付款需为正数")
        return result
    paid, refunded, claimed = amounts["已付款"], amounts["已退款"] or 0.0, amounts["机构扣款"]
    unreturned = round(paid - refunded, 2)
    pending = max(0.0, round(unreturned - claimed, 2)) if claimed is not None else None
    rule_gap = max(0.0, round(claimed - amounts["规则扣款"], 2)) if claimed is not None and amounts["规则扣款"] is not None else None
    display_gap = max(0.0, round(pending - amounts["页面显示应退"], 2)) if pending is not None and amounts["页面显示应退"] is not None else None
    quantity, used, remaining = counts["计费数量"], counts["已用次数"], counts["剩余次数"]
    count_gap = abs(round(quantity - used - remaining, 2)) if all(value is not None for value in (quantity, used, remaining)) else None
    estimate = round(quantity * amounts["计费单价"], 2) if quantity is not None and amounts["计费单价"] is not None else None
    frozen, actual_frozen, extended = counts["停课天数"], counts["实际停课天数"], counts["延期天数"]
    freeze_gap = abs(round(frozen - actual_frozen, 2)) if frozen is not None and actual_frozen is not None else None
    extension_gap = abs(round(extended - actual_frozen, 2)) if extended is not None and actual_frozen is not None else None
    equipment_count, returned_equipment = counts["讲义数量"], counts["已退讲义数量"]
    equipment_outstanding = max(0, round(equipment_count - returned_equipment, 2)) if equipment_count is not None and returned_equipment is not None else None
    works_count, delivered_works = counts["综合训练次数"], counts["已参加综合考核次数"]
    works_outstanding = max(0, round(works_count - delivered_works, 2)) if works_count is not None and delivered_works is not None else None
    shooting_count, shooting_assessed = counts["游泳训练次数"], counts["已参加游泳考核次数"]
    shooting_outstanding = max(0, round(shooting_count - shooting_assessed, 2)) if shooting_count is not None and shooting_assessed is not None else None
    cycling_count, cycling_assessed = counts["骑行训练次数"], counts["已参加骑行考核次数"]
    cycling_outstanding = max(0, round(cycling_count - cycling_assessed, 2)) if cycling_count is not None and cycling_assessed is not None else None
    running_count, running_assessed = counts["跑步训练次数"], counts["已参加跑步考核次数"]
    running_outstanding = max(0, round(running_count - running_assessed, 2)) if running_count is not None and running_assessed is not None else None
    original_days = (dates["到期日"] - dates["开卡日"]).days + 1 if dates["到期日"] and dates["开卡日"] else None
    remaining_days = max(0, min(original_days, (dates["到期日"] - base_date).days + 1)) if original_days and dates["到期日"] else None
    day_reference = round(paid / original_days * remaining_days, 2) if result["卡类型"] == "期限卡" and original_days and remaining_days is not None else None
    cost_total = round(sum(amounts[name] or 0.0 for name in COST_FIELDS), 2)
    result["金额"] = {"已付款": paid, "已退款": amounts["已退款"], "现金未退": unreturned, "定金已付": amounts["定金已付"], "机构扣款": claimed,
                      "规则扣款": amounts["规则扣款"], "按机构方案尚待退": pending, "页面显示应退": amounts["页面显示应退"],
                      "卡面金额": amounts["卡面金额"], "卡余额": amounts["卡余额"], "规则扣款差额": rule_gap,
                      "页面应退差额": display_gap, "扣款超费用参考": max(0.0, round(claimed - cost_total, 2)) if claimed is not None else None}
    result["费用"] = {name: amounts[name] for name in COST_FIELDS + EXTRA_COSTS}
    result["费用"].update({"八项费用参考合计": cost_total, "报价测算": estimate, "计费数量": quantity, "计费单价": amounts["计费单价"],
                           "已用次数": used, "剩余次数": remaining, "赠送次数": counts["赠送次数"], "次数差额": count_gap,
                           "停课期间到课次数": counts["停课期间到课次数"], "停课天数": frozen, "实际停课天数": actual_frozen,
                           "停课天数差额": freeze_gap, "延期天数": extended, "延期天数差额": extension_gap,
                           "请假次数": counts["请假次数"], "补课次数": counts["补课次数"],
                           "综合训练次数": works_count, "已参加综合考核次数": delivered_works, "未参加考核次数": works_outstanding,
                           "游泳训练次数": shooting_count, "已参加游泳考核次数": shooting_assessed, "未参加游泳考核次数": shooting_outstanding,
                           "骑行训练次数": cycling_count, "已参加骑行考核次数": cycling_assessed, "未参加骑行考核次数": cycling_outstanding,
                           "跑步训练次数": running_count, "已参加跑步考核次数": running_assessed, "未参加跑步考核次数": running_outstanding,
                           "讲义数量": equipment_count, "已退讲义数量": returned_equipment, "未退讲义数量": equipment_outstanding, "退课次数": counts["退课次数"],
                           "原始有效天数": original_days, "基准日剩余天数": remaining_days, "剩余天数金额参考": day_reference})
    result["日期"] = {name: value.isoformat() if value else None for name, value in dates.items()}
    major, risks = result["重大问题"], result["风险"]
    if unreturned < 0:
        major.append("已退款超过累计已付款 %.2f 元，需核对付款与退款口径" % -unreturned)
    if claimed is not None and claimed > unreturned:
        major.append("机构扣款超过现金未退 %.2f 元" % round(claimed - unreturned, 2))
    if rule_gap:
        major.append("机构扣款超过规则约定扣款 %.2f 元" % rule_gap)
    if dates["承诺退款日"] and base_date > dates["承诺退款日"] and pending is not None and pending > 0:
        major.append("超过承诺退款日期仍有未处理现金余额 %.2f 元" % pending)
    if display_gap:
        risks.append("页面显示应退低于按机构方案核算余额 %.2f 元" % display_gap)
    cost_over = result["金额"]["扣款超费用参考"]
    if cost_over:
        risks.append("机构扣款高于已填八项费用参考 %.2f 元" % cost_over)
    if count_gap:
        risks.append("次数台账与计费次数相差 %g 次，需核对赠送、冻结、有效期和转班" % count_gap)
    if freeze_gap:
        risks.append("填报停课天数与实际停课天数相差 %g 天" % freeze_gap)
    if extension_gap:
        risks.append("填报延期天数与实际停课天数相差 %g 天，需核对有效期顺延" % extension_gap)
    if equipment_outstanding:
        risks.append("尚有 %g 份讲义未退回，需核对讲义领取、未拆封退回、退课申请和讲义费用" % equipment_outstanding)
    if equipment_count and returned_equipment is None:
        risks.append("已填讲义数量但未填已退讲义数量，不能据此推定讲义已退回")
    if equipment_outstanding and not dates["讲义领取日"]:
        risks.append("尚有讲义未退回但未填讲义领取日，需核对领取与退课事实")
    if dates["器材领用日"] and not amounts["器材使用费"] and not amounts["铁人三项装备押金"]:
        risks.append("已填器材领用日但无器材使用费或铁人三项装备押金，需核对交易与套餐归属")
    if dates["铁人三项装备归还日"] and not dates["铁人三项装备领用日"]:
        risks.append("已填铁人三项装备归还日但无铁人三项装备领用日，需核对归还标的和来源")
    if dates["运动护具归还日"] and not dates["运动护具领用日"]:
        risks.append("已填运动护具归还日但无运动护具领用日，需核对护具标识、归还标的和来源")
    if works_outstanding:
        risks.append("尚有 %g 次考核未参加，需核对训练完成、考核确认、参与记录与课程费用" % works_outstanding)
    if shooting_outstanding:
        risks.append("尚有 %g 次游泳考核未参加，需核对游泳训练、考核确认、参与记录与课程费用" % shooting_outstanding)
    if shooting_count and shooting_assessed is None:
        risks.append("已填游泳训练次数但未填已参加游泳考核次数，不能据此推定已参加游泳考核")
    if shooting_assessed is not None and shooting_count is not None and shooting_assessed > shooting_count:
        major.append("已参加游泳考核次数超过游泳训练次数，需核对训练台账与参加记录")
    if shooting_outstanding and not dates["首次游泳训练日"]:
        risks.append("尚有游泳考核未参加但未填首次游泳训练日，需核对游泳训练与考核事实")
    if counts["游泳训练次数"] and not dates["首次游泳训练日"]:
        risks.append("已填游泳训练次数但无首次游泳训练日，需核对游泳训练与课程计次边界")
    if counts["已参加游泳考核次数"] and not dates["首次游泳考核日"]:
        risks.append("已填已参加游泳考核次数但无首次游泳考核日，需核对游泳考核签到与课程计次边界")
    if dates["首次游泳考核日"] and not dates["首次游泳训练日"]:
        risks.append("已填首次游泳考核日但无首次游泳训练日，需核对该次考核来源或历史综合训练记录")
    if cycling_outstanding:
        risks.append("尚有 %g 次骑行考核未参加，需核对骑行训练、考核确认、参与记录与课程费用" % cycling_outstanding)
    if running_outstanding:
        risks.append("尚有 %g 次跑步考核未参加，需核对跑步训练、考核确认、参与记录与课程费用" % running_outstanding)
    for label, trained, assessed, first_training, first_assessed, training_record, assessed_record in (
        ("游泳", shooting_count, shooting_assessed, "首次游泳训练日", "首次游泳考核日", "游泳训练记录", "游泳考核记录"),
        ("骑行", cycling_count, cycling_assessed, "首次骑行训练日", "首次骑行考核日", "骑行训练记录", "骑行考核记录"),
        ("跑步", running_count, running_assessed, "首次跑步训练日", "首次跑步考核日", "跑步训练记录", "跑步考核记录"),
    ):
        if trained and assessed is None:
            risks.append("已填%s训练次数但未填已参加%s考核次数，不能据此推定已参加%s考核" % (label, label, label))
        if assessed is not None and trained is not None and assessed > trained:
            major.append("已参加%s考核次数超过%s训练次数，需核对训练台账与参加记录" % (label, label))
        if (trained or 0) - (assessed or 0) > 0 and not dates[first_training]:
            risks.append("尚有%s考核未参加但未填%s，需核对%s训练与考核事实" % (label, first_training, label))
        if trained and not dates[first_training]:
            risks.append("已填%s训练次数但无%s，需核对%s训练与课程计次边界" % (label, first_training, label))
        if assessed and not dates[first_assessed]:
            risks.append("已填已参加%s考核次数但无%s，需核对%s考核签到与课程计次边界" % (label, first_assessed, label))
        if dates[first_assessed] and not dates[first_training]:
            risks.append("已填%s但无%s，需核对该次考核来源或历史训练记录" % (first_assessed, first_training))
        if dates[first_assessed] and dates[first_training] and dates[first_assessed] < dates[first_training]:
            major.append("日期矛盾：%s早于%s" % (first_assessed, first_training))
    if (works_count or delivered_works or shooting_count or shooting_assessed or cycling_count or cycling_assessed or running_count or running_assessed):
        risks.append("综合训练、游泳训练、骑行训练与跑步训练分别计数和取证，任一分项不推定其他分项，不把一次综合训练自动拆成三个分项次数，不重复计入课程次数，不自动调整退款")
    if works_count and delivered_works is None:
        risks.append("已填综合训练次数但未填已参加综合考核次数，不能据此推定已参加考核")
    if delivered_works is not None and works_count is not None and delivered_works > works_count:
        major.append("已参加综合考核次数超过综合训练次数，需核对训练台账与参加记录")
    if works_outstanding and not dates["首次综合训练日"]:
        risks.append("尚有考核未参加但未填首次综合训练日，需核对训练与考核事实")
    if amounts["讲义费"] and not dates["讲义领取日"]:
        risks.append("已填讲义费但未填讲义领取日，需核对未领取、已领取及合同拆分状态")
    if amounts["铁人三项装备押金"] and not dates["铁人三项装备领用日"]:
        risks.append("已填铁人三项装备押金但无铁人三项装备领用日，需核对铁人三项装备领用、归还和押金扣除记录")
    if amounts["运动护具使用费"] and not dates["运动护具领用日"]:
        risks.append("已填运动护具使用费但无运动护具领用日，需核对运动护具领用、归还和费用截止日")
    if amounts["器材使用费"] and not dates["器材领用日"]:
        risks.append("已填器材使用费但未填器材领用日，需核对领用、实际使用与费用截止日；铁人三项器材不推定已使用或必须退回")
    if counts["退课次数"] and not dates["退课申请日"]:
        risks.append("已填退课次数但无退课申请日，需核对退课记录与收费")
    if counts["综合训练次数"] and not dates["首次综合训练日"]:
        risks.append("已填综合训练次数但无首次综合训练日，需核对课堂训练与课程计次边界")
    if counts["已参加综合考核次数"] and not dates["首次综合考核日"]:
        risks.append("已填已参加综合考核次数但无首次综合考核日，需核对考核签到与课程计次边界")
    if dates["首次综合考核日"] and not dates["首次综合训练日"]:
        risks.append("已填首次综合考核日但无首次综合训练日，需核对该次考核来源或历史综合训练记录")
    if dates["首次游泳考核日"] and dates["首次游泳训练日"] and dates["首次游泳考核日"] < dates["首次游泳训练日"]:
        major.append("日期矛盾：首次游泳考核日早于首次游泳训练日")
    if original_days is not None and original_days <= 0:
        major.append("到期日不晚于开卡日，需核对会员卡有效口径")
    if amounts["定金已付"]:
        risks.append("定金属于累计已付款的组成部分，不额外加计")
    if amounts["卡余额"]:
        risks.append("卡余额不直接加计现金，需另按会员卡明细核对退卡或结转规则")
    if counts["赠送次数"]:
        risks.append("赠送次数不自动折算现金，需核对套餐与有效期")
    if works_count or delivered_works:
        risks.append("综合训练次数与已参加综合考核次数分别核对，不重复计入课程次数，不自动调整退款；器材使用、铁人三项装备与运动护具归还分别处理")
    for name in EXTRA_COSTS:
        if amounts[name]:
            risks.append("已填%s，需核对收费依据、实际服务、授权与扣款路径" % name)
    for name, date_name in (("铁人三项课费", "首次铁人三项课日"), ("集训课费", "首次集训课日"), ("小班课费", "首次小班课日"), ("一对一费", "首次一对一课日"),
                            ("铁人三项测评费", "铁人三项测评日"), ("讲义费", "讲义领取日"), ("器材使用费", "器材领用日"), ("运动护具使用费", "运动护具领用日"), ("停课费", "停课生效日"), ("转班费", "转班生效日"),
                            ("讲义补差价", "退课申请日"), ("预约爽约费", "预约日"), ("迟到费", "预约日")):
        if amounts[name] and not dates[date_name]:
            risks.append("已填%s但无%s，需核对实际发生与套餐归属" % (name, date_name))
    if amounts["预约爽约费"] and not dates["预约日"]:
        major.append("已填预约爽约费但无预约日，需核对是否实际缺席及收费授权")
    class_dates = [dates[name] for name in CLASS_DATES if dates[name]]
    used_service = bool(class_dates) or bool(dates["铁人三项测评日"]) or (used or 0) > 0
    if counts["请假次数"] or counts["补课次数"]:
        risks.append("请假次数与补课次数分别核对，不相互抵销，也不自动调整计费次数")
    stages = {
        "未开卡全退": (bool(dates["开卡日"]) or used_service, "未开卡全退遇已开卡、已评估测评、已到课或已用次数，需拆分入会、测评、课程与未发生服务"),
        "未使用全退": (used_service or (remaining is not None and remaining < (quantity or 0)), "未使用全退遇已评估测评、已到课、已用次数或剩余次数减少，需核对实际使用"),
        "剩余次数退": (remaining is None, "剩余次数退缺少可核对的剩余次数，需补充会员卡明细"),
        "有效期卡按剩余天数退": (result["卡类型"] != "期限卡" or original_days is None, "有效期卡按剩余天数退需核对期限卡类型、开卡日、到期日和基准日"),
        "停课期间不扣次": ((counts["停课期间到课次数"] or 0) > 0, "停课期间不扣次规则与已填停课期间到课次数存在冲突，需核对签到和冻结生效区间"),
        "请假不扣次": (False, "请假不扣次需核对请假申请、审批、补课安排与会员卡次数流水"),
        "提前取消免费退": (False, "提前取消免费退需核对取消时点、预约开始时间、改期与爽约规则"),
        "爽约扣款": (False, "爽约扣款需核对预约、提醒通知、签到和实际服务"),
        "转班手续费": (False, "转班手续费需核对转班申请、确认、新班级与套餐归属"),
        "门店停业余额退": (False, "门店停业余额退需核对闭店或搬迁通知、未使用服务与退费方案"),
    }
    for applicable_rule in rules:
        if applicable_rule in stages:
            conflict, message = stages[applicable_rule]
            if conflict and applicable_rule not in ("剩余次数退", "有效期卡按剩余天数退"):
                major.append(message)
            elif conflict or any(dates.values()):
                risks.append(message)
        elif applicable_rule == "需核对原文":
            risks.append("退费规则需有完整原文，遇已发生服务只拆分，不直接推定全退或全扣")
    if "提前取消免费退" in rules and any(amounts[name] for name in ("取消手续费", "预约爽约费", "迟到费")) and not used_service:
        major.append("提前取消免费退规则与已填取消手续费、预约爽约费或迟到费存在冲突，需核对取消时点和收费授权")
    if "停课期间不扣次" in rules and dates["停课生效日"] and dates["复课日"]:
        for name in CLASS_DATES:
            if dates[name] and dates["停课生效日"] <= dates[name] <= dates["复课日"]:
                major.append("停课期间不扣次规则与%s落在停课区间存在冲突，需核对实际签到" % name)
    if amounts["转班费"] and not dates["转班生效日"]:
        risks.append("已填转班费但无转班生效日，需核对转让事实和授权")
    if dates["开卡日"] and dates["到期日"] and actual_frozen and not dates["停课生效日"]:
        risks.append("已填实际停课天数但无停课生效日，无法核对冻结区间")
    for before, after in (("下单日", "预约日"), ("预约日", "入班评估日"), ("预约日", "开卡日"),
                          ("开卡日", "首次铁人三项课日"), ("开卡日", "首次集训课日"), ("开卡日", "首次小班课日"), ("开卡日", "首次一对一课日"),
                          ("铁人三项装备领用日", "铁人三项装备归还日"), ("运动护具领用日", "运动护具归还日"),
                          ("首次综合训练日", "首次综合考核日"),
                          ("停课申请日", "停课生效日"), ("停课生效日", "复课日"), ("转班申请日", "转班生效日")):
        if dates[before] and dates[after] and dates[after] < dates[before]:
            major.append("日期矛盾：%s早于%s" % (after, before))
    if dates["开卡日"] and dates["到期日"] and dates["开卡日"] > dates["到期日"]:
        major.append("日期矛盾：到期日早于开卡日")
    if result["退订原因"] == "健康或安全顾虑":
        risks.append("健康或安全顾虑只核对预约、评估测评、课程、停课、转班和就医事实，不自行诊断、归责或提供铁人三项训练建议；出现溺水、呛水、骑行碰撞、跌倒、扭伤、关节损伤、中暑、心脏不适、人身伤害、现场冲突或其他紧急危险信号时立即停止活动并联系现场工作人员或急救帮助")
    evidence = {name: evidence_state(get_text(fields, name)) for name in EVIDENCE_FIELDS}
    result["证据"] = evidence
    required = ["服务订单", "服务协议", "付款流水", "会员卡明细"]
    if unreturned > 0:
        required.append("退费方案")
    if refunded > 0:
        required.append("退款流水")
    for node_name, evidence_name in (("预约日", "预约记录"), ("开卡日", "到馆记录"), ("入班评估日", "入班评估记录"),
                                     ("铁人三项测评日", "铁人三项测评记录"), ("首次铁人三项课日", "铁人三项课签到"), ("首次集训课日", "集训课签到"),
                                     ("首次小班课日", "小班签到"), ("首次一对一课日", "一对一确认"), ("首次综合训练日", "综合训练记录"), ("首次综合考核日", "综合考核记录"), ("首次游泳训练日", "游泳训练记录"), ("首次游泳考核日", "游泳考核记录"), ("首次骑行训练日", "骑行训练记录"), ("首次骑行考核日", "骑行考核记录"), ("首次跑步训练日", "跑步训练记录"), ("首次跑步考核日", "跑步考核记录"), ("器材领用日", "器材领用记录"), ("铁人三项装备领用日", "铁人三项装备领用记录"), ("运动护具领用日", "运动护具领用记录"), ("铁人三项装备归还日", "铁人三项装备归还记录"), ("运动护具归还日", "运动护具归还记录"), ("讲义领取日", "讲义记录"), ("退课申请日", "退课记录"), ("铁人三项赛事活动日", "铁人三项赛事报名记录"), ("铁人三项赛事活动日", "铁人三项赛事活动确认"),
                                     ("停课申请日", "停课申请"), ("停课生效日", "停课确认"),
                                     ("转班申请日", "转班申请"), ("转班生效日", "转班确认"), ("复课日", "复课记录")):
        if dates[node_name]:
            required.append(evidence_name)
    if amounts["入会费"] or dates["入班评估日"]:
        required.append("入班评估记录")
    if amounts["铁人三项测评费"] or dates["铁人三项测评日"]:
        required.append("铁人三项测评记录")
    if amounts["铁人三项装备押金"]:
        required.append("押金凭证")
    if counts["请假次数"]:
        required.append("请假记录")
    if counts["补课次数"]:
        required.append("补课记录")
    if counts["综合训练次数"] or dates["首次综合训练日"]:
        required.append("综合训练记录")
    if counts["已参加综合考核次数"] or dates["首次综合考核日"]:
        required.append("综合考核记录")
    if counts["游泳训练次数"] or dates["首次游泳训练日"]:
        required.append("游泳训练记录")
    if counts["已参加游泳考核次数"] or dates["首次游泳考核日"]:
        required.append("游泳考核记录")
    if counts["骑行训练次数"] or dates["首次骑行训练日"]:
        required.append("骑行训练记录")
    if counts["已参加骑行考核次数"] or dates["首次骑行考核日"]:
        required.append("骑行考核记录")
    if counts["跑步训练次数"] or dates["首次跑步训练日"]:
        required.append("跑步训练记录")
    if counts["已参加跑步考核次数"] or dates["首次跑步考核日"]:
        required.append("跑步考核记录")
    if amounts["讲义费"] or equipment_count:
        required.append("讲义记录")
    if amounts["铁人三项装备押金"]:
        required.append("铁人三项装备领用记录")
    if amounts["器材使用费"]:
        required.append("器材领用记录")
    if amounts["运动护具使用费"] or dates["运动护具领用日"]:
        required.append("运动护具领用记录")
    if dates["运动护具归还日"]:
        required.append("运动护具归还记录")
    if amounts["讲义补差价"] or counts["退课次数"]:
        required.append("退课记录")
    if equipment_outstanding:
        required.append("讲义记录")
    if dates["器材领用日"]:
        required.append("器材领用记录")
    if dates["铁人三项装备归还日"]:
        required.append("铁人三项装备归还记录")
    if dates["铁人三项装备领用日"]:
        required.append("铁人三项装备领用记录")
    if count_gap or freeze_gap or extension_gap or (counts["停课期间到课次数"] or 0) > 0:
        required.append("停课期间签到")
    if claimed is not None:
        required.append("收费明细")
    if any(amounts[name] for name in EXTRA_COSTS):
        required.append("平台规则")
    if result["退订原因"] == "门店停业/搬迁":
        required.append("门店通知")
    if result["退订原因"] != "未明确":
        required.append("沟通记录")
    if result["卡类型"] == "期限卡" and dates["到期日"]:
        required.append("课程表")
    missing = list(dict.fromkeys([name for name in required if evidence.get(name) is not True] + [name for name, status in evidence.items() if status is False]))
    result["缺失证据"] = missing
    if missing:
        risks.append("关键证据缺失或状态待确认：%s" % "、".join(missing))
    result["重大异常"] = major
    result["结论"] = "不通过" if major else ("有风险" if risks or missing else "通过")
    return result


def render_report(result, fields, base_date):
    amounts, fees, dates = result["金额"], result["费用"], result["日期"]
    for name in ("已付款", "已退款", "现金未退", "定金已付", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退", "卡面金额", "卡余额", "规则扣款差额", "页面应退差额", "扣款超费用参考"):
        amounts.setdefault(name, None)
    for name in COST_FIELDS + EXTRA_COSTS + ("八项费用参考合计", "报价测算", "计费数量", "计费单价", "已用次数", "剩余次数", "赠送次数", "次数差额", "停课期间到课次数", "停课天数", "实际停课天数", "停课天数差额", "延期天数", "延期天数差额", "请假次数", "补课次数", "综合训练次数", "已参加综合考核次数", "未参加考核次数", "游泳训练次数", "已参加游泳考核次数", "未参加游泳考核次数", "骑行训练次数", "已参加骑行考核次数", "未参加骑行考核次数", "跑步训练次数", "已参加跑步考核次数", "未参加跑步考核次数", "讲义数量", "已退讲义数量", "未退讲义数量", "退课次数", "原始有效天数", "基准日剩余天数", "剩余天数金额参考"):
        fees.setdefault(name, None)
    for name in DATE_FIELDS:
        dates.setdefault(name, None)
    institution = get_text(fields, "机构") or "（未填机构）"
    rule_label = "；".join(result.get("适用规则") or [result["退费规则"]])
    lines = ["# 铁人三项课程退订退款核查报告", "", "报告基准日：%s" % base_date.isoformat(), "", "## 一、结论摘要", "",
             "- 综合结论：**%s**" % result["结论"], "- 服务类型：%s" % result["服务类型"], "- 卡类型：%s" % result["卡类型"], "- 订单状态：%s" % result["订单状态"],
             "- 退订原因：%s" % result["退订原因"], "- 退费规则：%s" % rule_label]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "按机构方案尚待退", "规则扣款", "页面显示应退"):
        lines.append("- %s：%s" % (label, money(amounts[label])))
    for label, value in (("规则约定扣款差额", amounts["规则扣款差额"]), ("页面应退差额", amounts["页面应退差额"]),
                         ("八项费用参考合计", fees["八项费用参考合计"]), ("报价测算", fees["报价测算"]), ("卡余额", amounts["卡余额"]),
                         ("原始有效天数", fees["原始有效天数"]), ("基准日剩余天数", fees["基准日剩余天数"]), ("剩余天数金额参考", fees["剩余天数金额参考"])):
        lines.append("- %s：%s" % (label, "未计算" if value is None else money(value) if label in ("规则约定扣款差额", "页面应退差额", "八项费用参考合计", "报价测算", "卡余额", "剩余天数金额参考") else "%g天" % value))
    for label, unit in (("次数差额", "次"), ("停课天数差额", "天"), ("延期天数差额", "天"), ("请假次数", "次"), ("补课次数", "次"), ("综合训练次数", "次"), ("已参加综合考核次数", "次"), ("未参加考核次数", "次"), ("游泳训练次数", "次"), ("已参加游泳考核次数", "次"), ("未参加游泳考核次数", "次"), ("骑行训练次数", "次"), ("已参加骑行考核次数", "次"), ("未参加骑行考核次数", "次"), ("跑步训练次数", "次"), ("已参加跑步考核次数", "次"), ("未参加跑步考核次数", "次"), ("讲义数量", "份"), ("已退讲义数量", "份"), ("未退讲义数量", "份"), ("退课次数", "次")):
        lines.append("- %s：%s" % (label, "未计算" if fees[label] is None else "%g%s" % (fees[label], unit)))
    lines += ["- 入班评估、铁人三项测评、铁人三项课、集训课、小班课、一对一课、铁人三项综合训练与考核、游泳、骑行与跑步训练与考核、器材领用、使用与归还、铁人三项装备与运动护具领用归还、讲义领取与退回、退课申请、铁人三项赛事活动、停课和转班分别核对；预约不推定开卡或到课，测评不推定正式上课，器材领用不推定课程服务、实际使用或必须退回",
              "- 八项费用参考合计和剩余天数金额参考不自动等于可扣款或法定应退金额"]
    lines += ["- 重大问题：%s" % item for item in result.get("重大问题", [])]
    lines += ["- 风险：%s" % item for item in result.get("风险", [])]
    lines += ["", "## 二、订单与课程时间线", "", "| 项目 | 内容 |", "| --- | --- |", "| 机构 | %s |" % institution,
              "| 会员卡号或订单号（脱敏） | %s |" % mask_order(get_text(fields, "订单号"))]
    for name in DATE_FIELDS:
        lines.append("| %s | %s |" % (name, dates[name] or "未填"))
    lines += ["", "预约不反推开卡、入班评估、铁人三项测评或到馆；入班评估和铁人三项测评分别取证，且不反推正式课程。器材领用、使用与归还、铁人三项装备与运动护具领用归还、铁人三项综合训练与考核、游泳训练与考核、讲义领取与退回、退课申请、铁人三项赛事活动、停课申请、停课生效、转班申请、转班生效和复课分别取证。", "",
              "## 三、付款、退款、卡余额与扣款对照", "", "| 项目 | 金额/状态 |", "| --- | --- |"]
    for label in ("已付款", "已退款", "现金未退", "机构扣款", "规则扣款", "按机构方案尚待退", "页面显示应退"):
        lines.append("| %s | %s |" % (label, money(amounts[label])))
    lines += ["", "现金未退按累计已付款减已退款核算；机构扣款未知时不计算机构方案余额。定金不重复加计；卡余额和赠送次数不直接折现；期限卡剩余天数参考仅按填报日期计算。", "",
              "| 费用项目 | 填报金额 | 核查口径 |", "| --- | --- | --- |"]
    for name in COST_FIELDS + EXTRA_COSTS:
        lines.append("| %s | %s | 核对合同、实际发生、授权与套餐归属 |" % (name, money(fees[name])))
    lines += ["| 报价测算 | %s | 数量乘单价仅作报价参考 |" % money(fees["报价测算"]),
              "| 八项费用参考合计 | %s | 不自动等于可扣款 |" % money(fees["八项费用参考合计"]),
              "| 卡面金额 | %s | 核对有效期与退卡规则 |" % money(amounts["卡面金额"]), "| 卡余额 | %s | 不直接加计现金 |" % money(amounts["卡余额"]), "",
              "## 四、课程节点与退费核查", "", "- 服务类型：%s；卡类型：%s；订单状态：%s" % (result["服务类型"], result["卡类型"], result["订单状态"]),
              "- 退订原因：%s；退费规则：%s" % (result["退订原因"], rule_label)]
    lines += ["- %s" % item for item in result.get("重大问题", []) + result.get("风险", [])]
    lines += ["", "全退规则须有完整原文；遇到已开卡、已评估测评、已到课或已用次数时只提示拆分，不直接认定全部扣款错误。停课期间到课、请假、补课、停课天数、实际停课天数和延期天数分别核对；器材领用、使用与归还、铁人三项装备与运动护具归还及押金、铁人三项综合训练与考核、游泳、骑行与跑步训练与考核、损坏赔偿、讲义和退课申请分别核对；已发放铁人三项装备不推定已使用或必须退回，不预设统一退款比例、测评结果、铁人三项技能或培训效果。", "",
              "## 五、证据清单与固定", "", "| 证据 | 状态 | 补正动作 |", "| --- | --- | --- |"]
    for name, value in result["证据"].items():
        lines.append("| %s | %s | 保留原件与完整上下文 |" % (name, "不适用" if value is None else "已填" if value else "待补"))
    lines += ["", "保留原始服务订单、课程协议、付款流水、会员卡明细、预约、到馆、入班评估、铁人三项测评、铁人三项课签到、集训课签到、小班签到、一对一确认、综合训练记录、综合考核记录、游泳训练记录、游泳考核记录、骑行训练记录、骑行考核记录、跑步训练记录、跑步考核记录、器材领用、使用与归还记录、铁人三项装备与运动护具领用归还记录、讲义记录、退课记录、铁人三项赛事活动材料、停课、转班、复课、请假、补课、退费方案、收费明细和退款凭证。",
              "姓名、电话、详细住址、健康资料、身体照片和完整支付凭证应按最小必要范围脱敏；本采集表不要求填写健康细节、身体特征、账号口令或铁人三项装备序列号，仅向处理费用争议的必要方提供交易与服务事实。", "",
              "## 六、退款余额与协商文本", "", "本次填报按机构方案尚待退：**%s**。" % money(amounts["按机构方案尚待退"]), "",
              "该金额不等于法定应退金额；八项费用、附加收费、铁人三项装备押金、卡余额、赠送次数、次数、有效天数与课程、器材使用、铁人三项装备与运动护具归还、训练与考核、讲义、退课申请、铁人三项赛事活动节点应分别核对，最终以合同、服务事实和有权机关处理为准。", "", "协商申诉文本：", "",
              "> 本人通过%s办理%s，会员卡类型为%s，订单号%s，当前状态为%s，退订原因为%s。累计已付款%s、已退款%s，现金未退%s；机构扣款%s，按机构方案尚待退%s。请提供服务订单、课程协议、付款流水、会员卡明细、预约、到馆、入班评估、铁人三项测评、铁人三项课签到、集训课签到、小班签到、一对一确认、器材领用记录、铁人三项装备与运动护具领用归还记录、铁人三项综合训练与综合考核记录、游泳训练与游泳考核记录、骑行训练与骑行考核记录、跑步训练与跑步考核记录、讲义记录、退课记录、铁人三项赛事活动材料、停课、转班、复课、请假、补课、收费明细和扣款依据，分别说明入会费、铁人三项测评费、铁人三项课费、集训课费、小班课费、一对一费、讲义费、器材使用费及附加费用如何适用，并确认计费次数、已用次数、剩余次数、赠送、开卡日、到期日、停课期间到课、请假补课、实际停课天数、有效期顺延、器材领用、使用与归还、铁人三项装备与运动护具归还及押金、铁人三项综合训练次数与参加状态、游泳训练次数与参加状态、骑行训练次数与参加状态、跑步训练次数与参加状态、讲义数量、领用状态、讲义费用与归还状态、退课次数和退款到账日期。" % (institution, result["服务类型"], result["卡类型"], mask_order(get_text(fields, "订单号")), result["订单状态"], result["退订原因"], money(amounts["已付款"]), money(amounts["已退款"]), money(amounts["现金未退"]), money(amounts["机构扣款"]), money(amounts["按机构方案尚待退"])), "",
              "## 七、机构、平台与投诉路径", "",
              "1. 向铁人三项培训机构、铁人三项俱乐部或平台提交书面核查申请，要求列明预约、入班评估、铁人三项测评、开卡、各类课程、器材领用、使用与归还、铁人三项装备与运动护具领用归还、训练与考核、讲义、退课申请、铁人三项赛事活动、停课、转班、复课、请假、补课、归还和退款日期，保存工单号。",
              "2. 通过原支付渠道发起交易咨询或争议，保留付款订单号与退款流水；次卡或期限卡应同时核对会员卡明细、签到、赠送、请假补课和有效期。",
              "3. 未解决时向属地市场监管部门或全国12315平台投诉；涉及校外培训、预付消费或门店停业的具体受理口径以当地规定为准。",
              "4. 服务争议只固定交易和服务事实，由具备相应资质的专业机构和人员判断；本工具不自行诊断、归责、承诺培训效果或赔偿。",
              "5. 出现溺水、呛水、骑行碰撞、跌倒、扭伤、关节损伤、中暑、心脏不适、人身伤害、现场冲突或其他紧急危险信号时，立即停止活动并联系现场工作人员或急救帮助，不等待退款核查。本工具不提供铁人三项训练、游泳训练、骑行训练、跑步训练、动作示范、器材调校、泳池、骑行场地或赛道规则、赛事裁判指导，不判断铁人三项技能、培训效果或比赛成绩。", "",
              "## 八、待办补正动作", "", "- 对机构扣款超过规则约定扣款的差额提交书面异议",
              "- 核对计费次数、已用、剩余、赠送、冻结、有效期和转班", "- 核对预约爽约、迟到、取消、升级、停课、转班、铁人三项装备押金、退课申请与平台收费的记录、时间和授权",
              "- 核对器材领用、使用与归还、铁人三项装备与运动护具领用归还及押金、铁人三项综合训练与考核、游泳、骑行与跑步训练与考核、损坏赔偿、讲义领取退回及讲义补差价", "- 分别核对入班评估、铁人三项测评、铁人三项课、集训、小班、一对一、铁人三项综合训练与考核、游泳、骑行与跑步训练与考核、铁人三项赛事活动、请假与补课记录"]
    lines += ["- 补充%s" % name for name in result.get("缺失证据", [])]
    lines += ["- 按机构方案尚待退金额申请退款，并核对到账流水", "", "## 九、边界与纪律", "",
              "本报告按填报信息本地核算，不连接铁人三项培训机构、平台、支付渠道或监管后台，不修改订单，不发起退款，不提供铁人三项训练、游泳训练、骑行训练、跑步训练、动作示范、器材调校、泳池、骑行场地或赛道规则、赛事裁判指导，不判断铁人三项技能、培训效果或比赛成绩，不判断安全状态或健康因果。",
              "现金未退、报价测算、规则差额、页面差额、押金、卡余额、赠送次数、次数、有效天数和费用参考属于不同核对口径，不直接相加为最终应退金额；退费、健康争议与安全异常分别处理。",
              "预约不反推开卡、入班评估、铁人三项测评或到馆；评估测评不反推正式上课；器材领用不推定正式课程、实际使用或必须退回，讲义领取不推定课程服务或铁人三项装备归还，铁人三项装备与运动护具领用不推定归还，训练不推定考核，器材领用不推定游泳训练、实际使用或必须退回，课程服务不推定退课申请、铁人三项赛事活动或讲义事实；停课申请不反推停课生效，停课生效不反推复课，转班申请不反推转班生效。",
              "不采集或输出健康细节、身体特征、诊断、身体照片、账号口令或铁人三项装备序列号；本报告不构成法律意见或专业医疗意见，不替代具备相应资质的专业人员、律师、鉴定机构或有权机关。", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="铁人三项课程退订退款核查")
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
