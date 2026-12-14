"""Turn the measurement results into a Markdown table and plots.

    python measurements/report.py

Reads docs/measurements/results-cache-on.json and results-cache-off.json,
writes docs/measurements/results.md and three PNG plots next to it.
"""
import json
import os
import statistics

import matplotlib
matplotlib.use("Agg")            # draw to files, no window needed
import matplotlib.pyplot as plt

DIR = os.path.join(os.path.dirname(__file__), "..", "docs", "measurements")


def load(label):
    with open(os.path.join(DIR, f"results-{label}.json"), encoding="utf-8") as f:
        return json.load(f)


def stats(values):
    ordered = sorted(values)
    p95 = ordered[int(0.95 * (len(ordered) - 1))]
    return statistics.mean(values), statistics.median(values), p95


def row(name, values):
    avg, med, p95 = stats(values)
    return f"| {name} | {len(values)} | {avg:.2f} | {med:.2f} | {p95:.2f} |"


def bar_plot(filename, title, labels, values, ylabel="Average latency (ms)"):
    fig, ax = plt.subplots(figsize=(6, 4))
    bars = ax.bar(labels, values, color=["#2E6DA4", "#9DB9D5", "#D98C3A", "#7A9A5A"][:len(labels)])
    ax.bar_label(bars, fmt="%.2f")
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(DIR, filename), dpi=150)
    plt.close(fig)


def main():
    on, off = load("cache-on"), load("cache-off")
    c = on["consistency"]
    q_on, q_off = statistics.mean(on["query"]), statistics.mean(off["query"])
    b_on, b_off = statistics.mean(on["buy"]), statistics.mean(off["buy"])
    speedup = q_off / q_on

    lines = [
        "# Lab 2 measurements",
        "",
        "All latencies are in milliseconds, measured by the client against the front-end",
        "(`measurements/measure.py`), with all five services running in Docker Compose.",
        "",
        "## 1. Response time with and without the cache",
        "",
        "| Request | n | Average | Median | p95 |",
        "|---|---|---|---|---|",
        row("Query, cache on", on["query"]),
        row("Query, cache off", off["query"]),
        row("Buy, cache on", on["buy"]),
        row("Buy, cache off", off["buy"]),
        "",
        f"Cache hits with the cache on: {on['query_hits']} of {len(on['query'])} queries.",
        f"The cache makes queries **{speedup:.1f}x faster** on average "
        f"({q_off:.2f} ms -> {q_on:.2f} ms). Buys are not cached, so their time stays similar "
        f"({b_off:.2f} ms vs {b_on:.2f} ms).",
        "",
        "## 2. Cache consistency",
        "",
        "Each round: read book 2 from the cache, buy it (the catalog replicas invalidate the",
        "cached entry before writing), then read it again.",
        "",
        "| Operation | n | Average | Median | p95 |",
        "|---|---|---|---|---|",
        row("Read, cache hit", c["hit"]),
        row("Buy (includes invalidation)", c["buy"]),
        row("First read after the buy (miss)", c["miss_after"]),
        row("One invalidate request", c["invalidate"]),
        "",
        f"- Reads after a buy that were a cache miss: {c['correct_misses']} of {len(c['hit'])}.",
        f"- Reads after a buy that returned an old quantity: {c['stale_reads']}.",
        f"- A read right after an invalidation costs about "
        f"{statistics.mean(c['miss_after']) / statistics.mean(c['hit']):.1f}x a cache hit.",
        "",
        "![Query latency](query_latency.png)",
        "![Buy latency](buy_latency.png)",
        "![Consistency](consistency.png)",
        "",
    ]
    with open(os.path.join(DIR, "results.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    bar_plot("query_latency.png", "Query latency", ["Cache on", "Cache off"], [q_on, q_off])
    bar_plot("buy_latency.png", "Buy latency", ["Cache on", "Cache off"], [b_on, b_off])
    bar_plot("consistency.png", "Cache consistency",
             ["Hit", "Buy", "Miss after buy", "Invalidate"],
             [statistics.mean(c[k]) for k in ("hit", "buy", "miss_after", "invalidate")])
    print(f"Wrote {os.path.normpath(os.path.join(DIR, 'results.md'))} and 3 plots")


if __name__ == "__main__":
    main()