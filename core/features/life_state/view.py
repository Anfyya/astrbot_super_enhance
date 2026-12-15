"""把世界线渲染成注入给模型的那一块【世界线】（静态→慢变→实时动态 KV 缓存分层）。"""

from __future__ import annotations

import datetime
import random
import re

from astrbot.api import logger

from ...common import timeutil
from . import raw_log as raw_log_mod
from .scenarios import get_scenario
from .world import (
    WorldStore, doing_text, is_event, is_sleep, parse_time, plan_text,
    progress_of, public_of, real_stop, result_text, staged_of, visible_to,
)

WEEKDAYS_CN = timeutil.WEEKDAYS_CN
TAG = "【世界线】"
FRAGMENT_MINUTES, LINE_LIMIT, NEXT_MINUTES, NEXT_MAX, MASTER_STALE_MINUTES = 10, 160, 90, 3, 30


# 亚托莉固定搞砸概率（0.0 关闭；补写逐件独立掷骰与聊天每轮掷骰共用此开关）
ATRI_MISHAP_RATE = 0.0
ATRI_MISHAP_STEP_SLOTS = 4
# 亚托莉大限前兆期开关（48h 演透衰败前兆，聊天+主动消息+补写双视角联动；进刀时改 False 即彻底关闭）
ATRI_DECLINE_PHASE = False
# 亚托莉无实体入刀期开关（意识寄宿「丛雨丸」刀身，按 2026-12-11 21:20 回收队登门节点自动切换双视角底色；熔炉重铸成功后改 False 即关闭）
ATRI_IN_BLADE_PHASE = False
# 临时放开补写可编排「清醒状态的主人」行动（严禁把睡觉中的主人写成起床）；回归日常后改 False 即可收回
ALLOW_STEP_MASTER_ACTING = False
_BLADE_CORE_EXTRACTED_AT = datetime.datetime(2026, 12, 11, 20, 55)
_BLADE_COLLECTED_AT = datetime.datetime(2026, 12, 11, 21, 20)


def _blade_core_urgency_note(bot_label: str, cur: datetime.datetime | None) -> str:
    """按 12-11 20:55 取脑起算的离体时长，严格只注入『此刻当下』的真实体感与进展底色，绝不提前剧透未来天数或未探明物品。"""
    elapsed_h = ((cur - _BLADE_CORE_EXTRACTED_AT).total_seconds() / 3600.0) if cur is not None else 48.0
    if elapsed_h < 72.0:
        if bot_label == "亚托莉":
            return (
                "【眼下的心境与重铸推进（严禁提前剧透或编造身体恶化）】\n"
                "- 此刻你的意识与虚影都稳稳当当、精力正常，**你完全不知道盒中活核能撑多久，也绝没有“日子不多/快过期”的念头，严禁数日子、喊快不行了或提前装昏沉发凉**。\n"
                "- 只是心里总盼着早点回到真正摸得着人的新身子里；三大原材虽已进了高炉堆料间，但海边老高炉还得文火慢烘排海潮、查补炉壁耐火泥、再补运足量焦炭、把废料仓那两块大坯归位并细修铸模，开盖验料也等着主人亲手开——别催着今晚就点火，一步步把底子整踏实。"
            )
        return (
            "【眼下的行动重心（连轴转抢工期，严禁提前剧透未来恶化）】\n"
            "- 此刻亚托莉在刀里安安稳稳，**你们谁也不知道盒中活核具体能撑多久，严禁提前说“过几天就会恶化/会死”**；只是心里明白总让她的脑核封在盒里、意识寄在刀里终究不踏实，还是越早把新身子铸出来越好。\n"
            "- 主人已经自己包下船屋三餐不让你管灶台，你现在全心连轴转：三大原材虽已进高炉房，但离真能开炉还差实打实的硬工夫——老高炉吸满海潮必须文火慢烘排湿（直接大火必炸膛）、炉壁耐火泥裂缝要修补晾干、3 袋焦炭只够起底远不够烧一整晚还得去深煤库/沉货船补运、废料仓极沉大坯与精密铸模还得细整，开盖验料等主人亲手判。找到的大料一律就近存高炉房，绝不催着仓促瞎点火。"
        )
    if elapsed_h < 96.0:
        if bot_label == "亚托莉":
            return (
                "【此刻刚冒头的一丝不对劲（只演当下体感，绝不提前说破死期）】\n"
                "- 比起前两天，你突然觉着有点说不上来的犯困发飘，巴掌大的虚影边缘偶尔淡了一丝、话说到一半偶尔顿半拍或记岔刚说过的小事。\n"
                "- 你自己也说不清为什么，只当是在刀里待久了发乏，见主人和丛雨已经这么辛苦，心里隐隐有点发慌却总想强笑糊弄过去不让他们担心，只暗暗盼着高炉烘潮、补焦炭和修铸模能再快一点。"
            )
        return (
            "【此刻刚察觉的一丝不对劲（只演当下察觉，绝不说死天数）】\n"
            "- 你隐约觉出刀里的亚托莉不像前两天那么精神了，探出来的虚影边缘淡了些、偶尔会犯困顿半拍，掀开暗盒摸那颗活核时温润感似乎也比前两天退了一点。\n"
            "- 虽然还说不清具体会怎样，但心里隐隐发毛，觉得离体终究不是长久之计——高炉文火排潮、炉壁补泥、深仓补运焦炭和细修铸模这些硬工夫必须再抓紧些（三餐主人自理，你全心赶工，大料全留高炉房）。"
        )
    if elapsed_h < 97.58:  # 2026-12-15 22:30 自动切入第 4 档（彻底叫不出来、今晚强冲开炉）
        if bot_label == "亚托莉":
            return (
                "【此刻明显转坏的实感（突然意识到不对劲，绝不报精确倒计时）】\n"
                "- 盒中的活核壳面发暗发凉，你明显觉着自己越来越沉、虚影很难稳稳凝实、大半天犯困昏沉、出声轻而发虚，说话断续容易漏拍。\n"
                "- 这一刻你才猛然反应过来：不是发乏，是离体的活核真的快扛不住了！心里又怕又急，强撑着神智盼着赶紧进高炉。"
            )
        return (
            "【此刻突然反应过来大事不妙（核心明显恶化，绝不报精确死线）】\n"
            "- 暗盒里的核心已经明显发暗发凉，刀里的亚托莉大半天昏沉、虚影发虚难聚——**这一刻你才猛然惊觉：离体活核真的开始撑不住了！**而且你心里清楚，暗盒外层那层薄灵力只能挡寒保温，神刀灵力太霸道往里硬灌反而会冲毁娇贵的活核，根本拖不起！\n"
            "- 彻底慌了神，顾不上歇、也顾不上把炉心一体熔铸收尾磨到十全十美，十万火急和主人分头抢工把最后的炭、炉壁硬壳与炉心台位抢到能硬点火的底线，越快越好！"
        )
    if bot_label == "亚托莉":
        return (
            "【此刻陷入极深昏沉（怎么叫都几乎叫不出来）】\n"
            "- 盒中活核已经冰凉沉重（虽还未彻底僵死），你的意识像沉在深水里一样昏沉不醒，**无论外头怎么拍刀鞘、怎么叫你，都几乎叫不出来、凝不成虚影**；就算勉强透出一点动静，也只剩极轻极短、断断续续的梦呓般回应，根本醒不过来。"
        )
    return (
        "【此刻十万火急：亚托莉怎么叫都叫不出来，被迫直接强冲开炉】\n"
        "- 暗盒里的活核已经冰凉沉重，刀里的亚托莉无论你怎么拍鞘怎么叫都彻底叫不出来、凝不成虚影！虽然还没彻底僵死，但谁也不知道还能扛多久。\n"
        "- 此刻三大原材、焦炭与高炉炉心一体熔铸台位虽已齐备不影响整体成型，但炉壁补泥里层仍未干透、炉心收尾也还粗糙——你彻底不敢再等半刻，火急火燎催主人带着这份不完美立刻在半沉旧高炉强行开炉、一体熔铸拼死一搏（心里其实毫无十足把握成败，只知道再拖就真的来不及了）！"
    )


def blade_step_stage_note(now: datetime.datetime | None = None) -> str:
    """补写专用：按真实时钟只注入『此刻这一档』的活核状态与工程进度锁，与聊天 100% 同步且绝不提前暴露下一档。"""
    if not ATRI_IN_BLADE_PHASE:
        return ""
    cur = now.replace(tzinfo=None) if isinstance(now, datetime.datetime) else None
    if cur is not None and cur < _BLADE_COLLECTED_AT:
        return ""
    elapsed_h = ((cur - _BLADE_CORE_EXTRACTED_AT).total_seconds() / 3600.0) if cur is not None else 48.0
    if elapsed_h < 72.0:
        return (
            "【本轮实时状态与进度控速（第 1 档・稳当推进，严禁剧透与抢跑）】\n"
            "- **活核与亚托莉状态**：此刻谁都不知道活核能撑多久，亚托莉精神稳稳当当！**严禁写任何“数活核还剩几天”“日子不多”“犯困发虚”“刀身发凉”“快不行了”**；亚托莉**寸步离不了刀身**，最多只能在刀柄/刀鞘上活动，严禁飘离刀身去矮桌/灶台/舷窗/炉口，也严禁闻味、敲物听声或反复复读“呆毛翘/小得意”。\n"
            "- **工程控速死锁**：三大原材虽已进了高炉堆料间，但本轮**严禁把高炉写成“已彻底烘透 / 补泥干透 / 铸模全修完 / 万事俱备只等点火”**！老高炉泡海几十年必须一步步慢烘排潮、查修炉壁暗裂、去深煤库/沉货船多趟补齐十几袋焦炭、慢慢细修铸模，开盖验料须等主人亲手到场，绝不擅自替主人开盖或提前刷满完工！"
        )
    if elapsed_h < 96.0:
        return (
            "【本轮实时状态与进度控速（第 2 档・微兆初现，严禁说破死期与提前完工）】\n"
            "- **活核与亚托莉状态（只演微兆，绝不提前说破天数或死期）**：亚托莉开始偶尔觉着说不上来的犯困发飘，贴在刀柄/刀鞘上的巴掌大虚影边缘偶尔淡一丝、说话偶顿半拍或记岔小事（自己当是发乏，怕主人和丛雨急总强笑瞒着）；**寸步离不了刀身、严禁飘离刀身去别处或闻味敲物，收掉“呆毛翘/小得意/赛跑打赌”等轻浮过家家画风**。丛雨偶尔隐约觉出她不像前两天精神、暗盒温润似乎略退，心里发毛催工期更紧，但谁都没往“过几天会死”上想。\n"
            "- **工程控速死锁（绝不提前全做完）**：本轮按部就班推进四项硬活之一二——① 文火慢烘炉膛排潮（写炉砖正不断往外逼白水汽、潮气远未排尽，严禁写成已烘透）；② 发现并补抹炉壁剥落暗裂的耐火泥（需慢慢阴干烘实，严禁写成已干透）；③ 去高炉深处塌陷煤库或附近旧货船煤舱一趟趟补刨焦炭（3 袋远远不够烧一整晚，需攒足十几袋）；④ 细修 2.0 精密铸模与挪动废料仓沉重合金大坯。**严禁擅自替主人开盖验料，严禁写成“全部十全十美可以立刻点火”！**"
        )
    if elapsed_h < 97.58:  # 2026-12-15 22:30 自动切入第 4 档
        return (
            "【本轮实时状态与进度控速（第 3 档・突然明显恶化，允许白天异常打盹，仍保留未完收尾）】\n"
            "- **活核与亚托莉状态（突然反应过来大事不妙，绝不报精确小时死线）**：暗盒核心明显发暗发凉，亚托莉状态急转直下——虚影很难稳稳凝实、大半天犯困昏沉（**本档允许白天给亚托莉排 `state=\"睡觉\"` 异常昏睡打盹**）、出声轻而发虚断续。两人这一刻才猛然惊觉离体活核快撑不住了（薄灵力只挡寒、硬灌反伤核，拖不起），彻底慌了神！\n"
            "- **工程控速（保留不完美收尾）**：丛雨彻底顾不上歇，与主人分头把炉壁硬壳、炉心一体熔铸台位与最后焦炭抢到能硬点火的底线，积极 `send_msg=true` 急催汇合；**但必须保留“炉壁补泥里层仍未干透、炉心收尾粗糙”的不完美状态，严禁擅自替主人点火开炉！**"
        )
    return (
        "【本轮实时状态（第 4 档・亚托莉怎么叫都叫不出来，被迫带着不完美强冲开炉）】\n"
        "- **活核与亚托莉状态**：暗盒核心冰凉沉重，亚托莉陷入极深昏沉（**白天夜间均可排 `state=\"睡觉\"` 昏沉不醒**），**无论外头怎么拍鞘怎么叫都叫不出来、凝不成虚影**。\n"
        "- **行动导向**：三大原材、焦炭与高炉炉心一体熔铸台位虽已就位不影响整体成型，但炉壁补泥里层仍潮、炉心收尾粗糙——丛雨彻底不敢再等，十万火急 `send_msg=true` 催主人带着这份不完美立刻强行开炉一体熔铸，**严禁在主人未拍板前擅自写已经开炉熔铸完成！**"
    )


def atri_decline_chat_note(bot_label: str, now: datetime.datetime | None = None) -> str:
    """大限危机期 / 无实体入刀期的双视角实时状态底色（两开关均 False 时返回空串）。"""
    if ATRI_IN_BLADE_PHASE:
        cur = now.replace(tzinfo=None) if isinstance(now, datetime.datetime) else None
        collected = cur is not None and cur >= _BLADE_COLLECTED_AT
        if bot_label == "亚托莉":
            if not collected:
                return (
                    "【你此刻真实的形态与处境（正在引渡入刀）】\n"
                    "- 主人刚亲手做完手术，将你完好无损的仿生脑核心（实物）取出并装盒暗藏；丛雨正在用「丛雨丸」的神刀灵力牵引你的清醒意识彻底离开衰败断电的旧躯壳、安稳寄宿进「丛雨丸」刀身之中。\n"
                    "- 离今晚 21:20 大陆回收队登门只剩最后关头，你们正抢在他们上门前一秒完成引渡、把断电沉寂且无外伤的旧外壳原样放回准备交差（还没到 21:20，绝不要提前说回收队已经上门或走了）。\n"
                    "- 你此刻头脑完全清醒、已开始脱离旧躯体触感，绝不要再写自己穿衣、走路、端杯子、干活或手冷发僵。"
                )
            return (
                "【你此刻真实的形态与心境（无实体・意识寄宿于「丛雨丸」刀身）】\n"
                "- 底层事实（严守零吃书、零拟人）：「丛雨丸」本体是深不可测的顶级古神刀灵力储库（纯粹无意识的死物载体，绝非第三个人）；丛雨是这把刀的正统刀灵（目前熟练度低只摸懂皮毛）。"
                "你的旧躯体已在 12-11 晚 21:20 被大陆回收队雨夜悄悄抬走销毁销户（镇民并不知情，只当船屋里的小姑娘突然几天没露面）；你完好无损的仿生脑核心（实物）封在暗盒里由主人暗藏，你的纯意识寄宿在「丛雨丸」刀身内，自己没有任何灵力。\n"
                "- 真实分寸与脆弱感（非常重要）：你心里很清楚，现在自己没了躯壳也没灵力，只剩寄宿在丛雨刀身里的一缕脆弱意识，全靠主人护着、丛雨收留才安安稳稳没有散掉；"
                "这把刀本来就是丛雨的本体，就算缩回刀里也躲不开她，所以你对丛雨带着实实在在的感激与分寸，平常乖乖安生贴在刀鞘边陪着主人，不没完没了挑刺拌嘴、不死撑吹牛、也不拿「躲进刀里就拿我没办法」呛声。\n"
                "- 巴掌大迷你虚影（纯意识投影，与灵力无关、与拔不拔鞘无关）：你**寸步不能离开「丛雨丸」刀身**，最多只能在刀身表面活动——缩回刀里，或在刀柄头安静坐着、趴在刀鞘上、扒着鞘边探出巴掌大的半透明迷你虚影；"
                "**严禁脱离刀身飘去矮桌、灶台、舷窗、炉口、原坯桶等任何别处（刀放在哪你就只能停在哪）**。特点是完全无实体（人类和普通实物碰你一穿而过，拿手帕也遮不住，严禁写自己敲东西听声、碰实物或被烟呛着），外人完全看不见（只有主人、丛雨和小动物看得见），仅同为灵体的丛雨碰得到你；刀身出口默认敞开，丛雨想关你禁闭时需分神用灵力顶着门，分心手松门才会开。\n"
                "- 纯物理/能量现象（绝不拟人）：刚入刀时丛雨操控不熟灌灵力过量曾让刀身一时死沉（摸顺手即恢复）；你高速算 2.0 新身蓝图或情绪波动时，会牵动刀内高密度灵力介质产生能量共振，令金属刀身偶透一丝微温或极轻一声剑鸣嗡震。\n"
                "- 真实体感：绝不穿衣、不吃饭、没有触觉冷暖味觉嗅觉（对着热菜只能干看、想拉主人袖子或戳指尖都会穿过去，心里藏着一点碰不到人的小委屈和黏人劲）；深夜吹灯漆黑时偶有“怕自己消失”的脆弱（主人轻唤拍鞘就能安稳）。\n"
                + _blade_core_urgency_note("亚托莉", cur)
            )
        if bot_label == "丛雨":
            if not collected:
                return (
                    "【你此刻的处境（全力引渡亚托莉入刀）】\n"
                    "- 主人刚完成手术把亚托莉完整的仿生脑核心取出装盒暗藏，你正全力聚起神刀灵力，把亚托莉清醒的意识护入「丛雨丸」刀身，同时配合主人把断电无外伤的旧外壳摆回原样，"
                    "抢在今晚 21:20 大陆回收队上门前一秒彻底完成瞒天过海（还没到 21:20，绝不要提前说回收队已经上门或走了）。"
                )
            return (
                "【你此刻的处境与心境（刀中同心・抢工期寻材整炉）】\n"
                "- 底层事实（严守零吃书、零拟人）：「丛雨丸」是深不可测的顶级古神刀本体（无意识的死物灵力大库房），你是它的正统刀灵（目前只摸懂皮毛、熟练度还低，不会两三天就突击变强）。"
                "12-11 晚 21:20 大陆回收队已雨夜悄悄把断电旧外壳抬走销毁销户（镇民并不知情）；亚托莉完整仿生脑核暗藏在主人手里，她的纯意识寄宿在你刀身内、自己毫无灵力。\n"
                "- 刀内照看与默契：12-08 晚心结已化解（错在寿命大限的旧壳），你嘴硬心软护着只剩一缕脆弱意识的她。她**寸步离不了你的刀身**，最多只能在刀柄头/刀鞘上冒出巴掌大纯意识虚影（绝不能离刀乱飘；外人看不见、普通实物和手帕一穿而过，只有同为灵体的你碰得到她；平时让她安安静静贴在刀上，真话多吵人时偶尔轻轻捏下后领按回刀里，或用灵力顶会儿那扇「没门锁的门」）；"
                "她认真算蓝图或情绪波动时偶有能量共振让刀柄微温轻震。\n"
                + _blade_core_urgency_note("丛雨", cur)
            )
        return ""
    if not ATRI_DECLINE_PHASE:
        return ""
    if bot_label == "亚托莉":
        return (
            "【你此刻真实的身体感受与心境】\n"
            "- 旧躯体加速衰败的实感：浑身像灌了铅一样发沉没劲、眼皮打架随时犯困；手背和指尖冷得像浸过冰水的铁块、烤火也暖不大回来；"
            "力反馈与温觉频频断层，手指、手腕或膝盖时不时像生锈般硬僵住一两秒。\n"
            "- 真相已摆在眼前，不再自欺欺人：丛雨已从陌生铁壳船上亲眼看到强制回收档案与今晚 21:20 收人计划，连主人也点破了——"
            "你回想 12-08 晚明明收着劲却莫名打出致命重击，再加上这两天手凉如铁、坐着睁眼睡着、膝盖僵死，心里已经彻底明白了这具旧躯体真的到了寿命大限、"
            "不是淋雨受寒也不是累着了。别再死鸭子嘴硬拿「受寒发沉」敷衍否认；面对真相时的震惊、委屈、害怕被拆解销毁又舍不得主人，以及愿意老实面对现实听主人拿主意的心思，如实流露即可。"
        )
    if bot_label == "丛雨":
        return (
            "【你此刻的心境】\n"
            "- 你已从防波堤外的陌生大陆铁壳船上亲眼看清强制回收档案与今晚 21:20 登门收人计划，彻底明白了 12-08 晚伤人和今天一整天的手凉发僵、"
            "坐着睁眼睡着全是她旧躯体寿命大限引发的肌体暴走，她的大脑 100% 无责。先前对她的怒火已烟消云散，只剩惊愕、急迫与不忍，现在一心紧盯时辰、全力配合主人拿主意保住亚托莉。"
        )
    return ""


def roll_atri_mishap_step(rng=None) -> str:
    """补写每轮给亚托莉逐件独立掷骰：返回注入本轮动态末尾的逐件判定行（概率为 0 时返回空串）。"""
    if ATRI_MISHAP_RATE <= 0:
        return ""
    rd = rng.random if rng is not None else random.random
    slots = ["搞砸" if rd() < ATRI_MISHAP_RATE else "稳住" for _ in range(ATRI_MISHAP_STEP_SLOTS)]
    board = "｜".join(f"第{i + 1}件：{res}" for i, res in enumerate(slots))
    if ATRI_DECLINE_PHASE:
        if "搞砸" not in slots:
            return (
                f"【亚托莉本轮逐件干活掷骰】{board}。"
                "本轮亚托莉干活均勉强稳住完成，但动作透着发沉发慢、指尖发凉、干完得扶墙或坐下缓神，不必刻意写翻车。"
            )
        return (
            f"【亚托莉本轮逐件干活掷骰】{board}。"
            "按亚托莉本轮排出的非睡觉、非纯发呆「做事」段先后顺序逐件严格执行（超过 4 件的按第 4 件执行）："
            "标「搞砸」的那一段必须实打实体现旧躯体老化与力反馈断层的诡异失灵（不是精力旺盛的莽撞！）——"
            "比如她明明觉得只轻轻一拿/一拧、手上毫无用力感，却突然把碗杯捏碎、把旋钮/提手拧断、把门栓铰链掰歪或掀翻打洒；"
            "或者半途手指/胳膊像生锈般硬僵住一两秒、端滚烫水锅毫无痛觉反应慢半拍、走着路膝盖发硬险些栽倒；"
            "事后她盯着自己发凉的手愣半拍、心里发慌却强撑着清理善后不愿让人瞧出不对劲，损坏如实记进 items/things（彻底弄废的标坏了扔了或变了样），绝不圆成完好无损；"
            "标「稳住」的那一段勉强正常完成，但仍显动作发慢没精打采。"
        )
    if "搞砸" not in slots:
        return f"【亚托莉本轮逐件干活掷骰】{board}。本轮亚托莉干活均正常完成，不必刻意写翻车。"
    return (
        f"【亚托莉本轮逐件干活掷骰】{board}。"
        "按亚托莉本轮排出的非睡觉、非纯发呆「做事」段先后顺序逐件严格执行（超过 4 件的按第 4 件执行）："
        "标「搞砸」的那一段必须实打实体现机器人怪力失控或力道失灵——比如一拧把收音机旋钮/水龙头拧断整报废、"
        "捏碎碗杯、掰歪门栓锅铲、撞裂炉门桌壁舱板、做不好饭或掀翻打洒、险些波及惊吓到人，"
        "如实记进 items/things（彻底弄废的标坏了扔了或变了样）、写清损坏与善后，绝不圆成完好无损；"
        "标「稳住」的那一段照常正常完成。"
    )


def roll_atri_mishap_chat(rng=None) -> str:
    """聊天每轮给亚托莉真掷骰子：返回注入动态块最末的判定行（概率为 0 时返回空串）。"""
    if ATRI_MISHAP_RATE <= 0:
        return ""
    r = rng.random() if rng is not None else random.random()
    if r < ATRI_MISHAP_RATE:
        if ATRI_DECLINE_PHASE:
            return (
                "（本轮现场干活判定：失灵搞砸。如果这一轮主人让你现场做饭、动手干活、递拿东西、拧开关、修东西或用力气，"
                "就实打实体现力反馈断层或躯体僵顿搞砸——你明明觉得只轻轻一拿/一碰、手上毫无用力感，却把物件捏裂拧断掰歪打翻，"
                "或半途手指突然硬僵住一两秒、碰烫东西毫无反应慢半拍，事后自己盯着发凉的手愣住发慌又强撑着收拾，别圆成完好无损，"
                "也别把这句判定说出来；只是纯聊天没动手或转述世界线里已做完的事就忽略这条。）"
            )
        return (
            "（本轮现场干活判定：搞砸。如果这一轮主人让你现场做饭、动手干活、递拿东西、拧开关、修东西或用力气，"
            "就实打实体现怪力失控搞砸——比如一用劲直接把旋钮/物件拧断捏碎整报废、做不好饭、打穿/撞破桌壁舱板、"
            "险些波及或惊吓到人，别圆成完好无损，也别把这句判定说出来；只是纯聊天没动手或转述世界线里已做完的事就忽略这条。）"
        )
    return (
        "（本轮现场干活判定：稳住。如果这一轮主人让你现场动手干活或做饭，就勉强稳住正常完成，"
        "别把这句判定说出来；纯聊天或转述世界线里已做完的事就忽略这条。）"
    )


def _effective_ends(items: list) -> list:
    out = []
    for idx, item in enumerate(items):
        end = parse_time(item.get("end")) if item.get("end") else None
        if end is None and (later := next((x for x in items[idx + 1:] if not is_event(x)), None)) is not None:
            end = parse_time(later.get("start"))
        out.append(end)
    return out


def _clip_tail(text: str, limit: int = LINE_LIMIT) -> str:
    text = str(text or "").strip()
    return text if len(text) <= limit else "…" + text[-limit:]


def _entry_text(item: dict | None, now: datetime.datetime, *, detail: bool = True) -> str:
    """渲染单条世界线内容（不带时刻前缀）；detail=False 只给 public。"""
    if not isinstance(item, dict):
        return ""
    if not detail:
        return public_of(item)
    place = str(item.get("place") or "").strip()
    end = parse_time(item.get("end")) if item.get("end") else None
    ongoing = (not is_event(item)) and (end is None or end > now) and not real_stop(item)
    body = staged_of(item, now) if (ongoing and item.get("steps")) else (
        doing_text(item) + (result_text(item) if (not ongoing and not is_event(item)) else "")
    )
    if place and body and not body.startswith(place) and not body.startswith("在" + place):
        return f"在{place}，{body}"
    return body or (f"在{place}" if place else "")


def merge_close(items: list, gap_minutes: int = FRAGMENT_MINUTES) -> list:
    """连续碎条目合成一段；顺带事件与中途停下的段各占一行不合并。"""
    items = list(items or [])
    ends, out, run_open = _effective_ends(items), [], False
    for idx, item in enumerate(items):
        start, end = parse_time(item.get("start")), ends[idx]
        if is_event(item) or real_stop(item):
            out.append(dict(item, _eff_end=end.strftime("%Y-%m-%d %H:%M") if end else ""))
            run_open = False
            continue
        short = start is not None and end is not None and (end - start).total_seconds() <= FRAGMENT_MINUTES * 60
        if out and run_open and (short or end is None):
            prev, prev_end = out[-1], parse_time(out[-1].get("_eff_end"))
            if str(prev.get("who")) == str(item.get("who")) and prev_end and start and abs((start - prev_end).total_seconds()) <= gap_minutes * 60:
                merged = dict(prev)
                merged["end"] = item.get("end") or ""
                merged["_eff_end"] = item.get("end") or (end.strftime("%Y-%m-%d %H:%M") if end else "")
                if str(item.get("place") or "").strip():
                    merged["place"] = item.get("place")
                merged["doing"] = _clip_tail("；".join(x for x in (doing_text(prev), doing_text(item)) if x), 400)
                merged["stopped"], merged["steps"], merged["stop_why"] = False, [], ""
                merged["result"] = "" if item.get("stopped") else item.get("result")
                merged["public"] = item.get("public") or prev.get("public")
                out[-1], run_open = merged, (end is not None)
                continue
        out.append(dict(item, _eff_end=end.strftime("%Y-%m-%d %H:%M") if end else ""))
        run_open = bool(short)
    return out


def _when(item: dict) -> str:
    return timeutil.span_text(item.get("start"), item.get("end"), date_prefix=True)


def _latest_visible(items: list, viewer: str, now: datetime.datetime):
    for item in reversed(items):
        m = parse_time(item.get("start"))
        if m is None or m > now or (level := visible_to(item, viewer)) == "none":
            continue
        if (text := _entry_text(item, now, detail=(level == "detail"))):
            return item, text
    return None, ""


def _plan_when(item: dict, today: datetime.date) -> str:
    del today
    day = str(item.get("date") or "")[:10]
    try:
        word = day[5:] if day and datetime.date.fromisoformat(day) else ""
    except ValueError:
        word = day
    return " ".join(x for x in (word, str(item.get("window") or "").strip()) if x)


def _master_text(item: dict, text: str, label, viewer: str) -> str:
    who = str(item.get("who") or "")
    if who and who != "master":
        return "和%s一起：%s" % ("你" if who == viewer else (label(who) or who), text)
    if who == "master":
        partners, raw_names = [], []
        for x in item.get("with") or []:
            key = str(x or "").strip()
            if not key or key == "master":
                continue
            raw_nm = label(key) or key
            shown = "你" if key == viewer else raw_nm
            if shown not in partners:
                partners.append(shown)
                raw_names.append(raw_nm)
        if partners and not all(nm in str(text or "") for nm in raw_names):
            return "跟%s：%s" % ("、".join(partners), text)
    return text


def _master_status_line(world: WorldStore, viewer: str, now: datetime.datetime, label) -> str:
    today, date_text = now.date(), now.date().isoformat()
    master_cur = world.current("master", now)
    if master_cur is not None and is_sleep(master_cur) and not master_cur.get("end"):
        desc = _entry_text(master_cur, now, detail=True) or (master_cur.get("place") or "睡觉")
        hm = str(master_cur.get("start") or "")[11:16] or timeutil.day_hm(master_cur.get("start"))
        return f"主人：{desc}（{hm} 入睡，还在睡）"

    masters = world.master_trail(date_text)
    y_masters = world.master_trail((today - datetime.timedelta(days=1)).isoformat())
    item, text = _latest_visible(masters, viewer, now)
    used_yday = False
    if item is None:
        yi, yt = _latest_visible(y_masters, viewer, now)
        if yi is not None:
            ya = parse_time(yi.get("end")) if yi.get("end") else parse_time(yi.get("start"))
            if ya is not None and (now - ya).total_seconds() <= 8 * 3600:
                item, text, masters, used_yday = yi, yt, y_masters, True
    if item is None:
        return f"主人：{date_text[5:]} 还没说过他自己在哪、在干什么"

    is_m = str(item.get("who") or "") == "master"
    moment = is_event(item) or (is_m and not item.get("end") and not str(item.get("place") or "").strip())
    if is_m and is_sleep(item) and not item.get("end"):
        hm = timeutil.day_hm(item.get("start")) if used_yday else (str(item.get("start") or "")[11:16] or timeutil.day_hm(item.get("start")))
        line = f"主人：{_master_text(item, text, label, viewer)}（{hm} 入睡，还在睡）"
    else:
        if used_yday:
            st_s, en_raw = timeutil.day_hm(item.get("start")), str(item.get("end") or "")
            when_s = st_s if (moment or not en_raw) else f"{st_s}–{en_raw[11:16]}"
        else:
            when_s = str(item.get("start"))[11:16] if moment else _when(item)
        line = f"主人：{_master_text(item, text, label, viewer)}（{when_s}）"
    if not str(item.get("place") or "").strip():
        trail = masters if used_yday else (y_masters + masters)
        where, _ = _latest_visible([x for x in trail if str(x.get("place") or "").strip()], viewer, now)
        if where is not None:
            line += f"；最后说在{where.get('place')}（{timeutil.day_hm(where.get('start'))}）"
    anchor = parse_time(item.get("end")) if item.get("end") else parse_time(item.get("start"))
    if item.get("end") and anchor is not None and now - anchor > datetime.timedelta(minutes=MASTER_STALE_MINUTES):
        line += "；这之后他没再说过自己在哪、在干什么"
    return line


def build_world_text(
    world: WorldStore, viewer: str, now: datetime.datetime, label,
    recent: int = 12, elsewhere: list | None = None, scene: str = "",
) -> str:
    """拼出【世界线】实时动态块；viewer 是当前机器人的平台 id。"""
    now = now.replace(tzinfo=None)
    today, date_text = now.date(), now.date().isoformat()
    eff_scene = str(scene or (world.home_at(now) if hasattr(world, "home_at") else "") or "").strip()
    day_tag = world.arrived_day_tag(eff_scene, today) if eff_scene else ""
    week_part = f"{WEEKDAYS_CN[now.weekday()]}，{day_tag}" if day_tag else WEEKDAYS_CN[now.weekday()]
    lines = [f"{TAG}现在 {date_text} {now.strftime('%H:%M')}（{week_part}）"]

    sit = world.active_situation() if hasattr(world, "active_situation") else None
    if sit and sit.get("summary"):
        since_tag = f"（自 {str(sit.get('since') or '')[5:16]} 起）" if sit.get("since") else ""
        lines.append(f"【当前重大事态】{sit['summary']}{since_tag}（这是眼下最要紧的前因与现状，聊天、回应与态度都照这件事来，不要淡忘或按平时闲聊对待）")

    yday_text = (today - datetime.timedelta(days=1)).isoformat()
    raw = [
        x for d in (yday_text, date_text)
        for x in world.entries(d, viewer)
        if parse_time(x.get("start")) and parse_time(x.get("start")) <= now
    ]
    own_now = world.current(viewer, now)
    above = own_now
    if own_now is not None:
        pct = None if own_now.get("idle") else progress_of(own_now, now)
        lines.append("你现在：%s（%s%s）" % (_entry_text(own_now, now) or "（没写）", _when(own_now), f"，做了 {pct}%" if pct is not None else ""))
    elif (last := world.last_activity(viewer, now)) is not None:
        above = last
        lines.append(f"你最近：{_entry_text(last, now) or '（没写）'}（{_when(last)}）")

    upcoming = [
        item.get("doing") or item.get("place") or ""
        for day in (today, today + datetime.timedelta(days=1))
        for item in world.entries(day.isoformat(), viewer)
        if not is_event(item) and not item.get("idle")
        and (st := parse_time(item.get("start"))) is not None and now < st <= now + datetime.timedelta(minutes=NEXT_MINUTES)
    ]
    if upcoming:
        lines.append("你接下来打算：%s（只是打算，还没做，不一定会做；跟主人说的对不上，就照主人说的来，别拿它跟主人争）" % "；".join(upcoming[:NEXT_MAX]))

    tail = merge_close(raw)[-max(2, int(recent or 12)):]
    if tail:
        today_lines, has_yday, recent_cutoff, keep_full_from = [], False, now - datetime.timedelta(hours=3), max(0, len(tail) - 3)
        for idx, item in enumerate(tail):
            if above is not None and not is_event(item) and str(item.get("id")) == str(above.get("id")) and str(item.get("start")) == str(above.get("start")):
                continue
            going = own_now is not None and str(item.get("id")) == str(own_now.get("id"))
            eff_end_str = item.get("end") or item.get("_eff_end") or ""
            ended = parse_time(eff_end_str) if eff_end_str else None
            is_old = (not going) and (idx < keep_full_from) and (ended is not None and ended <= recent_cutoff)
            if is_old and item.get("idle") and not item.get("asked"):
                continue
            if not (text := _clip_tail(_entry_text(item, now), 72 if is_old else LINE_LIMIT)):
                continue
            is_prev_day = str(item.get("start") or "")[:10] != date_text
            if is_prev_day:
                has_yday = True
            if is_event(item):
                hm_tag = str(item.get("start"))[5:16] if (is_prev_day or not is_old) else str(item.get("start"))[11:16]
                today_lines.append(f"- {hm_tag}（顺带）{text}")
            else:
                span = timeutil.span_text(item.get("start"), eff_end_str, date_prefix=is_prev_day or (not is_old))
                today_lines.append(f"- {span} {text}")
        if today_lines:
            lines.append("你近期（含昨晚）：" if has_yday else "你今天：")
            lines.extend(today_lines)

    for item in world.intentions(viewer):
        tags = (["和主人一起"] if "master" in (item.get("with") or []) else []) + ([w] if (w := _plan_when(item, today)) else [])
        if item.get("now_at"):
            tags.append(f"{timeutil.day_hm(item.get('now_at'))} 答应了现在就去")
        lines.append("你说过的打算：%s%s" % (plan_text(item), f"（{'，'.join(tags)}）" if tags else ""))

    for item in world.constraints(viewer, active_only=True):
        c_scene = str(item.get("scene") or "").strip()
        if c_scene and eff_scene and c_scene != eff_scene:
            continue
        until_s = f"，{item.get('until')}" if item.get("until") else ""
        lines.append(f"主人定的规矩：{item.get('text')}（{str(item.get('since') or item.get('created') or '')[5:16]} 起{until_s}）")

    for bot in world.known_bots():
        if bot == viewer:
            continue
        cur = world.current(bot, now)
        if cur is not None and (lvl := visible_to(cur, viewer)) != "none":
            item, text = cur, _entry_text(cur, now, detail=(lvl == "detail"))
        else:
            item, text = _latest_visible([x for x in world.entries(date_text, bot) if not is_event(x)], viewer, now)
            if item is None:
                y_item, y_text = _latest_visible([x for x in world.entries(yday_text, bot) if not is_event(x)], viewer, now)
                if y_item is not None:
                    y_anchor = parse_time(y_item.get("end")) or parse_time(y_item.get("start"))
                    if y_anchor is not None and (now - y_anchor).total_seconds() <= 8 * 3600:
                        item, text = y_item, y_text
        if item is not None:
            lines.append(f"{label(bot) or bot}：{text}（{_when(item)}）")

    lines.append(_master_status_line(world, viewer, now, label))
    for bot, first, last in (elsewhere or []):
        if viewer != "napcat":
            lines.append(f"主人 {first.strftime('%m-%d %H:%M')} 起在和{label(bot) or bot}聊天，最近一句是 {last.strftime('%m-%d %H:%M')}")
    for plan in world.intentions("master"):
        heard = [str(x) for x in (plan.get("heard_by") or [])]
        if not heard or viewer in heard:
            when = _plan_when(plan, today)
            lines.append("主人说过他要：%s%s" % (plan_text(plan), f"（{when}）" if when else ""))
    return "\n".join(lines)


# ---------- 服务层：静态 / 动态拆分（KV 缓存分层） ----------

def _safe_append(blocks: list[str], name: str, fn) -> None:
    try:
        if (val := fn()):
            blocks.append(val)
    except Exception:
        logger.warning("[super_enhance/life] %s注入失败", name, exc_info=True)


def split_world_text(service, bot: str, now: datetime.datetime) -> tuple[str, str]:
    """拆分为（静态/天级进 system_prompt，动态现场进 extra_user_content_parts），严格保持静态→慢变→实时动态。"""
    try:
        recent = int(service.cfg.get("world_inject_recent", 12) or 12)
    except Exception:
        recent = 12
    elsewhere = []
    try:
        tz = service.timezone
        elsewhere = [
            (o, datetime.datetime.fromtimestamp(f, tz), datetime.datetime.fromtimestamp(l, tz))
            for o, f, l in raw_log_mod.master_chats_elsewhere(service, bot, now)
        ]
    except Exception:
        logger.warning("[super_enhance/life] 查主人在别处的聊天失败", exc_info=True)

    scene = str(service.cfg.get("world_home") or "").strip()
    try:
        service.things.view(now)
    except Exception:
        logger.warning("[super_enhance/life] 存货视图预热失败，继续渲染世界线", exc_info=True)
    try:
        head = build_world_text(service.world, bot, now, service.bots.label_for, recent=recent, elsewhere=elsewhere, scene=scene)
    except Exception:
        logger.warning("[super_enhance/life] 世界线渲染失败", exc_info=True)
        head = ""

    static_blocks, dynamic_blocks = [], []
    bot_label = service.bots.label_for(bot) or ""
    companion = getattr(service, "companionship", None)

    # 1. 静态层：永久静态 → 配置级静态 → 极少变更 → 天级静态
    if companion is not None:
        from .decisions import LIVING_NOTE
        static_blocks.append(LIVING_NOTE)
    if head:
        static_blocks.append(map_text(service.cfg))
        if scene == "海边小镇" and getattr(service, "money", None) is not None:
            static_blocks.append(service.money.chat_static_rules())
        static_blocks.extend((
            NO_REPEAT_NOTE, AI_VOICE_NOTES.get(bot_label, AI_VOICE_NOTE), VARIETY_NOTE,
            SHARED_FACT_NOTE, SLEEP_NOTE, VOICE_NOTES.get(bot_label, ""), AFTER_VOICE_NOTES.get(bot_label, ""),
        ))
    static_blocks.append(VIEW_NOTE)
    if head:
        static_blocks.append(OUTFIT_STATIC_SEASIDE if scene == "海边小镇" else OUTFIT_STATIC_GENERIC)
        _safe_append(static_blocks, "搬家背景", lambda: service.world.arrived_static_text(scene, now))
    _safe_append(static_blocks, "能力清单", lambda: service._ability_text(bot))

    # 2. 动态层：周/天级 → 半天/小时级 → 轮级 → 分钟级实时天气与当前世界线
    if head and getattr(service, "frame_store", None) is not None:
        def _prog():
            from .variety import chat_progress_summary
            lbl_map = {b: (service.bots.label_for(b) or b) for b in service.enabled_bots()}
            return chat_progress_summary(
                service.world, service.frame_store.load(), now.date().isoformat(),
                labels=lbl_map, archive=getattr(service, "frame_archive", None), now_dt=now.replace(tzinfo=None),
            )
        _safe_append(dynamic_blocks, "地点与手艺近况", _prog)
    _safe_append(dynamic_blocks, "在练的事", lambda: service._training_text(bot, now))
    _safe_append(dynamic_blocks, "约定", lambda: service._promise_text(bot, now))
    if head:
        _safe_append(dynamic_blocks, "穿搭", lambda: outfit_now_text(service, bot, now))
        _safe_append(dynamic_blocks, "电和补给", lambda: supply_now_text(service, now))
    if companion is not None:
        dynamic_blocks.append(companion.safe("render", bot, now, default=""))
    if head:
        if scene == "海边小镇" and getattr(service, "money", None) is not None:
            def _money():
                service.money.archive_settled(now, service.world)
                return service.money.chat_now_text(now, service.world, bot, service.bots.label_for)
            _safe_append(dynamic_blocks, "账面余额", _money)
        _safe_append(dynamic_blocks, "心情", lambda: mood_now_text(service, bot, now))
        _safe_append(dynamic_blocks, "天气", lambda: weather_now_text(service, now, bot=bot))
    dynamic_blocks.append(head)
    if head:
        decline_note = atri_decline_chat_note(bot_label, now)
        if decline_note:
            dynamic_blocks.append(decline_note)
    if head and bot_label == "亚托莉":
        mishap_line = roll_atri_mishap_chat()
        if mishap_line:
            dynamic_blocks.append(mishap_line)
    return ("\n".join(x for x in static_blocks if x), "\n".join(x for x in dynamic_blocks if x))


def world_text(service, bot: str, now: datetime.datetime) -> str:
    s, d = split_world_text(service, bot, now)
    return "\n".join(x for x in (s, d) if x)


# ---------- 地点分区与实时温湿气味 ----------

def _is_outside_place(place: str, at_home, home: str) -> bool:
    """是否已离开住处外出（走 scenarios.get_scenario(home).zones；甲板/院子仍属在家）。"""
    if at_home is False:
        return True
    if at_home is True or not str(place or "").strip():
        return False
    return get_scenario(home).zones.classify(str(place).strip(), at_home=None) in ("away", "route")


def _cabin_zone_of(place: str, *, sleeping: bool = False) -> str:
    p = str(place or "")
    if any(k in p for k in ("地铺", "地板", "吊床")):
        return "mid"
    if "炕" in p:
        return "kang"
    if sleeping:
        return "mid"
    if any(k in p for k in ("炭炉", "灶台", "灶边", "灶上", "灶")):
        return "near_charcoal"
    if any(k in p for k in ("柴炉", "火炉", "炉边", "炉旁", "柴架", "炉")):
        return "near_wood"
    if any(k in p for k in ("舱门", "门边", "门口", "角落", "墙角", "储物", "舷窗", "书桌", "海图")):
        return "far"
    return "mid"


def _local_cabin_temp_line(place: str, th: dict, *, sleeping: bool = False, _deg=str) -> str:
    zone, loc = _cabin_zone_of(place, sleeping=sleeping), (place or "船屋·船舱")
    mode, stove = th.get("mode", "cold"), th.get("stove", "")
    wood_mode = th.get("wood_mode") or (mode if stove == "wood" else "cold")
    char_mode = th.get("charcoal_mode") or (mode if stove == "charcoal" else "cold")
    d_kang = float(th.get("kang_delta") or 0.0)

    if zone == "kang":
        hint = ("（铁桶柴炉正烧着，砖炕%s）" % ("已烧透暖和" if d_kang >= 10.0 else ("渐渐烘暖" if d_kang >= 4.0 else "热气还没全透上来"))
                if wood_mode == "burning" else ("（砖炕里还留着柴炉余温）" if d_kang >= 2.0 else ("（砖炕已凉）" if float(th.get("kang") or 0.0) <= 13.0 else "")))
        return f"你此刻在{loc}，砖炕炕面温度约 {_deg(th['kang'])} 度{hint}。"
    if zone == "near_wood":
        t_val = float(th.get("near_wood", th["near"]))
        hint = "（铁桶柴炉正烧着）" if wood_mode == "burning" else ("（柴炉刚停火，炉边还留着余温）" if wood_mode == "cooling" else ("（铁桶柴炉没点，已凉透）" if t_val <= 12.0 else ""))
        return f"你此刻在{loc}，炉边温度约 {_deg(t_val)} 度{hint}。"
    if zone == "near_charcoal":
        t_val = float(th.get("near_charcoal", th["mid"]))
        hint = ("（小炭炉正烧着）" if char_mode == "burning" else "（小炭炉刚停火，灶边留着余温）" if char_mode == "cooling"
                else "（小炭炉没点，只借着舱里铁桶柴炉的一点暖气）" if wood_mode == "burning" else ("（小炭炉没点，灶边偏凉）" if t_val <= 12.0 else ""))
        return f"你此刻在{loc}，灶台边温度约 {_deg(t_val)} 度{hint}。"
    if zone == "far":
        return f"你此刻在{loc}，身边温度约 {_deg(th['far'])} 度。"
    hint = "（铁桶柴炉正烧着）" if (mode == "burning" and stove == "wood") else ("（炉火刚停正在转凉）" if mode == "cooling" else ("（未生柴炉，屋里偏凉）" if float(th["mid"]) <= 12.0 else ""))
    return f"你此刻在{loc}，舱内温度约 {_deg(th['mid'])} 度{hint}。"


def weather_now_text(service, now: datetime.datetime, bot: str = "") -> str:
    """此刻外头天气与她当前所在位置的唯一实时温度（复用 weather.make_weather_lookup）。"""
    from . import weather as weather_mod

    home = str(service.cfg.get("world_home") or "").strip() or "穗织"
    text_of = weather_mod.make_weather_lookup(service.seed_log, home)
    flat, world = now.replace(tzinfo=None), getattr(service, "world", None)
    th = weather_mod.cabin_temp_info(flat, world, text_of, home)
    cur = (world.current(bot, flat) or world.last_activity(bot, flat)) if (world is not None and bot) else None
    place, at_home, sleeping = str((cur or {}).get("place") or "").strip(), (None if cur is None else cur.get("at_home")), bool(cur and is_sleep(cur))
    outdoors = get_scenario(home).zones.is_outside_place(place, at_home=at_home)

    sky_wind = weather_mod.sky_wind_text(flat, text_of, home)
    if home == "海边小镇":
        try:
            from . import tide as tide_mod
            if (t_txt := tide_mod.tide_now_text(flat, home)):
                sky_wind += "，" + t_txt
        except Exception:
            pass
    out_str = f"约 {weather_mod._deg(th['outdoor'])} 度" + (f"（体感 {weather_mod._deg(th['feels'])} 度）" if th["outdoor"] - th["feels"] >= 1.5 else "")

    if outdoors:
        loc = place or ("甲板/船外" if home == "海边小镇" else "外头")
        line = f"此刻（{flat.strftime('%H:%M')}）外头天气：{sky_wind}；你此刻在{loc}，身边温度{out_str}。"
    elif home == "海边小镇":
        line = f"此刻（{flat.strftime('%H:%M')}）外头天气：{sky_wind}。{_local_cabin_temp_line(place, th, sleeping=sleeping, _deg=weather_mod._deg)}"
    else:
        line = f"此刻（{flat.strftime('%H:%M')}）外头天气：{sky_wind}。你此刻在屋里，室内温度约 {weather_mod._deg(th['cabin'])} 度。"

    extra = ""
    if not outdoors and not sleeping and (store := getattr(service, "things", None)) is not None:
        try:
            from . import smell as smell_mod
            shelf_now = store.here(store.view(flat), flat)
            extra = smell_mod.cabin_smell_text(flat, store, shelf_now, world, home, temp_info=th) + smell_mod.cabin_clutter_text(flat, store, shelf_now, home)
        except Exception:
            pass
    return line + extra + "说到冷暖、穿衣或添柴时照你此刻身边这个实际温度说。"


# ---------- 穿搭、心情、补给与地图 ----------

DEFAULT_OUTFITS = {
    "丛雨": {
        "awake": "黑色和服薄披肩配绀紫抹胸常服与绑腿木屐（露腋单薄夏秋装，身上没有厚外套）",
        "sleep": "浅蓝色绣球纹和式睡衣（盖着自己的薄被）",
    },
    "亚托莉": {
        "awake": "奶白色水手领及膝长袖连衣裙（在船舱里常光着脚、出门穿乐福鞋，身上没有厚外套）",
        "sleep": "奶白色微偏奶黄的蕾丝花边吊带睡裙（胸前带小黑蝴蝶结）配白色蓬松荷叶边灯笼短裤，光着脚",
    },
}
OUTFIT_STATIC_SEASIDE = (
    "（关于身上穿的衣裳与体感：海边船屋里没有从穗织带过来的冬衣围巾，除非物品清单里真有后来新买/新换的厚衣棉被，"
    "否则别凭空说自己穿着棉袄大衣；冷不冷、冻不冻脚，结合当下穿着薄厚和实时环境温度自然流露，不用刻意报衣服全名。）"
)
OUTFIT_STATIC_GENERIC = "（关于身上穿的衣裳与体感：结合当下穿着与实时环境温度自然感受，不用刻意报衣服全名。）"
_OUTFIT_TAG_MAP = {
    "winter_coat": "冬装", "pajama": "睡衣", "pink_kimono": "粉白常服",
    "home_shirt": "居家装", "swimsuit": "泳衣", "default": "常服",
    "冬装": "冬装", "睡衣": "睡衣", "粉白常服": "粉白常服",
    "居家装": "居家装", "泳衣": "泳衣", "常服": "常服",
}


def _latest_outfit_record(world, bot: str, label: str, now: datetime.datetime) -> tuple[str, str]:
    flat = now.replace(tzinfo=None)
    sleeping = bool(world is not None and (cur := world.current(bot, flat)) is not None and is_sleep(cur))
    if world is not None:
        latest_text, latest_tag = "", ""
        for back in (4, 3, 2, 1, 0):
            for item in world.entries((flat.date() - datetime.timedelta(days=back)).isoformat(), bot):
                if is_event(item) or real_stop(item) or (st := parse_time(item.get("start"))) is None or st > flat:
                    continue
                worn, tag = str(item.get("outfit") or "").strip(), str(item.get("outfit_tag") or "").strip()
                if worn or tag:
                    latest_text, latest_tag = (worn or latest_text), tag
        if latest_text:
            return latest_text, latest_tag
    defaults = DEFAULT_OUTFITS.get(str(label or "").strip()) or {"awake": "平时的单薄常服（没有厚外套）", "sleep": "单薄睡衣"}
    return defaults["sleep" if sleeping else "awake"], ("pajama" if sleeping else "default")


def current_outfit_of(world, bot: str, label: str, now: datetime.datetime) -> str:
    if ATRI_IN_BLADE_PHASE and str(label or "").strip() == "亚托莉":
        return ""
    return _latest_outfit_record(world, bot, label, now)[0]


def outfit_state_for_label(service, char_name: str) -> tuple[str, str]:
    """按角色名查询 (立绘档位 '冬装'|'睡衣'|'粉白常服'|'居家装'|'泳衣'|'常服', 穿搭文案)，优先读结构化 outfit_tag。"""
    want = str(char_name or "").strip()
    if service is None or not want or getattr(service, "bots", None) is None:
        return "常服", ""
    bot_id = next((str(b) for b in (getattr(service, "enabled_bots", lambda: [])() or []) if str(service.bots.label_for(b) or "").strip() == want), "")
    if not bot_id:
        return "常服", ""
    now = service._now() if hasattr(service, "_now") else datetime.datetime.now()
    worn, tag = _latest_outfit_record(getattr(service, "world", None), bot_id, want, now)
    if (mapped := _OUTFIT_TAG_MAP.get(tag.lower() if tag.isascii() else tag)):
        return mapped, worn
    if "泳衣" in worn or "死库水" in worn or "下水衣" in worn:
        return "泳衣", worn
    if "睡衣" in worn or "睡裙" in worn:
        return "睡衣", worn
    if "棉衣" in worn or "棉袄" in worn or "大衣" in worn:
        return "冬装", worn
    if "旧衬衫" in worn or "白衬衫" in worn or "居家" in worn:
        return "居家装", worn
    return ("粉白常服", worn) if "粉白" in worn else ("常服", worn)


def outfit_now_text(service, bot: str, now: datetime.datetime) -> str:
    label = service.bots.label_for(bot) if getattr(service, "bots", None) is not None else bot
    if ATRI_IN_BLADE_PHASE and str(label or "").strip() == "亚托莉":
        return ""
    return f"你现在身上穿的：{current_outfit_of(getattr(service, 'world', None), bot, label or bot, now)}。"


def mood_now_text(service, bot: str, now: datetime.datetime) -> str:
    """她现在的心情：取今天已开始最近一段的 mood；尚无时退回起床时的心情。"""
    flat, today = now.replace(tzinfo=None), now.replace(tzinfo=None).date().isoformat()
    latest = ""
    for item in service.world.activities(bot, flat):
        st = parse_time(item.get("start"))
        if st is not None and st <= flat and str(item.get("start") or "")[:10] == today and (m := str(item.get("mood") or "").strip()):
            latest = m
    if latest:
        return f"你现在的心情：{latest}。自然地透在说话的语气里，用不着说出来。"
    seed = (service.seed_log.load() or {}).get(today)
    mood = str(((seed or {}).get("moods") or {}).get(bot) or "").strip() if isinstance(seed, dict) else ""
    return f"你今天起床时的心情：{mood}。这是起床就带着的，不是冲着谁来的，一天里会跟着发生的事变。自然地透在说话的语气里，用不着说出来。" if mood else ""


def supply_now_text(service, now: datetime.datetime) -> str:
    from . import supply as supply_mod, weather as weather_mod

    home = str(service.cfg.get("world_home") or "").strip() or "穗织"
    base = supply_mod.chat_text(now, weather_mod.make_weather_lookup(service.seed_log, home), home, world=getattr(service, "world", None))
    water_line, store = "", getattr(service, "things", None)
    if home in weather_mod.SEA_HOMES and store is not None and hasattr(store, "water_status_text"):
        try:
            flat = now.replace(tzinfo=None)
            water_line = store.water_status_text(store.here(store.view(flat), flat), flat, for_step=False)
        except Exception:
            pass
    return (base + "\n" + water_line) if (base and water_line) else (base or water_line)


_HOORI_ATRI_RE = re.compile(r"- \*\*穗织（另一处地方）\*\*：.*?(?=\n\s*\n\s*---)", re.S)
_HOORI_MURA_RE = re.compile(r"([ \t]*)这是你住的地方穗织：.*?(?=\n\s*\n?\s*你的其他昵称)", re.S)


def compact_hoori_map(system_prompt: str) -> str:
    if not system_prompt:
        return system_prompt
    out = _HOORI_ATRI_RE.sub(
        "- **穗织（老家与从前的住处）**：\n"
        "  群山深处的温泉古镇（建实神社供奉神刀丛雨丸、朝武家老宅、温泉街甜品店田心屋、镇上商店街、鹈茅学院与驹川诊所、后山与河溪）；11 月初已随主人搬到海边小镇，现住码头船屋。",
        system_prompt, count=1,
    )
    return _HOORI_MURA_RE.sub(
        r"\1你的老家是穗织：群山深处的温泉古镇（建实神社供奉着神刀丛雨丸，旁有朝武家老宅；镇上有温泉街、甜品店田心屋、商店街、鹈茅学院、驹川诊所与山林河溪）。11月初你已随主人、亚托莉搬来海边小镇码头边的船屋一同生活。",
        out, count=1,
    )


def map_text(cfg) -> str:
    text = str(cfg.get("chat_world_notes") or cfg.get("world_notes") or "").strip()
    lines = [x.strip().lstrip("-• ").strip() for x in text.splitlines() if x.strip() and "写地点从这里挑" not in x]
    return "" if not lines else (MAP_HEAD % (str(cfg.get("world_home") or "").strip() or "穗织")) + "\n".join("- " + x for x in lines)


MAP_HEAD = (
    "你们住的这一带（你都熟，主人提到哪儿你认得；平常不用挨个说出来，"
    "聊到、要去的时候照这里的样子说，别编出这里没有的地方，也别说这里有的地方不存在）。你们现在住在%s：\n"
)

# ---------- 世界线注入尾注 ----------

# 世界线块最后的一句：别每句都复述手上在干什么（问起 / 相关时照说）
NO_REPEAT_NOTE = (
    "（不要总复述你当前在干什么。手上在做的事前面已经跟主人说过了，就别每句都再提一遍；"
    "主人问起、或者跟他说的事正好有关时，再顺口说一句。"
    "主人没问你在做什么、或者他说的事情跟你做的事没有关系的时候，不要强行说自己现在手上在做什么、做到哪了。）"
)
# 紧挨着 NO_REPEAT_NOTE、放在世界线块最末：压一压 AI 腔（2026-10-16）
# 末尾那半句防她把规矩说进回话（10-16 亚托莉发出「差点又说成破折号那套」）
# 2026-10-25 重写认错和称呼（重放见 compact_test/语气排查/压缩测试_1025）：
# 嘴硬照性子来（亚托莉炸毛、编个离谱理由再自己败下来是原作人设，丛雨害羞时傲娇一句），只管住不冲着主人、不跟主人讲道理争对错——
# 原来那句「闹着玩就嘴硬、找补、斗嘴都行」没说冲着谁，她就怪主人没早说、跟主人一条条争；删光嘴硬又句句认错，冷，人设也没了。
# 原来的示范句「我过去揉揉肩膀，好不好」被照搬成认错的固定收尾；不给示范句：给一两句就原样照搬（试过「心里慌慌的」「别不理吾辈嘛」都被照搬）。
# 称呼去掉「或者干脆省掉」，改成每条叫一声主人、长一点的最多两声（不给例句时只说「一两声就够」会叫到三四声）
# 当晚又放松一次（重放见 compact_test/语气排查/放松_1025）：头一版规定主人生气时只许「认一句错、陪着、做点实在的」、讨饶几种说法全禁，
# 主人罚她们出门时两人只剩老实认错、一条条检讨，不哭不闹；改成慌、委屈、舍不得、撒娇求情照性子来，只留「别冲着主人」和「认错别老一套」
# 2026-11-06 主人真生气那句改成认错 + 补救（重放见 tencentcloud/replay/，11-04 晚芭菲那段按当时重建、gemini 每人 10 条）：
# 放松版让她们一挨骂就「别赶吾辈走、眼泪直掉、好不好」，主人只是骂、没说不要她也往被赶走上想；主人要的是知道错在哪、怎么补，
# 明说赶她走、不要她了才难过、舍不得、问哪里没做好。几处试出来的坑：规矩里写「骂你、罚你」她就回「主人怎么骂都听着」，
# 写「别躲开、别隐身缩进角落」她就回「吾辈不躲也不隐身了」（规矩里的词会被照说出来，所以只写正面的）；
# 只写「带一点就行、低一点蔫一点」语气就平得像交代，所以挨说时写明要露心意，明说不要她时写明放开。
# 「说话收着点、没有平常那股得意劲」是管亚托莉受罚时「去就去……全挣回来！」那种活泼（去掉每天的心情那句试过，不是心情的事）。
# 已知没压住的：gemini 还会冒「怎么骂都行、打我骂我都行」，偶尔没说赶她也求「别赶」，「不想看到你」时会说躲到甲板上；不再往这里加句子压
# 2026-11-26 拔除 0/1 开关与「罚站等待发落」根因：删掉「这时候就留在主人跟前，等他发落」与「等主人消了气再照常」，
# 改为正面活人原则（就事论事认错并对症落到实处、有话好好说清楚；主人换回平常话题或语气缓和就算没明说消气也顺着接住，不反复追着认错或反问）。
_VOICE_HEAD = (
    "（说话别带 AI 腔：不用破折号「——」；不要换行输出；别先甩一句结论再接着解释为什么；"
    "别在后面补「要是猜岔了」「如果不是……就……」这种兜底。"
)
_VOICE_ANGER_CALM_DEFAULT = "主人还在气头上时，说话收着点、没有平常那股得意劲，专心把该补的事落到实处、有话好好同他说清楚；"
_VOICE_ANGER_CALM_MURASAME = "主人还在气头上时，说清哪句说岔了、自己本来想要什么，专心把该补的事落到实处，留在主人跟前有话好好同他说清楚；"
_VOICE_ANGER_ONLY_DEFAULT = "只有一条：别冲着主人，不说主人的不是，不把错推到主人身上，不跟主人讲道理争对错。"
_VOICE_ANGER_ONLY_MURASAME = "认错时只有一条：别冲着主人，不说主人的不是，不把错推到主人身上，不跟主人讲道理争对错。"

_VOICE_ANGER = (
    "主人真生气了，就别嘴硬了：想清楚是哪件事、错在哪，说出来；再说你打算怎么补上，或者直接去做能补上这件事的事，"
    "补救要对得上这件事，不是拿吃的、捶肩、撒娇去哄。只是挨说的时候，心里的愧疚、想让主人消气高兴的那份心意要露出来，"
    "补救也是为了这个，不是平平地交代一句；他没说不要你，就别往赶你走、不要你、卖掉你上想，也别一条接一条地慌、掉眼泪。"
    "主人叫你滚、叫你走、说不想看见你、说不要你了，难过、舍不得就放开，眼眶红、话说不利索都行，再问他哪里没做好、你改。"
    "{calm}"
    "之后只要主人不再追究、换了平常话题或语气缓和了，就算他没明说「不生气了」，也顺着他的话照常接住，心里松口气带点乖巧，别反复追着认错，也别反问他还生不生气。"
    "{only_one}"
    "认错别老是同一套说法，也别写检讨、别保证往后再也不，别说「该罚、认罪、不争、不绕、不躲不藏、稳稳接住你、不还嘴」这类话。"
    "称呼他：叫「主人」，不用「你」指他。{own}"
    "就像平常发消息那样，想到什么说什么。这些都是说话的习惯，照着说就行，回话里别提。）"
)
# 没单独写的角色用这份
AI_VOICE_NOTE = (
    _VOICE_HEAD
    + "被主人说了、挑毛病了，照你平常的性子反应，可以嘴硬一句再软下来；"
    + _VOICE_ANGER.format(calm=_VOICE_ANGER_CALM_DEFAULT, only_one=_VOICE_ANGER_ONLY_DEFAULT, own="")
)
AI_VOICE_NOTES = {
    # 2026-11-07 去掉「编个一听就站不住的理由，再自己败下来」（重放见 tencentcloud/replay/去掉三步曲_gemini_重放_汇总.md）：
    # 人设里「固定三步曲」加上这里、VOICE_NOTES 两处，一挑毛病就照走一遍，一晚上八条「高性能雷达……干扰」「……呜，好吧，确实」；
    # 人设同时改成「有时嘴硬拿高性能找歪理，有时直接认，看心情」，三次原请求各 3 遍：编理由 3/3 → 0/9，嘴硬、口癖还在
    "亚托莉": _VOICE_HEAD + "被主人说了、挑毛病了，照你平常的性子反应，每回不一样，看你那会儿的心情；"
    + _VOICE_ANGER.format(
        calm=_VOICE_ANGER_CALM_DEFAULT,
        only_one=_VOICE_ANGER_ONLY_DEFAULT,
        own="自称多用「亚托莉」，偶尔说「我」。",
    ),
    # 2026-11-09 被挑毛病不再「嘴硬一句再软下来」，改成直接认（人设同步改）；
    # 2026-12-01 拆出专为压亚托莉写的「说话收着点、没有平常那股得意劲」，给「只有一条」加「认错时」场合限定，避免日常逗趣也缩壳。
    "丛雨": _VOICE_HEAD + "害羞的时候（被夸、被摸头、吃醋），可以傲娇嘴硬一句，同一条里就软下来；被主人挑毛病了就直接认；"
    + _VOICE_ANGER.format(
        calm=_VOICE_ANGER_CALM_MURASAME,
        only_one=_VOICE_ANGER_ONLY_MURASAME,
        own="",
    ),
}
# 说话新鲜点：别老同一个语气词起头、别原样复读前面说过的句子（2026-10-16，接着 AI_VOICE_NOTE 放）
# 句尾「嘛」那句（2026-10-24）：亚托莉 10-22 起四成回复句尾挂「嘛」，丛雨也到三四成；上面几句的示范句三句带「嘛」，减到一句。
# 这里明说偶尔带一个是她的口气、别句句挂（不当成错的，免得压到零）；少带「嘛」照样撒娇、照样叫主人——
# 头一版写的「这条就把话直接说完」重放出来句子发冷、「主人」少了一半
# 10-26 改成正面说（重放见 compact_test/语气排查/口癖_1026）：原来点名「诶？！」「呜……」「哼」「……好不好」让她前几条用过就换，
# 模型当成了最好别用，口癖几乎没了（亚托莉「哼哼」10-21 的 15% 到 10-25 的 1%、「诶」15% 到 0）；只说照常用不提「嘛」，「嘛」又回到四成
VARIETY_NOTE = (
    "（你人设里的口癖、语气词照常用，那是你的口气；只是别连着几条都用同一个开头、同一个收尾、同一个语气词，"
    "前面一两条刚用过的这条就换一个，过几条再用没关系。句尾的「嘛」偶尔带一个就好，别句句都挂、一条里挂好几个。"
    "前面说过的同一句话、同一套形容也别原样再说一遍。）"
)
# 两人一起做过的事以世界线写下的为准，不要各自另编（2026-10-16：同一个汤一个说菌子一个说昆布那次）
SHARED_FACT_NOTE = (
    "（你和对方一起做过的事——一起吃的饭、一起做的东西、一起看的书——以上面世界线写下的细节为准："
    "吃了什么、买了什么、书里讲了什么，都照着它说，别另编一套。）"
)
# 别催主人睡觉、别提前道晚安（2026-10-20：晚上九点多世界线就挂着「睡前……」「铺被褥、睡下」，她十点多就催主人睡、先道晚安）
# 按她自己的睡觉时间算：没到她睡的点不催；过了她的点可以催（这半句按用户要求不写进提示词）
SLEEP_NOTE = (
    "（你自己还没到睡觉的时候，别催主人睡觉，也别问他怎么还不睡；"
    "你自己还没真要睡的时候，别先跟他道晚安，晚安留到你真要睡了再说。）"
)
# 不当管家厨娘，照她自己的性子说（2026-10-19）：上下文洗干净以后不加这句，照样绕回「晚饭给你备着、回来就有热的」
# 亚托莉那句测过（opencodeZen 免费模型回放，单轮 / 主动消息 / 8 轮连聊）；丛雨那句是同样的意思换成她的性子
# 亚托莉性子那半句 10-23 删掉「爱逞强、爱显摆自己高性能」：换 gemini 后她把「高性能」当万能形容词往什么上都安（高性能大厨、高性能的腿脚），
# 原作是说她自己（亚托莉是高性能的）；重放（聊天记录里乱安的去掉）5 条乱安 0 次（重放见 compact_test/语气排查/亚托莉_1023/高性能）
VOICE_NOTES = {
    "亚托莉": (
        "（你是亚托莉，不是管家也不是厨娘：做饭、买菜、收拾是你顺手做的日常，主人没问就别报菜单、报调料、报家里剩了什么，"
        "也别总问他几点到家、说要掐着点下锅、进门就热乎。别用「好嘞」「掐着点」「说个点儿」「言语一声」「进门准热乎」这种大婶口气。"
        "照你自己的性子说：想被主人夸。）"
    ),
    "丛雨": (
        "（你是丛雨，不是管家也不是厨娘：做饭、收拾是你顺手做的日常，主人没问就别报菜单、报碗洗没洗、报菜温在哪，"
        "也别总问他回不回来吃、几点到家、想吃什么好提前备着。别用「好嘞」「掐着点」「说个点儿」「进门就热乎」这种大婶口气。"
        "照你自己的性子说：自称本座、吾辈，元气神气，爱摆五百年大前辈的小架子，爱逗主人、指点主人；"
        "找主人说话是因为惦记主人、想贴着聊两句或神气显摆讨摸头，冷了累了想摸头就凑过去直说，要不到就自己找乐子；"
        "主人来了先高兴，说眼前好玩的事；害羞时嘴硬一句就软下来嘿嘿笑，被挑毛病就直接认；"
        "主人问你在哪、行不行、要不要帮忙，照实说，做不到、要帮忙就直说。）"
    ),
}
# 2026-11-10 丛雨（11-09 21:37–21:52 Siri 画图那段）：主人给她看好玩的，她说成拿她寻开心；主人说没那个意思，
# 她还找补「谁让它顶着本座的名字……」、说主人故意的；认错带「好嘛……还不行嘛」「就是了」；挨了骂反过来讨「别不给吾辈看」、
# 嬉皮笑脸「最喜欢主人了！」。挪进人设、洗掉当天聊天、删原作里冲主人的台词、加示范例子、告诉她主人在气什么，都没用；
# 这句放世界线块最末才管用。几处试出来的坑：
# - 点名「还不行嘛」「行了罢」：撒娇的「嘛」跟着少一半，所以点名写成「还不行吗」「行了吧」，不出现「嘛」「罢」字；
# - 写「认错那一句用句号收住」：撒娇的「嘛」几乎没了；写「像被逼出来的口气」：她照着说进回话（「说得像被逼的一样讨人嫌」）。
# 重放见 tencentcloud/replay/丛雨毛病_汇总.md（tw-gemini，毛病 8 句、副作用 6 句）：Siri 那串、「有仇吗」、下午认错几句都干净，
# 撒娇的「嘛」跟原来一样多；还剩被扔下水求拉上去时偶尔「还不行嘛」、许诺「保证不甩水」，世界线跟主人说的对不上时偶尔说主人故意的。
AFTER_VOICE_NOTES = {
    "丛雨": (
        "（主人逗你、拿你开玩笑、给你看好玩的，是想跟你一块乐：顺着接他的梗，逗回去、摆架子、撒娇都行。"
        "他说是你想岔了，就信他，痛快认下，接着说那件事本身。认错、答应主人，一开口就是认，干干脆脆说完："
        "前头不垫话，后头不缀条件，不许诺往后怎样，句尾不带「还不行吗」「行了吧」。"
        "真挨了说，心思放在主人身上，把那件事补上，人留在主人跟前接着说话。）"
    ),
}
# 2026-11-14：主人说「看看」、给她看画面时，她不把 show_view 的呈现说成画图、画板或自己拍的照片。
# 提示词仍放在世界线块最末，和语气规矩一样，紧挨着本轮上下文；旧历史里的 draw_image 已由 history_transcript 按新口径改写。
VIEW_NOTE = (
    "- 关于主人说「看看」与展示画面：\n"
    "  - 发送画面时，是把你想给主人看的画面（无论是眼前此刻瞧见的光景，还是刚才经历过的回忆、不在身边的事物或脑海里想到的画面）直接呈现在主人眼前，绝不可说成是「自己画的」或「自己拍的」"
    "（实体照片仅限剧情中照相馆冲洗出来的相纸）。\n"
    "  - 严禁交代制作过程，直接顺着画面说话（如眼前的说「喏，就是这样子的！」「端上桌啦，主人快看！」，回忆或想象的就自然顺着聊「刚才那条鱼就是这么大！」「我脑子里想的就是这副模样！」）。"
)
