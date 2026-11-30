from .fundamentals import prior


def compute(d, year):
    p = lambda s: prior(s, year)
    f = d[[]].copy()

    def index(s):
        return s / p(s)

    f["dsri"] = index(d.receivables / d.revenue)
    f["gmi"] = 1 / index(1 - d.cogs / d.revenue)
    f["aqi"] = index(1 - (d.current_assets + d.ppe) / d.assets)
    f["sgi"] = index(d.revenue)
    f["depi"] = 1 / index(d.depreciation / (d.depreciation + d.ppe))
    f["sgai"] = index(d.sga / d.revenue)
    f["lvgi"] = index((d.current_liabilities + d.debt_lt) / d.assets)
    f["tata"] = (d.income - d.ocf) / d.assets
    f["beneish_m"] = (
        -4.84
        + 0.92 * f.dsri
        + 0.528 * f.gmi
        + 0.404 * f.aqi
        + 0.892 * f.sgi
        + 0.115 * f.depi
        - 0.172 * f.sgai
        + 4.679 * f.tata
        - 0.327 * f.lvgi
    )
    f["sloan_accruals"] = (d.income - d.ocf) / ((d.assets + p(d.assets)) / 2)
    f["effective_tax"] = d.tax / d.pretax
    f["sbc_sales"] = d.sbc / d.revenue
    return f
