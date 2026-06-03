# 🚢 ShipFlow AI — Intelligent Chartering & Email Automation

ShipFlow AI is a high-performance, premium Single Page Application (SPA) designed to streamline email operations and automate data extraction for maritime chartering managers. By integrating IMAP email servers, rule-based keyword classification, and automatic matching algorithms, ShipFlow AI extracts and matches vessel availability with cargo opportunities in real time.

---

## 🌟 Core Features

- ✉️ **Automated Background Ingestion**: Runs a periodic background fetching cycle (every 5 minutes) via `APScheduler` to poll your IMAP inbox, automatically filtering out non-shipping clutter.
- 🔍 **Strict Relevance Classification**: Uses a multi-keyword scoring engine (`MV`, `OPEN`, `DWT`, `LAYCAN`, etc.) to verify that only actual shipping circulars and orders are ingested into the database.
- 📊 **Real-time Analytics Dashboard**: 
  - Tracks key metrics (Total Emails, Vessels, Tonnage, Cargo VC, Cargo TC, Matches Found) with custom eased count animations.
  - Generates beautiful Canvas-rendered charts showing historical email ingestion categories.
- ⚡ **Manual & Automated Ingestion Controls**: Securely configure your IMAP host, port, folder, and SSL settings from the UI and run a manual fetch on-demand with instant toast and alert confirmations.
- 🤝 **Smart Matchmaking Engine**: Scores compatibility between vessel specifications (like DWT and location) and cargo requirements (loading ports, laycan dates) to present ranked matches.
- 📱 **Premium Responsive Dark UI**: A visually-stunning dark interface designed with CSS variables, custom glassmorphism panels, loading states, and mobile-friendly sidebars.

---

## 🛠️ Tech Stack

- **Backend**: Django 4.x (Python)
- **Database**: SQLite (Default)
- **Background Engine**: APScheduler (Advanced Python Scheduler)
- **Frontend**: Vanilla HTML5, Modern CSS3 variables, ES6 JavaScript (Single Page Architecture, HTML5 Canvas API)

---

## 📁 Project Directory Structure

```text
FreedomVerse/
├── emails/                # Django Application for core logic
│   ├── apps.py            # Scheduler integration on startup
│   ├── classifier.py      # Rule-based email classification keyword engine
│   ├── email_fetcher.py   # IMAP fetcher, parser & database ingest routines
│   ├── models.py          # Database schemas (Email, Vessel, CargoVC, CargoTC, Match, IMAPSettings)
│   ├── scheduler.py       # Background scheduler setup (APScheduler)
│   └── views.py           # REST API endpoints for SPA
├── shipping_project/      # Django project configuration
├── static/                # Single Page Application assets
│   ├── app.js             # SPA Router, API communications, Chart rendering, UI interactivity
│   ├── index.html         # Main dashboard layout
│   └── style.css          # Premium stylesheet (Layout, variables, keyframe animations)
├── requirements.txt       # Dependencies
├── db.sqlite3             # Database instance
└── manage.py              # Django command line utility
```

---

## 🧠 Core System Functionality & Logic

ShipFlow AI employs three distinct pipelines to automate chartering operations: **Classification**, **Entity Extraction**, and **Matching**.

```mermaid
graph TD
    A[IMAP Email Inbox] -->|Fetch UNSEEN| B[Classification Engine]
    B -->|Check Keywords| C{Relevance Score >= 10?}
    C -->|No| D[Discard UNKNOWN Email]
    C -->|Yes| E[Create Email Record]
    E --> F[Entity Extraction Pipeline]
    F -->|Regex Parsing| G{Email Category?}
    G -->|Tonnage| H[Extract Vessel & Create Record]
    G -->|Cargo VC / TC| I[Extract Cargo & Create Record]
    H --> J[Matchmaking Engine]
    I --> J
    J -->|Calculate 100-pt Score| K[Create Match Record]
```

### 1. The Rule-Based Classification Engine (`emails/classifier.py`)
To prevent database clutter (newsletters, receipts, personal emails), every email body is combined with a triple-weighted subject line (`subject + subject + body`) and scored against three category vocabularies:

- **Tonnage (Vessel Availability)**: Evaluates terms like `MV` (wt. 5), `DWT` (wt. 5), `SUPRAMAX` (wt. 3), and `OPEN` (wt. 3).
- **Cargo VC (Voyage Charter Opportunities)**: Evaluates terms like `LAYCAN` (wt. 5), `LOAD` (wt. 4), `DISCHARGE` (wt. 4), and `CARGO` (wt. 3).
- **Cargo TC (Time Charter Enquiries)**: Evaluates terms like `TIME CHARTER` (wt. 5), `REDELIVERY` (wt. 5), `PERIOD` (wt. 4), and `DURATION` (wt. 4).

#### Classification Logic:
* **Frequency Cap**: Each keyword count is capped at 3 occurrences to prevent repetitive body signatures from falsely skewing a category.
* **Strict Threshold**: If the highest category score is less than **`10`**, it is classified as `UNKNOWN` and discarded.

---

### 2. Entity Extraction Pipeline (`emails/extractor.py`)
Once classified, the email content is processed through highly structured Regular Expression (regex) parsers based on the determined category:

- **Tonnage Extraction**:
  - **Vessel Name**: Matches prefixes like `M/V`, `M/T`, `MV`, or `VESSEL` followed by up to 30 characters, cleaning suffixes like bulker categories (e.g. Supramax).
  - **Dwt**: Captures numbers associated with `DWT` or `DEADWEIGHT`.
  - **Open Port & Date**: Captures location and dates trailing keywords like `OPEN`, `SPOT`, or `ETA`.
- **Cargo VC Extraction**:
  - **Quantity**: Extracts quantity numbers trailing `MT`, `MTS`, or `QUANTITY`.
  - **Ports**: Separately extracts loading port and discharge port.
- **Cargo TC Extraction**:
  - **Ports**: Separately extracts delivery port and redelivery port.
  - **Duration**: Extracts period strings (e.g. `6 MONTHS`, `12-14 MONTHS`).

---

### 3. Matchmaking Engine (`emails/matcher.py`)
The matchmaking engine calculates a **100-point compatibility score** between vessels and cargo enquiries:

$$\text{Match Score} = \text{Size Score (30 pts)} + \text{Region Proximity (40 pts)} + \text{Date Alignment (30 pts)}$/

#### Score Calculations:
1. **Size Fit (Max 30 pts)**:
   * Compares Vessel DWT to Cargo Quantity. If Vessel DWT $\ge$ Cargo Quantity, points are awarded based on efficiency ratio:
     * Ratio $\ge 0.6 \implies$ **30 pts** (Good size fit)
     * Ratio $\ge 0.4 \implies$ **20 pts** (Acceptable size fit)
     * Ratio $< 0.4 \implies$ **10 pts** (Vessel larger than needed)
   * If Vessel DWT $<$ Cargo Quantity $\implies$ **0 pts** (Vessel too small).
2. **Region Proximity (Max 40 pts)**:
   * Maps ports to 7 global zones: `EAST_ASIA`, `SE_ASIA`, `SOUTH_ASIA`, `MIDDLE_EAST`, `EUROPE`, `AFRICA`, and `AMERICAS`.
   * **40 pts** are awarded for a perfect region match.
   * **20 pts** are awarded for adjacent regions (e.g., a vessel open in `SE_ASIA` matching cargo loading in `EAST_ASIA`).
3. **Date Alignment (Max 30 pts)**:
   * Employs a rough-date regex parser to convert shipping-specific dates (e.g. `"2nd June"`, `"Mid June"`, `"01-15 June"`) into timestamps.
   * Calculates difference in days:
     * $\le 3\text{ days} \implies$ **30 pts**
     * $\le 7\text{ days} \implies$ **20 pts**
     * $\le 14\text{ days} \implies$ **10 pts**
     * $> 14\text{ days} \implies$ **0 pts**

A match record is created if the combined compatibility score is **$\ge 40$**, alerting chartering managers via the SPA dashboard.

---

## 🚀 Installation & Setup

### Prerequisites
* Python 3.8 or higher installed on your system.

### 1. Clone & Set Up Virtual Environment
Initialize a virtual environment in the project directory:
```bash
python -m venv venv
```

Activate the virtual environment:
* **Windows (PowerShell)**:
  ```powershell
  .\venv\Scripts\Activate.ps1
  ```
* **macOS/Linux**:
  ```bash
  source venv/bin/activate
  ```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Run Database Migrations
Apply the Django database migrations to set up your tables:
```bash
python manage.py migrate
```

### 4. Start the Web Server
Launch the development server:
```bash
python manage.py runserver
```
Navigate to `http://127.0.0.1:8000/` in your browser.

> [!NOTE]  
> The background email fetcher is configured to only register and start executing on Django's primary thread worker when running the server, preventing duplicate background threads during automatic reloading.

---

## ⚙️ Configuration & Ingestion

1. **Configure settings**: Navigate to the **Settings** tab on the sidebar.
2. **IMAP Credentials**: Enter your host (e.g. `imap.gmail.com`), port (`993`), username, and password.
   > [!IMPORTANT]  
   > For Gmail accounts, you must use a **Gmail App Password** rather than your regular account password, and ensure IMAP access is enabled in your Google account settings.
3. **Save & Test**: Click **Save Settings**. Click **Fetch Now** to manually trigger the parser. The application will fetch the 20 most recent unread emails, classify them, extract vessels and cargo structures, and show a confirmation popup with the exact count of fetched shipping emails.
4. **Demo Data**: If you don't have active IMAP credentials, click **Generate Demo Data** at the bottom of the Settings page to seed the database with synthetic shipping emails, vessels, cargoes, and matches.

---

## 🔒 Security Best Practices

- **Password Masking**: The UI masks saved passwords with dots (`••••••••`) and only updates the database value if a new password is typed and submitted.
- **SSL/TLS**: Connection default to SSL/TLS (port 993) to protect email credentials in transit.
- **Local Ingest limits**: Capped at 20 unseen emails per cycle to prevent memory overload or server rate-limiting.
