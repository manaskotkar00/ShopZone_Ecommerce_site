"""Pick the best basket within a budget: at most one product per category.
No Django imports, so the logic is easy to read and test."""


def score(rating, count):
    """Covering one more category (100) always beats a better rating (at most 50)."""
    return 100 + round((rating if count else 3) * 10)


def best_basket(budget, groups):
    """groups: one list per category of (price, score, item).
    Returns (total, items). Highest score wins; on a tie, the cheaper basket."""
    baskets = [(0, 0, [])]  # (cost, score, items)
    for group in groups:
        options = list(baskets)
        for cost, pts, items in baskets:
            for price, s, item in group:
                if cost + price <= budget:
                    options.append((cost + price, pts + s, items + [item]))
        options.sort(key=lambda b: (b[0], -b[1]))
        baskets, top = [], -1
        for b in options:  # drop baskets that cost more without scoring more
            if b[1] > top:
                baskets.append(b)
                top = b[1]
    cost, _, items = baskets[-1]
    return cost, items
