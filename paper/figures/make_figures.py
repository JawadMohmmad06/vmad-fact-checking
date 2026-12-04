"""Generate the paper's figures as draw.io XML (.drawio).

Fig. 1  fig1_pipeline.drawio       V-MAD pipeline (decompose -> retrieve -> debate -> verify -> decide)
Fig. 2  fig2_risk_coverage.drawio  risk-coverage curves computed from the raw run outputs

Run from the project root:  python3 paper/figures/make_figures.py
Inputs: vmad/full_run/A_full.jsonl, vmad/full_run/V_full.jsonl (all 448 claims)
Shared style (both figures): Helvetica; navy #16213D, teal #0F8A8A, orange #E8A33B,
slate #5B7A99, grey #8A93A3, mint fill #E8F0EE.
"""
import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent

NAVY, TEAL, ORANGE, SLATE, GREY, MINT, WHITE = (
    "#16213D", "#0F8A8A", "#E8A33B", "#5B7A99", "#8A93A3", "#E8F0EE", "#FFFFFF")
FONT = "fontFamily=Helvetica;"


class Diagram:
    def __init__(self, name):
        self.name, self.cells, self.n = name, [], 2

    def _id(self):
        self.n += 1
        return f"c{self.n}"

    def box(self, x, y, w, h, text="", style=""):
        i = self._id()
        self.cells.append(
            f'<mxCell id="{i}" value="{escape(text, {chr(34): "&quot;"})}" style="{style}{FONT}html=1;'
            f'whiteSpace=wrap;" vertex="1" parent="1"><mxGeometry x="{x:.1f}" y="{y:.1f}" '
            f'width="{w:.1f}" height="{h:.1f}" as="geometry"/></mxCell>')
        return i

    def text(self, x, y, w, h, text, size=11, color=NAVY, align="center", bold=False, extra=""):
        st = (f"text;strokeColor=none;fillColor=none;align={align};verticalAlign=middle;"
              f"fontSize={size};fontColor={color};{'fontStyle=1;' if bold else ''}{extra}")
        return self.box(x, y, w, h, text, st)

    def line(self, pts, color=NAVY, width=1.5, dash="", arrow="none", src=None, tgt=None):
        i = self._id()
        st = (f"endArrow={arrow};endFill=1;html=1;rounded=0;strokeColor={color};"
              f"strokeWidth={width};{dash}")
        conn = (f' source="{src}"' if src else "") + (f' target="{tgt}"' if tgt else "")
        geo = '<mxGeometry relative="1" as="geometry">'
        if not src:
            geo += f'<mxPoint x="{pts[0][0]:.1f}" y="{pts[0][1]:.1f}" as="sourcePoint"/>'
        if not tgt:
            geo += f'<mxPoint x="{pts[-1][0]:.1f}" y="{pts[-1][1]:.1f}" as="targetPoint"/>'
        mid = pts[1:-1] if not (src or tgt) else []
        if mid:
            geo += '<Array as="points">' + "".join(
                f'<mxPoint x="{x:.1f}" y="{y:.1f}"/>' for x, y in mid) + "</Array>"
        geo += "</mxGeometry>"
        self.cells.append(f'<mxCell id="{i}" style="{st}" edge="1" parent="1"{conn}>{geo}</mxCell>')
        return i

    def save(self, path):
        xml = ('<mxfile host="app.diagrams.net"><diagram name="' + self.name + '" id="' + self.name +
               '"><mxGraphModel grid="0" page="0" math="0" shadow="0"><root>'
               '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(self.cells) +
               "</root></mxGraphModel></diagram></mxfile>\n")
        path.write_text(xml)
        print("wrote", path)


# ----------------------------------------------------------------- Fig. 1 pipeline
def fig1():
    d = Diagram("fig1_pipeline")
    claim = d.box(0, 70, 92, 56, "<b>News claim</b>",
                  f"rounded=1;arcSize=30;fillColor={NAVY};strokeColor={NAVY};fontColor={WHITE};fontSize=11;")
    steps = [
        ("1", "Decompose", "1–4 atomic facts +<br>2–3 neutral queries"),
        ("2", "Retrieve", "Web + Wikipedia, ≤10 snippets;<br>fact-check sites blocked"),
        ("3", "Debate", "TRUE vs FALSE agent;<br>cite evidence ids"),
        ("4", "Verify", "Label facts &amp; assertions:<br>Supported / Contradicted /<br>Unverifiable"),
        ("5", "Decide", "Judge weighs verified<br>evidence; may abstain"),
    ]
    x0, w, gap, y = 116, 118, 22, 52
    prev = claim
    for k, (num, title, desc) in enumerate(steps):
        x = x0 + k * (w + gap)
        last = k == len(steps) - 1
        fill, stroke = (ORANGE, ORANGE) if last else (MINT, TEAL)
        b = d.box(x, y, w, 92, f"<b>{title}</b><br><font style='font-size:9px'>{desc}</font>",
                  f"rounded=1;arcSize=12;fillColor={fill};strokeColor={stroke};strokeWidth=1.5;"
                  f"fontColor={NAVY};fontSize=12;verticalAlign=middle;spacingTop=10;")
        d.box(x + w / 2 - 12, y - 12, 24, 24, f"<b>{num}</b>",
              f"ellipse;fillColor={NAVY if last else TEAL};strokeColor={WHITE};strokeWidth=1.5;"
              f"fontColor={WHITE};fontSize=11;")
        d.line([], color=NAVY, width=1.5, arrow="block", src=prev, tgt=b)
        prev = b
    # outputs under Decide
    dx = x0 + 4 * (w + gap) + w / 2
    outs = [("REAL", TEAL, WHITE), ("FAKE", NAVY, WHITE), ("INSUFFICIENT<br>(abstain)", ORANGE, NAVY)]
    ow, oy = 84, 186
    ox0 = dx - (3 * ow + 2 * 10) / 2 - 150
    for j, (t, f, fc) in enumerate(outs):
        ox = ox0 + j * (ow + 10)
        o = d.box(ox, oy, ow, 34, f"<b>{t}</b>",
                  f"rounded=1;arcSize=50;fillColor={f};strokeColor={f};fontColor={fc};fontSize=10;")
        d.line([(dx, y + 92), (ox + ow / 2, oy)], color=GREY, width=1, arrow="block", tgt=o)
    d.text(0, 182, 300, 40,
           "One LLM plays every role: 5 calls per claim.<br>Forced mode: REAL if p<sub>true</sub> ≥ 50, else FAKE.",
           size=9, color=SLATE, align="left")
    d.save(OUT / "fig1_pipeline.drawio")


# ------------------------------------------------------------ Fig. 2 risk-coverage
def load(p):
    return {r["id"]: r for r in (json.loads(l) for l in open(p) if l.strip())}


def rc(ok, score):
    order = sorted(range(len(ok)), key=lambda i: -score[i])  # stable: ties keep file order
    pts, wrong = [], 0
    for k, i in enumerate(order, 1):
        wrong += not ok[i]
        pts.append((k / len(ok), wrong / k))
    return pts


def fig2():
    A = load(ROOT / "vmad/full_run/A_full.jsonl")
    V = load(ROOT / "vmad/full_run/V_full.jsonl")
    ids = sorted(V)  # a claim the baseline failed on counts as wrong, margin 0
    okA = [i in A and A[i]["verdict"] == V[i]["gold"] for i in ids]
    mA = lambda i: abs(A[i]["scores"]["Affirmative"] - A[i]["scores"]["Negative"]) if i in A else 0
    okD = [V[i]["forced_verdict"] == V[i]["gold"] for i in ids]
    curves = [
        ("D2D/ED2D impl., score margin", GREY, "",
         rc(okA, [mA(i) for i in ids])),
        ("V-MAD, judge confidence", TEAL, "dashed=1;dashPattern=6 3;",
         rc(okD, [abs(V[i]["judge"]["p_true"] - 50) for i in ids])),
        ("V-MAD, evidence coverage", ORANGE, "dashed=1;dashPattern=1 2;",
         rc(okD, [V[i]["decisive_frac"] + 0.1 * abs(V[i]["judge"]["p_true"] - 50) / 50 for i in ids])),
    ]
    ans = [(V[i]["gold"], V[i]["verdict"]) for i in ids if V[i]["verdict"] != "INSUFFICIENT"]
    star = (len(ans) / len(ids), sum(g != p for g, p in ans) / len(ans))

    d = Diagram("fig2_risk_coverage")
    L, T, W, H, YMAX = 46, 10, 300, 190, 0.5
    X = lambda c: L + c * W
    Y = lambda r: T + H - (r / YMAX) * H
    d.box(L, T, W, H, "", f"fillColor={WHITE};strokeColor={NAVY};strokeWidth=1;")
    for t in (0.2, 0.4, 0.6, 0.8):
        d.line([(X(t), T), (X(t), T + H)], color="#D5DBE0", width=0.5)
    for r in (0.1, 0.2, 0.3, 0.4):
        d.line([(L, Y(r)), (L + W, Y(r))], color="#D5DBE0", width=0.5)
    for t in (0, 0.2, 0.4, 0.6, 0.8, 1.0):
        d.text(X(t) - 15, T + H + 2, 30, 14, f"{t:.1f}", size=9)
    for r in (0, 0.1, 0.2, 0.3, 0.4, 0.5):
        d.text(L - 30, Y(r) - 7, 26, 14, f"{r:.1f}", size=9, align="right")
    d.text(L, T + H + 16, W, 16, "Coverage (share of claims answered)", size=10)
    d.text(-62, T + H / 2 - 8, 140, 16, "Risk (error on answered)", size=10, extra="rotation=-90;")
    for name, col, dash, pts in curves:
        xy = []
        for c, r in pts:  # one point per 0.5 px step; repeated points break draw.io edges
            q = (round(X(c) * 2) / 2, round(Y(min(r, YMAX)) * 2) / 2)
            if not xy or q != xy[-1]:
                xy.append(q)
        d.line(xy, color=col, width=1.6, dash=dash)
    d.box(X(star[0]) - 7, Y(star[1]) - 7, 14, 14, "",
          f"shape=mxgraph.basic.star;fillColor={ORANGE};strokeColor={NAVY};strokeWidth=0.8;")
    # legend
    lx, ly = L + 0.38 * W, Y(0.37)  # empty band between the curves
    for k, (name, col, dash, _) in enumerate(curves):
        yy = ly + k * 14 + 7
        d.line([(lx, yy), (lx + 22, yy)], color=col, width=1.6, dash=dash)
        d.text(lx + 26, yy - 7, 170, 14, name, size=9, align="left")
    yy = ly + 3 * 14 + 7
    d.box(lx + 5, yy - 6, 12, 12, "", f"shape=mxgraph.basic.star;fillColor={ORANGE};strokeColor={NAVY};strokeWidth=0.8;")
    d.text(lx + 26, yy - 7, 190, 14,
           f"V-MAD abstains ({star[0]:.0%} cov., {star[1]:.1%} risk)", size=9, align="left")
    d.save(OUT / "fig2_risk_coverage.drawio")


if __name__ == "__main__":
    fig1()
    fig2()
