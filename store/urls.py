from django.urls import path
from . import views, seller, budget_views

urlpatterns = [
    path('', views.home, name='home'),
    path('product/<int:pk>/', views.product_detail, name='product_detail'),
    path('product/<int:pk>/review/', views.add_review, name='add_review'),
    path('wishlist/', views.wishlist_view, name='wishlist'),
    path('wishlist/toggle/<int:pk>/', views.toggle_wishlist, name='toggle_wishlist'),
    path('compare/', views.compare_view, name='compare'),
    path('compare/toggle/<int:pk>/', views.compare_toggle, name='compare_toggle'),
    path('compare/clear/', views.compare_clear, name='compare_clear'),
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('cart/', views.cart_view, name='cart'),
    path('cart/add/<int:pk>/', views.add_to_cart, name='add_to_cart'),
    path('cart/update/<int:pk>/<str:action>/', views.update_cart, name='update_cart'),
    path('checkout/', views.checkout_view, name='checkout'),
    path('orders/', views.orders_view, name='orders'),
    # store owner side (staff only)
    path('budget/', budget_views.budget_mode, name='budget'),
    path('budget/add/', budget_views.budget_add, name='budget_add'),
    path('store/', seller.dashboard, name='seller_dashboard'),
    path('store/orders/', seller.orders_list, name='seller_orders'),
    path('store/orders/<int:pk>/', seller.order_detail, name='seller_order_detail'),
    path('store/orders/<int:pk>/status/', seller.order_update_status, name='seller_order_status'),
    path('store/products/', seller.products_list, name='seller_products'),
    path('store/products/new/', seller.product_edit, name='seller_product_new'),
    path('store/products/<int:pk>/edit/', seller.product_edit, name='seller_product_edit'),
    path('store/products/<int:pk>/stock/', seller.product_stock, name='seller_product_stock'),
    path('store/pending-count/', seller.pending_count, name='seller_pending_count'),
    path('orders/<int:pk>/cancel/', views.cancel_order, name='cancel_order'),
]
