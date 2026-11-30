MarketDesk — Multi-Asset Financial Workstation

Author: Mohammad Raziq Mohammad Arshad Shaikh

MarketDesk is a self-hosted, Bloomberg Terminal-inspired web application built with Flask, SQLite, HTML, CSS, and JavaScript. It brings seven workstation modules into one interface.

This is an independent project, not Bloomberg Terminal and not affiliated with Bloomberg L.P. Market data, coverage, latency, and API limits depend on your provider subscriptions. The application is not investment advice and does not execute trades.


1. Seven modules

    • Portfolio management — user accounts, recorded BUY/SELL transactions, net positions, and average cost basis.
    
    • Equities and indices — enter supported ticker symbols (for example `AAPL`, `MSFT`, `SPY`, or supported index symbols) through the Twelve Data symbol API. Availability depends on your plan and symbol format.
    
    • Advanced charts — OHLC candlesticks, SMA 20/50 overlays, RSI 14, MACD, and Bollinger Band levels.
    
    • Economic calendar — upcoming events via Finnhub's economic calendar endpoint.
    
    • Command interface — keyboard commands: `EURUSD`, `GBPUSD`, `USDJPY`, `AAPL`, `SPY`, `NEWS`, `PORT`, `CAL`, `WATCH`, `HELP`.
    
    • Watchlists and alerts — per-user saved symbols and ABOVE/BELOW price thresholds.
    
    • Persistent backend — SQLite storage for accounts, trades, watchlists, and alerts; password hashes rather than plaintext passwords.


2. Requirements

    - Python 3.10+
    - Twelve Data API key for market quotes/candles
    - Optional Marketaux API key for news
    - Optional Finnhub API key for the economic calendar

Your API subscription must permit the symbols, endpoints, and intervals you request. Index symbol notation varies by provider. A ticker typed into the terminal is sent to Twelve Data; it is not guaranteed to be available on every plan.


3. Installation

  python -m venv .venv


    Activate it:
    - macOS / Linux
    source .venv/bin/activate

    - Windows PowerShell
    .venv\Scripts\Activate.ps1
    

  Install:

    pip install -r requirements.txt


    Create your environment file:

      - macOS / Linux
      cp .env.example .env

      - Windows PowerShell
      Copy-Item .env.example .env

    Edit `.env`:

    ```dotenv
    TWELVE_DATA_KEY=your_real_twelve_data_key
    MARKETAUX_KEY=your_real_marketaux_key
    FINNHUB_API_KEY=your_real_finnhub_key
    SECRET_KEY=use-a-long-random-secret
    REFRESH_SECONDS=60
    FLASK_DEBUG=0
    ```


  Run:

    python app.py
    

  Open [http://127.0.0.1:5000], create an account, and sign in. The SQLite database is created automatically.


4. Command bar

    - `EURUSD` — opens EUR/USD
    - `GBPUSD` — opens GBP/USD
    - `USDJPY` — opens USD/JPY
    - `AAPL`, `MSFT`, `SPY` — requests that symbol from Twelve Data
    - `PORT` — portfolio
    - `CAL` — economic calendar
    - `WATCH` — watchlist and alerts
    - `NEWS` — scrolls to the news panel
    - `HELP` — lists commands

    The command bar is an instrument/module launcher, not a full Bloomberg proprietary command language.


5. Portfolio

  Record a BUY or SELL with quantity and execution price. Position quantity and average cost are calculated from the transaction ledger. This is a simple average-cost view; it does not calculate tax lots, realized P&L, FX conversion, dividends, corporate actions, or live mark-to-market valuation. No orders are routed to a broker.


6. Alerts

  Alerts are evaluated when the corresponding instrument is requested from the market endpoint. They are stored and marked triggered in the database, but this initial version does not run a background polling worker, send email/SMS/push notifications, or guarantee continuous monitoring while the browser is closed.


7. Charts

  Candlestick OHLC data and technical overlays use provider candles. MACD and RSI are calculated from the returned history. The chart currently renders OHLC candles and SMA overlays; MACD values and Bollinger levels are shown in the indicator panel. It is not a full charting package.


8. API endpoints

    All account-specific endpoints require a signed-in session.

    | Method  | Path                                     | Purpose |
    
    | GET     | `/api/health`                            | Provider-key configuration status |
    | GET     | `/api/market?symbol=AAPL&interval=15min` | Candles, indicators, news, heuristic signal |
    | GET     | `/api/calendar`                          | Economic calendar |
    | GET     | `/api/portfolio`                         | Positions and transaction history |
    | POST    | `/api/transactions`                      | Record BUY/SELL trade |
    | GET     | `/api/watchlist`                         | List saved symbols |
    | POST    | `/api/watchlist`                         | Add a symbol |
    | DELETE  | `/api/watchlist/<symbol>`                | Remove a symbol |
    | GET     | `/api/alerts`                            | List price alerts |
    | POST    | `/api/alerts`                            | Create ABOVE/BELOW alert |
    | DELETE  | `/api/alerts/<id>`                       | Delete alert |

    Example transaction body:

    json
    {
      "symbol": "AAPL",
      "side": "BUY",
      "quantity": 10,
      "price": 190.25
    }


9. Security and production notes

    - Set a strong, unique `SECRET_KEY`; do not use the development fallback.
    - Keep `.env` out of source control.
    - Use HTTPS and secure cookie settings behind a trusted reverse proxy.
    - Add CSRF protection before public deployment. This starter uses same-site session cookies but does not yet include a CSRF token framework.
    - Use a production WSGI server; do not expose Flask's development server.
    - SQLite is suitable for a small single-instance deployment. Consider PostgreSQL for concurrent or larger deployments.
    - Add rate limiting, API response caching, audit logging, backups, monitoring, and background alert evaluation before production use.
    - Consider stronger account policies, password reset, email verification, session expiry, and multi-factor authentication for a public service.

    Example production command:

    gunicorn --workers 2 --bind 0.0.0.0:8000 app:app
    

10. Known limitations

    - No broker connection, order execution, market depth, options chain, fixed-income analytics, or Bloomberg messaging.
    - No guaranteed real-time quotes; provider feeds may be delayed or plan-limited.
    - Marketaux sentiment may be absent for instruments or articles.
    - Finnhub calendar availability depends on the API plan and endpoint access.
    - Alerts are evaluated on quote requests, not continuously in the background.
    - Portfolio P&L is not yet a full accounting ledger or live valuation engine.


11. Project structure

    marketdesk_pro/
    ├── app.py
    |
    ├── marketdata.py
    |
    ├── requirements.txt
    |
    ├── .env.example
    |
    ├── .gitignore
    |
    ├── README.md
    |
    ├── templates/
    │   ├── auth.html
    │   └── index.html
    |
    └── static/
        ├── app.js
        └── style.css