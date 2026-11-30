# -*- coding: utf-8 -*-
"""婚纱摄影/旅拍 定金与套餐退费维权核查。

输入：Markdown 采集表（支持 | 字段 | 值 | 表格与 字段：值 两种写法，全角冒号均认）
输出：9 段核查报告，结论四态：通过 / 有风险 / 不通过 / 待补正

核心事实缺失（服务类型、问题描述、已付金额三选一为空）→ 退出码 2，锁「待补正」。
"""
import os
import sys
import re
import json
import argparse
from datetime import date, datetime

# ---------------------------------------------------------------------------
# 基础工具
# ---------------------------------------------------------------------------
EMPTY_TOKENS = (
    "", "-", "--", "/", "|", "未知", "不详", "待填", "待补", "待确认",
    "不清楚", "不知道", "没填", "未填写", "空", "暂无", "n/a", "na",
    "null", "none", "？", "?", "填什么", "做没做",
)

FIELD_ALIAS = [
    "服务类型", "机构名称", "服务提供者", "有无合同", "合同主体",
    "付款方式", "收款主体", "已付金额", "问题描述", "套餐内容",
    "发生时间", "有无平台", "平台名称", "损害情况", "是否预付费",
    "剩余服务期", "证据留存", "诉求", "定金性质", "拍摄进度",
]


def norm(s):
    if s is None:
        return ""
    return re.sub(r"\s+", "", str(s)).strip()


def filled(v):
    return norm(v) != "" and norm(v).lower() not in [t.lower() for t in EMPTY_TOKENS]


def unknown(v):
    return not filled(v)


def money(v):
    if v is None:
        return "¥0"
    try:
        f = float(v)
        s = ("%.2f" % f).rstrip("0").rstrip(".")
        return "¥" + s
    except Exception:
        return "¥" + str(v)


def parse_md(path):
    data = {}
    if not os.path.exists(path):
        return data
    with open(path, "r", encoding="utf-8") as fh:
        lines = fh.readlines()
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if cells and set(norm(c) for c in cells) <= set("-: "):
                continue
            if len(cells) >= 2:
                data[cells[0]] = cells[1]
            continue
        if ":" in s or "：" in s:
            parts = re.split(r"[:：]", s, 1)
            if len(parts) == 2:
                data[parts[0].strip()] = parts[1].strip()
    return data


def get_text(f, field):
    target = norm(field)
    for k, v in f.items():
        if norm(k) == target:
            return v
    for alias in sorted(FIELD_ALIAS, key=len, reverse=True):
        if norm(alias) == target:
            for k, v in f.items():
                nk = re.sub(r"^\d+[.、)]\s*", "", norm(k))
                if nk == norm(alias):
                    return v
    return ""


def yesno(v):
    if not filled(v):
        return None
    s = norm(v)
    NEG = ("否", "没有", "未", "不", "无", "否认", "拒绝", "不知情", "没做", "没有做")
    POS = ("是", "已", "有", "承认", "确认", "同意", "认可", "已做", "做过")
    for w in NEG:
        if w in s:
            return False
    for w in POS:
        if w in s:
            return True
    return None


# ---------------------------------------------------------------------------
# 各模块核查
# ---------------------------------------------------------------------------
def check_contract(f):
    items, risk = [], []
    has_contract = yesno(get_text(f, "有无合同"))
    provider = get_text(f, "机构名称") or get_text(f, "服务提供者")
    entity = get_text(f, "合同主体")
    payee = get_text(f, "收款主体")
    platform = get_text(f, "有无平台")
    plat_name = get_text(f, "平台名称")

    if has_contract is False:
        items.append("未签订书面合同/服务协议：婚纱摄影多为预付费大额消费，口头约定难举证，退费与重拍、精修数量等边界易扯皮")
    elif has_contract is True:
        items.append("已签订书面合同/协议，后续重点核对合同主体与收款主体是否一致、退费与定金条款是否显失公平")
    else:
        items.append("未填写是否有合同，**合同情况无法确认**")

    if filled(entity) and filled(payee) and norm(entity) != norm(payee):
        risk.append("合同主体与收款主体不一致（%s 收钱但 %s 签约）：存在挂靠、转包或跑路风险"
                    % (norm(payee), norm(entity)))
    if filled(provider) and not filled(entity):
        items.append("填写了机构名称但未填合同主体，**签约方身份不明**")
    if filled(platform) and yesno(platform) is True and not filled(plat_name):
        items.append("声称通过平台但**未填写平台名称**，难以走平台投诉与担保赔付")
    if yesno(platform) is False and filled(provider):
        items.append("未通过平台、直接私下交易：缺少平台担保与先行赔付机制，维权靠直接举证")
    status = "不通过" if risk else ("有风险" if has_contract is False else "通过")
    return status, items, risk


def check_pay(f):
    items, risk = [], []
    paid = get_text(f, "已付金额")
    prepay = yesno(get_text(f, "是否预付费"))
    remain = get_text(f, "剩余服务期")
    pay_way = get_text(f, "付款方式")
    dep = get_text(f, "定金性质")
    progress = get_text(f, "拍摄进度")

    if not filled(paid):
        items.append("未填写已付金额，**退费基数无法测算**")
    else:
        items.append("已付金额：%s" % money(paid))

    # 定金 vs 订金 核心口径
    dblob = norm(dep)
    if "订金" in dblob and "定金" not in dblob:
        items.append("填写性质为「订金」：属预付款性质，消费者可主张退还（不适用定金罚则）")
    elif "定金" in dblob and "订金" not in dblob:
        items.append("填写性质为「定金」：适用定金罚则——消费者违约原则上不退，影楼/摄影机构违约应双倍返还；"
                     "注意实务中大量商家混淆二字，可主张对方未尽提示说明义务")
    elif filled(dep):
        items.append("定金性质填写为「%s」：**未能明确是定金还是订金**，退费口径存疑，建议核对合同原文用词" % dep)
    else:
        items.append("未填写定金/订金性质：**退费口径无法确认**（关系到能否退、退多少）")

    if prepay is True:
        items.append("属于预付费（先付后用）：可主张按未履约部分比例退费；"
                     "若机构停业、跑路，可报市场监管并主张全额退")
        if not filled(remain):
            items.append("未填写剩余服务期/拍摄进度，**可退区间无法测算**")
    elif prepay is False:
        items.append("非预付费（按次/按阶段结算）：退费按已发生费用扣减后结算")
    else:
        items.append("未填写是否预付费，**退费口径无法确认**")

    if filled(pay_way) and ("微信" in norm(pay_way) or "个人" in norm(pay_way)
                            or "现金" in norm(pay_way)) and "对公" not in norm(pay_way):
        risk.append("付款至个人账户/现金/微信直转：缺少对公凭证，退款追偿难，建议补开发票或收据")

    status = "不通过" if risk else ("有风险" if (prepay is True or "定金" in norm(dep)) else "通过")
    return status, items, risk


NEG_DESC = ("无", "没有", "没", "否", "无损害", "正常", "暂无", "未填写", "没坏", "无损")


def check_loss(f):
    """财产损失、隐形消费与欺诈识别（婚纱摄影无人身损害，侧重财物与欺诈）。"""
    items, risk, crit = [], [], []
    dmg = get_text(f, "损害情况")
    pkg = get_text(f, "套餐内容")
    real_dmg = dmg if (filled(dmg) and norm(dmg) not in NEG_DESC) else ""
    real_pkg = pkg if (filled(pkg) and norm(pkg) not in NEG_DESC) else ""
    if not filled(real_dmg) and not filled(real_pkg):
        items.append("未填写损害/争议情况：如底片相册丢失损坏、婚纱礼服损坏、隐形消费加价、机构跑路等")
        return "待补正", items, risk, crit
    blob = norm(real_dmg) + norm(real_pkg)
    if any(w in blob for w in ("跑路", "闭店", "关停", "失联", "消失", "搬走", "联系不上",
                               "欺诈", "诈骗", "骗", "卷款", "注销")):
        crit.append("涉及机构跑路/失联/疑似欺诈：第一时间固定付款与合同证据，可向公安报案（诈骗）"
                    "并同步报市场监管，主张全额退")
        risk.append("跑路/欺诈风险高")
    property_nouns = ("底片", "照片", "相册", "原片", "精修", "婚纱", "礼服", "财物")
    loss_terms = ("丢失", "损坏", "划伤", "破损", "坏", "丢", "碎", "不全", "少给",
                  "扣留", "无法提供", "没给", "未交付", "拒不交付")
    if any(w in blob for w in property_nouns) and any(w in blob for w in loss_terms):
        risk.append("涉及底片/相册/婚纱礼服等财物损坏或丢失：列明物品与损失价值，可主张照价赔偿")
    if any(w in blob for w in ("隐形消费", "加价", "加选", "二次", "升级", "外景费",
                               "指定费", "化妆", "安瓶", "强迫", "强制")):
        risk.append("涉及隐形消费/强迫二次消费（加选精修、外景费、指定化妆等）：可主张未事先约定"
                    "的收费无效，要求按原合同履约")
    if any(w in blob for w in ("重拍", "样片", "不满意", "缩水", "虚假", "货不对板",
                               "承诺", "不符", "差距")):
        risk.append("涉及样片不满意、服务缩水或虚假宣传：可主张按约定重拍/补拍或退费，"
                    "宣传承诺截图是关键证据")
    if not risk and not crit:
        items.append("争议情况已填但未识别到明确风险，按一般服务纠纷处理")
    status = "不通过" if crit else ("有风险" if risk else "通过")
    return status, items, risk, crit


def check_evidence(f):
    have, miss = [], []
    ev = norm(get_text(f, "证据留存"))
    checks = [
        ("合同/协议", ("合同", "协议", "订单", "预约单")),
        ("付款凭证", ("付款", "转账", "收据", "发票", "记录")),
        ("沟通记录", ("聊天", "记录", "微信", "短信", "承诺")),
        ("宣传/样片证据", ("宣传", "样片", "海报", "朋友圈", "网页", "截图")),
        ("服务过程记录", ("照片", "视频", "探视", "工单", "底片")),
    ]
    for label, keys in checks:
        if any(k in ev for k in keys):
            have.append(label)
        else:
            miss.append(label)
    return have, miss


def build_report(f, cc, cp, cd, have, miss):
    lines = []
    lines.append("# 婚纱摄影/旅拍 定金与套餐退费维权核查报告")
    lines.append("")
    lines.append("## 一、结论摘要")
    core_missing = []
    if not filled(get_text(f, "服务类型")):
        core_missing.append("服务类型")
    if not filled(get_text(f, "问题描述")):
        core_missing.append("问题描述")
    if not filled(get_text(f, "已付金额")):
        core_missing.append("已付金额")
    if core_missing:
        concl = "**待补正**"
        reason = "以下核心信息缺失，暂无法给出明确结论：" + "、".join(core_missing)
    else:
        blocking = []
        for name, st in [("合同主体", cc[0]), ("付款", cp[0]), ("财产/欺诈", cd[0])]:
            if st == "不通过":
                blocking.append(name)
        if blocking:
            concl = "**不通过**"
            reason = "存在明确风险点：" + "、".join(blocking) + "，建议谨慎并立即固定证据"
        elif any(st == "有风险" for st in (cc[0], cp[0], cd[0])):
            concl = "**有风险**"
            reason = "部分环节存在风险，可按本报告补正后推进维权"
        else:
            concl = "**通过**"
            reason = "核心环节未见重大风险，可按标准路径维权"
    lines.append("- 综合结论：%s" % concl)
    lines.append("- 说明：%s" % reason)
    lines.append("")

    lines.append("## 二、服务类型与机构")
    lines.append("- 服务类型：%s" % (get_text(f, "服务类型") or "（未填）"))
    lines.append("- 机构名称：%s" % ((get_text(f, "机构名称") or get_text(f, "服务提供者")) or "（未填）"))
    lines.append("- 有无平台：%s" % (get_text(f, "有无平台") or "（未填）"))
    lines.append("- 拍摄进度：%s" % (get_text(f, "拍摄进度") or "（未填）"))
    lines.append("")

    lines.append("## 三、合同与主体一致性")
    for x in cc[1]:
        lines.append("- " + x)
    if cc[2]:
        lines.append("- **风险项**：")
        for x in cc[2]:
            lines.append("  - " + x)
    lines.append("")

    lines.append("## 四、付款与定金/订金退费口径")
    for x in cp[1]:
        lines.append("- " + x)
    if cp[2]:
        lines.append("- **风险项**：")
        for x in cp[2]:
            lines.append("  - " + x)
    lines.append("")

    lines.append("## 五、财产损失、隐形消费与欺诈识别")
    if cd[1]:
        for x in cd[1]:
            lines.append("- " + x)
    if cd[3]:
        lines.append("- **高危项**：")
        for x in cd[3]:
            lines.append("  - " + x)
    if cd[2]:
        lines.append("- 风险项：")
        for x in cd[2]:
            lines.append("  - " + x)
    lines.append("")

    lines.append("## 六、证据清单与固定要点")
    lines.append("- 已具备：%s" % ("、".join(have) if have else "（无）"))
    lines.append("- 缺失/待补：%s" % ("、".join(miss) if miss else "（齐全）"))
    lines.append("- 通用要点：合同/预约单截图、付款转账记录、与影楼的聊天记录与宣传承诺截图、"
                 "底片/样片与拍摄过程照片，均应在纠纷发生前后及时固定")
    lines.append("")

    lines.append("## 七、维权与投诉路径")
    lines.append("- 平台内投诉：若经婚纱摄影平台/电商下单，先走平台纠纷处理与先行赔付")
    lines.append("- 12315 / 全国 12315 平台（网站、APP、微信小程序）：生活服务类消费纠纷统一入口")
    lines.append("- 消费者协会（12315 已整合消协职能）：调解退费与服务争议")
    lines.append("- 市场监管部门：无照经营、虚假宣传、预付费跑路")
    lines.append("- 公安：涉及诈骗（虚构机构收钱跑路）")
    lines.append("- 人民法院 / 人民调解：主张退费与赔偿，小额诉讼或诉前调解")
    lines.append("")

    lines.append("## 八、待办补正动作")
    todos = []
    if core_missing:
        todos.append("补齐核心信息：" + "、".join(core_missing))
    if miss:
        todos.append("补充证据：" + "、".join(miss))
    if cc[2]:
        todos.append("核实机构工商信息（国家企业信用信息公示系统），确认合同与收款是否同一主体")
    if cp[2]:
        todos.append("补开正规发票或收据，固定付款凭证")
    if cd[3]:
        todos.append("立即固定付款与合同证据并向市场监管/公安反映跑路线索")
    if not todos:
        todos.append("证据齐全，可直接走 12315 或平台投诉发起退费诉求")
    for i, t in enumerate(todos, 1):
        lines.append("%d. %s" % (i, t))
    lines.append("")

    lines.append("## 九、边界与纪律")
    lines.append("- 本报告仅做信息核查与维权路径指引，**不构成法律意见**，复杂或涉诉案件请咨询律师")
    lines.append("- 不提供任何中介、代办投诉或代制证据服务")
    lines.append("- 定金/订金口径以合同原文用词与《民法典》第 586-588 条为准，商家混淆二字时可主张未尽提示说明义务")
    lines.append("- 证据关键：时间越早固定越有利，切勿等机构注销或跑路后再补证")
    lines.append("")
    return "\n".join(lines), concl


def main():
    ap = argparse.ArgumentParser(description="婚纱摄影/旅拍 定金与套餐退费维权核查")
    ap.add_argument("input", nargs="?", default=None, help="采集表 Markdown 路径")
    ap.add_argument("--base", default=None, help="基准日期 YYYY-MM-DD")
    ap.add_argument("--out", default=None, help="报告输出路径")
    ap.add_argument("--json", action="store_true", help="结构化输出")
    args = ap.parse_args()

    if not args.input or not os.path.exists(args.input):
        msg = "采集表不存在或未指定：%s" % args.input
        if args.json:
            print(json.dumps({"错误": msg, "结论": "待补正"}, ensure_ascii=False))
        else:
            print(msg)
        return 2

    f = parse_md(args.input)

    if (not filled(get_text(f, "服务类型")) or not filled(get_text(f, "问题描述"))
            or not filled(get_text(f, "已付金额"))):
        cc = check_contract(f)
        cp = check_pay(f)
        cd = check_loss(f)
        have, miss = check_evidence(f)
        rep, concl = build_report(f, cc, cp, cd, have, miss)
        if args.json:
            print(json.dumps({"结论": concl, "报告": rep}, ensure_ascii=False))
        elif args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(rep)
        else:
            print(rep)
        return 2

    cc = check_contract(f)
    cp = check_pay(f)
    cd = check_loss(f)
    have, miss = check_evidence(f)
    rep, concl = build_report(f, cc, cp, cd, have, miss)

    if args.json:
        print(json.dumps({
            "结论": concl,
            "合同主体状态": cc[0],
            "付款状态": cp[0],
            "财产/欺诈状态": cd[0],
            "证据已具备": have,
            "证据缺失": miss,
            "报告": rep,
        }, ensure_ascii=False))
    elif args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(rep)
    else:
        print(rep)
    return 0


if __name__ == "__main__":
    sys.exit(main())
