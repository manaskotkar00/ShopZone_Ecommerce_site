import random
from datetime import timedelta

from django.utils import timezone

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from store.models import Category, Product, Review, Order, OrderItem, OrderEvent

CATEGORIES = [
    ('Electronics', 'electronics'), ('Fashion', 'fashion'), ('Books', 'books'),
    ('Home & Kitchen', 'home-kitchen'), ('Beauty', 'beauty'), ('Sports', 'sports'),
]

# (category slug, name, description, price, stock, image_url)
# Products without an image_url get an auto-generated coloured tile.
PRODUCTS = [
    ('electronics', 'Wireless Noise Cancelling Headphones', 'Over-ear Bluetooth headphones with 30-hour battery life.', 2999, 25, 'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=500'),
    ('electronics', 'Smart Fitness Watch', 'AMOLED display smartwatch with heart rate and SpO2 tracking.', 1999, 40, 'https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=500'),
    ('electronics', 'Bluetooth Speaker', 'Portable waterproof speaker with deep bass and 12-hour playtime.', 1299, 3, ''),
    ('electronics', 'Power Bank 20000mAh', 'Fast-charging power bank with dual USB and USB-C ports.', 1599, 60, ''),
    ('electronics', 'Wireless Mouse', 'Silent-click ergonomic mouse with 18-month battery life.', 599, 0, ''),
    ('electronics', 'USB-C Fast Charger 65W', 'Compact GaN charger for phones, tablets and laptops.', 1199, 35, ''),
    ('fashion', 'Classic Men Cotton T-Shirt', '100% breathable cotton regular fit t-shirt.', 499, 100, 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=500'),
    ('fashion', 'Running Sneakers', 'Lightweight cushioned sports running shoes.', 1499, 30, 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=500'),
    ('fashion', 'Slim Fit Denim Jeans', 'Stretch denim jeans with a comfortable slim fit.', 1299, 45, ''),
    ('fashion', 'Hooded Sweatshirt', 'Warm fleece-lined hoodie for everyday wear.', 999, 4, ''),
    ('fashion', 'Canvas Backpack', 'Water-resistant 25L backpack with laptop compartment.', 899, 50, ''),
    ('books', 'Python Crash Course', 'Hands-on project-based introduction to programming.', 650, 20, 'https://images.unsplash.com/photo-1544716278-ca5e3f4abd8c?w=500'),
    ('books', 'Atomic Habits', 'A practical guide to building good habits and breaking bad ones.', 399, 80, ''),
    ('books', 'The Psychology of Money', 'Timeless lessons on wealth, greed and happiness.', 349, 65, ''),
    ('books', 'Clean Code', 'A handbook of agile software craftsmanship.', 799, 15, ''),
    ('home-kitchen', 'Non-stick Cookware Set (5 pcs)', 'Induction-friendly non-stick pans and kadai set.', 2499, 18, ''),
    ('home-kitchen', 'Electric Kettle 1.5L', 'Stainless steel kettle with auto shut-off.', 799, 55, ''),
    ('home-kitchen', 'Cotton Bedsheet Set', 'Double bedsheet with 2 pillow covers, 180 TC cotton.', 1199, 2, ''),
    ('beauty', 'Vitamin C Face Serum', 'Brightening serum with 10% Vitamin C, 30 ml.', 499, 70, ''),
    ('beauty', 'Aloe Vera Gel', 'Pure soothing aloe vera gel for skin and hair.', 249, 120, ''),
    ('beauty', 'Beard Trimmer', 'Cordless trimmer with 20 length settings.', 1099, 28, ''),
    ('sports', 'Yoga Mat 6mm', 'Anti-slip eco-friendly yoga mat with carry strap.', 699, 40, ''),
    ('sports', 'Adjustable Dumbbell Pair', 'Pair of adjustable dumbbells, 2 to 10 kg each.', 2199, 12, ''),
    ('sports', 'Skipping Rope', 'Speed rope with ball bearings and foam handles.', 199, 90, ''),
]

COMMENTS = {
    5: ['Excellent quality, totally worth it.', 'Exactly as described. Very happy!', 'Great value for money.'],
    4: ['Good product, does the job well.', 'Nice, though delivery took a day longer.'],
    3: ['Average. Okay for the price.', 'Decent but nothing special.'],
    2: ['Not as good as I expected.'],
    1: ['Disappointed, would not buy again.'],
}


class Command(BaseCommand):
    help = 'Populate the database with sample categories and products'

    def add_arguments(self, parser):
        parser.add_argument('--demo-orders', action='store_true',
                            help='Also create demo customers and ~25 orders over the last 2 weeks (to try the store panel)')
        parser.add_argument('--demo-reviews', action='store_true',
                            help='Also create demo users and sample reviews (for trying out ratings and filters)')

    def handle(self, *args, **options):
        cats = {slug: Category.objects.get_or_create(slug=slug, defaults={'name': name})[0]
                for name, slug in CATEGORIES}
        for slug, name, desc, price, stock, img in PRODUCTS:
            Product.objects.get_or_create(
                name=name,
                defaults={'category': cats[slug], 'description': desc, 'price': price,
                          'stock': stock, 'image_url': img})
        self.stdout.write(self.style.SUCCESS(f'{len(PRODUCTS)} sample products ready.'))

        if options['demo_reviews']:
            rng = random.Random(42)
            users = []
            for i in range(1, 7):
                u, created = User.objects.get_or_create(
                    username=f'demo_user{i}', defaults={'first_name': f'Demo User {i}', 'email': f'demo{i}@example.com'})
                if created:
                    u.set_unusable_password()
                    u.save()
                users.append(u)
            for product in Product.objects.all():
                for u in rng.sample(users, rng.randint(0, 5)):
                    rating = rng.choices([5, 4, 3, 2, 1], weights=[40, 30, 15, 10, 5])[0]
                    Review.objects.get_or_create(
                        user=u, product=product,
                        defaults={'rating': rating, 'comment': rng.choice(COMMENTS[rating])})
            self.stdout.write(self.style.SUCCESS('Demo users and reviews added.'))

        if options['demo_orders']:
            self.make_demo_orders()
        from store.models import Product as P
        for p in P.objects.filter(mrp__isnull=True, pk__iregex=r'[02468]$'):
            p.mrp = round(p.price * 5 / 4)
            p.save(update_fields=['mrp'])

    def make_demo_orders(self):
        if Order.objects.filter(user__username__startswith='demo_user').exists():
            self.stdout.write('Demo orders already exist, skipping.')
            return
        rng = random.Random(7)
        cities = [('Pune', '411001'), ('Mumbai', '400001'), ('Nagpur', '440001'), ('Nashik', '422001'), ('Delhi', '110001')]
        users = []
        for i in range(1, 7):
            u, created = User.objects.get_or_create(
                username=f'demo_user{i}', defaults={'first_name': f'Demo User {i}', 'email': f'demo{i}@example.com'})
            if created:
                u.set_unusable_password()
                u.save()
            users.append(u)
        products = list(Product.objects.filter(stock__gt=0))
        now = timezone.now()
        for n in range(25):
            age_days = rng.choice([0, 0, 0, 1, 1, 2, 3, 4, 5, 6, 8, 10, 13])
            created_at = now - timedelta(days=age_days, hours=rng.randint(0, 9), minutes=rng.randint(0, 59))
            status = 'Pending' if age_days == 0 and rng.random() < .7 else (
                rng.choices(['Processing', 'Shipped', 'Delivered', 'Cancelled'], weights=[2, 3, 6, 1])[0]
                if age_days else 'Processing')
            user = rng.choice(users)
            city, pin = rng.choice(cities)
            order = Order.objects.create(user=user, full_name=user.first_name, address=f'{rng.randint(1, 99)}, Main Road',
                                         city=city, pincode=pin, total_amount=0, status=status)
            total = 0
            for product in rng.sample(products, rng.randint(1, 3)):
                qty = rng.randint(1, 2)
                OrderItem.objects.create(order=order, product=product, quantity=qty, price=product.price)
                total += product.price * qty
            Order.objects.filter(pk=order.pk).update(total_amount=total, created_at=created_at)
            steps = ['Pending', 'Processing', 'Shipped', 'Delivered']
            history = steps[:steps.index(status) + 1] if status != 'Cancelled' else ['Pending', 'Cancelled']
            for i, st in enumerate(history):
                ev = OrderEvent.objects.create(order=order, status=st, note='Order placed' if st == 'Pending' else '')
                OrderEvent.objects.filter(pk=ev.pk).update(created_at=created_at + timedelta(hours=3 * i))
        self.stdout.write(self.style.SUCCESS('25 demo orders added.'))
