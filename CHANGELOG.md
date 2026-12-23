# Changelog

Goal: build a Django shop that is not just an Amazon/Flipkart clone, but one with its own clear ideas
("shop smart, stay in budget, never overpay"). Each step is tested before it is added here.

## Step 3 - Store side (receive and manage orders)
**Added**
- **Store panel at `/store/`** (staff only): dashboard, orders, products
- Dashboard: today's orders and revenue, new orders waiting, ready-to-ship count, 7-day sales chart,
  30-day totals, best sellers, low-stock list with quick stock edit, recent orders
- Orders: tabs by status with counts, search (order #, customer, city, pincode), pagination
- Order page: customer + address, items, **accept / ship / deliver / cancel** buttons with optional note
  (courier or tracking no.), full history with time and who did it, printable packing slip
- Only legal status steps are allowed (Pending > Processing > Shipped > Delivered; cancel before shipping)
- Live badge: the store panel checks for new orders every 30 seconds and shows a "New order" toast
- Products: search, filters (low / out of stock / hidden), inline stock update, add / edit product,
  hide a product instead of deleting it (so old orders stay intact)
- `python manage.py make_staff <username>` gives an account store access
- `populate_db --demo-orders` adds demo customers and 25 orders so the dashboard has data
- Customer side: order history with timestamps, and "Cancel order" while the order is still Pending
- Friendly 403 and 404 pages
- 61 automated tests in total

**Fixed (these were listed under "still to do" before)**
- Checkout is now atomic: stock is checked and deducted in one step; if any item is short, nothing is ordered
- Cancelling an order puts its items back into stock (only once, even on double click)
- Cart can no longer hold more than the stock available
- Checkout validates name, address, city and a 6-digit pincode

**Still to do**
- Cart actions and logout are still GET links; settings still need `.env` / `DEBUG=False` for real deployment
- No payment (cash on delivery only); no email/SMS to customers when status changes
- Deleting a product in Django admin also deletes its past order lines. Use "hide" in the store panel instead

## Step 2 - Browse, compare, review
**Added**
- Sorting: newest, price low/high, name A-Z, and **Top rated** (weighted score, so 1 lucky review does not beat 40 good ones)
- Filters: category, price range, minimum rating, in-stock only; removable filter chips; "Clear all"
- Pagination (12 per page) that keeps your filters; handles bad page numbers safely
- Wishlist (heart on every card, private per user, own page)
- Compare up to 3 products side by side, with "Lowest price" and "Top rated" highlighted (works without login)
- Reviews and star ratings (1 review per user per product, editable), rating breakdown bars
- "Verified purchase" badge on reviews from people who actually bought the product
- Recently viewed products and "You may also like" (same category)
- Seed data grown to 24 products in 6 categories; `populate_db --demo-reviews` adds demo users and reviews
- Products without an image get an auto-generated coloured tile instead of a broken image
- Better admin: editable price/stock/status in lists, search, filters, order items inline
- **37 automated tests** (`python manage.py test store`)

**Fixed / improved**
- Login now honours `?next=` (safely, no open redirects)
- Category bar and footer now appear on every page (they were only on the home page)
- Wishlist/compare/review actions use POST + CSRF (not GET links)

**Honest limits (still to do)**
- Cart actions and logout are still GET links; stock is not reduced on order; checkout is not atomic (Step 4)
- No payment yet; Google login button is a placeholder
- 5 product photos are external Unsplash links, so they need internet and can break

## Step 1 - Redesign
- New design system (indigo + green, CSS variables), responsive header/footer, toasts, empty states
- Split-screen login/signup: login with username **or** email, password strength meter, show/hide password,
  duplicate-email check, strong password rules
- Redesigned product, cart, checkout and orders pages (order status timeline)

## Planned
- Next: Budget Mode (best basket under your budget), price history graph + "lowest in 60 days", price-drop alerts
- Security pass: POST cart/logout, .env settings, production setup
- Step 5: Group cart with bill split, gift-link wishlist, natural-language search, payments (Razorpay test mode)
- New storefront look (announcement bar, hero, category tiles, price tags) and MRP/discount. Not yet run or tested with Django.

- Inner page styling, Top deals row, delivery info on product page. Not run with Django.- Budget Mode (/budget/).
