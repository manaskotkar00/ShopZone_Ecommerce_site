from decimal import Decimal, InvalidOperation
from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.core.paginator import Paginator
from django.db.models import Count, ExpressionWrapper, F, FloatField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import SignupForm, LoginForm, CheckoutForm
from .models import Category, Product, CartItem, Order, OrderItem, OrderEvent, Wishlist, Review

PER_PAGE = 12
MAX_COMPARE = 3
RECENT_LIMIT = 6

SORT_CHOICES = [
    ('new', 'Newest first'),
    ('price_asc', 'Price: low to high'),
    ('price_desc', 'Price: high to low'),
    ('rating', 'Top rated'),
    ('name', 'Name: A to Z'),
]


# ---------- helpers ----------
def _safe_next(request, default='home'):
    """Where to send the user back to, only if it is a safe URL on this site."""
    target = request.POST.get('next') or request.GET.get('next') or request.META.get('HTTP_REFERER')
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()},
                                                  require_https=request.is_secure()):
        return target
    return reverse(default)


def _parse_decimal(value):
    if not value:
        return None
    try:
        d = Decimal(value.strip())
    except (InvalidOperation, AttributeError):
        return None
    return d if d.is_finite() and d >= 0 else None


def _products():
    return Product.objects.active().select_related('category').with_ratings()


def _ordered(ids):
    """Products for the given ids, keeping the order of ids."""
    found = _products().in_bulk(ids)
    return [found[i] for i in ids if i in found]


# ---------- browsing ----------
def home(request):
    categories = Category.objects.all()
    products = _products()

    query = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '')
    min_price = _parse_decimal(request.GET.get('min_price'))
    max_price = _parse_decimal(request.GET.get('max_price'))
    in_stock = request.GET.get('in_stock') == '1'
    try:
        min_rating = int(request.GET.get('min_rating', ''))
        min_rating = min_rating if 1 <= min_rating <= 4 else None
    except ValueError:
        min_rating = None
    sort = request.GET.get('sort', 'new')
    if sort not in dict(SORT_CHOICES):
        sort = 'new'

    if query:
        products = products.filter(Q(name__icontains=query) | Q(description__icontains=query))
    if category_slug:
        products = products.filter(category__slug=category_slug)
    if min_price is not None:
        products = products.filter(price__gte=min_price)
    if max_price is not None:
        products = products.filter(price__lte=max_price)
    if in_stock:
        products = products.filter(stock__gt=0)
    if min_rating:
        products = products.filter(rating_avg__gte=min_rating)

    if sort == 'price_asc':
        products = products.order_by('price', 'id')
    elif sort == 'price_desc':
        products = products.order_by('-price', 'id')
    elif sort == 'rating':
        # Weighted score so 1 lucky 5-star review doesn't beat 40 reviews averaging 4.8.
        # Behaves like every product starts with 5 imaginary 3-star reviews.
        score = ExpressionWrapper(
            (Coalesce(Sum('reviews__rating'), 0) + Value(15.0)) / (Count('reviews') + Value(5.0)),
            output_field=FloatField())
        products = products.annotate(rating_score=score).order_by('-rating_score', '-rating_count', 'id')
    elif sort == 'name':
        products = products.order_by('name', 'id')
    else:
        products = products.order_by('-created_at', '-id')

    paginator = Paginator(products, PER_PAGE)
    page_obj = paginator.get_page(request.GET.get('page'))
    page_range = [n if isinstance(n, int) else None
                  for n in paginator.get_elided_page_range(page_obj.number, on_each_side=1, on_ends=1)]

    params = request.GET.copy()
    params.pop('page', None)

    filters_active = bool(query or category_slug or min_price is not None or max_price is not None
                          or in_stock or min_rating)

    recent_ids = request.session.get('recent', [])[:RECENT_LIMIT]
    return render(request, 'store/home.html', {
        'page_obj': page_obj,
        'page_range': page_range,
        'total': paginator.count,
        'categories': categories,
        'selected_category': category_slug,
        'query': query,
        'min_price': request.GET.get('min_price', '') if min_price is not None else '',
        'max_price': request.GET.get('max_price', '') if max_price is not None else '',
        'in_stock': in_stock,
        'min_rating': min_rating,
        'sort': sort,
        'sort_choices': SORT_CHOICES,
        'filters_active': filters_active,
        'deals': [] if filters_active else [p for p in _products() if p.discount_percent][:4],
        'qs': params.urlencode(),
        'recent': _ordered(recent_ids) if not filters_active and page_obj.number == 1 else [],
    })


def product_detail(request, pk):
    product = get_object_or_404(_products(), pk=pk)

    # recently viewed (kept in the session)
    recent = [i for i in request.session.get('recent', []) if i != product.pk]
    recent_for_display = recent[:RECENT_LIMIT]
    request.session['recent'] = ([product.pk] + recent)[:10]

    reviews = list(product.reviews.select_related('user'))
    buyer_ids = set(OrderItem.objects.filter(
        product=product, order__user_id__in=[r.user_id for r in reviews]
    ).values_list('order__user_id', flat=True))
    for r in reviews:
        r.verified = r.user_id in buyer_ids

    counts = {s: 0 for s in range(1, 6)}
    for r in reviews:
        counts[r.rating] += 1
    breakdown = [(s, counts[s], round(counts[s] * 100 / len(reviews)) if reviews else 0)
                 for s in range(5, 0, -1)]

    user_review = None
    if request.user.is_authenticated:
        user_review = next((r for r in reviews if r.user_id == request.user.id), None)

    related = list(_products().filter(category=product.category).exclude(pk=product.pk)[:4])
    return render(request, 'store/product_detail.html', {
        'product': product,
        'reviews': reviews,
        'breakdown': breakdown,
        'user_review': user_review,
        'related': related,
        'recent': _ordered(recent_for_display),
    })


# ---------- reviews ----------
@require_POST
@login_required
def add_review(request, pk):
    product = get_object_or_404(Product.objects.active(), pk=pk)
    try:
        rating = int(request.POST.get('rating', ''))
    except ValueError:
        rating = 0
    if not 1 <= rating <= 5:
        messages.error(request, "Please choose a star rating from 1 to 5.")
    else:
        comment = request.POST.get('comment', '').strip()[:1000]
        _, created = Review.objects.update_or_create(
            user=request.user, product=product, defaults={'rating': rating, 'comment': comment})
        messages.success(request, "Thanks for your review!" if created else "Your review was updated.")
    return redirect(reverse('product_detail', args=[pk]) + '#reviews')


# ---------- wishlist ----------
@require_POST
def toggle_wishlist(request, pk):
    product = get_object_or_404(Product.objects.active(), pk=pk)
    if not request.user.is_authenticated:
        messages.error(request, "Please log in to save items to your wishlist.")
        return redirect(f"{reverse('login')}?next={quote(_safe_next(request))}")
    item, created = Wishlist.objects.get_or_create(user=request.user, product=product)
    if created:
        messages.success(request, "Saved to your wishlist.")
    else:
        item.delete()
        messages.success(request, "Removed from your wishlist.")
    return redirect(_safe_next(request))


@login_required
def wishlist_view(request):
    ids = list(Wishlist.objects.filter(user=request.user).order_by('-created_at')
               .values_list('product_id', flat=True))
    return render(request, 'store/wishlist.html', {'products': _ordered(ids)})


# ---------- compare ----------
@require_POST
def compare_toggle(request, pk):
    get_object_or_404(Product.objects.active(), pk=pk)
    ids = list(request.session.get('compare', []))
    if pk in ids:
        ids.remove(pk)
        messages.success(request, "Removed from compare.")
    elif len(ids) >= MAX_COMPARE:
        messages.error(request, f"You can compare up to {MAX_COMPARE} products. Remove one first.")
    else:
        ids.append(pk)
        messages.success(request, "Added to compare.")
    request.session['compare'] = ids
    return redirect(_safe_next(request))


@require_POST
def compare_clear(request):
    request.session['compare'] = []
    return redirect(_safe_next(request))


def compare_view(request):
    products = _ordered(list(request.session.get('compare', [])))
    if len(products) > 1:
        cheapest = min(p.price for p in products)
        rated = [p.rating_avg for p in products if p.rating_avg is not None]
        best = max(rated) if rated else None
        for p in products:
            p.is_cheapest = p.price == cheapest
            p.is_top_rated = best is not None and p.rating_avg == best
    return render(request, 'store/compare.html', {'products': products})


# ---------- auth ----------
def signup_view(request):
    if request.method == 'POST':
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend='store.backends.EmailOrUsernameBackend')
            messages.success(request, "Account created successfully!")
            return redirect('home')
    else:
        form = SignupForm()
    return render(request, 'store/auth.html', {'form': form, 'title': 'Create Account', 'btn_text': 'Sign Up'})


def login_view(request):
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            nxt = request.GET.get('next', '')
            if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()},
                                                       require_https=request.is_secure()):
                return redirect(nxt)
            return redirect('home')
    else:
        form = LoginForm()
    return render(request, 'store/auth.html', {'form': form, 'title': 'Sign In', 'btn_text': 'Login'})


def logout_view(request):
    logout(request)
    return redirect('home')


# ---------- cart & orders ----------
class StockError(Exception):
    def __init__(self, names):
        self.names = names
        super().__init__(", ".join(names))


@login_required
def add_to_cart(request, pk):
    product = get_object_or_404(Product.objects.active(), pk=pk)
    cart_item, created = CartItem.objects.get_or_create(user=request.user, product=product, defaults={'quantity': 0})
    if cart_item.quantity >= product.stock:
        if created:
            cart_item.delete()
        messages.error(request, "Sorry, this item is out of stock." if product.stock == 0
                       else f"Only {product.stock} available, and you already have them in your cart.")
    else:
        cart_item.quantity += 1
        cart_item.save()
        messages.success(request, f"{product.name} added to cart.")
    return redirect(_safe_next(request))


@login_required
def cart_view(request):
    items = CartItem.objects.filter(user=request.user).select_related('product__category')
    total = sum(item.subtotal for item in items)
    return render(request, 'store/cart.html', {'items': items, 'total': total})


@login_required
def update_cart(request, pk, action):
    item = get_object_or_404(CartItem, pk=pk, user=request.user)
    if action == 'inc':
        if item.quantity >= item.product.stock:
            messages.error(request, f"Only {item.product.stock} in stock.")
        else:
            item.quantity += 1
            item.save()
    elif action == 'dec':
        if item.quantity > 1:
            item.quantity -= 1
            item.save()
        else:
            item.delete()
    elif action == 'remove':
        item.delete()
    return redirect('cart')


@login_required
def checkout_view(request):
    items = list(CartItem.objects.filter(user=request.user).select_related('product__category'))
    if not items:
        return redirect('home')
    total = sum(item.subtotal for item in items)

    if request.method == 'POST':
        form = CheckoutForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    fresh = {p.pk: p for p in Product.objects.filter(pk__in=[i.product_id for i in items])}
                    order = Order.objects.create(user=request.user, total_amount=0, **form.cleaned_data)
                    order_total = 0
                    problems = []
                    for item in items:
                        product = fresh[item.product_id]
                        # take stock only if enough is left; this is atomic in the database
                        taken = Product.objects.filter(pk=product.pk, is_active=True, stock__gte=item.quantity) \
                            .update(stock=F('stock') - item.quantity)
                        if not taken:
                            problems.append(product.name)
                            continue
                        OrderItem.objects.create(order=order, product=product, quantity=item.quantity, price=product.price)
                        order_total += product.price * item.quantity
                    if problems:
                        raise StockError(problems)  # rolls back everything above
                    order.total_amount = order_total
                    order.save(update_fields=['total_amount'])
                    OrderEvent.objects.create(order=order, status='Pending', note='Order placed', by=request.user)
                    CartItem.objects.filter(user=request.user).delete()
            except StockError as e:
                messages.error(request, "Not enough stock for: " + ", ".join(e.names) + ". Please adjust your cart.")
                return redirect('cart')
            messages.success(request, f"Order #{order.id} placed successfully!")
            return redirect('orders')
    else:
        form = CheckoutForm(initial={'full_name': request.user.first_name})

    return render(request, 'store/checkout.html', {'items': items, 'total': total, 'form': form})


@login_required
def orders_view(request):
    orders = (Order.objects.filter(user=request.user)
              .prefetch_related('items__product__category', 'events'))
    return render(request, 'store/orders.html', {'orders': orders})


@require_POST
@login_required
def cancel_order(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    if order.status == 'Pending' and order.change_status('Cancelled', by=request.user, note='Cancelled by customer'):
        messages.success(request, f"Order #{order.id} was cancelled.")
    else:
        messages.error(request, "This order can no longer be cancelled. Please contact the store.")
    return redirect('orders')
