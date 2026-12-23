from .models import CartItem, Wishlist, Category, Order


def store_state(request):
    """Counts and ids used by the header and product cards on every page."""
    compare_ids = request.session.get('compare', [])
    ctx = {
        'categories': Category.objects.all(),
        'cart_count': 0,
        'wishlist_ids': set(),
        'wishlist_count': 0,
        'compare_ids': compare_ids,
        'compare_count': len(compare_ids),
        'pending_orders': 0,
    }
    if request.user.is_authenticated:
        ctx['cart_count'] = sum(CartItem.objects.filter(user=request.user).values_list('quantity', flat=True))
        ids = set(Wishlist.objects.filter(user=request.user).values_list('product_id', flat=True))
        ctx['wishlist_ids'] = ids
        ctx['wishlist_count'] = len(ids)
    if request.user.is_authenticated and request.user.is_staff:
        ctx['pending_orders'] = Order.objects.filter(status='Pending').count()
    return ctx
