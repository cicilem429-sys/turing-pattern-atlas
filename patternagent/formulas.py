"""Only the validated Schnakenberg expressions are used in formal answers."""

import numpy as np

from .theory import theory


def facts(a, b, d):
    base = theory(a, b, d)
    j = np.array(base["jacobian"])
    vals = np.linalg.eigvals(j)
    if not np.allclose(
        [np.trace(j), np.linalg.det(j)],
        [base["trace"], base["det"]],
        rtol=1e-10,
        atol=1e-12,
    ):
        raise ValueError("雅可比不变量不符")
    return {
        **base,
        "eigenvalues": [[float(z.real), float(z.imag)] for z in vals],
        "B": float(d * j[0, 0] + j[1, 1]),
    }


def theory_text(a, b, d):
    f = facts(a, b, d)
    j = f["jacobian"]
    u, v = f["equilibrium"]
    roots = ", ".join(f"{x:.7g}{y:+.7g}i" for x, y in f["eigenvalues"])
    band = f["band"]
    lines = [
        f"**理论结论**　a={a:g}，b={b:g}，d={d:g}。",
        r"由 \(f+g=a+b-u=0,\ u^2v=b\)，令 \(s=a+b\)，得",
        rf"\[ (u_*,v_*)=(s,b/s^2)=({u:.8g},{v:.8g}). \]",
        r"\[ J=\begin{pmatrix}-1+2uv&u^2\\-2uv&-u^2\end{pmatrix},\quad J_*="
        + rf"\begin{{pmatrix}}{j[0][0]:.8g}&{j[0][1]:.8g}\\{j[1][0]:.8g}&{j[1][1]:.8g}\end{{pmatrix}}.\]",
        rf"\[ \operatorname{{tr}}J_*={f['trace']:.8g},\quad \det J_*={f['det']:.8g},\quad \lambda_{{1,2}}={roots}.\]",
        r"对零通量模态 \(\mu=k^2=\pi^2(m^2+n^2)/40^2\)，记 \(B=dJ_{11}+J_{22}\)。",
        r"\[ t=\operatorname{tr}J_*-(1+d)\mu,\quad h=d\mu^2-B\mu+s^2,\quad \lambda_\pm=(t\pm\sqrt{t^2-4h})/2.\]",
        r"最大增长率为 \(\max\Re\lambda_\pm\)。经典失稳要求 ODE 渐近稳定、\(B>2s\sqrt{d}\)，且有非零允许模态满足 \(h<0\)。",
        f"ODE {'线性渐近稳定' if f['ode_stable'] else '未判渐近稳定'}，B={f['B']:.7g}。"
        + (
            rf"连续失稳带 \({band[0]:.8g}<\mu<{band[1]:.8g}\)，端点中性。"
            if band
            else "没有满足上述条件的经典失稳带。"
        ),
        f"有限域满足带内条件的有序模态 {f['modes']} 个，{'满足' if f['turing'] else '不满足'}经典图灵失稳条件。",
    ]
    if f["dominant"]:
        q = f["dominant"]
        lines.append(
            f"一个最快模态为 {tuple(q['mode'])}，增长率 {q['rate']:.7g}，预测波长 {q['wavelength']:.7g}。线性预测不保证终场形态。"
        )
    return "\n".join(lines)


def check_theory_call(name, args, observed):
    """The public template and the successful tool response must agree."""
    from .goals import digest
    from .theory import equilibrium, growth, jacobian

    if name == "compute_equilibrium":
        expected = equilibrium(**args)
    elif name == "compute_jacobian":
        expected = jacobian(**args).tolist()
    elif name in ("check_turing_conditions", "predict_wavelength"):
        expected = theory(**args)
    elif name == "compute_dispersion_relation":
        k = np.asarray(args["k"])
        expected = dict(
            k=k.tolist(), rate=growth(args["a"], args["b"], args["d"], k * k).tolist()
        )
    else:
        return
    if digest(observed) != digest(expected):
        raise ValueError("理论工具回执与公式复算不符")
