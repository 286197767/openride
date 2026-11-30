# 软包电池选型调研

调研日期 2026-11-30。对应 BOM Q8（2000 mAh 软包，放电上限 ≥60 °C，带 NTC 和保护板）。本文不改 BOM.md。

## 结论

没有找到一款能用公开资料证明全部满足要求的型号。最接近的是江门 Ufine（Guangdong Ufine New Energy Co., Ltd）的标准品系列：放电 -20~60 °C、充电 0~45 °C、自带保护板、厂商官网可直接下载规格书。差两条：

1. **不带 NTC。** 规格书写明 NTC: No。这不挡路：PROTOTYPE.md 裁决 X11 已经定了用引线式 10 kΩ NTC 贴电芯、经连接器回板。也可以向厂家订三线版。
2. **持续放电只写到 0.5C。** 官网产品页写 Max. Discharge Current = 1C（如 2000 mA），同一型号的 PDF 规格书写 Max. Continuous Discharge Current = 0.5C（1000 mA）。以 PDF 为准。整机峰值约 1.1 A，比 2000 mAh 款的 0.5C 略高，比 2300 mAh 款的 0.5C（1150 mA）低。保护板过流点 3.2±0.5 A，峰值不会触发保护。

**推荐 Ufine UFX804060（2300 mAh，8×40×62 mm）。** 理由：唯一一款 PDF 标的持续放电（1150 mA）不低于整机峰值 1.1 A；容量多 15%；尺寸放得进 50×95；出线已是 JST PH2.0 两针。代价是 8 mm 厚，正好在上限。若厚度更要紧，选 UFX604070（6 mm 厚，2000 mAh），代价是峰值 1.1 A 略超 PDF 的 1.0 A 持续值，要实测压降和温升。

下单前要向厂家要书面确认的三件事：持续放电到底是 0.5C 还是 1C；能否做三线 10 kΩ / B3435 NTC 版（与 BQ25622E 默认的 103AT 曲线一致）；价格和起订量（官网只有询价）。

## 候选对比

| # | 型号 | 厂家 | 尺寸 T×W×L（mm，含保护板） | 容量 | 重量 | 放电温度 | 充电温度 | 最大持续放电 | NTC | 保护板 | 价格与渠道 | 规格书 | 核实状态 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 | UFX804060 | Ufine（广东江门） | 8×40×62 | 2300 mAh | 43.4 g | -20~60 °C | 0~45 °C | PDF 1150 mA（0.5C）；网页 2300 mA | 无 | 过充 4.28±0.05 V，过放 2.40±0.10 V，放电过流 3.2±0.5 A，短路保护；JST-PHR-2.0，UL1007 26AWG | 官网询价，无公开价 | [厂商 PDF](https://www.ufinebattery.com/images/upload/ufx0252-13-3-7v-2300mah-lithium-ion-battery-product-datasheet.pdf)，[产品页](https://www.ufinebattery.com/products/3-7-v-2300mah-lithium-ion-battery-804060/) | 单一来源（厂商）。网页与 PDF 放电电流冲突 |
| C2 | UFX604070 | Ufine | 6×40×72 | 2000 mAh | 38 g | -20~60 °C | 0~45 °C | PDF 1000 mA（0.5C）；网页 2000 mA | 无 | 同 C1；无插头，UL1007 26AWG | 官网询价 | [厂商 PDF](https://www.ufinebattery.com/images/upload/ufx0217-13-3-7v-2000mah-lithium-ion-battery-product-datasheet.pdf)，[产品页](https://www.ufinebattery.com/products/3-7-v-2000mah-lithium-ion-battery-604070/) | 单一来源（厂商）。冲突同上 |
| C3 | UFX654267 | Ufine | 6.5×42×69 | 2000 mAh | 37 g（网页） | -20~60 °C | 0~45 °C | PDF 1000 mA（0.5C）；网页 2000 mA | 无 | 同 C1；JST-PH2.0-2P | 官网询价 | [厂商 PDF](https://www.ufinebattery.com/images/upload/ufx0280-06-3-7v-2000mah-lithium-ion-battery-product-datasheet.pdf)，[产品页](https://www.ufinebattery.com/products/3-7-v-2000mah-lithium-ion-battery-654267/) | 单一来源（厂商）。冲突同上 |
| C4 | 704065LT（低温款） | Ufine | 7×40×65（型号推算，产品页未给尺寸） | 2000 mAh | 36 g | -40~60 °C | 0~45 °C | 1000 mA（0.5C，网页） | 无 | 过充 4.28 V，过放 2.4 V，过流 2.5~4.5 A（网页） | 官网询价 | 只能填表索取，未下载；[产品页](https://www.ufinebattery.com/products/3-7-v-2000mah-low-temperature-battery-704065lt/) | 单一来源（厂商网页） |
| C5 | LP-803860 | 深圳 PKCELL | 7×36×60（Adafruit 实测标注；型号名对应 8×38×60） | 2000 mAh（最低 1900） | 34 g（Adafruit） | -20~60 °C | 0~45 °C | 1C | 无（Adafruit 明说无热敏电阻） | 规格书写带 PCM，未列保护阈值；Adafruit 称 3.0 V 截止 | 国内价未找到；Adafruit 零售价不作参考 | [PKCELL 规格书，Adafruit 转存，2014 版](https://cdn-shop.adafruit.com/datasheets/LiIon2000mAh37V.pdf) | 单一来源。规格书 2014 年，PKCELL 官网现以碱性电池为主，未找到该型号在售页 |

C1~C3 的规格书 PDF 已存到 `hardware/datasheets/power/battery/`，另存了两份同系列备选（UFX803273 2000 mAh 8×32×75，UFX804258 2500 mAh 8×42×60），参数格式相同，持续放电同为 0.5C。C5 的 PDF 来自 Adafruit，不是厂商或立创，按要求没存。

## 价格渠道

- 立创商城：szlcsc.com 搜索要登录，未核实。lcsc.com 国际站搜 "2000mAh" 只出晶振，没有锂聚合物电芯在售。
- 1688：未登录时第一次搜索能看到结果，第二次跳转登录。看到的一条参考：「604060-654060 聚合物锂电池 2000mAh」，深圳市吉芯星能源，¥5.2（未核实规格，不在候选内）。其余需登录。
- 淘宝：需登录，未查。
- Ufine 官网：只有询价表单，无公开价。

## 排除的型号

| 型号 | 排除原因 | 来源 |
|---|---|---|
| Grepow 2000 mAh | 放电上限 50 °C | BOM.md 已记 |
| FLYOUNG 804050-2000mAh（立创托管规格书） | 放电 -10~55 °C，最大放电 0.5C | [立创 PDF](https://atta.szlcsc.com/upload/public/pdf/source/20221202/0883911B98F177D5C9FFC580F9C8B10B.pdf) |
| DNK306990 2000 mAh | 宽 69 mm，放不下 | [DNK PDF](https://www.dnkpower.com/wp-content/uploads/2023/11/DNK306990-3.7V-2000mAh-Lipo-Battery-Specification.pdf) |
| DNK104543、各家 103450 | 厚 10 mm | 搜索结果 |
| Ufine 506080 2400 mAh（唯一自带 NTC 的 Ufine 款） | 宽 60 mm（型号推算） | Ufine 产品列表 |
| EEMB LP803860 / LP103454 | 官网拒绝访问，参数无法核实 | — |

## 没做到的

- 没找到任何一款同时公开写明「自带 10 kΩ NTC + 1C 持续 + -20~60 °C + ≤8 mm」的标准品。三线 NTC 在国内软包厂普遍是定制选项，要向厂家询。
- 没查到 ATL、力神、亿纬、鹏辉、德朗能、聚和源、豪鹏、贝特瑞这个尺寸段的公开规格书。这些厂不在官网公开小软包标准品参数，需要走销售。
- 低温（-20 °C）下的实际容量和压降，所有规格书只给范围不给曲线数值，要按 PROTOTYPE.md 的冷柜测试实测。
