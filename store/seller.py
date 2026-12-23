"""Store-owner side: dashboard, incoming orders, product and stock management.
Only users with is_staff=True can open these pages."""
from datetime import timedelta
import csv
from functools import wraps
from urllib.parse import quote

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ProductForm
from .models import Order, OrderItem, Product, LOW_STOCK


def staff_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={quote(request.get_full_path())}")
        if not request.user.is_staff:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


def _cell(value):
    """Stop spreadsheet apps from running customer text as a formula."""
    text = str(value)
    return "'" + text if text.lstrip().startswith(('=', '+', '-', '@')) else text


def _orders_csv(orders):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="orders.csv"'
    response.write('\ufeff')
    writer = csv.writer(response)
    writer.writerow(['Order', 'Date', 'Customer', 'City', 'Pincode', 'Items', 'Total', 'Status'])
    for o in orders:
        date = timezone.localtime(o.created_at).strftime('%d-%m-%Y %H:%M')
        writer.writerow([o.id, date, _cell(o.full_name), _cell(o.city), _cell(o.pincode),
                         o.item_count, o.total_amount, o.status])
    return response


def _money(qs_value):
    return qs_value or 0


@staff_required
def dashboard(request):
    now = timezone.now()
    today = timezone.localdate()
    live = Order.objects.exclude(status='Cancelled')

    today_qs = live.filter(created_at__date=today)
    today_revenue = _money(today_qs.aggregate(t=Sum('total_amount'))['t'])
    month = live.filter(created_at__gte=now - timedelta(days=30)).aggregate(t=Sum('total_amount'), n=Count('id'))

    # last 7 days chart
    start = today - timedelta(days=6)
    rows = (live.filter(created_at__date__gte=start).annotate(d=TruncDate('created_at'))
            .values('d').annotate(rev=Sum('total_amount'), n=Count('id')))
    by_day = {r['d']: r for r in rows}
    days = []
    for i in range(7):
        d = start + timedelta(days=i)
        r = by_day.get(d)
        days.append({'label': d.strftime('%a'), 'date': d, 'rev': r['rev'] if r else 0, 'n': r['n'] if r else 0})
    peak = max((d['rev'] for d in days), default=0) or 1
    for d in days:
        d['pct'] = max(4, round(float(d['rev']) * 100 / float(peak))) if d['rev'] else 0

    top = (OrderItem.objects.filter(order__created_at__gte=now - timedelta(days=30))
           .exclude(order__status='Cancelled')
           .values('product_id', 'product__name')
           .annotate(units=Sum('quantity'),
                     revenue=Sum(ExpressionWrapper(F('price') * F('quantity'),
                                                   output_field=DecimalField(max_digits=12, decimal_places=2))))
           .order_by('-units', 'product__name')[:5])

    return render(request, 'store/seller/dashboard.html', {
        'today_orders': today_qs.count(),
        'today_revenue': today_revenue,
        'pending': Order.objects.filter(status='Pending').count(),
        'to_ship': Order.objects.filter(status='Processing').count(),
        'month_revenue': _money(month['t']),
        'month_orders': month['n'],
        'avg_order': (month['t'] / month['n']) if month['n'] else 0,
        'days': days,
        'top_products': top,
        'low_stock': Product.objects.filter(is_active=True, stock__lte=LOW_STOCK).select_related('category').order_by('stock', 'name')[:8],
        'recent_orders': Order.objects.select_related('user').order_by('-created_at')[:8],
        'LOW_STOCK': LOW_STOCK,
        'active': 'dashboard',
    })


@staff_required
def orders_list(request):
    status = request.GET.get('status', '')
    q = request.GET.get('q', '').strip()
    orders = Order.objects.select_related('user').annotate(item_count=Count('items')).order_by('-created_at', '-id')
    if status in dict(Order.STATUS_CHOICES):
        orders = orders.filter(status=status)
    else:
        status = ''
    if q:
        cond = Q(full_name__icontains=q) | Q(city__icontains=q) | Q(pincode__icontains=q) | Q(user__username__icontains=q)
        if q.lstrip('#').isdigit():
            cond |= Q(id=int(q.lstrip('#')))
        orders = orders.filter(cond)
    if request.GET.get('export') == 'csv':
        return _orders_csv(orders)
    counts = {row['status']: row['n'] for row in Order.objects.values('status').annotate(n=Count('id'))}
    tabs = [('', 'All', sum(counts.values()))] + [(k, label, counts.get(k, 0)) for k, label in Order.STATUS_CHOICES]
    page = Paginator(orders, 15).get_page(request.GET.get('page'))
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'store/seller/orders.html', {
        'page_obj': page, 'tabs': tabs, 'status': status, 'q': q, 'qs': params.urlencode(), 'active': 'orders'})


@staff_required
def order_detail(request, pk):
    order = get_object_or_404(Order.objects.select_related('user').prefetch_related('items__product', 'events__by'), pk=pk)
    return render(request, 'store/seller/order_detail.html', {'order': order, 'active': 'orders'})


@require_POST
@staff_required
def order_update_status(request, pk):
    order = get_object_or_404(Order, pk=pk)
    new_status = request.POST.get('status', '')
    note = request.POST.get('note', '').strip()[:200]
    if order.change_status(new_status, by=request.user, note=note):
        messages.success(request, f"Order #{order.id} marked as {new_status}.")
    else:
        messages.error(request, f"Order #{order.id} can't move from {order.status} to {new_status or '(nothing)'}.")
    return redirect('seller_order_detail', pk=order.pk)


@staff_required
def products_list(request):
    q = request.GET.get('q', '').strip()
    flt = request.GET.get('show', '')
    products = Product.objects.select_related('category').order_by('name')
    if q:
        products = products.filter(Q(name__icontains=q) | Q(category__name__icontains=q))
    if flt == 'low':
        products = products.filter(stock__gt=0, stock__lte=LOW_STOCK)
    elif flt == 'out':
        products = products.filter(stock=0)
    elif flt == 'hidden':
        products = products.filter(is_active=False)
    else:
        flt = ''
    page = Paginator(products, 20).get_page(request.GET.get('page'))
    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'store/seller/products.html', {
        'page_obj': page, 'q': q, 'show': flt, 'qs': params.urlencode(), 'LOW_STOCK': LOW_STOCK, 'active': 'products'})


@staff_required
def product_edit(request, pk=None):
    product = get_object_or_404(Product, pk=pk) if pk else None
    if request.method == 'POST':
        form = ProductForm(request.POST, instance=product)
        if form.is_valid():
            saved = form.save()
            messages.success(request, f"“{saved.name}” saved.")
            return redirect('seller_products')
    else:
        form = ProductForm(instance=product)
    return render(request, 'store/seller/product_form.html', {
        'form': form, 'product': product, 'active': 'add' if product is None else 'products'})


@require_POST
@staff_required
def product_stock(request, pk):
    product = get_object_or_404(Product, pk=pk)
    try:
        stock = int(request.POST.get('stock', ''))
        if stock < 0 or stock > 1_000_000:
            raise ValueError
    except ValueError:
        messages.error(request, "Enter a valid stock number (0 or more).")
    else:
        product.stock = stock
        product.save(update_fields=['stock'])
        messages.success(request, f"Stock for “{product.name}” set to {stock}.")
    return redirect(request.POST.get('next') if request.POST.get('next', '').startswith('/store/') else 'seller_products')


@staff_required
def pending_count(request):
    """Polled by the seller pages so new orders show up without refreshing."""
    latest = Order.objects.order_by('-id').values_list('id', flat=True).first() or 0
    return JsonResponse({'pending': Order.objects.filter(status='Pending').count(), 'latest_id': latest})
