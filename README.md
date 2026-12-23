# ShopZone - Django E-Commerce (customer + store side)

A full-stack E-Commerce web application built using **Python, Django, SQLite, HTML, CSS, and JavaScript**.

## Features
- Realistic split-screen Login/Signup, login with username OR email, password strength meter, show/hide password
- Modern design system (indigo + green, CSS variables in style.css), responsive navbar, toast notifications, order status timeline
- Product Listing, Search & Category Filtering
- Interactive Shopping Cart (Add, Update Quantity, Remove items)
- Order Checkout & Order History

## Setup Instructions
1. Extract the ZIP folder and open it in VS Code / Terminal.
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # Mac/Linux:
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Apply database migrations & load sample products:
   ```bash
   python manage.py migrate
   python manage.py populate_db --demo-reviews --demo-orders   # (drop the flags for products only)
   ```
5. Create an admin superuser (optional):
   ```bash
   python manage.py createsuperuser
   ```
6. Run the development server:
   ```bash
   python manage.py runserver
   ```
7. Open `http://127.0.0.1:8000/` in your browser.

## Roadmap
- [x] Step 1: Design system, home, auth, cart, checkout, orders redesign
- [x] Step 2: Sorting, filters, pagination, comparison, wishlist, reviews, recently viewed
- [x] Store side: dashboard, order management, stock management
- [ ] Next: Budget Mode, price history graph
- [ ] Step 4: Security/backend fixes (POST cart, stock, transactions)
- [ ] Step 5: Group cart, payments

To change the theme, edit the colors in `:root` at the top of `store/static/store/css/style.css`.

## Store side (for the shop owner)
1. Sign up on the site as a normal user, then give that account store access:
   ```
   python manage.py make_staff <your-username>
   ```
2. Log in again. A **Store** link appears in the header (or open `http://127.0.0.1:8000/store/`).
3. New customer orders show up under Orders. Open one to accept, ship, deliver or cancel it.

## Run the tests
```
python manage.py test store
```
See `CHANGELOG.md` for everything added so far.
