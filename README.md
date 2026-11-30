# 消费者退款核查 Skills

收录 116 个已在本地完成构建、回归测试、包完整性检查和样例运行验证的消费者退款核查技能。

每个技能保留完整八文件发布包：`SKILL.md`、`overview.md`、`icon.svg`、两份规则、Python 脚本和两份模板。

## 使用边界

- 工具按填报信息本地核算，不连接机构、平台、支付渠道或监管后台。
- 现金未退、机构方案余额、规则差额、页面差额、费用参考、押金和卡余额分别核对，不自动相加为法定应退金额。
- 报告不构成法律意见或专业医疗意见，不替代律师、鉴定机构、医疗机构或有权机关。
- 不包含凭证、公司消防整改材料、QMS 材料或控制室值班资料。

## 技能清单

| Slug | 名称 | 版本 |
| --- | --- | --- |
| `wedding-photo-refund-check-tianbao` | 婚纱摄影退费维权 | 1.0.0 |
| `used-car-odometer-check-tianbao` | 二手车调表核查与维权 | 1.0.0 |
| `powerbank-overcharge-check-tianbao` | 共享充电宝乱扣费核查与退款追讨 | 1.0.0 |
| `rental-deposit-release-check-tianbao` | 租车押金退还与预授权解冻核查 | 1.0.0 |
| `wedding-banquet-refund-check-tianbao` | 婚宴退订定金退还与违约金核查 | 1.0.0 |
| `scenic-ticket-refund-check-tianbao` | 景区门票退票退款核查 | 1.0.0 |
| `movie-ticket-refund-check-tianbao` | 电影票退改与现金退款核查 | 1.0.0 |
| `hotel-stay-refund-check-tianbao` | 酒店住宿退订退款核查 | 1.0.0 |
| `elder-care-refund-check-tianbao` | 养老机构退住退费与护理费核查 | 1.0.0 |
| `property-agency-fee-refund-tianbao` | 房屋买卖中介费退还核查 | 1.0.0 |
| `broadband-cancellation-refund-tianbao` | 宽带销户退款核查 | 1.0.0 |
| `jewelry-customization-refund-tianbao` | 婚戒及三金定制退订退款核查 | 1.0.0 |
| `medical-companion-refund-tianbao` | 陪诊预约取消与服务退款核查 | 1.0.0 |
| `print-signage-refund-tianbao` | 标牌印刷制作退订退款核查 | 1.0.0 |
| `self-storage-refund-tianbao` | 迷你仓寄存退租退款核查 | 1.0.0 |
| `shoe-care-refund-tianbao` | 洗鞋养护退订退款核查 | 1.0.0 |
| `carpet-cleaning-refund-tianbao` | 地毯清洗退订退款核查 | 1.0.0 |
| `sofa-refurbishment-refund-tianbao` | 沙发翻新退订退款核查 | 1.0.0 |
| `leather-care-refund-tianbao` | 皮具护理退订退款核查 | 1.0.0 |
| `beauty-service-refund-tianbao` | 美甲美睫退订退款核查 | 1.0.0 |
| `property-inspection-refund-tianbao` | 验房服务退订退款核查 | 1.0.0 |
| `pet-grooming-refund-tianbao` | 宠物洗护美容退订退款核查 | 1.0.0 |
| `dental-implant-refund-tianbao` | 种植牙退订退款核查 | 1.0.0 |
| `ev-charger-refund-tianbao` | 家用充电桩安装退订退款核查 | 1.0.0 |
| `water-purifier-refund-tianbao` | 净水器安装退订退款核查 | 1.0.0 |
| `water-heater-refund-tianbao` | 热水器安装退订退款核查 | 1.0.0 |
| `smart-lock-refund-tianbao` | 智能门锁退订退款核查 | 1.0.0 |
| `curtain-refund-tianbao` | 窗帘定制退订退款核查 | 1.0.0 |
| `door-window-refund-tianbao` | 门窗定制退订退款核查 | 1.0.0 |
| `custom-cabinet-refund-tianbao` | 全屋定制柜退订退款核查 | 1.0.0 |
| `dental-scaling-refund-tianbao` | 洗牙洁牙退订退款核查 | 1.0.0 |
| `contact-lens-refund-tianbao` | 隐形眼镜退订退款核查 | 1.0.0 |
| `eyeglass-frame-refund-tianbao` | 眼镜框定制退订退款核查 | 1.0.0 |
| `formaldehyde-treatment-refund-tianbao` | 甲醛治理退订退款核查 | 1.0.0 |
| `hearing-aid-refund-tianbao` | 助听器退订退款核查 | 1.0.0 |
| `counseling-session-refund-tianbao` | 心理咨询退订退款核查 | 1.0.0 |
| `yoga-pilates-refund-tianbao` | 瑜伽普拉提课程退订退款核查 | 1.0.0 |
| `swimming-course-refund-tianbao` | 游泳课程退订退款核查 | 1.0.0 |
| `coding-robotics-course-refund-tianbao` | 少儿编程与机器人课程退订退款核查 | 1.0.0 |
| `piano-course-refund-tianbao` | 钢琴课程退订退款核查 | 1.0.0 |
| `art-course-refund-tianbao` | 美术课程退订退款核查 | 1.0.0 |
| `calligraphy-course-refund-tianbao` | 书法课程退订退款核查 | 1.0.0 |
| `pottery-course-refund-tianbao` | 陶艺课程退订退款核查 | 1.0.0 |
| `ski-course-refund-tianbao` | 滑雪课程退订退款核查 | 1.0.0 |
| `coffee-course-refund-tianbao` | 咖啡课程退订退款核查 | 1.0.0 |
| `baking-course-refund-tianbao` | 烘焙课程退订退款核查 | 1.0.0 |
| `chess-course-refund-tianbao` | 棋类课程退订退款核查 | 1.0.0 |
| `speech-course-refund-tianbao` | 口才课程退订退款核查 | 1.0.0 |
| `dance-course-refund-tianbao` | 舞蹈课程退订退款核查 | 1.0.0 |
| `model-course-refund-tianbao` | 模特课程退订退款核查 | 1.0.0 |
| `flower-course-refund-tianbao` | 花艺课程退订退款核查 | 1.0.0 |
| `drama-course-refund-tianbao` | 戏剧课程退订退款核查 | 1.0.0 |
| `magic-course-refund-tianbao` | 魔术课程退订退款核查 | 1.0.0 |
| `equestrian-course-refund-tianbao` | 马术课程退订退款核查 | 1.0.0 |
| `golf-course-refund-tianbao` | 高尔夫课程退订退款核查 | 1.0.0 |
| `archery-course-refund-tianbao` | 射箭课程退订退款核查 | 1.0.0 |
| `climbing-course-refund-tianbao` | 攀岩课程退订退款核查 | 1.0.0 |
| `badminton-course-refund-tianbao` | 羽毛球课程退订退款核查 | 1.0.0 |
| `table-tennis-course-refund-tianbao` | 乒乓球课程退订退款核查 | 1.0.0 |
| `tennis-course-refund-tianbao` | 网球课程退订退款核查 | 1.0.0 |
| `basketball-course-refund-tianbao` | 篮球课程退订退款核查 | 1.0.0 |
| `volleyball-course-refund-tianbao` | 排球课程退订退款核查 | 1.0.0 |
| `football-course-refund-tianbao` | 足球课程退订退款核查 | 1.0.0 |
| `taekwondo-course-refund-tianbao` | 跆拳道课程退订退款核查 | 1.0.0 |
| `boxing-course-refund-tianbao` | 拳击课程退订退款核查 | 1.0.0 |
| `gymnastics-course-refund-tianbao` | 体操课程退订退款核查 | 1.0.0 |
| `fencing-course-refund-tianbao` | 击剑课程退订退款核查 | 1.0.0 |
| `ice-hockey-course-refund-tianbao` | 冰球课程退订退款核查 | 1.0.0 |
| `figure-skating-course-refund-tianbao` | 花样滑冰课程退订退款核查 | 1.0.0 |
| `kayaking-course-refund-tianbao` | 皮划艇课程退订退款核查 | 1.0.0 |
| `paddleboard-course-refund-tianbao` | 桨板课程退订退款核查 | 1.0.0 |
| `sailing-course-refund-tianbao` | 帆船课程退订退款核查 | 1.0.0 |
| `diving-course-refund-tianbao` | 潜水课程退订退款核查 | 1.0.0 |
| `surfing-course-refund-tianbao` | 冲浪课程退订退款核查 | 1.0.0 |
| `windsurfing-course-refund-tianbao` | 帆板课程退订退款核查 | 1.0.0 |
| `water-skiing-course-refund-tianbao` | 尾波滑水课程退订退款核查 | 1.0.0 |
| `dragon-boat-course-refund-tianbao` | 龙舟课程退订退款核查 | 1.0.0 |
| `rowing-course-refund-tianbao` | 赛艇课程退订退款核查 | 1.0.0 |
| `motorboat-course-refund-tianbao` | 摩托艇课程退订退款核查 | 1.0.0 |
| `water-ski-course-refund-tianbao` | 滑水课程退订退款核查 | 1.0.0 |
| `baseball-course-refund-tianbao` | 棒球课程退订退款核查 | 1.0.0 |
| `softball-course-refund-tianbao` | 垒球课程退订退款核查 | 1.0.0 |
| `rugby-course-refund-tianbao` | 橄榄球课程退订退款核查 | 1.0.0 |
| `field-hockey-course-refund-tianbao` | 曲棍球课程退订退款核查 | 1.0.0 |
| `handball-course-refund-tianbao` | 手球课程退订退款核查 | 1.0.0 |
| `squash-course-refund-tianbao` | 壁球课程退订退款核查 | 1.0.0 |
| `bowling-course-refund-tianbao` | 保龄球课程退订退款核查 | 1.0.0 |
| `billiards-course-refund-tianbao` | 台球课程退订退款核查 | 1.0.0 |
| `curling-course-refund-tianbao` | 冰壶课程退订退款核查 | 1.0.0 |
| `short-track-speed-skating-course-refund-tianbao` | 短道速滑课程退订退款核查 | 1.0.0 |
| `speed-skating-course-refund-tianbao` | 速度滑冰课程退订退款核查 | 1.0.0 |
| `cross-country-skiing-course-refund-tianbao` | 越野滑雪课程退订退款核查 | 1.0.0 |
| `biathlon-course-refund-tianbao` | 冬季两项课程退订退款核查 | 1.0.0 |
| `nordic-combined-course-refund-tianbao` | 北欧两项课程退订退款核查 | 1.0.0 |
| `skeleton-course-refund-tianbao` | 钢架雪车课程退订退款核查 | 1.0.0 |
| `luge-course-refund-tianbao` | 无舵雪橇课程退订退款核查 | 1.0.0 |
| `ski-jumping-course-refund-tianbao` | 跳台滑雪课程退订退款核查 | 1.0.0 |
| `bobsleigh-course-refund-tianbao` | 雪车课程退订退款核查 | 1.0.0 |
| `pickleball-course-refund-tianbao` | 匹克球课程退订退款核查 | 1.0.0 |
| `frisbee-course-refund-tianbao` | 飞盘课程退订退款核查 | 1.0.0 |
| `roller-skating-course-refund-tianbao` | 轮滑课程退订退款核查 | 1.0.0 |
| `skateboard-course-refund-tianbao` | 滑板课程退订退款核查 | 1.0.0 |
| `parkour-course-refund-tianbao` | 跑酷课程退订退款核查 | 1.0.0 |
| `cheerleading-course-refund-tianbao` | 啦啦队课程退订退款核查 | 1.0.0 |
| `wushu-course-refund-tianbao` | 武术课程退订退款核查 | 1.0.0 |
| `karate-course-refund-tianbao` | 空手道课程退订退款核查 | 1.0.0 |
| `judo-course-refund-tianbao` | 柔道课程退订退款核查 | 1.0.0 |
| `wrestling-course-refund-tianbao` | 摔跤课程退订退款核查 | 1.0.0 |
| `triathlon-course-refund-tianbao` | 铁人三项课程退订退款核查 | 1.0.0 |
| `sport-diving-course-refund-tianbao` | 跳水课程退订退款核查 | 1.0.0 |
| `trampoline-course-refund-tianbao` | 蹦床课程退订退款核查 | 1.0.0 |
| `instrument-rental-refund-tianbao` | 乐器租赁退订退款核查 | 1.0.0 |
| `child-photography-refund-tianbao` | 儿童摄影退订退款核查 | 1.0.0 |
| `immersive-game-refund-tianbao` | 密室剧本杀桌游退订退款核查 | 1.0.0 |
| `camping-rental-refund-tianbao` | 露营装备租赁退订退款核查 | 1.0.0 |
| `performance-ticket-refund-tianbao` | 演出票务退订退款核查 | 1.0.0 |
