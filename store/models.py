from urllib.parse import quote

from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models, transaction
from django.db.models import Avg, Count, F


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)

    class Meta:
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name


LOW_STOCK = 5  # at or below this the store sees a "low stock" warning


class ProductQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True)

    def with_ratings(self):
        """Annotate each product with rating_avg and rating_count."""
        return self.annotate(
            rating_avg=Avg('reviews__rating'),
            rating_count=Count('reviews', distinct=True),
        )


CATEGORY_EMOJI = {
    'electronics': '🎧', 'fashion': '👕', 'books': '📚',
    'home-kitchen': '🏠', 'beauty': '💄', 'sports': '⚽',
}


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    name = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    mrp = models.DecimalField('MRP', max_digits=10, decimal_places=2, null=True, blank=True)
    image_url = models.URLField(max_length=500, blank=True, default="")
    stock = models.PositiveIntegerField(default=10)
    is_active = models.BooleanField(default=True, help_text="Untick to hide from the shop without deleting it.")
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ProductQuerySet.as_manager()

    @property
    def discount_percent(self):
        if self.mrp and self.mrp > self.price:
            return int((self.mrp - self.price) * 100 / self.mrp)
        return 0

    def __str__(self):
        return self.name

    @property
    def display_image(self):
        """The product image, or a generated colourful tile when none is set."""
        if self.image_url:
            return self.image_url
        emoji = CATEGORY_EMOJI.get(self.category.slug, '🛍️')
        hue = ((self.pk or 0) * 47) % 360
        svg = (
            "<svg xmlns='http://www.w3.org/2000/svg' width='400' height='400'>"
            "<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'>"
            f"<stop offset='0' stop-color='hsl({hue},70%,90%)'/>"
            f"<stop offset='1' stop-color='hsl({(hue + 45) % 360},70%,78%)'/>"
            "</linearGradient></defs><rect width='400' height='400' fill='url(#g)'/>"
            f"<text x='200' y='235' font-size='130' text-anchor='middle'>{emoji}</text></svg>"
        )
        return "data:image/svg+xml;utf8," + quote(svg)


class CartItem(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cart_items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    @property
    def subtotal(self):
        return self.product.price * self.quantity

    def __str__(self):
        return f"{self.quantity} x {self.product.name}"


class Wishlist(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='wishlist_items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='wishlisted_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'product'], name='unique_wishlist_item')]

    def __str__(self):
        return f"{self.user.username} ♥ {self.product.name}"


class Review(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True, max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        constraints = [models.UniqueConstraint(fields=['user', 'product'], name='one_review_per_user_product')]

    def __str__(self):
        return f"{self.user.username} rated {self.product.name} {self.rating}/5"


class Order(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Processing', 'Processing'),
        ('Shipped', 'Shipped'),
        ('Delivered', 'Delivered'),
        ('Cancelled', 'Cancelled'),
    ]
    # which status an order may move to next
    NEXT_STATUS = {
        'Pending': ['Processing', 'Cancelled'],
        'Processing': ['Shipped', 'Cancelled'],
        'Shipped': ['Delivered'],
        'Delivered': [],
        'Cancelled': [],
    }
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    full_name = models.CharField(max_length=150)
    address = models.TextField()
    city = models.CharField(max_length=100)
    pincode = models.CharField(max_length=10)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']

    @property
    def allowed_next(self):
        return self.NEXT_STATUS.get(self.status, [])

    @property
    def status_steps(self):
        if self.status == 'Cancelled':
            return [('Placed', True), ('Cancelled', True)]
        flow = ['Pending', 'Processing', 'Shipped', 'Delivered']
        idx = flow.index(self.status) if self.status in flow else 0
        return [('Placed' if s == 'Pending' else s, i <= idx) for i, s in enumerate(flow)]

    def change_status(self, new_status, by=None, note=''):
        """Move the order to new_status if that is a legal step. Returns True on success.
        Cancelling puts the items back into stock. Everything is logged as an OrderEvent."""
        with transaction.atomic():
            current = Order.objects.select_for_update().get(pk=self.pk)
            if new_status not in self.NEXT_STATUS.get(current.status, []):
                return False
            if new_status == 'Cancelled':
                for item in current.items.all():
                    Product.objects.filter(pk=item.product_id).update(stock=F('stock') + item.quantity)
            current.status = new_status
            current.save(update_fields=['status'])
            OrderEvent.objects.create(order=current, status=new_status, note=note, by=by)
            self.status = new_status
        return True

    def __str__(self):
        return f"Order #{self.id} - {self.user.username}"


class OrderEvent(models.Model):
    """One line of an order's history (placed, packed, shipped...)."""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='events')
    status = models.CharField(max_length=20)
    note = models.CharField(max_length=200, blank=True)
    by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f"Order #{self.order_id}: {self.status}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
