import numpy as np

from givecalc.calculations.tax import calculate_donation_metrics


def calculate_target_donation(
    situation, df, baseline_metrics, target_reduction, is_percentage=False
):
    """
    Find the first gift on the curve that reaches a target net income reduction.

    Interpolate in gift order and refine if the point result differs by
    more than one cent. The realised reduction can exceed the target at a jump.
    Within $1 above the sampled maximum, aim for the maximum.

    Args:
        df (pandas.DataFrame): DataFrame with donation effects
        baseline_metrics (dict): Dictionary containing baseline metrics (with $0 donations)
        target_reduction (float): Target reduction in net income (or percentage if is_percentage=True)
        is_percentage (bool): Whether target_reduction is a percentage

    Returns:
        tuple: (required_donation, net_income_after, actual_reduction,
        actual_percentage), with the reduction measured at the required
        donation; or None for nonpositive baseline income, no usable curve,
        or a target more than $1 above the sampled maximum.
    """
    baseline_net_income = float(
        np.asarray(baseline_metrics["baseline_net_income"]).ravel()[0]
    )
    baseline_tax = float(
        np.asarray(baseline_metrics["baseline_income_tax"]).ravel()[0]
    )

    # With no net income there is nothing to reduce, in dollars or percent.
    if baseline_net_income <= 0:
        return None

    # Convert percentage to amount if needed
    if is_percentage:
        target_amount = (target_reduction / 100) * baseline_net_income
    else:
        target_amount = target_reduction

    curve = df.sort_values("charitable_cash_donations")
    gifts = curve["charitable_cash_donations"].to_numpy(dtype=float)
    taxes = curve["income_tax_after_donations"].to_numpy(dtype=float)
    reductions = gifts + (taxes - baseline_tax)
    valid = np.isfinite(gifts) & np.isfinite(reductions)
    gifts, reductions = gifts[valid], reductions[valid]
    if not reductions.size:
        return None
    maximum = float(reductions.max())
    if target_amount > maximum + 1:
        return None
    target_amount = min(target_amount, maximum)
    if target_amount <= 0:
        return 0.0, baseline_net_income, 0.0, 0.0

    # Use adjacent gifts around the first crossing, even if the curve later
    # dips, repeats the same reduction, or peaks before the last gift.
    index = int(np.argmax(reductions >= target_amount))
    high = float(gifts[index])
    low = float(gifts[index - 1]) if index else 0.0
    before = float(reductions[index - 1]) if index else 0.0
    fraction = (target_amount - before) / (float(reductions[index]) - before)
    gift = low + fraction * (high - low)

    def at(gift):
        metrics = calculate_donation_metrics(situation, gift)
        income = float(metrics["baseline_net_income"][0])
        reduction = (baseline_net_income - income) + gift
        return (
            gift,
            income - gift,
            reduction,
            reduction / baseline_net_income * 100,
        )

    result = at(gift)
    if abs(result[2] - target_amount) <= 0.01:
        return result

    # A policy cliff can put the interpolated gift far from the target.
    # Bisect the same grid interval to find a gift that reaches the target
    # within a cent of the crossing, even when the target is in the jump.
    upper = result if gift == high else at(high)
    if upper[2] < target_amount:
        return max(result, upper, key=lambda point: point[2])
    while high - low > 0.01:
        midpoint = low + (high - low) / 2
        if midpoint == low or midpoint == high:
            break
        candidate = at(midpoint)
        if candidate[2] < target_amount:
            low = midpoint
        else:
            high = midpoint
            upper = candidate

    return upper
