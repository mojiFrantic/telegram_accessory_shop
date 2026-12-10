# Telegram Accessory Shop Bot

A complete online-store bot for Telegram, built for an accessory shop (necklaces, bracelets, earrings, rings). Customers browse, search, fill a cart and check out inside the chat; the shop owner manages products and orders from the same bot — no separate admin website needed.

Built with **Python 3**, **aiogram 3** and **async SQLAlchemy + SQLite**. The UI is in Persian (Farsi); the code and this documentation are in English.

<!--
Add screenshots here once you have them, e.g.:

<p align="center">
  <img src="docs/screenshots/catalog.png" width="260">
  <img src="docs/screenshots/cart.png" width="260">
  <img src="docs/screenshots/admin.png" width="260">
</p>
-->

## Features

**For customers**
- Browse products by category, one product per message with **Previous / Next** pagination (the message is edited in place, so the chat stays clean)
- **Search** by name or description, tolerant of Persian/Arabic letter variants and half-spaces
- Shopping cart with add / remove / clear and a live total
- Checkout with a step-by-step form (name → phone → address) and input validation
- **Card-to-card payment**: the customer uploads a receipt photo and is notified when it is approved or rejected
- "My orders" with status, and a pay button for unpaid orders
- Persistent menu keyboard (products, cart, orders, support, search)

**For the shop owner (inside the bot, via `/admin`)**
- Order list and details; change status (pending / paid / shipped / delivered / canceled) with an automatic notification to the customer
- Approve or reject payment receipts with one tap
- Add, edit and delete products (name, price, stock, description, photo), with a confirmation step before deleting
- Stock tracking: stock is reserved when an order is placed and returned when an order is canceled

## Engineering highlights

- **Modular routers** — handlers are split into `user`, `cart`, `order` and `admin` routers; the admin filter is applied once on the whole admin router, so a new admin handler can't be left unprotected by accident.
- **Atomic stock reservation** — stock is decremented with a single conditional `UPDATE ... WHERE stock >= qty` inside one transaction, so two customers can't buy the last item at the same time. If any item is short, the whole order is rolled back.
- **Race-free cart** — a unique index on `(user_id, product_id)` plus an `INSERT ... ON CONFLICT DO UPDATE` upsert prevents duplicate rows from fast double taps.
- **Order snapshots** — an order stores the product name and price at the time of purchase, so later edits or deletions never rewrite history.
- **Anti-spam middleware** — a sliding-window rate limiter that temporarily blocks users who flood the bot (the admin is exempt).
- **FSM forms** with validation on every field (phone format, price/stock ranges, text length limits).
- **Trust boundaries** — every `callback_data` is treated as untrusted input: IDs are parsed and checked, editable product fields go through a whitelist, order ownership is verified before accepting a receipt.
- **Database tuning** — composite indexes for the common queries, SQLite WAL mode, and `LIMIT/OFFSET` pagination instead of loading whole categories.
- **Logging and error handling** — rotating log file, a global error handler that tells the user something went wrong and notifies the admin, and fail-fast config validation at startup.

## Tech stack

| Area | Tools |
|---|---|
| Bot framework | [aiogram 3](https://docs.aiogram.dev/) (async, routers, FSM, middlewares) |
| Database | SQLite via SQLAlchemy 2 (async) + aiosqlite |
| Config | python-dotenv |
| Proxy support | aiohttp-socks (optional, for networks where Telegram is blocked) |

## Project structure

```
.
├── main.py            # app setup: logging, dispatcher, routers, middleware, error handler
├── config.py          # reads and validates environment variables
├── database.py        # models, migrations/indexes, all queries
├── keyboards.py       # inline and reply keyboards, button labels
├── middlewares.py     # rate limiting
├── states.py          # FSM state groups
├── utils.py           # small helpers (digit/text normalization, safe delete)
├── handlers/
│   ├── user.py        # /start, menu, catalog, pagination, search, my orders
│   ├── cart.py        # cart actions
│   ├── order.py       # checkout form and payment receipts
│   └── admin.py       # order management, product management
├── requirements.txt
└── .env.example
```

## Getting started

### 1. Create the bot
Talk to [@BotFather](https://t.me/BotFather), send `/newbot`, and copy the token. To find your own numeric Telegram ID (needed for the admin account), message [@userinfobot](https://t.me/userinfobot).

### 2. Install

```bash
git clone https://github.com/USERNAME/telegram_accessory_shop.git
cd telegram_accessory_shop

python -m venv venv
# Windows (cmd):   venv\Scripts\activate
# Linux / macOS:   source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure

Copy `.env.example` to `.env` and fill in the values:

| Variable | Required | Description |
|---|---|---|
| `BOT_TOKEN` | yes | Token from BotFather |
| `ADMIN_ID` | yes | Numeric Telegram ID of the shop owner; only this user can use `/admin` |
| `CARD_NUMBER` | for payments | Card number shown to customers for card-to-card payment |
| `CARD_OWNER` | for payments | Name of the card owner |
| `SUPPORT_USERNAME` | no | Telegram username (without `@`) shown by the support button |
| `PROXY_URL` | no | e.g. `http://127.0.0.1:10809`; leave empty if Telegram is reachable directly |

> The admin must send `/start` to the bot at least once, otherwise the bot can't message them.

### 4. Run

```bash
python main.py
```

The database (`shop.db`) and the log file (`bot.log`) are created automatically on first run.

### 5. Add products
Open the bot with the admin account, send `/admin` → **Add product**, and follow the prompts. Products appear in the catalog immediately.

## How an order flows

```
Customer: add to cart → checkout form → order created (stock reserved)
        → pays by card → sends receipt photo
Admin:    receives receipt → approves or rejects
Customer: gets a notification → admin ships → status updates are pushed to the customer
```

## Known limitations and roadmap

This project is intentionally simple to deploy. Things I would do next for a larger shop:

- [ ] Use a persistent FSM storage (Redis) — form progress is currently kept in memory and is lost on restart
- [ ] Online payment gateway instead of manual card-to-card confirmation
- [ ] Automatically cancel unpaid orders after a timeout so reserved stock is released
- [ ] Database migrations with Alembic (currently done with small idempotent startup migrations)
- [ ] Move from SQLite to PostgreSQL for concurrent, multi-instance deployments
- [ ] Automated tests for the database layer
- [ ] Docker setup and webhook mode for deployment

## Security notes

- Never commit `.env`; it is listed in `.gitignore`. If a bot token is ever exposed, revoke it with BotFather (`/revoke`) immediately.
- Receipt photos are only a hint — the admin should verify the payment in their bank app before approving.

## License

MIT — see [LICENSE](LICENSE).