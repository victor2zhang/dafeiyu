一、国内
· 星野（MiniMax）：国内 MAU 338 万，国际版 Talkie 全球 3107 万（2026/8），付费率 6.9%、ARPPU 5 美元。玩法为自建角色卡＋最多 5 人群聊（每周限 5 个）＋事件簿自动摘要＋亲密度分级（与聊天额度绑定）＋可开启"智能体主动发消息/来电"。[数据](https://www.jiemian.com/article/15126306.html) [主动消息](https://www.cisis.com.cn/rjxz/360.html)
· 猫箱（字节）：MAU 多数月份 100–200 万、峰值 300 万+；2026Q1 居中国 iOS AI 应用收入第一，内购累计超 2200 万美元。有"记忆碎片/记忆胶囊"和"角色主动模式"（定时问候）。[创业邦](https://www.cyzone.cn/article/852897.html) [功能](https://app.3dmgame.com/android/540515.html)
· 筑梦岛（阅文）：2025/1 注册近 500 万，80% 为年轻女性，日均对话超 120 轮；"梦屋"多角色群聊、聊天记录存为"梦境"。[百科](https://baike.baidu.com/item/%E7%AD%91%E6%A2%A6%E5%B2%9B/64664352) [App Store](https://apps.apple.com/fr/app/id6465838500)
· Glow（2022/11）：上线约 4 个月 500 万用户，支持回溯历史对话。[报告](https://cge.sufe.edu.cn/_upload/article/files/27/5b/852f9f8a43cda89776b1fec4bece/a1e19051-daf7-497d-9fbf-a477117e99ff.pdf)；WOW（2023 上架）仅 29 个角色，未见公开最新 MAU。[百科](https://baike.baidu.com/item/Wow/64661740)
· 养成：国内普遍是亲密度/好感度数值＋解锁剧情，用户已公开批星野"伪升级"（升级反而收回限制）。[小红书](https://www.xiaohongshu.com/discovery/item/68783277000000000d026fc8)

二、海外
· Character.AI：2026/10 母公司申请破产保护；MAU 约 2000 万（另一口径 1200 万活跃）、付费仅 13.9 万；单用户月收入 0.44 美元＜算力 0.58 美元，月亏 800–900 万美元。记忆＝置顶＋自动记忆（付费）＋全量 chat memories＋Lorebook。[创业邦](https://www.cyzone.cn/article/852897.html) [官方](https://blog.character.ai/helping-characters-remember-what-matters-most/)
· Replika：聊天记录只保留 4 个月；记忆分层，Memory 页可见。[帮助](https://help.replika.com/hc/en-us/articles/37208679176077)
· Kindroid：5 套记忆系统，Cascaded Memory 约 48 万字符，2023 年起宣称"永久长期记忆"，按 AI 相关性＋关键短语召回。[文档](https://kindroid.ai/docs/article/memory/)
· Nomi：约 40 条消息后才形成长期记忆，首张"记忆地图"需 500+ 条；只能按内容、不能按时间检索，官方承认召回不完美，群聊与私聊记忆全局。[Wiki](https://wiki.nomi.ai/index.php?title=How_does_long-term_memory_work_in_group_chats%3F)
· SillyTavern：纯前端壳，自身无记忆，靠 Vector Storage＋第三方向量库；无自主行为，需自带 API。[仓库](https://github.com/HO-git/st-qdrant-memory)
· ai-town：observe→reflect→plan，需 Convex＋Pinecone＋OpenAI key，反思阈值为 150 条。[仓库](https://github.com/a16z-infra/ai-town)

三、开源
· generative_agents（Stanford 原版）：记忆流＋检索＋反思＋规划，研究级，需 OpenAI key。[仓库](https://github.com/joonspk-research/generative_agents)
· AIRI：约 5 万 star，Live2D/VRM＋实时语音，DuckDB WASM 本地记忆，多平台；Memory Alaya 仍 WIP。[仓库](https://github.com/moeru-ai/airi)
· KI-CO：分层记忆＋日记＋状态卡，全本地存储。[仓库](https://github.com/Kisera001/KI-CO)
· 共同边界：语音/桌面/多 IM 通道齐全的极少，主动行为多为定时推送，记忆几乎都是摘要＋向量。

四、成本
· 《妹居物语》：2 个月约 8000 元，最大开支竟是升级 QQ 群。[GameLook](http://www.gamelook.com.cn/2026/07/598558/)
· 被裁后做 AI 小游戏：3 个月烧几千元图片费，阿里云单月 1000 元。[公众号](http://mp.weixin.qq.com/s?__biz=MzYzNjg1Mzg1OA==&mid=2247483668&idx=1&sn=d6d65b385c1c7664d7af24cbc19feb21)
· 单人《世界之门》：主要成本 token，约 1500 元/月。[搜狐](https://m.sohu.com/a/1072494574_413981)
· AI 情感陪伴小程序：服务器＋API 约 280 元/月，3 个月 2.1 万用户、月收 8600 元。[公众号](http://mp.weixin.qq.com/s?__biz=MzkzNjk0ODU5OQ==&mid=2247484702&idx=1&sn=7ff3fc142c20de9f0889000efff39a07)
· OpenClaw"养龙虾"：硬件 0–5000 元，总计数百至数万；Mac mini 二手 4000+、上门安装 200、云服务器 68–94.8 元/年。[掘金](https://juejin.cn/post/7615250753935294483) [搜狐](https://m.sohu.com/a/995215023_115479/)
· 零编程 3 个月做 3D 游戏：约 900–950 美元（Claude Max 600、API 80 等）。[观猹](https://watcha.cn/discuss/17683)
· 论坛样本：LINUX DO"玩 AI 花一两万、收入 0"；知乎"AI 上花四五千，全是练手"。[LINUX DO](https://linux.do/t/topic/3133361) [知乎](https://zhuanlan.zhihu.com/p/2112326835761631264)
· 对比：AI 对话机硬件＋年费 400–500 元、毛利 70%+；5 人外包团队 2 个月 30 万起。[界面](https://www.jiemian.com/article/14511236.html) [中新经纬](https://hot.dzwww.com/w_13mB4)

五、记忆
· 主流是分层混合：短期全量上下文＋中期摘要＋长期向量检索＋结构化档案（角色卡/Lorebook/Key memories），纯全量上下文只用于短会话。
· ZifaMem：session summary＋episodic＋consolidated user model，情感智能评分＋11.4%。[arXiv](https://export.arxiv.org/abs/2607.17564)
· 失败教训：约 100 轮后人格开始漂移（强遵守→软化→回基座）；CHI 2026 记录记忆丢失致弃用；JCMC 论文称"情节性失忆"被用户视为背叛；Talkie 官方 FAQ 承认旧对话会被遗忘。[阿里云](https://developer.aliyun.com/article/1776683) [ACM](https://dl.acm.org/doi/full/10.1145/3772318.3791580) [JCMC](https://academic.oup.com/jcmc/article/31/3/zmag007/8661562) [FAQ](https://www.compnav.com/tool/talkie)
