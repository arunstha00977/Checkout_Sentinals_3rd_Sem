# Checkout Sentinels roadmap

One improvement a day. Each item is finished, tested and committed on its own day, then ticked here.

- [x] Day 1: Build the core app (auth, shop, cart, checkout, admin, Sentinel alerts) and README

## Design and usability first
- [x] Day 2: Design system: one clean web font, consistent spacing scale, button and card styles everywhere
- [ ] Day 3: Product images with safe upload checks (type, size, random filenames) and a placeholder image
- [ ] Day 4: New homepage: featured products row, "how we keep you safe" section, one clear call to action
- [ ] Day 5: Plain-language pass: friendly wording for every message, rename admin "Sentinel alerts" to "Security alerts"
- [ ] Day 6: Checkout progress steps (Cart, Details, Done) and an order confirmation page
- [ ] Day 7: Live password rules checklist on register (tick each rule as it is met)
- [ ] Day 8: Mobile navigation menu toggle
- [ ] Day 9: Footer with About, Privacy, Security and Contact pages (semantic HTML)
- [ ] Day 10: Accessibility pass: skip link, focus styles, aria labels, colour contrast

## Testing
- [ ] Day 11: Set up pytest with a separate test database and a test client fixture
- [ ] Day 12: Tests for input validators
- [ ] Day 13: Tests for registration, login, logout and the brute-force block
- [ ] Day 14: Tests for the Sentinel order rules (large order, order burst)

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
- [ ] Day 27: Add to cart without reloading (Fetch API), with an "Added" message and live cart count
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

## Finish
- [ ] Day 43: Demo data seed command
- [ ] Day 44: Tests for admin CRUD and role-based access
- [ ] Day 45: Tests for checkout, stock locking and IDOR protection
- [ ] Day 46: Final review: fix bugs, tidy code and comments, update README with screenshots section and how to test
