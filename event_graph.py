import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from matplotlib.path import Path

# (fill, border, text) per stage
COLORS = {
    "gray":   ("#F1EFE8", "#5F5E5A", "#2C2C2A"),
    "teal":   ("#E1F5EE", "#0F6E56", "#04342C"),
    "purple": ("#EEEDFE", "#534AB7", "#26215C"),
    "coral":  ("#FAECE7", "#993C1D", "#4A1B0C"),
}

W, H = 110, 52          # node size
ROW1, ROW2 = 64, 254    # top y of each row of nodes
COLS = [20, 180, 340, 500]  # left x of each column


def draw_event_graph(pickers=4, packers=2, qc=1, arrival_mean=2,
                     save_path=None, show=True):
    """Draw the event graph. Parameters only change the edge labels."""
    # name: (x, y, title, state change, color)
    nodes = {
        "RUN":  (COLS[0], ROW1, "Run",        "Q=0, B=0",    "gray"),
        "ARR":  (COLS[1], ROW1, "Arrival",    "Q1++",        "gray"),
        "SP":   (COLS[2], ROW1, "Start pick", "Q1--, B1++",  "teal"),
        "EP":   (COLS[3], ROW1, "End pick",   "B1--, Q2++",  "teal"),
        "SK":   (COLS[3], ROW2, "Start pack", "Q2--, B2++",  "purple"),
        "EK":   (COLS[2], ROW2, "End pack",   "B2--, Q3++",  "purple"),
        "SQ":   (COLS[1], ROW2, "Start QC",   "Q3--, B3++",  "coral"),
        "EQ":   (COLS[0], ROW2, "End QC",     "B3--, depart", "coral"),
    }

    # (points of the path, label, label position)
    r1, r2 = ROW1 + H / 2, ROW2 + H / 2   #
    edges = [
        ([(130, r1), (178, r1)], "0", (154, r1 - 12)),
        ([(215, ROW1), (205, 24), (255, 24), (245, ROW1)],
         f"Exp({arrival_mean})", (230, 16)),
        ([(290, r1), (338, r1)], f"{{B1<{pickers}}}", (314, r1 - 12)),
        ([(450, r1), (498, r1)], "N(8,2)", (474, r1 - 12)),
        ([(525, ROW1 + H), (465, 162), (405, ROW1 + H)], "{Q1>0}", (465, 158)),
        ([(575, ROW1 + H), (575, ROW2 - 2)], f"{{B2<{packers}}}", (585, 186)),
        ([(498, r2), (452, r2)], "U(3,5)", (475, r2 - 12)),
        ([(338, r2), (292, r2)], f"{{B3<{qc}}}", (315, r2 - 12)),
        ([(178, r2), (132, r2)], "2", (155, r2 - 12)),
        ([(405, ROW2 + H), (465, 352), (525, ROW2 + H)], "{Q2>0}", (465, 348)),
        ([(75, ROW2 + H), (135, 352), (195, ROW2 + H)], "{Q3>0}", (135, 348)),
    ]

    fig, ax = plt.subplots(figsize=(11, 7.1))
    ax.set_xlim(0, 680)
    ax.set_ylim(440, 0)          
    ax.axis("off")

    for x, y, title, state, color in nodes.values():
        fill, edge, text = COLORS[color]
        ax.add_patch(FancyBboxPatch((x, y), W, H,
                                    boxstyle="round,pad=0,rounding_size=6",
                                    fc=fill, ec=edge, lw=1))
        ax.text(x + W / 2, y + 18, title, ha="center", va="center",
                fontsize=10, fontweight="bold", color=text)
        ax.text(x + W / 2, y + 37, state, ha="center", va="center",
                fontsize=8.5, color=edge)

    codes = {2: [Path.MOVETO, Path.LINETO],
             3: [Path.MOVETO, Path.CURVE3, Path.CURVE3],
             4: [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4]}
    for pts, label, (lx, ly) in edges:
        ax.add_patch(FancyArrowPatch(path=Path(pts, codes[len(pts)]),
                                     arrowstyle="-|>", mutation_scale=12,
                                     lw=1.2, color="#444444",
                                     shrinkA=0, shrinkB=0))
        ha = "left" if label.startswith("{B2") else "center"
        ax.text(lx, ly, label, ha=ha, va="center", fontsize=8.5,
                color="#333333")

    ax.text(20, 396, "Arrow = schedules the next event. {cond} = edge fires "
            "only if true. Value = delay; no value = immediate.",
            fontsize=8.5, color="#555555", va="center")
    ax.text(20, 416, f"Q1, Q2, Q3 = queue lengths. B1, B2, B3 = busy servers "
            f"(capacity {pickers}, {packers}, {qc}).",
            fontsize=8.5, color="#555555", va="center")

    fig.tight_layout()
    if save_path:
        fig.savefig(save_path, dpi=200, bbox_inches="tight")
    if show:
        plt.show()
    return fig


if __name__ == "__main__":
    import matplotlib
    matplotlib.use("Agg")
    draw_event_graph(save_path="event_graph.png", show=False)
    print("Saved event_graph.png")
