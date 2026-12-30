"""Follow-ups after locks. No changes to selected parameters."""

from phase4.core import R, load
from phase4.live import Panel


def ask(name, q):
    j = load(next(R.glob("logs/" + name + "-*.json")))["job"]
    p = Panel("review_" + name, 0, [])
    p.sid = j["sid"]
    p.registry.pop("experiment")
    p.ask(
        q
        + " 此轮已封存，不得再选参，只有theory可用。直接用中文作答，只提有反证办法的猜想与局限，不用JSON。",
        prior=j["messages"],
    )


if __name__ == "__main__":
    ask(
        "dense",
        "刚才你称17斑稳定，实际只验证了有限时间。另对(.1,1.72,38)在不同初值下观察到20个规则斑、或8个圆斑伴58%杂质，两种结果都经加密及时间减半复现。请核对自己的理论解释，提出能区分线性选模与非线性饱和的检验。",
    )
    ask(
        "robs",
        "补充复核：同一幅目标，已锁定的候选3与生成参数在30个全新初值下均30/30达标，平均损失差−.00539，风险差−.00687。请检验你提出的低增长率解释是否自洽，给出一个可用多初值统计验证的替代机制，勿推测真值。",
    )
    ask(
        "model",
        "锁定后的新测试56场，MAE由1.140降至0.609，但方法只对能成斑的经典子集适用。短波强失稳可能出现条带。请提出二维反演中区分成斑与条件数量的可证伪改进，指出现有经验系数的局限。",
    )
