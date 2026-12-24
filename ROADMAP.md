# Checkout Sentinels roadmap

One improvement a day. Each item is finished, tested and committed on its own day, then ticked here.

- [x] Day 1: Build the core app (auth, shop, cart, checkout, admin, Sentinel alerts) and README

## Design and usability first
- [x] Day 2: Design system: one clean web font, consistent spacing scale, button and card styles everywhere
- [x] Day 3: Product images with safe upload checks (type, size, random filenames) and a placeholder image
- [x] Day 4: New homepage: featured products row, "how we keep you safe" section, one clear call to action
- [x] Day 5: Plain-language pass: friendly wording for every message, rename admin "Sentinel alerts" to "Security alerts"
- [x] Day 6: Checkout progress steps (Cart, Details, Done) as an ordered list (<ol>) and an order confirmation page
- [ ] Day 7: Live password rules checklist on register (tick each rule as it is met)
- [x] Day 8: Mobile navigation menu toggle
- [ ] Day 9: Footer with About, Privacy, Security and Contact pages (semantic HTML)
- [ ] Day 10: Accessibility pass: skip link, focus styles, aria labels, colour contrast
- [x] Extra (22 Dec): full redesign, new product pictures, and sale events with a countdown, sale prices and admin CRUD

## Testing
- [x] Day 11: Set up pytest with a separate test database and a test client fixture
- [x] Day 12: Tests for input validators
- [x] Day 13: Tests for registration, login, logout and the brute-force block
- [x] Day 14: Tests for the Sentinel order rules (large order, order burst)

## Accounts and security
- [ ] Day 15: "My account" page showing profile details and last login time and IP
- [ ] Day 16: Change password (must enter the current password, new one must be strong)
- [ ] Day 17: Delete my own account (password confirmation required)
- [ ] Day 18: Login history page for each user (time, IP, success or failure)
- [ ] Day 19: Sentinel rule: many failed logins from one IP across different usernames
- [ ] Day 20: Limit registrations per IP to slow down bot sign-ups
- [ ] Day 21: Password reset with hashed, single-use, expiring tokens (link printed to console for the demo)
- [ ] Day 22: Audit log table recording every admin action
- [ ] Day 23: Audit log viewer in the admin panel
- [ ] Day 24: Session timeout warning in JavaScript
- [ ] Day 25: Extra security headers (Permissions-Policy, HSTS when on HTTPS), security.txt and robots.txt
- [ ] Day 26: Log security events to a rotating log file

## Shop features
- [ ] Day 27: Add to cart without reloading (Fetch API with async/await, try/catch and response status checks), with an "Added" message and live cart count
- [ ] Day 28: Live product search using the Fetch API and a JSON endpoint
- [ ] Day 29: Product categories table with admin CRUD
- [ ] Day 30: Filter the shop by category
- [ ] Day 31: Coupon codes table with admin CRUD and validation
- [ ] Day 32: Apply coupons at checkout (server-side price calculation)
- [ ] Day 33: Product reviews: customers post, admins delete, output escaped
- [ ] Day 34: Contact form that saves messages, with admin inbox (read, mark done, delete)
- [ ] Day 35: Dark mode toggle saved in localStorage

## Admin panel
- [ ] Day 36: Pagination and status filter for admin orders
- [ ] Day 37: Pagination and type filter for security alerts
- [ ] Day 38: Admin product search
- [ ] Day 39: Order status history (who changed it and when)
- [ ] Day 40: Low-stock warnings on the admin dashboard
- [ ] Day 41: Alerts-by-type bar chart on the dashboard (pure CSS)
- [ ] Day 42: Export security alerts to CSV (admin only)

## Course coverage (topics from the campus notes not yet shown)
- [x] Day 43: Common meta tags (description, theme-color, favicon) in base.html and cache-busting ?v= on CSS/JS links
- [ ] Day 44: Cart and order tables with <caption> and a <tfoot> totals row, plus mobile-first media queries so tables stay readable on phones
- [ ] Day 45: Delivery option radio buttons at checkout (standard or express), checked server-side and priced on the server
- [ ] Day 46: Product page uses <figure>/<figcaption> for the image and an <aside> with related products
- [ ] Day 47: Custom confirm dialog (modal) replacing the browser confirm(): toggled with classList, closes on Escape (keydown) and Cancel
- [ ] Day 48: Live cart subtotal preview in JavaScript using map/reduce, destructuring and template literals (server still calculates the real price)
- [ ] Day 49: JSON API for "my orders" (/api/orders and /api/orders/<id>) with an ownership check so other users' orders return 404 (IDOR), plus a short note on inspecting it in DevTools
- [ ] Day 50: Admin dashboard counters loaded with async/await and Promise.all from admin-only JSON endpoints, with a friendly error message if a request fails

## Finish
- [ ] Day 51: Demo data seed command
- [ ] Day 52: Tests for admin CRUD and role-based access
- [ ] Day 53: Tests for checkout, stock locking and IDOR protection
- [ ] Day 54: Final review: fix bugs, tidy code and comments, update README with screenshots section and how to test
