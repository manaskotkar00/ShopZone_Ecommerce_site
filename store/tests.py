from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Category, Product, Review, Wishlist, CartItem, Order, OrderItem

STRONG = 'Str0ng!Pass92'


def make_product(name, price, cat, stock=10, **kw):
    return Product.objects.create(name=name, description=f"{name} description", price=price,
                                  category=cat, stock=stock, **kw)


class BaseTestCase(TestCase):
    def setUp(self):
        self.books = Category.objects.create(name='Books', slug='books')
        self.tech = Category.objects.create(name='Electronics', slug='electronics')
        self.user = User.objects.create_user('rahul', 'rahul@example.com', STRONG, first_name='Rahul')
        self.other = User.objects.create_user('aman', 'aman@example.com', STRONG)


class AuthTests(BaseTestCase):
    def test_signup_creates_user_and_logs_in(self):
        r = self.client.post(reverse('signup'), {'first_name': 'Neha', 'username': 'neha', 'email': 'NEHA@x.com',
                                                 'password1': STRONG, 'password2': STRONG})
        self.assertRedirects(r, reverse('home'))
        self.assertEqual(User.objects.get(username='neha').email, 'neha@x.com')

    def test_weak_password_rejected(self):
        self.client.post(reverse('signup'), {'first_name': 'A', 'username': 'weak', 'email': 'w@x.com',
                                             'password1': '12345678', 'password2': '12345678'})
        self.assertFalse(User.objects.filter(username='weak').exists())

    def test_duplicate_email_rejected(self):
        r = self.client.post(reverse('signup'), {'first_name': 'A', 'username': 'dup', 'email': 'RAHUL@example.com',
                                                 'password1': STRONG, 'password2': STRONG})
        self.assertContains(r, 'already exists')
        self.assertFalse(User.objects.filter(username='dup').exists())

    def test_login_with_username_and_email(self):
        for ident in ('rahul', 'rahul@example.com'):
            self.client.logout()
            r = self.client.post(reverse('login'), {'username': ident, 'password': STRONG})
            self.assertEqual(r.status_code, 302, ident)

    def test_wrong_password(self):
        r = self.client.post(reverse('login'), {'username': 'rahul', 'password': 'nope'})
        self.assertContains(r, 'Incorrect')

    def test_login_next_redirect_and_open_redirect_blocked(self):
        r = self.client.post(reverse('login') + '?next=/orders/', {'username': 'rahul', 'password': STRONG})
        self.assertRedirects(r, '/orders/', fetch_redirect_response=False)
        self.client.logout()
        r = self.client.post(reverse('login') + '?next=https://evil.example/', {'username': 'rahul', 'password': STRONG})
        self.assertRedirects(r, reverse('home'), fetch_redirect_response=False)


class BrowsingTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.cheap = make_product('Cheap Book', 100, self.books)
        self.mid = make_product('Mid Gadget', 500, self.tech)
        self.pricey = make_product('Pricey Laptop', 5000, self.tech)
        self.gone = make_product('Sold Out Cable', 200, self.tech, stock=0)
        Review.objects.create(user=self.user, product=self.mid, rating=5)
        Review.objects.create(user=self.other, product=self.mid, rating=4)
        Review.objects.create(user=self.user, product=self.cheap, rating=2)

    def names(self, **params):
        r = self.client.get(reverse('home'), params)
        self.assertEqual(r.status_code, 200)
        return [p.name for p in r.context['page_obj']]

    def test_search(self):
        self.assertEqual(self.names(q='laptop'), ['Pricey Laptop'])
        self.assertEqual(self.names(q='zzzz'), [])

    def test_category_filter(self):
        self.assertEqual(self.names(category='books'), ['Cheap Book'])

    def test_price_range(self):
        self.assertEqual(sorted(self.names(min_price='150', max_price='600')), ['Mid Gadget', 'Sold Out Cable'])

    def test_bad_price_input_is_ignored(self):
        self.assertEqual(len(self.names(min_price='abc', max_price='-5')), 4)
        self.assertEqual(len(self.names(min_price='NaN')), 4)

    def test_in_stock_only(self):
        self.assertNotIn('Sold Out Cable', self.names(in_stock='1'))

    def test_min_rating(self):
        self.assertEqual(self.names(min_rating='4'), ['Mid Gadget'])
        self.assertEqual(len(self.names(min_rating='bogus')), 4)

    def test_sorting(self):
        self.assertEqual(self.names(sort='price_asc')[0], 'Cheap Book')
        self.assertEqual(self.names(sort='price_desc')[0], 'Pricey Laptop')
        self.assertEqual(self.names(sort='rating')[0], 'Mid Gadget')
        self.assertEqual(self.names(sort='name')[0], 'Cheap Book')
        self.assertEqual(len(self.names(sort='hacked')), 4)  # unknown sort falls back safely

    def test_top_rated_sort_weighs_review_count(self):
        lucky = make_product('One Lucky Review', 10, self.books)
        Review.objects.create(user=self.user, product=lucky, rating=5)
        trusted = make_product('Many Good Reviews', 10, self.books)
        for i in range(8):
            u = User.objects.create_user(f'fan{i}', f'fan{i}@x.com', STRONG)
            Review.objects.create(user=u, product=trusted, rating=5)
        order = self.names(sort='rating')
        self.assertLess(order.index('Many Good Reviews'), order.index('One Lucky Review'))
        self.assertLess(order.index('One Lucky Review'), order.index('Cheap Book'))  # 5.0 still beats 2.0

    def test_pagination(self):
        for i in range(15):
            make_product(f'Filler {i:02d}', 10 + i, self.books)
        r = self.client.get(reverse('home'), {'sort': 'name'})
        self.assertEqual(len(r.context['page_obj']), 12)
        self.assertEqual(r.context['total'], 19)
        r2 = self.client.get(reverse('home'), {'sort': 'name', 'page': 2})
        self.assertEqual(len(r2.context['page_obj']), 7)
        self.assertContains(r2, 'sort=name&amp;page=1')  # filters kept in pagination links
        r3 = self.client.get(reverse('home'), {'page': 999})
        self.assertEqual(r3.status_code, 200)  # out-of-range page handled

    def test_detail_page_shows_rating(self):
        r = self.client.get(reverse('product_detail', args=[self.mid.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(float(r.context['product'].rating_avg), 4.5)
        self.assertEqual(r.context['product'].rating_count, 2)

    def test_detail_404(self):
        self.assertEqual(self.client.get(reverse('product_detail', args=[9999])).status_code, 404)

    def test_generated_image_when_no_url(self):
        self.assertTrue(self.mid.display_image.startswith('data:image/svg+xml'))
        p = make_product('With Img', 1, self.books, image_url='https://x.test/a.jpg')
        self.assertEqual(p.display_image, 'https://x.test/a.jpg')

    def test_recently_viewed(self):
        self.client.get(reverse('product_detail', args=[self.cheap.pk]))
        self.client.get(reverse('product_detail', args=[self.mid.pk]))
        r = self.client.get(reverse('home'))
        self.assertEqual([p.pk for p in r.context['recent']], [self.mid.pk, self.cheap.pk])
        r = self.client.get(reverse('product_detail', args=[self.mid.pk]))
        self.assertEqual([p.pk for p in r.context['recent']], [self.cheap.pk])  # current excluded


class WishlistTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.p = make_product('Thing', 100, self.books)

    def test_get_not_allowed(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse('toggle_wishlist', args=[self.p.pk])).status_code, 405)

    def test_anonymous_redirected_to_login(self):
        r = self.client.post(reverse('toggle_wishlist', args=[self.p.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertIn('/login/', r.url)
        self.assertEqual(Wishlist.objects.count(), 0)

    def test_toggle_on_and_off(self):
        self.client.force_login(self.user)
        self.client.post(reverse('toggle_wishlist', args=[self.p.pk]))
        self.assertTrue(Wishlist.objects.filter(user=self.user, product=self.p).exists())
        r = self.client.get(reverse('wishlist'))
        self.assertContains(r, 'Thing')
        self.client.post(reverse('toggle_wishlist', args=[self.p.pk]))
        self.assertEqual(Wishlist.objects.count(), 0)

    def test_wishlists_are_private(self):
        Wishlist.objects.create(user=self.other, product=self.p)
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get(reverse('wishlist')), 'Thing')

    def test_unsafe_next_ignored(self):
        self.client.force_login(self.user)
        r = self.client.post(reverse('toggle_wishlist', args=[self.p.pk]), {'next': 'https://evil.example/'})
        self.assertEqual(r.url, reverse('home'))


class CompareTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.ps = [make_product(f'P{i}', 100 * (i + 1), self.books) for i in range(4)]

    def add(self, p):
        return self.client.post(reverse('compare_toggle', args=[p.pk]))

    def test_max_three_and_toggle(self):
        for p in self.ps:
            self.add(p)
        self.assertEqual(self.client.session['compare'], [p.pk for p in self.ps[:3]])
        self.add(self.ps[0])  # toggles off
        self.assertEqual(len(self.client.session['compare']), 2)

    def test_compare_page_highlights_winners(self):
        Review.objects.create(user=self.user, product=self.ps[1], rating=5)
        for p in self.ps[:3]:
            self.add(p)
        r = self.client.get(reverse('compare'))
        prods = {p.name: p for p in r.context['products']}
        self.assertTrue(prods['P0'].is_cheapest)
        self.assertFalse(prods['P1'].is_cheapest)
        self.assertTrue(prods['P1'].is_top_rated)
        self.assertContains(r, 'Lowest price')

    def test_compare_works_for_anonymous_and_clear(self):
        self.add(self.ps[0])
        self.assertEqual(self.client.get(reverse('compare')).status_code, 200)
        self.client.post(reverse('compare_clear'))
        self.assertEqual(self.client.session['compare'], [])

    def test_get_not_allowed(self):
        self.assertEqual(self.client.get(reverse('compare_toggle', args=[self.ps[0].pk])).status_code, 405)


class ReviewTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.p = make_product('Gizmo', 100, self.tech)
        self.url = reverse('add_review', args=[self.p.pk])

    def test_requires_login(self):
        self.client.post(self.url, {'rating': 5})
        self.assertEqual(Review.objects.count(), 0)

    def test_create_then_update_keeps_one_review(self):
        self.client.force_login(self.user)
        self.client.post(self.url, {'rating': 3, 'comment': 'ok'})
        self.client.post(self.url, {'rating': 5, 'comment': 'better now'})
        self.assertEqual(Review.objects.count(), 1)
        self.assertEqual(Review.objects.get().rating, 5)

    def test_invalid_ratings_rejected(self):
        self.client.force_login(self.user)
        for bad in ('0', '6', 'x', ''):
            self.client.post(self.url, {'rating': bad})
        self.assertEqual(Review.objects.count(), 0)

    def test_comment_is_escaped(self):
        self.client.force_login(self.user)
        self.client.post(self.url, {'rating': 4, 'comment': '<script>alert(1)</script>'})
        r = self.client.get(reverse('product_detail', args=[self.p.pk]))
        self.assertNotContains(r, '<script>alert(1)</script>')

    def test_verified_purchase_badge(self):
        order = Order.objects.create(user=self.user, full_name='R', address='a', city='c', pincode='1', total_amount=100)
        OrderItem.objects.create(order=order, product=self.p, quantity=1, price=100)
        Review.objects.create(user=self.user, product=self.p, rating=5)
        Review.objects.create(user=self.other, product=self.p, rating=4)
        r = self.client.get(reverse('product_detail', args=[self.p.pk]))
        flags = {rv.user.username: rv.verified for rv in r.context['reviews']}
        self.assertEqual(flags, {'rahul': True, 'aman': False})


class CartAndOrderTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.p = make_product('Gizmo', 250, self.tech)
        self.client.force_login(self.user)

    def test_cart_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('cart')).status_code, 302)

    def test_cart_checkout_orders_flow(self):
        self.client.get(reverse('add_to_cart', args=[self.p.pk]))
        item = CartItem.objects.get()
        self.client.get(reverse('update_cart', args=[item.pk, 'inc']))
        r = self.client.get(reverse('cart'))
        self.assertEqual(r.context['total'], Decimal('500'))
        self.client.post(reverse('checkout'), {'full_name': 'Rahul', 'address': 'MG Road', 'city': 'Pune', 'pincode': '411001'})
        order = Order.objects.get()
        self.assertEqual(order.total_amount, Decimal('500'))
        self.assertEqual(CartItem.objects.count(), 0)
        self.assertContains(self.client.get(reverse('orders')), 'Order #')

    def test_cannot_edit_someone_elses_cart(self):
        theirs = CartItem.objects.create(user=self.other, product=self.p)
        r = self.client.get(reverse('update_cart', args=[theirs.pk, 'remove']))
        self.assertEqual(r.status_code, 404)
        self.assertTrue(CartItem.objects.filter(pk=theirs.pk).exists())

    def test_header_and_footer_categories_on_every_page(self):
        r = self.client.get(reverse('cart'))
        self.assertContains(r, 'Electronics')  # categories come from the context processor


# ---------------------------------------------------------------- store side
from .models import OrderEvent  # noqa: E402

ADDRESS = {'full_name': 'Rahul', 'address': 'MG Road', 'city': 'Pune', 'pincode': '411001'}


def place_order(client, user, product, qty=1):
    client.force_login(user)
    CartItem.objects.filter(user=user).delete()
    CartItem.objects.create(user=user, product=product, quantity=qty)
    return client.post(reverse('checkout'), ADDRESS)


class CheckoutStockTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.p = make_product('Gizmo', 250, self.tech, stock=3)

    def test_checkout_deducts_stock_and_logs_event(self):
        place_order(self.client, self.user, self.p, qty=2)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 1)
        order = Order.objects.get()
        self.assertEqual(order.status, 'Pending')
        self.assertEqual(order.total_amount, Decimal('500'))
        self.assertEqual(list(order.events.values_list('status', flat=True)), ['Pending'])

    def test_not_enough_stock_blocks_order_and_changes_nothing(self):
        other = make_product('Other', 100, self.tech, stock=5)
        self.client.force_login(self.user)
        CartItem.objects.create(user=self.user, product=other, quantity=1)
        CartItem.objects.create(user=self.user, product=self.p, quantity=2)
        self.p.stock = 1  # someone else bought it meanwhile
        self.p.save()
        r = self.client.post(reverse('checkout'), ADDRESS)
        self.assertRedirects(r, reverse('cart'))
        self.assertEqual(Order.objects.count(), 0)
        other.refresh_from_db()
        self.assertEqual(other.stock, 5)  # the first item's stock was rolled back too
        self.assertEqual(CartItem.objects.filter(user=self.user).count(), 2)  # cart kept

    def test_invalid_pincode_rejected(self):
        self.client.force_login(self.user)
        CartItem.objects.create(user=self.user, product=self.p, quantity=1)
        r = self.client.post(reverse('checkout'), {**ADDRESS, 'pincode': '12'})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, '6-digit')
        self.assertEqual(Order.objects.count(), 0)

    def test_cart_cannot_exceed_stock(self):
        self.client.force_login(self.user)
        for _ in range(5):
            self.client.get(reverse('add_to_cart', args=[self.p.pk]))
        self.assertEqual(CartItem.objects.get().quantity, 3)
        item = CartItem.objects.get()
        self.client.get(reverse('update_cart', args=[item.pk, 'inc']))
        item.refresh_from_db()
        self.assertEqual(item.quantity, 3)

    def test_out_of_stock_cannot_be_added(self):
        self.p.stock = 0
        self.p.save()
        self.client.force_login(self.user)
        self.client.get(reverse('add_to_cart', args=[self.p.pk]))
        self.assertEqual(CartItem.objects.count(), 0)

    def test_customer_can_cancel_pending_order_and_stock_returns(self):
        place_order(self.client, self.user, self.p, qty=2)
        order = Order.objects.get()
        self.client.post(reverse('cancel_order', args=[order.pk]))
        order.refresh_from_db(); self.p.refresh_from_db()
        self.assertEqual(order.status, 'Cancelled')
        self.assertEqual(self.p.stock, 3)

    def test_customer_cannot_cancel_someone_elses_or_shipped_order(self):
        place_order(self.client, self.user, self.p)
        order = Order.objects.get()
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(reverse('cancel_order', args=[order.pk])).status_code, 404)
        self.client.force_login(self.user)
        order.status = 'Shipped'; order.save()
        self.client.post(reverse('cancel_order', args=[order.pk]))
        order.refresh_from_db()
        self.assertEqual(order.status, 'Shipped')

    def test_hidden_product_not_visible_or_buyable(self):
        self.p.is_active = False
        self.p.save()
        self.assertEqual(self.client.get(reverse('product_detail', args=[self.p.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse('home')), 'Gizmo')
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse('add_to_cart', args=[self.p.pk])).status_code, 404)


class SellerTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.staff = User.objects.create_user('owner', 'owner@example.com', STRONG, is_staff=True)
        self.p = make_product('Gizmo', 250, self.tech, stock=10)
        self.low = make_product('Almost Gone', 99, self.books, stock=2)
        place_order(self.client, self.user, self.p, qty=2)
        self.order = Order.objects.get()
        self.client.logout()

    PAGES = ['seller_dashboard', 'seller_orders', 'seller_products', 'seller_product_new', 'seller_pending_count']

    def test_anonymous_sent_to_login(self):
        for name in self.PAGES:
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302, name)
            self.assertIn('/login/', r.url)

    def test_customers_get_403(self):
        self.client.force_login(self.user)
        for name in self.PAGES:
            self.assertEqual(self.client.get(reverse(name)).status_code, 403, name)
        self.assertEqual(self.client.get(reverse('seller_order_detail', args=[self.order.pk])).status_code, 403)
        r = self.client.post(reverse('seller_order_status', args=[self.order.pk]), {'status': 'Processing'})
        self.assertEqual(r.status_code, 403)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'Pending')

    def test_staff_pages_load(self):
        self.client.force_login(self.staff)
        for name in self.PAGES:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        self.assertEqual(self.client.get(reverse('seller_order_detail', args=[self.order.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('seller_product_edit', args=[self.p.pk])).status_code, 200)

    def test_dashboard_numbers(self):
        self.client.force_login(self.staff)
        r = self.client.get(reverse('seller_dashboard'))
        self.assertEqual(r.context['today_orders'], 1)
        self.assertEqual(r.context['today_revenue'], Decimal('500'))
        self.assertEqual(r.context['pending'], 1)
        self.assertEqual([p.name for p in r.context['low_stock']], ['Almost Gone'])
        self.assertEqual(r.context['top_products'][0]['units'], 2)
        self.assertEqual(r.context['days'][-1]['rev'], Decimal('500'))

    def test_cancelled_orders_not_counted_in_revenue(self):
        self.order.change_status('Cancelled')
        self.client.force_login(self.staff)
        r = self.client.get(reverse('seller_dashboard'))
        self.assertEqual(r.context['today_revenue'], 0)
        self.assertEqual(r.context['pending'], 0)

    def test_full_status_flow_and_history(self):
        self.client.force_login(self.staff)
        url = reverse('seller_order_status', args=[self.order.pk])
        for status in ('Processing', 'Shipped', 'Delivered'):
            self.client.post(url, {'status': status, 'note': 'ok'})
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'Delivered')
        self.assertEqual(list(self.order.events.values_list('status', flat=True)),
                         ['Pending', 'Processing', 'Shipped', 'Delivered'])
        self.assertEqual(self.order.events.last().by, self.staff)

    def test_illegal_transitions_refused(self):
        self.client.force_login(self.staff)
        url = reverse('seller_order_status', args=[self.order.pk])
        self.client.post(url, {'status': 'Delivered'})  # skipping steps
        self.client.post(url, {'status': 'Bogus'})
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'Pending')
        self.order.change_status('Delivered')  # direct call refused too
        self.assertEqual(self.order.status, 'Pending')

    def test_cancel_restores_stock_once(self):
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 8)
        self.client.force_login(self.staff)
        url = reverse('seller_order_status', args=[self.order.pk])
        self.client.post(url, {'status': 'Cancelled'})
        self.client.post(url, {'status': 'Cancelled'})  # double click
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 10)

    def test_status_change_requires_post(self):
        self.client.force_login(self.staff)
        r = self.client.get(reverse('seller_order_status', args=[self.order.pk]))
        self.assertEqual(r.status_code, 405)

    def test_order_search_and_filter(self):
        self.client.force_login(self.staff)
        def ids(**params):
            return [o.pk for o in self.client.get(reverse('seller_orders'), params).context['page_obj']]
        self.assertEqual(ids(), [self.order.pk])
        self.assertEqual(ids(status='Shipped'), [])
        self.assertEqual(ids(q=str(self.order.pk)), [self.order.pk])
        self.assertEqual(ids(q='pune'), [self.order.pk])
        self.assertEqual(ids(q='nobody-here'), [])
        self.assertEqual(ids(status='nonsense'), [self.order.pk])  # bad filter ignored

    def test_pending_count_endpoint(self):
        self.client.force_login(self.staff)
        data = self.client.get(reverse('seller_pending_count')).json()
        self.assertEqual(data, {'pending': 1, 'latest_id': self.order.pk})

    def test_add_edit_hide_product(self):
        self.client.force_login(self.staff)
        r = self.client.post(reverse('seller_product_new'), {
            'name': 'New Thing', 'category': self.books.pk, 'description': 'd', 'price': '49.50',
            'stock': '7', 'image_url': '', 'is_active': 'on'})
        self.assertEqual(r.status_code, 302)
        new = Product.objects.get(name='New Thing')
        self.assertEqual(new.stock, 7)
        self.client.post(reverse('seller_product_edit', args=[new.pk]), {
            'name': 'New Thing', 'category': self.books.pk, 'description': 'd', 'price': '60', 'stock': '7', 'image_url': ''})
        new.refresh_from_db()
        self.assertFalse(new.is_active)  # checkbox left off = hidden
        self.assertEqual(new.price, Decimal('60'))

    def test_product_validation(self):
        self.client.force_login(self.staff)
        r = self.client.post(reverse('seller_product_new'), {
            'name': 'Bad', 'category': self.books.pk, 'description': 'd', 'price': '-5', 'stock': '1'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Product.objects.filter(name='Bad').exists())

    def test_quick_stock_update(self):
        self.client.force_login(self.staff)
        url = reverse('seller_product_stock', args=[self.p.pk])
        self.client.post(url, {'stock': '25'})
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 25)
        self.client.post(url, {'stock': '-3'})
        self.client.post(url, {'stock': 'abc'})
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock, 25)
        r = self.client.post(url, {'stock': '5', 'next': 'https://evil.example/'})
        self.assertEqual(r.url, reverse('seller_products'))  # unsafe next ignored

    def test_staff_link_only_for_staff(self):
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get(reverse('home')), 'Store')
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse('home')), reverse('seller_dashboard'))

    def test_customer_sees_order_history(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse('orders')), 'Order placed')
