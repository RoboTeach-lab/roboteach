"""Revised Figures 1 and 3 in Turkish (figures_v2_tr) and English (figures_v2).

Usage: python makale/make_figures_rev.py [tr|en|all]
Figure 2 (rendered task scenes) and Figure 4 (results) are produced elsewhere.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Circle

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 13})
INK, BLUE, GREY, AMBER, AMBER_D, GREEN = "#1f2937", "#2563eb", "#6b7280", "#d97706", "#b45309", "#047857"

T = {
    "tr": dict(
        steps=[("Komut", "Türkçe / İngilizce"), ("Görev\nayrıştırma", "6 görev türü"), ("Algılama", "4 RGB-D kamera"),
               ("Kod üretimi", "LLM"), ("AST\ndenetimi", "5 izinli komut"), ("Yürütme", "güvenli yükselme"),
               ("VLM hakemi", "başarılı mı?")],
        reject="ret: deneme\nbaşarısız", calib="Kalibrasyon kayıtları", calib_sub="görev türüne göre hareket ayarları ve kurallar",
        fail="başarısızsa\nhata türüne göre\ngüncelle", feed="sonraki iterasyonda kullanılır",
        evalnote="Değerlendirme denemelerinde başarı, hakem yerine simülatörden okunan gerçek konumlarla belirlenir.",
        cams={"tepe": (0.16, 0.0), "ön": (0.68, -0.48), "yan": (0.16, 0.78), "karşı": (0.68, 0.48)},
        robot="robot", table="masa", work="çalışma alanı", a_title="(a) Kamera yerleşimi (üstten görünüm)",
        hidden="örtülü\nküp", topcam="tepe kamerası", sees="yalnızca üstteki\nküpü görür", sidecam="yan kamera",
        face="görünen yüzün\nortancası", est="kestirilen merkez = ortanca + 0,82·r·u", b_title="(b) Örtülü küpün konumu",
        out="figures_v2_tr"),
    "en": dict(
        steps=[("Command", "Turkish / English"), ("Task\nparsing", "6 task types"), ("Perception", "4 RGB-D cameras"),
               ("Code\ngeneration", "LLM"), ("AST\ncheck", "5 commands"), ("Execution", "safe lifting"),
               ("VLM critic", "success?")],
        reject="rejected:\ntrial fails", calib="Calibration records", calib_sub="motion settings and rules per task type",
        fail="on failure,\nupdate by\nfailure type", feed="used in the next iteration",
        evalnote="In evaluation trials, success is determined from simulator ground truth instead of the critic.",
        cams={"top": (0.16, 0.0), "front": (0.68, -0.48), "side": (0.16, 0.78), "opposite": (0.68, 0.48)},
        robot="robot", table="table", work="work area", a_title="(a) Camera layout (top view)",
        hidden="covered\ncube", topcam="top camera", sees="sees only\nthe upper cube", sidecam="side camera",
        face="median of\nvisible face", est="estimated center = median + 0.82·r·u", b_title="(b) Locating a covered cube",
        out="figures_v2"),
}


def save(fig, out, name):
    d = os.path.join(ROOT, "makale", out)
    os.makedirs(d, exist_ok=True)
    fig.savefig(os.path.join(d, name + ".png"), dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(os.path.join(d, name + ".svg"), bbox_inches="tight", facecolor="white")
    plt.close(fig)


def box(ax, x, y, w, h, title, sub, fc="#eff6ff", ec=BLUE):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=fc, ec=ec, lw=1.6))
    ax.text(x + w / 2, y + h * 0.63, title, ha="center", va="center", fontsize=13, weight="bold", color=INK, linespacing=1.0)
    ax.text(x + w / 2, y + h * 0.2, sub, ha="center", va="center", fontsize=10.5, color=GREY)


def arrow(ax, p, q, color=INK, rad=0.0, lw=1.6):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=15, lw=lw, color=color,
                                 connectionstyle=f"arc3,rad={rad}"))


def fig1(L):
    t = T[L]
    fig, ax = plt.subplots(figsize=(13, 6.4))
    ax.set_xlim(0, 13.2)
    ax.set_ylim(-0.75, 5.85)
    ax.axis("off")
    w, h = 2.5, 1.35
    xs = [0.3, 3.3, 6.3, 9.3]
    y1, y2, y3 = 4.3, 2.15, 0.1
    st = t["steps"]
    for x, (ti, su) in zip(xs, st[:4]):
        box(ax, x, y1, w, h, ti, su)
    for x, (ti, su) in zip([9.3, 6.3, 3.3], st[4:]):
        box(ax, x, y2, w, h, ti, su)
    for a, b in zip(xs[:-1], xs[1:]):
        arrow(ax, (a + w, y1 + h / 2), (b, y1 + h / 2))
    arrow(ax, (9.3 + w / 2, y1), (9.3 + w / 2, y2 + h))
    arrow(ax, (9.3, y2 + h / 2), (6.3 + w, y2 + h / 2))
    arrow(ax, (6.3, y2 + h / 2), (3.3 + w, y2 + h / 2))
    # AST rejection
    arrow(ax, (9.3 + w / 2, y2), (9.3 + w / 2, y2 - 0.22), color="#b91c1c", lw=1.3)
    ax.text(9.3 + w / 2, y2 - 0.5, t["reject"].replace("\n", " "), ha="center", va="center", fontsize=11, color="#b91c1c")
    # calibration records
    cx, cw, ch = 3.3, 8.5, 1.2
    ax.add_patch(FancyBboxPatch((cx, y3), cw, ch, boxstyle="round,pad=0.02,rounding_size=0.12", fc="#fef3c7", ec=AMBER, lw=1.6))
    ax.text(cx + cw / 2, y3 + ch * 0.64, t["calib"], ha="center", va="center", fontsize=14, weight="bold", color=INK)
    ax.text(cx + cw / 2, y3 + ch * 0.25, t["calib_sub"], ha="center", va="center", fontsize=11.5, color=GREY)
    arrow(ax, (3.3 + w / 2, y2), (3.3 + w / 2, y3 + ch), color=AMBER)
    ax.text(3.3 + w / 2 - 0.15, (y2 + y3 + ch) / 2, t["fail"], ha="right", va="center", fontsize=11, color=AMBER_D, style="italic")
    xr = 12.4
    ax.plot([cx + cw, xr, xr], [y3 + ch / 2, y3 + ch / 2, y1 + h / 2], color=AMBER, lw=1.6)
    arrow(ax, (xr, y1 + h / 2), (9.3 + w, y1 + h / 2), color=AMBER)
    ax.text(xr + 0.15, (y1 + y3) / 2 + 0.6, t["feed"], ha="left", va="center", fontsize=11, color=AMBER_D, style="italic", rotation=90)
    ax.text(0.3, -0.5, t["evalnote"], fontsize=11, color=GREY)
    save(fig, t["out"], "fig1_architecture")


def fig3(L):
    t = T[L]
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.6), gridspec_kw={"width_ratios": [1, 1.05]})
    a.add_patch(Rectangle((-0.40, -0.55), 1.10, 1.10, fc="#f3f4f6", ec=GREY, lw=1.2))
    a.text(-0.37, 0.52, t["table"], ha="left", va="top", fontsize=11, color=GREY)
    a.add_patch(Rectangle((-0.48, -0.08), 0.16, 0.16, fc="#d1d5db", ec=INK))
    a.text(-0.40, -0.13, t["robot"], ha="center", va="top", fontsize=12, color=INK)
    a.add_patch(Rectangle((0.02, -0.22), 0.28, 0.40, fc="none", ec=GREY, lw=1, ls="--"))
    a.text(0.16, -0.27, t["work"], ha="center", va="top", fontsize=11, color=GREY)
    names = list(t["cams"])
    offs = [(0.0, 0.08), (0.0, -0.09), (0.0, 0.08), (0.12, 0.07)]
    for (name, (x, y)), (dx, dy) in zip(t["cams"].items(), offs):
        a.add_patch(Circle((x, y), 0.035, fc="white", ec=BLUE, lw=2))
        if name != names[0]:
            a.annotate("", xy=(0.16, 0.0), xytext=(x, y), arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.0, alpha=0.5))
        a.text(x + dx, y + dy, name, ha="center", va="center", fontsize=12, color=BLUE, weight="bold")
    a.set_xlim(-0.6, 0.95)
    a.set_ylim(-0.7, 0.92)
    a.set_aspect("equal")
    a.axis("off")
    a.set_title(t["a_title"], fontsize=14, color=INK)
    b.plot([-0.2, 1.3], [0, 0], color=GREY, lw=2)
    b.add_patch(Rectangle((0.3, 0.0), 0.3, 0.3, fc="#2563eb", ec=INK, lw=1.2))
    b.add_patch(Rectangle((0.3, 0.3), 0.3, 0.3, fc="#dc2626", ec=INK, lw=1.2))
    b.text(0.25, 0.15, t["hidden"], ha="right", va="center", color=INK, fontsize=12)
    b.add_patch(Circle((0.45, 1.05), 0.05, fc="white", ec=BLUE, lw=2))
    b.text(0.45, 1.17, t["topcam"], ha="center", fontsize=12, color=BLUE)
    b.annotate("", xy=(0.45, 0.62), xytext=(0.45, 1.0), arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.4))
    b.text(0.62, 0.8, t["sees"], fontsize=11, color=GREY, va="center")
    b.add_patch(Circle((1.2, 0.35), 0.05, fc="white", ec=BLUE, lw=2))
    b.text(1.2, 0.48, t["sidecam"], ha="center", fontsize=12, color=BLUE)
    b.annotate("", xy=(0.61, 0.15), xytext=(1.15, 0.33), arrowprops=dict(arrowstyle="-|>", color=BLUE, lw=1.4))
    b.plot([0.6], [0.15], "o", color=INK, ms=6)
    b.text(0.66, -0.04, t["face"], fontsize=10.5, color=INK, va="top")
    b.plot([0.45], [0.15], "x", color="white", ms=10, mew=2.5)
    b.annotate("", xy=(0.47, 0.15), xytext=(0.6, 0.15), arrowprops=dict(arrowstyle="-|>", color="#facc15", lw=2))
    b.text(0.55, -0.27, t["est"], fontsize=11, color=INK, ha="center")
    b.set_xlim(-0.25, 1.4)
    b.set_ylim(-0.35, 1.3)
    b.set_aspect("equal")
    b.axis("off")
    b.set_title(t["b_title"], fontsize=14, color=INK)
    fig.tight_layout()
    save(fig, t["out"], "fig3_cameras")


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    for L in (["tr", "en"] if which == "all" else [which]):
        fig1(L)
        fig3(L)
        print("done", L)
