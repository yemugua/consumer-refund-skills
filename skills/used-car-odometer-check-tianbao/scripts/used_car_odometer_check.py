# -*- coding: utf-8 -*-
"""二手车里程多来源核查与维权材料整理。"""
import argparse
import json
import os
import re
import sys
from datetime import date

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

EMPTY_TOKENS = ("", "-", "--", "/", "|", "未知", "不详", "待填", "待补", "待确认",
                "不清楚", "不知道", "没填", "未填写", "空", "暂无", "无", "n/a", "na",
                "null", "none", "？", "?")
FIELD_ALIAS = (
    "车辆类型", "品牌车型", "车辆识别代号", "车架号", "车牌号码", "首次上牌日期",
    "卖家类型", "商家名称", "交易平台", "交易日期", "有无书面合同", "合同主体",
    "收款主体", "付款方式", "车辆成交价", "已付金额", "当前表显里程", "表显日期",
    "卖家承诺", "问题描述", "调表说明", "事故车说明", "泡水车说明", "火烧车说明",
    "有无检测报告", "证据留存", "诉求", "历史里程1", "历史里程2", "历史里程3",
    "历史里程4", "历史里程5", "历史里程6", "历史里程7", "历史里程8",
)
NEG_WORDS = ("否", "没有", "无", "未", "不", "否认", "不知情")
POS_WORDS = ("是", "有", "已", "承认", "确认", "属实", "存在")
TRUSTED_SOURCES = ("4s", "保养", "维修", "保险", "年检", "检测", "交管", "厂家", "售后")
REPORT_SECTIONS = (
    "一、结论摘要", "二、车辆与交易概况", "三、合同与收款主体", "四、里程多来源核对",
    "五、车况与隐瞒风险", "六、证据清单与固定", "七、维权与投诉路径",
    "八、待办补正动作", "九、边界与纪律",
)


def norm(value):
    return re.sub(r"\s+", "", str(value or ""))


def filled(value):
    return norm(value).lower() not in EMPTY_TOKENS


def yesno(value):
    if not filled(value):
        return None
    text = norm(value)
    if any(word in text for word in NEG_WORDS):
        return False
    if any(word in text for word in POS_WORDS):
        return True
    return None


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


def parse_number(value, wan_scale=10000):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = norm(str(value)).replace(",", "").replace("，", "")
    match = re.search(r"(-?\d+(?:\.\d+)?)\s*(亿|万)?", text)
    if not match:
        return None
    number = float(match.group(1))
    unit = match.group(2)
    if unit == "万":
        number *= wan_scale
    elif unit == "亿":
        number *= wan_scale * 10000
    return number


def money(value):
    number = parse_number(value)
    if number is None:
        return "¥" + str(value or "未填")
    return "¥" + ("%.2f" % number).rstrip("0").rstrip(".")


def mileage(value):
    number = parse_number(value)
    if number is None or number < 0 or number > 10000000:
        return None
    return int(round(number))


def mask_id(value):
    text = norm(value)
    if len(text) <= 6:
        return text[:2] + "***" if text else "（未填）"
    return text[:3] + "***" + text[-4:]


def parse_input(path):
    fields, history = {}, []
    if not os.path.exists(path):
        return fields, history
    with open(path, "r", encoding="utf-8-sig", errors="replace") as handle:
        lines = handle.readlines()
    for line in lines:
        text = line.strip()
        if not text:
            continue
        if text.startswith("|") and text.endswith("|"):
            cells = [cell.strip() for cell in text.strip("|").split("|")]
            if not cells or all(set(norm(cell)) <= set("-: ") for cell in cells):
                continue
            if len(cells) == 4 and re.match(r"^\d{4}[年./-]", cells[0]):
                history.append({"date": cells[0], "source": cells[1],
                                "mileage": cells[2], "material": cells[3]})
                continue
            if len(cells) >= 2:
                fields.setdefault(cells[0], cells[1])
            continue
        match = re.match(r"^[-*]?\s*(\d{4}[年./-]\d{1,2}[月./-]\d{1,2}日?)\s*[｜|]\s*([^｜|]+)\s*[｜|]\s*([^｜|]+)", text)
        if match:
            history.append({"date": match.group(1), "source": match.group(2),
                            "mileage": match.group(3), "material": "见原始记录"})
            continue
        match = re.match(r"^[-*]?\s*([^:：]+)[:：]\s*(.*)$", text)
        if match:
            fields.setdefault(match.group(1).strip(), match.group(2).strip())
    for index in range(1, 9):
        key = "历史里程%d" % index
        if not filled(fields.get(key)):
            continue
        parts = [part.strip() for part in re.split(r"[｜|]", fields[key])]
        history.append({"date": parts[0], "source": parts[1] if len(parts) > 1 else "",
                        "mileage": parts[2] if len(parts) > 2 else "",
                        "material": parts[3] if len(parts) > 3 else "见填报"})
    return fields, history


def get_text(fields, name):
    target = norm(name)
    for key, value in fields.items():
        if norm(key) == target:
            return value
    for alias in sorted(FIELD_ALIAS, key=len, reverse=True):
        if norm(alias) == target:
            for key, value in fields.items():
                clean = re.sub(r"^\d+[.、)]\s*", "", norm(key))
                if clean == norm(alias):
                    return value
    return ""


def check_contract(fields):
    items, risks, critical = [], [], []
    contract = yesno(get_text(fields, "有无书面合同"))
    seller_type = get_text(fields, "卖家类型")
    entity = get_text(fields, "合同主体")
    payee = get_text(fields, "收款主体")
    pay_way = get_text(fields, "付款方式")
    vin = get_text(fields, "车辆识别代号") or get_text(fields, "车架号")

    if contract is False:
        risks.append("未签订书面合同：车辆里程、事故、泡水与退车条件难以固定")
    elif contract is True:
        items.append("已填写书面合同，继续核对里程与车况承诺是否写入可追溯条款")
    else:
        risks.append("书面合同情况未明确")
    if filled(entity) and filled(payee) and norm(entity) != norm(payee):
        critical.append("合同主体与收款主体不一致：%s 签约、%s 收款" % (entity, payee))
    elif filled(entity) and not filled(payee):
        risks.append("已填合同主体但未填收款主体，需补付款回单核对")
    if not filled(vin):
        risks.append("未填写车架号，无法确认保养、保险和检测记录是否对应本车")
    elif not re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", norm(vin).upper()):
        risks.append("车架号格式异常（标准应为17位且不含I、O、Q），需核对原件")
    else:
        items.append("车架号格式通过基础校验，仍需与行驶证、车辆铭牌和记录逐一核对")
    if filled(pay_way) and any(word in norm(pay_way) for word in ("个人", "现金", "微信", "支付宝")):
        risks.append("付款至个人账户或现金：应补正规发票、收据及收款方授权关系")
    if filled(seller_type) and "个人" in norm(seller_type):
        items.append("个人之间交易：重点核实车辆权属、是否有抵押/查封及完整车况披露")
    status = "不通过" if critical else ("有风险" if risks else "通过")
    return status, items, risks, critical


def normalize_history(raw_history, base_date):
    records, notes, risks = [], [], []
    for index, raw in enumerate(raw_history, 1):
        record = dict(raw)
        record["number"] = index
        record["km"] = mileage(raw.get("mileage"))
        record["parsed_date"] = parse_date(raw.get("date"))
        record["delta"] = None
        record["trusted"] = any(word in norm(raw.get("source")).lower() for word in TRUSTED_SOURCES)
        if record["km"] is None:
            notes.append("第%d条历史里程读数缺失或无效，未参与数值比较" % index)
            risks.append("历史里程读数无效")
        if record["parsed_date"] is None:
            notes.append("第%d条历史里程日期缺失或格式无效，未参与时间排序" % index)
            risks.append("历史里程日期缺失")
        elif record["parsed_date"] > base_date:
            notes.append("第%d条记录日期晚于基准日，需排除填写错误" % index)
            risks.append("历史记录日期晚于基准日")
        if not record["trusted"]:
            notes.append("第%d条来源不属于强来源，仅作线索，需原始材料复核" % index)
            risks.append("历史里程来源待核")
        records.append(record)
    usable = [record for record in records if record["km"] is not None
              and record["parsed_date"] and record["parsed_date"] <= base_date]
    usable.sort(key=lambda record: (record["parsed_date"], record["number"]))
    for pos, record in enumerate(usable):
        record["delta"] = record["km"] - usable[pos - 1]["km"] if pos else None
    return records, usable, notes, risks


def check_mileage(fields, raw_history, base_date):
    items, risks, critical, notes = [], [], [], []
    current = mileage(get_text(fields, "当前表显里程"))
    records, usable, parse_notes, parse_risks = normalize_history(raw_history, base_date)
    risks.extend(parse_risks)
    items.extend(parse_notes)
    if current is None:
        risks.append("当前表显里程缺失或无效，无法与历史记录对照")
    else:
        items.append("当前表显：%s 公里（%s）" % (current, get_text(fields, "表显日期") or "日期未填"))
    if not raw_history:
        risks.append("未提供任何历史里程记录，不能据此判断是否调表")
    trusted = [record for record in usable if record["trusted"] and record["km"] is not None]
    if trusted and current is not None:
        peak = max(trusted, key=lambda record: record["km"])
        difference = current - peak["km"]
        items.append("历史可信最高里程：%s 公里（%s，%s）" %
                     (peak["km"], peak["date"], peak["source"]))
        items.append("当前表显相对历史可信最高值：%+d 公里" % difference)
        if difference < 0:
            if any(word in norm(get_text(fields, "卖家承诺")) for word in ("实表", "真实里程", "未调表")):
                risks.append("卖家承诺实表与里程对照需一并固定，承诺本身不能证明表显真实")
        if difference < -1000:
            critical.append("表显低于历史可信最高里程 %d 公里：存在调表、记录错车或仪表更换待查" % abs(difference))
        elif difference < 0:
            risks.append("表显略低于历史可信最高里程 %d 公里：需核实单位、抄录或记录误差" % abs(difference))
    for record in usable:
        delta = record["delta"]
        if delta is None or delta > -1000:
            continue
        if delta <= -5000:
            critical.append("%s 的 %s 记录比前一条下降 %d 公里，需核查错录、仪表更换或调表" %
                            (record["date"], record["source"], abs(delta)))
        else:
            risks.append("%s 的 %s 记录比前一条下降 %d 公里，列为待核异常" %
                         (record["date"], record["source"], abs(delta)))
    dated_trusted = [record for record in trusted if record["parsed_date"]]
    onboard = parse_date(get_text(fields, "首次上牌日期"))
    if dated_trusted and onboard and onboard <= base_date:
        years = max((base_date - onboard).days / 365.25, 0.1)
        latest = max(dated_trusted, key=lambda record: (record["parsed_date"], record["km"]))
        annual = latest["km"] / years
        items.append("按首次上牌至基准日粗算年均里程：约 %.0f 公里/年（仅作异常参考）" % annual)
        if annual > 30000:
            risks.append("粗算年均里程超过3万公里：可能高强度使用，也可能历史记录有误，需结合用途核验")
    table = []
    for record in records:
        table.append((record["date"] or "日期未填", record["source"] or "来源未填",
                      record["km"], record["delta"], record["trusted"]))
    status = "不通过" if critical else ("有风险" if risks else "通过")
    return status, items, risks, critical, table


def check_condition(fields):
    items, risks, critical = [], [], []
    adjustment = get_text(fields, "调表说明")
    description = get_text(fields, "问题描述")
    report = get_text(fields, "有无检测报告")
    promise = norm(get_text(fields, "卖家承诺"))
    blob = norm(adjustment) + norm(description)

    if yesno(adjustment) is True or any(word in blob for word in ("已调表", "调过表", "承认调表", "确认调表")):
        critical.append("填报材料明确提到调表：固定原始承诺、聊天或报告，并申请独立复核")
    elif yesno(adjustment) is False:
        items.append("调表说明填写为否，仍应以多来源里程与独立检测核验")
    else:
        risks.append("调表说明未明确")
    for label in ("事故车说明", "泡水车说明", "火烧车说明"):
        state = yesno(get_text(fields, label))
        if state is True:
            items.append("%s：%s" % (label, get_text(fields, label)))
        elif state is False:
            items.append("%s填报为否，需与检测报告及车况证据相互印证" % label)
        else:
            risks.append(label + "未明确")
    if "无事故" in promise and yesno(get_text(fields, "事故车说明")) is True:
        critical.append("卖家承诺无事故，但事故车说明填写为有，承诺与事实填报冲突")
    if "无泡水" in promise and yesno(get_text(fields, "泡水车说明")) is True:
        critical.append("卖家承诺无泡水，但泡水车说明填写为有，承诺与事实填报冲突")
    condition_terms = ("泡水", "水泡", "涉水", "结构件", "气囊", "事故", "火烧", "锈蚀")
    if any(word in blob for word in condition_terms):
        risks.append("问题描述涉及事故、泡水、火烧或结构安全，需附检测部位与原图")
    if yesno(report) is True:
        items.append("已填写有检测报告：核对报告日期、车架号、里程读数与检测机构")
    elif yesno(report) is False:
        risks.append("无第三方检测报告：车况与里程结论证据强度有限")
    else:
        risks.append("检测报告情况未明确")
    status = "不通过" if critical else ("有风险" if risks else "通过")
    return status, items, risks, critical


def check_evidence(fields):
    have, missing = [], []
    evidence = norm(get_text(fields, "证据留存"))
    checks = (
        ("书面合同/订单", ("合同", "协议", "订单", "认购书")),
        ("付款凭证", ("付款", "转账", "收据", "发票", "回单")),
        ("完整聊天承诺", ("聊天", "微信", "短信", "承诺", "录音")),
        ("表显与车辆照片", ("仪表", "表显", "铭牌", "照片", "视频")),
        ("历史里程原始记录", ("保养", "维修", "保险", "年检", "记录")),
        ("第三方检测报告", ("检测", "鉴定", "报告")),
        ("车辆权属与违章记录", ("行驶证", "登记", "权属", "违章", "抵押")),
    )
    for label, words in checks:
        (have if any(word in evidence for word in words) else missing).append(label)
    return have, missing


def build_report(fields, raw_history, base_date, contract, mile, condition, have, missing):
    lines = ["# 二手车调表核查与维权报告", "", "## 一、结论摘要"]
    core_missing = [name for name in ("车辆类型", "问题描述", "已付金额")
                    if not filled(get_text(fields, name))]
    if core_missing:
        conclusion = "**待补正**"
        reason = "核心信息缺失：" + "、".join(core_missing)
    elif contract[3] or mile[3] or condition[3]:
        conclusion = "**不通过**"
        reason = "存在重大异常或明确冲突，应先固定证据并独立复核，不宜直接完成交易"
    elif contract[2] or mile[2] or condition[2]:
        conclusion = "**有风险**"
        reason = "存在待核风险或证据缺口，不代表已认定调表"
    else:
        conclusion = "**通过**"
        reason = "已填材料未见重大异常；通过不等于官方鉴定或绝对无风险"
    lines.extend(["- 综合结论：%s" % conclusion, "- 判定说明：%s" % reason,
                  "- 核查基准日：%s" % base_date.isoformat(),
                  "- 核心纪律：里程倒退只是异常线索，调表认定须排除错车、错录、单位及仪表更换。", ""])

    lines.extend(["## 二、车辆与交易概况",
                  "- 车辆类型：%s" % (get_text(fields, "车辆类型") or "（未填）"),
                  "- 品牌车型：%s" % (get_text(fields, "品牌车型") or "（未填）"),
                  "- 首次上牌：%s" % (get_text(fields, "首次上牌日期") or "（未填）"),
                  "- 车架号（脱敏）：%s" % mask_id(get_text(fields, "车辆识别代号") or get_text(fields, "车架号")),
                  "- 车牌（脱敏）：%s" % mask_id(get_text(fields, "车牌号码")),
                  "- 卖家类型：%s" % (get_text(fields, "卖家类型") or "（未填）"),
                  "- 商家名称：%s" % (get_text(fields, "商家名称") or "（未填）"),
                  "- 交易平台：%s" % (get_text(fields, "交易平台") or "（未填）"),
                  "- 交易日期：%s" % (get_text(fields, "交易日期") or "（未填）"),
                  "- 成交价：%s" % money(get_text(fields, "车辆成交价")),
                  "- 已付金额：%s" % money(get_text(fields, "已付金额")),
                  "- 诉求：%s" % (get_text(fields, "诉求") or "（未填）"), ""])

    lines.append("## 三、合同与收款主体")
    for text in contract[1] + contract[2] + contract[3]:
        lines.append("- " + text)
    lines.extend(["", "## 四、里程多来源核对"])
    if mile[4]:
        lines.extend(["| 日期 | 来源 | 里程公里 | 较上一条变化 | 来源强度 |",
                      "| --- | --- | ---: | ---: | --- |"])
        for day, source, km, delta, trusted in mile[4]:
            lines.append("| %s | %s | %s | %s | %s |" %
                         (day, source, km if km is not None else "无效",
                          ("%+d" % delta) if delta is not None else "—",
                          "较强" if trusted else "待核"))
        lines.append("")
    else:
        lines.append("- 未提供历史里程记录。")
    for text in mile[1] + mile[2] + mile[3]:
        lines.append("- " + text)
    lines.extend(["", "## 五、车况与隐瞒风险"])
    for text in condition[1] + condition[2] + condition[3]:
        lines.append("- " + text)
    lines.extend(["", "## 六、证据清单与固定",
                  "- 已具备：%s" % ("、".join(have) if have else "（无）"),
                  "- 缺失/待补：%s" % ("、".join(missing) if missing else "（齐全）"),
                  "- 每份保养、保险、维修和检测记录均应核对车架号；截图保留来源、日期与完整上下文。",
                  "- 表显照片应包含仪表全景、车辆识别信息与拍摄时间，避免单独裁剪读数。", ""])

    lines.extend(["## 七、维权与投诉路径",
                  "- 购车前：先书面要求商家提供车架号对应历史里程、检测报告与车况披露，异常未查清不付款。",
                  "- 已付款未过户：书面提出暂停付款/过户并固定证据，按合同协商解除或补充检测条件。",
                  "- 平台交易：先发起平台纠纷申诉，保存订单、聊天与验车记录。",
                  "- 12315 / 全国12315平台：投诉虚假宣传、隐瞒车况、预付消费与退款争议。",
                  "- 消费者协会、市场监管部门：请求调解或核查经营主体、格式条款与宣传承诺。",
                  "- 公安：掌握虚构车况收款、伪造记录或卷款失联等犯罪线索时报案，民事争议不当然等于诈骗。",
                  "- 人民法院 / 人民调解：依据合同与证据主张解除、退款、差价或损失；金额与结果不预先保证。", ""])

    lines.append("## 八、待办补正动作")
    todos = []
    if core_missing:
        todos.append("补齐核心信息：" + "、".join(core_missing))
    if missing:
        todos.append("补充证据：" + "、".join(missing))
    if mile[3]:
        todos.append("对异常里程逐条向来源方核实，并申请有资质机构独立检测/鉴定")
    if contract[3]:
        todos.append("核对合同主体、实际收款主体与商家授权，保存付款回单和发票")
    if condition[3]:
        todos.append("固定车况承诺与检测报告冲突，先书面协商，再选择平台、12315或诉讼")
    if not todos:
        todos.append("材料较齐全，继续核验车架号一致性并保留交易全过程记录")
    for index, todo in enumerate(todos, 1):
        lines.append("%d. %s" % (index, todo))
    lines.extend(["", "## 九、边界与纪律",
                  "- 本报告仅做信息核查与维权材料整理，**不构成调表鉴定或法律意见**。",
                  "- 不连接车辆、不读取或修改 OBD 数据，不提供调表设备、伪造记录或规避检测方法。",
                  "- 退车、退费、差价及惩罚性赔偿以合同、证据、过错和司法认定为准。",
                  "- 不涂改原始记录；对外投诉或提交材料前，对车架号、车牌、姓名、电话与账号脱敏。", ""])
    return "\n".join(lines), conclusion


def main():
    parser = argparse.ArgumentParser(description="二手车调表核查与维权材料整理")
    parser.add_argument("input", nargs="?", help="Markdown 信息采集表")
    parser.add_argument("--base", default=date.today().isoformat(), help="核查基准日 YYYY-MM-DD")
    parser.add_argument("--out", help="报告输出路径")
    parser.add_argument("--json", action="store_true", help="输出结构化 JSON")
    args = parser.parse_args()
    base_date = parse_date(args.base)
    if base_date is None:
        message = "基准日期无效，应为 YYYY-MM-DD"
        print(json.dumps({"错误": message, "结论": "待补正"}, ensure_ascii=False) if args.json else message)
        return 2
    if not args.input or not os.path.exists(args.input):
        message = "采集表不存在或未指定：%s" % args.input
        print(json.dumps({"错误": message, "结论": "待补正"}, ensure_ascii=False) if args.json else message)
        return 2

    fields, raw_history = parse_input(args.input)
    contract = check_contract(fields)
    mile = check_mileage(fields, raw_history, base_date)
    condition = check_condition(fields)
    have, missing = check_evidence(fields)
    report, conclusion = build_report(fields, raw_history, base_date, contract, mile,
                                      condition, have, missing)
    core_missing = [name for name in ("车辆类型", "问题描述", "已付金额")
                    if not filled(get_text(fields, name))]
    if args.json:
        print(json.dumps({"结论": conclusion, "核心信息缺失": core_missing,
                          "合同状态": contract[0], "里程状态": mile[0],
                          "车况状态": condition[0], "证据已具备": have,
                          "证据缺失": missing, "报告": report}, ensure_ascii=False))
    elif args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(report)
    else:
        print(report)
    return 2 if core_missing else 0


if __name__ == "__main__":
    sys.exit(main())
