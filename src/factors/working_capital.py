from .fundamentals import prior


def compute(d, year):
    p = lambda s: prior(s, year)
    f = d[[]].copy()
    f["dso"] = 365 * (d.receivables + p(d.receivables)) / 2 / d.revenue
    f["dio"] = 365 * (d.inventory + p(d.inventory)) / 2 / d.cogs
    f["dpo"] = 365 * (d.payables + p(d.payables)) / 2 / d.cogs
    f["ccc"] = f.dso + f.dio - f.dpo
    f["ccc_change"] = f.ccc - p(f.ccc)
    f["inventory_sales_gap"] = d.inventory / p(d.inventory) - d.revenue / p(d.revenue)
    f["credit_extended"] = d.receivables / d.revenue
    f["credit_received"] = d.payables / d.revenue
    return f
