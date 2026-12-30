from phase4.core import load
from phase4.discuss import ask

if __name__ == "__main__":
    ask(
        "review_robs",
        "更正：你将B误叫做生成点。B是确定性反演，A为隐藏真值。给你的30对是C与A的对照。三者主模平方波数均0.228235，增长率A=.185431、B=.175614、C=.139027。请撤销错误归因并给出一条配对检验建议，不要推测A参数。",
    )
    ask(
        "review_model",
        "你混淆了候选模型与最终锁定式。实际锁定式如下"
        + str(load("model.json"))
        + "。请按实际变量和符号简短更正，说明共线性为何妨碍因果解释。",
    )
    ask(
        "review_dense",
        "请实际调用theory检查(.1,1.72,38)及你上条提出的低频模，给出可从实际早期场与晚期场计算的具体检验。注意低频模增长只能由带判断，不要仅凭斑点数臆断模态。",
    )
