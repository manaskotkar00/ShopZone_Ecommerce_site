from django.test import TestCase
from django.urls import reverse

from .budget import best_basket
from .models import Category, Product


class BudgetTests(TestCase):
    def test_covers_more_categories_within_budget(self):
        total, items = best_basket(100, [[(90, 150, 'a'), (40, 130, 'b')], [(60, 130, 'c')]])
        self.assertEqual((total, items), (100, ['b', 'c']))

    def test_page_suggests_and_rejects_bad_input(self):
        cat = Category.objects.create(name='Books', slug='books')
        Product.objects.create(category=cat, name='Novel', description='x', price=200, stock=3)
        self.assertContains(self.client.get(reverse('budget'), {'budget': '500'}), 'Novel')
        self.assertContains(self.client.get(reverse('budget'), {'budget': 'abc'}), 'whole rupees')
