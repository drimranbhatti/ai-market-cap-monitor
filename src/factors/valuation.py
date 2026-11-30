def compute(d, cap, rev_growth):
    ev = cap + d.debt_lt + d.debt_st - d.cash
    f = d[[]].copy()
    f["price_sales"] = cap / d.revenue
    f["ev_sales"] = ev / d.revenue
    f["ev_ebit"] = ev / d.ebit.where(d.ebit > 0)
    f["price_book"] = cap / d.equity.where(d.equity > 0)
    f["expectations_gap"] = cap.pct_change(52, fill_method=None) - rev_growth
    # Constant FCF margin and perpetual revenue growth: EV=FCF*(1+g)/(r-g).
    fcf = (d.ocf - d.capex).where(lambda x: x > 0)
    f["implied_growth"] = (0.09 * ev - fcf) / (ev + fcf).where(ev > 0)
    return f
