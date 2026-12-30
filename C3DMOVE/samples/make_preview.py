"""Draw a dimensioned top view from the sample profiles, in Korean."""
from html import escape
from math import atan2, cos, sin, pi, radians
from subprocess import run
from make_models import ROOT, MOVE, STOP, models

INK, GRAY, TEAL = "#122f45", "#476174", "#006f89"
BLUE, ORANGE = (f"rgb{rgb}" for rgb in (MOVE, STOP))
RUST, RED = "#b54712", "#b82635"
svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1090" viewBox="0 0 1600 1090">
<defs>
<pattern id="shade" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(40)">
<rect width="10" height="10" fill="#ffdcbe"/><rect width="4" height="10" fill="#be323e"/>
</pattern>
<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse">
<circle cx="4" cy="4" r="1.2" fill="#c9d8df"/>
</pattern>
</defs>
<rect width="1600" height="1090" fill="white"/>
<g font-family="Noto Sans CJK KR, sans-serif" stroke-linecap="round" stroke-linejoin="round">''']


def label(x, y, s, size=22, color=INK, weight=400, anchor="start"):
    svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
               f'text-anchor="{anchor}" font-weight="{weight}">{escape(s)}</text>')


def rect(x, y, w, h, fill):
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>')


def path(points, color=GRAY, thickness=2, fill="none", close=False, dash="none"):
    pts = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
    svg.append(f'<path d="M {pts} {"Z" if close else ""}" stroke="{color}" fill="{fill}" '
               f'stroke-width="{thickness}" stroke-dasharray="{dash}"/>')


def tip(a, b, size, color):
    angle = atan2(b[1] - a[1], b[0] - a[0])
    points = [(b[0] + size*cos(angle+d), b[1] + size*sin(angle+d)) for d in (pi-.4, pi+.4)]
    path([b, *points], color, 1, color, True)


def arrow(points, color=INK):
    path(points, color, 3.8)
    tip(points[-2], points[-1], 15, color)


def measure(x, x2, y, base, text, color=GRAY):
    for edge in (x, x2):
        path([(edge, y-7), (edge, base-6)], color, 1.4)
    path([(x, y), (x2, y)], color, 1.6)
    tip((x, y), (x2, y), 9, color)
    tip((x2, y), (x, y), 9, color)
    label((x+x2)/2, y-10, text, 19, color, 700, "middle")


def panel(x, y, width, number, title, mode, first, second):
    path([(x, y), (x+width, y)], INK, 2)
    label(x, y+42, number, 26, TEAL, 700)
    label(x+52, y+42, title, 27, INK, 700)
    label(x+width-2, y+41, mode, 17, GRAY, 700, "end")
    rect(x, y+64, width, 245, "#f4f8fa")
    rect(x, y+64, width, 245, "url(#dots)")
    label(x, y+349, first, 22, INK, 700)
    label(x, y+382, second, 20, GRAY)


def plot(model, ox, oy, scale, upper=None):
    for part in [*model.moving, model.stop]:
        fixed = part is model.stop
        color, fill = (RUST, ORANGE) if fixed else (TEAL, BLUE)
        if part.z:
            fill = "#85e2f5"
        points = [(ox+x*scale, oy-y*scale) for x, y in part.outline]
        if upper is not None:
            left, right = points[0][0], points[1][0]
            top = points[2][1]
            points = [(left, top), (right, top), (right, upper), (right-14, upper+5),
                      (right-25, upper-5), (left, upper+2)]
        path(points, color, 2.3, fill, True)


def axis(x, y, r=13):
    path([(x-r, y), (x+r, y)], INK, 1.6)
    path([(x, y-r), (x, y+r)], INK, 1.6)


def draw():
    a, b, c, d, e = models()
    rect(52, 40, 6, 77, BLUE)
    label(79, 57, "C3DMOVE     /     1.86.2-L27     /     AutoCAD 2022", 21, TEAL, 700)
    label(76, 115, "충돌·간섭 시험 모델 5종", 46, INK, 700)
    for x, color, txt in [(1070, BLUE, "이동 블록"), (1245, ORANGE, "고정 솔리드"), (1440, "url(#shade)", "간섭")]:
        rect(x, 85, 24, 24, color)
        label(x+36, 105, txt, 21, INK, 700)
    label(1548, 55, "윗면도    /    단위 mm    /    도면별 축척 다름", 18, GRAY, 400, "end")

    panel(52, 162, 474, "01", "슬라이더와 벽", "On  ·  2 mm",
          "오른쪽으로 밀어 최소 간격 확인", "8 mm 이동하기 전에 멈춰야 합니다.")
    plot(a, 109, 427, 12)
    measure(229, 349, 275, 307, "10 mm")
    path([(289, 295), (289, 452)], "#8598a7", 1.6, dash="6 5")
    arrow([(180, 367), (320, 367)])
    label(267, 348, "+X", 18, INK, 700, "middle")

    panel(563, 162, 474, "02", "시작부터 겹침", "정지 검사  ·  0 mm",
          "겹친 폭 2 mm, 간섭 체적 200 mm³", "C3DSAFETYCHECK에서 INTERFERENCE 예상")
    plot(b, 674, 441, 14)
    rect(786, 301, 28, 140, "url(#shade)")
    path([(786, 301), (814, 301), (814, 441), (786, 441)], RED, 2, "none", True)
    measure(786, 814, 275, 301, "2 mm", RED)

    panel(1074, 162, 474, "03", "얇은 벽", "On  ·  0 mm",
          "판 끝을 잡고 오른쪽으로 빠르게 이동", "0.3 mm 이동 전에 멈추는지 확인하세요.")
    plot(c, 1161, 300 + 100*600, 600, 419)
    measure(1221, 1401, 275, 300, "0.3 mm")
    arrow([(1197, 356), (1356, 356)])
    label(1311, 342, "+X", 18, INK, 700, "middle")
    label(1311, 454, "두께 0.1 mm  ·  위쪽 끝 확대", 17, GRAY, 400, "middle")

    panel(52, 591, 730, "04", "회전 암과 스토퍼", "Frame  ·  Z축 회전",
          "오른쪽 끝을 잡고 반시계 방향으로 회전", "28°에서는 떨어져 있고 30°에서는 스토퍼와 겹칩니다.")
    ox, oy, k = 277, 847, 5.2
    plot(d, ox, oy, k)
    def polar(r, angle):
        return ox+r*cos(radians(angle)), oy-r*sin(radians(angle))
    axis(ox, oy, 33)
    path([(ox, oy), polar(305, 30)], INK, 1.7, dash="6 6")
    arrow([polar(314, t) for t in range(2, 31, 2)])
    label(595, 767, "+30°", 20, INK, 700)
    label(221, 854, "Z축", 18, GRAY, 700, "end")
    path([(448, 688), (414, 688)], GRAY, 1.6)
    label(404, 695, "스토퍼", 18, GRAY, 700, "end")

    panel(818, 591, 730, "05", "포크와 삽입부", "On  /  Frame 비교",
          "옆면 간격은 3 mm이지만 On에서는 이동이 보류될 수 있습니다.",
          "Frame에서 오른쪽으로 12 mm 이동하면 닿고 13 mm에서 겹칩니다.")
    ox, oy, k = 1015, 873, 8
    plot(e, ox, oy, k)
    measure(1063, 1159, 760, 788, "12 mm")
    arrow([(1038, 805), (1130, 805)])
    path([(1292, 721), (1392, 721)], GRAY, 1.5)
    path([(1358, 745), (1392, 745)], GRAY, 1.5)
    top, bottom = (1382, 721), (1382, 745)
    path([top, bottom], GRAY, 1.5)
    tip(top, bottom, 8, GRAY)
    tip(bottom, top, 8, GRAY)
    label(1404, 740, "3 mm", 19, GRAY, 700)

    path([(52, 1007), (1548, 1007)], "#afc0cc", 1.6)
    label(52, 1053, "처음이라면 02부터", 22, TEAL, 700)
    label(266, 1053, "DXF 열기    →    L27 로드    →    C3DSAFETYCHECK    →    하늘색 블록 선택    →    Enter    →    0", 21, INK, 500)
    svg.append("</g></svg>")
    run(["inkscape", "--pipe", "--export-filename", str(ROOT / "Preview.png"), "--export-width=2000"],
        input="\n".join(svg).encode("utf-8"), check=True)


if __name__ == "__main__":
    draw()
