"""OCAD chart kit: exhibit types beyond bar and line charts, in the OCAD palette.

Import next to chart_style.py:
    from chart_style import apply_style, save, NAVY, BROWN, OLIVE, CAMEL
    import chart_kit as ck
    apply_style()
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ck.waterfall(ax, ['Net income', 'D&A', 'Working capital', 'Capex', 'FCF'], [10.8, 3.1, -1.2, -2.4, None])
    save(fig, 'fcf_bridge')

Functions (each draws on a matplotlib Axes and returns it):
    waterfall        bridge between two figures (EBIT to FCF, EV to equity, revenue bridge)
    sankey           money flow from revenue to costs, profit and uses of cash
    tree             hierarchy: value driver tree, DuPont tree, corporate or segment structure
    football_field   valuation ranges by method against the current price
    fan_chart        scenario paths (bear, base, bull) after a historical series
    heatmap_table    shaded sensitivity grid with the base cell outlined
    scatter_peers    peer positioning with labels and an optional fitted line
    underwater       drawdown from running peak
    return_hist      distribution of daily returns with historical VaR and CVaR
    risk_matrix      probability against impact, value impact as bubble size
    maturity_ladder  debt maturities against available liquidity
    tornado          which driver moves value per share the most

Positive and negative values are told apart by Navy against Tweed Brown, never by green and red.
Run this file to write one sample of every exhibit to charts/kit_samples/.
"""
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.path import Path
from matplotlib.patches import PathPatch, Rectangle, FancyBboxPatch
from matplotlib.colors import LinearSegmentedColormap, to_rgb

NAVY = '#172A3A'; BROWN = '#6B5744'; OLIVE = '#3F4A32'; CAMEL = '#C8AE82'
IVORY = '#F5F1E8'; PANEL = '#FBF9F3'; GRID = '#E3DAC3'


def tint(color, share):
    """Mix a palette colour with ivory. share=1 keeps the colour, share=0 gives ivory."""
    c = np.array(to_rgb(color)); w = np.array(to_rgb(IVORY))
    return tuple(w + (c - w) * share)


def _clean(ax, grid_axis='y'):
    ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False)
    ax.grid(True, axis=grid_axis, color=GRID, lw=0.5); ax.set_axisbelow(True)
    if grid_axis == 'y':
        ax.grid(False, axis='x')
    elif grid_axis == 'x':
        ax.grid(False, axis='y')


def waterfall(ax, labels, values, fmt='{:,.1f}', unit=''):
    """values: list of numbers; None marks a subtotal computed from the running sum.
    The first value is a starting total. Increases in Navy, decreases in Tweed Brown, totals in Olive."""
    run = 0.0; bottoms = []; heights = []; colors = []; shown = []
    for i, v in enumerate(values):
        if i == 0:
            bottoms.append(0); heights.append(v); colors.append(OLIVE); run = v; shown.append(v)
        elif v is None:
            bottoms.append(0); heights.append(run); colors.append(OLIVE); shown.append(run)
        else:
            bottoms.append(run if v >= 0 else run + v); heights.append(abs(v))
            colors.append(NAVY if v >= 0 else BROWN); run += v; shown.append(v)
    x = np.arange(len(labels))
    ax.bar(x, heights, bottom=bottoms, color=colors, width=0.58, zorder=3)
    top = max(b + h for b, h in zip(bottoms, heights))
    for i in range(len(labels) - 1):
        level = bottoms[i] + heights[i] if (values[i] is None or i == 0 or values[i] >= 0) else bottoms[i]
        ax.plot([x[i] + 0.29, x[i + 1] - 0.29], [level, level], color=BROWN, lw=0.6, ls=':', zorder=2)
    for i, (b, h, s) in enumerate(zip(bottoms, heights, shown)):
        txt = fmt.format(s) + unit
        if values[i] is not None and i > 0 and s > 0:
            txt = '+' + txt
        ax.text(x[i], b + h + top * 0.015, txt, ha='center', va='bottom', fontsize=7, color=NAVY)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=7)
    ax.set_ylim(0, top * 1.12); _clean(ax)
    return ax


def sankey(ax, columns, flows, unit='', fmt='{:,.0f}', gap=0.04, node_w=0.018, colors=None):
    """Layered money-flow diagram.
    columns: list of lists of node names, left to right, e.g.
        [['Segment A','Segment B'], ['Revenue'], ['Cost of sales','Gross profit'], ...]
    flows: list of (source, target, value). A node's height is the larger of its inflow and outflow.
    colors: optional dict node -> colour; bands take the colour of their target node."""
    colors = colors or {}
    inflow = {}; outflow = {}
    for s, t, v in flows:
        outflow[s] = outflow.get(s, 0) + v; inflow[t] = inflow.get(t, 0) + v
    size = {n: max(inflow.get(n, 0), outflow.get(n, 0)) for col in columns for n in col}
    total = max(sum(size[n] for n in col) for col in columns)
    scale = (1 - gap * (max(len(c) for c in columns) - 1)) / total
    pos = {}
    ncol = len(columns)
    for ci, col in enumerate(columns):
        x = ci / (ncol - 1) * (1 - node_w)
        h_col = sum(size[n] for n in col) * scale + gap * (len(col) - 1)
        y = 1 - (1 - h_col) / 2
        for n in col:
            h = size[n] * scale
            pos[n] = [x, y - h, h]
            y -= h + gap
    out_cursor = {n: pos[n][1] + pos[n][2] for n in pos}
    in_cursor = dict(out_cursor)
    default = [NAVY, OLIVE, BROWN, CAMEL]
    for ci, col in enumerate(columns):
        for k, n in enumerate(col):
            colors.setdefault(n, default[(ci + k) % 4])
    for s, t, v in flows:
        h = v * scale
        x0 = pos[s][0] + node_w; x1 = pos[t][0]
        y0t = out_cursor[s]; y0b = y0t - h; out_cursor[s] = y0b
        y1t = in_cursor[t]; y1b = y1t - h; in_cursor[t] = y1b
        xm = (x0 + x1) / 2
        verts = [(x0, y0t), (xm, y0t), (xm, y1t), (x1, y1t), (x1, y1b), (xm, y1b), (xm, y0b), (x0, y0b), (x0, y0t)]
        codes = [Path.MOVETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.LINETO,
                 Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.CLOSEPOLY]
        ax.add_patch(PathPatch(Path(verts, codes), facecolor=tint(colors[t], 0.35), edgecolor='none', zorder=1))
    for ci, col in enumerate(columns):
        for n in col:
            x, y, h = pos[n]
            ax.add_patch(Rectangle((x, y), node_w, h, facecolor=colors[n], edgecolor='none', zorder=2))
            label = f'{n}\n{fmt.format(size[n])}{unit}'
            if ci == ncol - 1:
                ax.text(x + node_w + 0.008, y + h / 2, label, va='center', ha='left', fontsize=6.8, color=NAVY)
            elif ci == 0:
                ax.text(x - 0.008, y + h / 2, label, va='center', ha='right', fontsize=6.8, color=NAVY)
            else:
                ax.text(x + node_w + 0.006, y + h / 2, label, va='center', ha='left', fontsize=6.6, color=NAVY, zorder=5,
                        bbox=dict(boxstyle='square,pad=0.15', facecolor=PANEL, edgecolor='none', alpha=0.85))
    ax.set_xlim(-0.16, 1.16); ax.set_ylim(-0.02, 1.08); ax.axis('off')
    return ax


def tree(ax, node, box_w=0.26, box_h=0.13, orient='LR'):
    """Hierarchy diagram. node = {'label': 'ROIC 18.2%', 'note': '+2.1 pts vs FY2021', 'children': [...]}.
    'note' is optional (second line in Tweed Brown). 'emph': True draws the box in Navy.
    Leaves are spaced evenly; parents sit at the mean of their children. orient 'LR' (left to right) or 'TB'."""
    leaves = []

    def depth(n):
        return 1 + max((depth(c) for c in n.get('children', [])), default=0)

    def collect(n):
        if not n.get('children'):
            leaves.append(n)
        for c in n.get('children', []):
            collect(c)
    collect(node); D = depth(node); L = len(leaves)
    coords = {}

    def place(n, d):
        if not n.get('children'):
            i = leaves.index(n); s = 1 - (i + 0.5) / L
        else:
            s = np.mean([place(c, d + 1) for c in n['children']])
        p = d / max(D - 1, 1)
        if orient == 'LR':
            coords[id(n)] = (p * (1 - box_w) + box_w / 2, s)
        else:
            coords[id(n)] = (1 - s, 1 - p * (1 - box_h) - box_h / 2)
        return s

    place(node, 0)

    def draw(n):
        x, y = coords[id(n)]
        for c in n.get('children', []):
            cx, cy = coords[id(c)]
            if orient == 'LR':
                xm = (x + box_w / 2 + cx - box_w / 2) / 2
                ax.plot([x + box_w / 2, xm, xm, cx - box_w / 2], [y, y, cy, cy], color=BROWN, lw=0.7, zorder=1)
            else:
                ym = (y - box_h / 2 + cy + box_h / 2) / 2
                ax.plot([x, x, cx, cx], [y - box_h / 2, ym, ym, cy + box_h / 2], color=BROWN, lw=0.7, zorder=1)
            draw(c)
        emph = n.get('emph', False)
        ax.add_patch(FancyBboxPatch((x - box_w / 2, y - box_h / 2), box_w, box_h, boxstyle='square,pad=0',
                                    facecolor=NAVY if emph else PANEL, edgecolor=NAVY, lw=0.7, zorder=2))
        fc = IVORY if emph else NAVY
        if n.get('note'):
            ax.text(x, y + box_h * 0.16, n['label'], ha='center', va='center', fontsize=6.8, color=fc, weight='bold', zorder=3)
            ax.text(x, y - box_h * 0.22, n['note'], ha='center', va='center', fontsize=6.0, color=CAMEL if emph else BROWN, zorder=3)
        else:
            ax.text(x, y, n['label'], ha='center', va='center', fontsize=6.8, color=fc, weight='bold', zorder=3)

    draw(node)
    ax.set_xlim(-0.01, 1.01); ax.set_ylim(-0.02, 1.02); ax.axis('off')
    return ax


def football_field(ax, rows, price, unit='USD per share', price_label='Current price'):
    """rows: list of (method label, low, high[, mid]). Draws horizontal ranges with a price line."""
    y = np.arange(len(rows))[::-1]
    for yi, r in zip(y, rows):
        lo, hi = r[1], r[2]
        ax.barh(yi, hi - lo, left=lo, height=0.5, color=tint(NAVY, 0.85), zorder=3)
        ax.text(lo, yi, f'{lo:,.0f} ', ha='right', va='center', fontsize=6.8, color=BROWN)
        ax.text(hi, yi, f' {hi:,.0f}', ha='left', va='center', fontsize=6.8, color=BROWN)
        if len(r) > 3 and r[3] is not None:
            ax.plot([r[3], r[3]], [yi - 0.25, yi + 0.25], color=CAMEL, lw=2, zorder=4)
    ax.axvline(price, color=BROWN, lw=1.0, ls='--', zorder=4)
    ax.text(price, len(rows) - 0.3, f'{price_label} {price:,.2f}', ha='center', va='bottom', fontsize=7, color=BROWN)
    ax.set_yticks(y); ax.set_yticklabels([r[0] for r in rows], fontsize=7)
    lo = min(r[1] for r in rows + [(0, price, price)]); hi = max(r[2] for r in rows + [(0, price, price)])
    pad = (hi - lo) * 0.12
    ax.set_xlim(lo - pad, hi + pad); ax.set_ylim(-0.6, len(rows) + 0.05)
    ax.set_xlabel(unit); _clean(ax, 'x')
    return ax


def fan_chart(ax, hist_x, hist_y, proj_x, bear, base, bull, unit=''):
    """Historical line then the three scenario paths; the band between bear and bull is shaded."""
    ax.plot(hist_x, hist_y, color=NAVY, lw=1.6, label='Reported')
    xs = [hist_x[-1]] + list(proj_x)
    j = lambda s: [hist_y[-1]] + list(s)
    ax.fill_between(xs, j(bear), j(bull), color=tint(CAMEL, 0.45), lw=0, label='Bear to bull range')
    ax.plot(xs, j(base), color=NAVY, lw=1.3, ls='--', label='Base')
    ax.plot(xs, j(bull), color=OLIVE, lw=1.0, label='Bull')
    ax.plot(xs, j(bear), color=BROWN, lw=1.0, label='Bear')
    for s, c in ((bull, OLIVE), (base, NAVY), (bear, BROWN)):
        ax.text(xs[-1], s[-1], f'  {s[-1]:,.1f}{unit}', va='center', fontsize=6.8, color=c)
    ax.axvline(hist_x[-1], color=GRID, lw=0.8)
    ax.legend(loc='upper left', fontsize=6.8, ncol=2); _clean(ax)
    return ax


def heatmap_table(ax, row_labels, col_labels, matrix, base=None, fmt='{:,.0f}', ref=None, row_title='', col_title=''):
    """Sensitivity grid. Cells above ref (for example the current price) shade toward Navy, below toward Tweed Brown.
    base: (row index, col index) of the base case, outlined."""
    m = np.array(matrix, dtype=float)
    ref = np.median(m) if ref is None else ref
    span = max(abs(m.max() - ref), abs(ref - m.min())) or 1
    cmap = LinearSegmentedColormap.from_list('ocad_div', [tint(BROWN, 0.85), IVORY, tint(NAVY, 0.85)])
    ax.imshow((m - ref) / span, cmap=cmap, vmin=-1, vmax=1, aspect='auto')
    for i in range(m.shape[0]):
        for k in range(m.shape[1]):
            v = (m[i, k] - ref) / span
            ax.text(k, i, fmt.format(m[i, k]), ha='center', va='center', fontsize=7,
                    color=IVORY if abs(v) > 0.6 else NAVY)
    if base is not None:
        ax.add_patch(Rectangle((base[1] - 0.5, base[0] - 0.5), 1, 1, fill=False, edgecolor=NAVY, lw=1.6))
    ax.set_xticks(range(len(col_labels))); ax.set_xticklabels(col_labels, fontsize=7)
    ax.set_yticks(range(len(row_labels))); ax.set_yticklabels(row_labels, fontsize=7)
    ax.xaxis.tick_top(); ax.xaxis.set_label_position('top')
    ax.set_xlabel(col_title, fontsize=7); ax.set_ylabel(row_title, fontsize=7)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0); ax.grid(False)
    return ax


def scatter_peers(ax, x, y, labels, highlight=None, fit=True, xlabel='', ylabel=''):
    """Peer positioning. highlight: label of the company analysed (drawn in Navy, peers in Camel)."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    if fit and len(x) >= 4:
        b, a = np.polyfit(x, y, 1); r2 = np.corrcoef(x, y)[0, 1] ** 2
        xs = np.linspace(x.min(), x.max(), 50)
        ax.plot(xs, a + b * xs, color=BROWN, lw=0.8, ls='--', zorder=2)
        ax.text(0.99, 0.02, f'Fitted line, R squared {r2:.2f}', transform=ax.transAxes, ha='right', fontsize=6.5, color=BROWN)
    for xi, yi, lab in zip(x, y, labels):
        me = lab == highlight
        ax.scatter(xi, yi, s=46 if me else 30, color=NAVY if me else CAMEL, edgecolor=NAVY, lw=0.5, zorder=3)
        ax.annotate(lab, (xi, yi), xytext=(4, 3), textcoords='offset points', fontsize=6.8,
                    color=NAVY, weight='bold' if me else 'normal')
    ax.set_xlabel(xlabel); ax.set_ylabel(ylabel); _clean(ax, 'both')
    return ax


def underwater(ax, dates, prices):
    """Drawdown from running peak, in percent. Marks the maximum drawdown."""
    p = np.asarray(prices, float); dd = p / np.maximum.accumulate(p) - 1
    ax.fill_between(dates, dd * 100, 0, color=tint(BROWN, 0.55), lw=0)
    ax.plot(dates, dd * 100, color=BROWN, lw=0.8)
    i = int(np.argmin(dd))
    ax.annotate(f'Maximum {dd[i] * 100:.1f}%', (dates[i], dd[i] * 100), xytext=(8, -2), textcoords='offset points',
                fontsize=6.8, color=NAVY)
    ax.set_ylabel('Percent below prior peak'); ax.set_ylim(dd.min() * 100 * 1.15, 2); _clean(ax)
    return ax


def return_hist(ax, returns, level=0.95, bins=50):
    """Histogram of daily returns (decimals) with historical VaR and CVaR at the given level."""
    r = np.asarray(returns, float) * 100
    var = np.percentile(r, (1 - level) * 100); cvar = r[r <= var].mean()
    ax.hist(r, bins=bins, color=tint(NAVY, 0.8), edgecolor=PANEL, lw=0.3, zorder=3)
    ax.hist(r[r <= var], bins=bins // 3 or 1, color=BROWN, edgecolor=PANEL, lw=0.3, zorder=4)
    ax.axvline(var, color=BROWN, lw=0.9, ls='--'); ax.axvline(cvar, color=OLIVE, lw=0.9, ls=':')
    top = ax.get_ylim()[1]
    ax.text(var, top * 0.92, f' VaR {int(level * 100)}%: {var:.2f}%', fontsize=6.8, color=BROWN)
    ax.text(cvar, top * 0.80, f' CVaR: {cvar:.2f}%', fontsize=6.8, color=OLIVE, ha='right')
    ax.set_xlabel('Daily return, percent'); ax.set_ylabel('Trading days'); _clean(ax)
    return ax


def risk_matrix(ax, risks):
    """risks: list of (label, probability 1 to 5, impact 1 to 5, value impact per share or None).
    Bubble area follows the value impact when given."""
    for i in range(1, 6):
        for k in range(1, 6):
            ax.add_patch(Rectangle((i - 0.5, k - 0.5), 1, 1, facecolor=tint(CAMEL, 0.08 + 0.07 * (i + k - 2)), edgecolor=PANEL, lw=1))
    vals = [abs(r[3]) for r in risks if len(r) > 3 and r[3] is not None]
    vmax = max(vals) if vals else 1
    for r in risks:
        lab, p, im = r[0], r[1], r[2]
        s = 60 + 340 * (abs(r[3]) / vmax if len(r) > 3 and r[3] is not None else 0.3)
        ax.scatter(p, im, s=s, color=NAVY, alpha=0.85, zorder=3, edgecolor=IVORY, lw=0.6)
        ax.annotate(lab, (p, im), xytext=(7, 5), textcoords='offset points', fontsize=6.6, color=NAVY, zorder=4)
    ax.set_xlim(0.5, 5.5); ax.set_ylim(0.5, 5.5)
    ax.set_xticks(range(1, 6)); ax.set_xticklabels(['Remote', 'Low', 'Medium', 'High', 'Very high'], fontsize=6.6)
    ax.set_yticks(range(1, 6)); ax.set_yticklabels(['Minor', 'Moderate', 'Material', 'Severe', 'Critical'], fontsize=6.6)
    ax.set_xlabel('Probability over the forecast horizon'); ax.set_ylabel('Impact on value')
    for s in ax.spines.values():
        s.set_visible(False)
    ax.grid(False)
    return ax


def maturity_ladder(ax, years, amounts, liquidity=None, unit=''):
    """Debt maturities by year with an optional horizontal line for liquidity (cash plus undrawn facilities)."""
    x = np.arange(len(years))
    ax.bar(x, amounts, color=NAVY, width=0.55, zorder=3)
    for xi, a in zip(x, amounts):
        ax.text(xi, a, f'{a:,.1f}', ha='center', va='bottom', fontsize=6.8, color=NAVY)
    if liquidity is not None:
        ax.axhline(liquidity, color=BROWN, lw=1, ls='--')
        ax.text(-0.4, liquidity, f'Cash and undrawn facilities {liquidity:,.1f}{unit}', ha='left', va='bottom', fontsize=6.8, color=BROWN)
    ax.set_xticks(x); ax.set_xticklabels(years, fontsize=7); _clean(ax)
    return ax


def tornado(ax, drivers, low, high, base, unit=''):
    """drivers: names; low/high: value per share when each driver is at its bear and bull setting.
    Sorted by total swing, widest at the top."""
    order = np.argsort([abs(h - l) for l, h in zip(low, high)])
    y = np.arange(len(drivers))
    for yi, i in zip(y, order):
        ax.barh(yi, low[i] - base, left=base, color=BROWN, height=0.55, zorder=3)
        ax.barh(yi, high[i] - base, left=base, color=NAVY, height=0.55, zorder=3)
        ax.text(min(low[i], high[i]), yi, f'{min(low[i], high[i]):,.0f} ', ha='right', va='center', fontsize=6.6, color=BROWN)
        ax.text(max(low[i], high[i]), yi, f' {max(low[i], high[i]):,.0f}', ha='left', va='center', fontsize=6.6, color=NAVY)
    ax.axvline(base, color=OLIVE, lw=1)
    ax.set_yticks(y); ax.set_yticklabels([drivers[i] for i in order], fontsize=7)
    span = max(max(abs(h - base), abs(l - base)) for l, h in zip(low, high))
    ax.set_xlim(base - span * 1.3, base + span * 1.3)
    ax.set_xlabel(f'Value per share{", " + unit if unit else ""}; base {base:,.0f}'); _clean(ax, 'x')
    return ax


if __name__ == '__main__':
    import os
    from chart_style import apply_style
    apply_style()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'charts', 'kit_samples')
    os.makedirs(out, exist_ok=True)

    def sv(fig, name):
        fig.savefig(os.path.join(out, name + '.png'), dpi=220, bbox_inches='tight', facecolor=fig.get_facecolor()); plt.close(fig)

    f, a = plt.subplots(figsize=(6.4, 2.8))
    waterfall(a, ['Net income', 'D&A', 'SBC', 'Working capital', 'Capex', 'Free cash flow'], [10.8, 3.1, 1.4, -1.2, -2.4, None]); sv(f, 'waterfall')
    f, a = plt.subplots(figsize=(6.4, 3.2))
    sankey(a, [['Products', 'Services'], ['Revenue'], ['Cost of sales', 'Gross profit'], ['Operating costs', 'Operating income'], ['Tax and interest', 'Net income']],
           [('Products', 'Revenue', 62), ('Services', 'Revenue', 38), ('Revenue', 'Cost of sales', 45), ('Revenue', 'Gross profit', 55),
            ('Gross profit', 'Operating costs', 30), ('Gross profit', 'Operating income', 25), ('Operating income', 'Tax and interest', 6), ('Operating income', 'Net income', 19)],
           colors={'Cost of sales': BROWN, 'Operating costs': BROWN, 'Tax and interest': BROWN, 'Net income': OLIVE}); sv(f, 'sankey')
    f, a = plt.subplots(figsize=(6.6, 3.4))
    tree(a, {'label': 'ROIC 18.2%', 'note': '+2.1 pts vs FY2021', 'emph': True, 'children': [
        {'label': 'NOPAT margin 14.0%', 'note': '+1.4 pts', 'children': [{'label': 'Gross margin 41.0%', 'note': '+0.8 pts'}, {'label': 'Opex ratio 22.5%', 'note': 'minus 0.9 pts'}, {'label': 'Tax rate 19.0%', 'note': 'flat'}]},
        {'label': 'Capital turnover 1.30x', 'note': '+0.05x', 'children': [{'label': 'Working capital 9% of sales', 'note': 'minus 2 pts'}, {'label': 'Fixed assets 68% of sales', 'note': '+1 pt'}]}]}); sv(f, 'tree')
    f, a = plt.subplots(figsize=(6.4, 2.6))
    football_field(a, [('DCF, WACC 7.5% to 8.5%', 288, 381, 344), ('EV/EBIT, 5-year range', 301, 402, None), ('Peer EV/EBIT, interquartile', 276, 359, None), ('52-week trading range', 298, 391, None)], 372.59); sv(f, 'football_field')
    f, a = plt.subplots(figsize=(6.4, 2.6))
    fan_chart(a, [2021, 2022, 2023, 2024, 2025], [38, 39.4, 42.3, 47.7, 50.1], [2026, 2027, 2028, 2029, 2030], [52, 53.6, 55, 56.3, 57.5], [56.4, 60.3, 63.9, 67.4, 70.8], [57, 62, 67, 72.3, 77.6], unit='bn'); sv(f, 'fan_chart')
    f, a = plt.subplots(figsize=(5.2, 2.6))
    heatmap_table(a, ['7.0%', '7.5%', '8.0%', '8.5%', '9.0%'], ['1.5%', '2.0%', '2.5%', '3.0%', '3.5%'],
                  [[371, 395, 426, 464, 512], [337, 357, 381, 410, 446], [309, 325, 344, 367, 395], [285, 298, 314, 332, 354], [264, 275, 288, 303, 320]], base=(2, 2), ref=372.59, row_title='WACC', col_title='Terminal growth'); sv(f, 'heatmap')
    f, a = plt.subplots(figsize=(6.4, 3.0))
    scatter_peers(a, [12, 18, 9, 22, 15, 11], [14, 21, 11, 26, 16, 12], ['GD', 'LMT', 'HII', 'NOC', 'RTX', 'LHX'], highlight='GD', xlabel='ROIC, %', ylabel='EV/EBIT, x'); sv(f, 'scatter')
    rng = np.random.default_rng(4); r = rng.standard_t(4, 1260) * 0.011; px = 100 * np.exp(np.cumsum(r)); d = np.arange(1260)
    f, a = plt.subplots(figsize=(6.4, 2.2)); underwater(a, d, px); sv(f, 'underwater')
    f, a = plt.subplots(figsize=(6.4, 2.4)); return_hist(a, r[-252:]); sv(f, 'return_hist')
    f, a = plt.subplots(figsize=(6.4, 3.0))
    risk_matrix(a, [('Credit cycle', 3, 4, -62), ('Fee regulation', 3, 5, -80), ('Rewards competition', 4, 3, -35), ('Partner concentration', 2, 3, -28), ('Funding cost', 3, 2, -15)]); sv(f, 'risk_matrix')
    f, a = plt.subplots(figsize=(6.4, 2.4)); maturity_ladder(a, ['2026', '2027', '2028', '2029', '2030', '2031+'], [2.1, 3.4, 4.0, 2.2, 3.1, 14.5], liquidity=9.8, unit='bn'); sv(f, 'maturity_ladder')
    f, a = plt.subplots(figsize=(6.4, 2.4)); tornado(a, ['Terminal margin', 'Revenue growth', 'WACC', 'Capex intensity'], [290, 305, 309, 330], [402, 384, 381, 357], 344, 'USD'); sv(f, 'tornado')
    print('samples written to', out)
