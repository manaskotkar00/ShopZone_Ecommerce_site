from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .budget import best_basket, score
from .models import CartItem, Category, Product


def budget_mode(request):
    categories = Category.objects.all()
    chosen = request.GET.getlist('cat')
    raw = request.GET.get('budget', '').strip()
    context = {'categories': categories, 'chosen': chosen, 'budget': raw}
    if raw:
        if not raw.isdecimal() or not 1 <= int(raw) <= 10_000_000:
            context['error'] = 'Enter a budget in whole rupees, for example 5000.'
        else:
            groups = {}
            products = Product.objects.active().filter(stock__gt=0).select_related('category').with_ratings()
            if chosen:
                products = products.filter(category__slug__in=chosen)
            for p in products:
                groups.setdefault(p.category_id, []).append((p.price, score(p.rating_avg, p.rating_count), p))
            total, items = best_basket(int(raw), list(groups.values()))
            context.update(done=True, items=items, total=total, left=int(raw) - total)
    return render(request, 'store/budget.html', context)


@require_POST
@login_required
def budget_add(request):
    ids = [i for i in request.POST.getlist('id') if i.isdecimal()]
    for product in Product.objects.active().filter(pk__in=ids, stock__gt=0):
        CartItem.objects.get_or_create(user=request.user, product=product, defaults={'quantity': 1})
    messages.success(request, "Basket added to your cart.")
    return redirect('cart')
