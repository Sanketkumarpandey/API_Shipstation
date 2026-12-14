# ShipStation V1 (Legacy) API Web Client

A simple, polished, and secure web application UI client for the **ShipStation V1 (Legacy) API**.

Built with **Python 3.10+**, **Flask**, **Jinja2**, and **Bootstrap 5**. No frontend build step or external database is required.

---

## Features

- **Single-Time Authentication**: Authenticate once on the home page using HTTP Basic Auth (API Key & API Secret) with an editable Base URL (default: `https://ssapi.shipstation.com/`).
- **Immediate Credential Verification**: Verifies credentials on login via `GET /accounts/listtags` before establishing the session.
- **Complete API Coverage (11 Groups / 47 Operations)**:
  - **Accounts**: Account tags metadata.
  - **Carriers**: Carriers, packages, services, and add funds (with approval warning).
  - **Customers**: Customer listing, filtering, and detail views.
  - **Fulfillments**: 3PL and internal fulfillments tracking.
  - **Orders**: Create/update, bulk create, get, delete, create label, mark shipped, hold/restore, assign/unassign user, add/remove tags, and tag-filtered lists.
  - **Products**: Catalog products, detail view, and product presets/dimension updates.
  - **Shipments**: Shipment history, rate quotes, label generation, and void label.
  - **Stores**: Connected stores, store detail, store updates, deactivate/reactivate, store refresh, and marketplaces.
  - **Users**: List account users.
  - **Warehouses**: Origin and return warehouse locations, create, update, and delete.
  - **Webhooks**: List webhooks, subscribe (with event dropdown: `ORDER_NOTIFY`, `ITEM_ORDER_NOTIFY`, `SHIP_NOTIFY`, `ITEM_SHIP_NOTIFY`, `FULFILLMENT_SHIPPED`, `FULFILLMENT_REJECTED`), unsubscribe/delete by ID, and UI modification note.
- **Safety First for Write Operations**: `POST`, `PUT`, and `DELETE` operations display a safety confirmation modal showing the exact HTTP method, target URL, and JSON payload before dispatch.
- **Smart Data Visualization**:
  - **List Endpoints**: Sortable Bootstrap data tables with client-side filter and pagination details (`total`, `page`, `pages`).
  - **Detail Endpoints**: Key/value summary cards.
  - **Formatted JSON**: Collapsible syntax-highlighted JSON viewer with one-click copy button.
- **Copy as cURL**: Generate and copy ready-to-use `curl` commands for every endpoint with the API Secret securely masked (`••••••••`).
- **Rate Limit & Performance Tracking**: Displays status code, response time in milliseconds (`ms`), and rate limit usage (`X-Rate-Limit-Remaining`, `Reset`, `Limit`). Handles HTTP 429 with clear retry wait time guidance.
- **Dark & Light Mode**: Built-in toggle with persistent preference.

---

## Project Structure

```text
API_SHIPSTATION/
├── app.py                      # Flask web application, routing, session guards, and context processor
├── shipstation_client.py       # Centralized ShipStation HTTP client, auth, rate limiting, and cURL builder
├── endpoints.py                # Declarative registry of all 47 endpoints across 11 API groups
├── requirements.txt            # Python dependencies (Flask, requests)
├── README.md                   # Setup guide, credentials guide, and endpoint registry documentation
├── static/
│   ├── css/
│   │   └── custom.css          # Custom styling, method badges, sidebar, and animations
│   └── js/
│       └── main.js             # Theme toggle, live search, cURL copy, modal safety, and table sorting
└── templates/
    ├── base.html               # Base layout with sidebar, top navbar, masked key, and modals
    ├── login.html              # Single-time authentication card with credential verification
    ├── dashboard.html          # Overview dashboard with group cards and quick actions
    ├── group.html              # API Group view displaying all endpoints in that group
    └── endpoint.html           # Endpoint runner with parameter forms, safety modal, and visualizers
```

---

## Quick Start & Setup

### 1. Prerequisites
- Python 3.10 or higher.
- A valid ShipStation account (or mock server).

### 2. Create Virtual Environment & Install Dependencies

```bash
# Clone or navigate to the repository directory
cd /path/to/API_SHIPSTATION

# Create a virtual environment
python3 -m venv .venv

# Activate the virtual environment
# On Linux/macOS:
source .venv/bin/activate
# On Windows:
# .venv\Scripts\activate

# Install required dependencies
pip install -r requirements.txt
```

### 3. Run the Application

```bash
flask run --port=5000
```
Or directly with Python:
```bash
python3 app.py
```

Open your browser and navigate to:
```
http://127.0.0.1:5000
```

---

## How to Get Your ShipStation API Key and Secret

1. Log into your [ShipStation Account](https://shipstation.com).
2. Click the **Settings icon (gear)** in the top right corner.
3. In the left navigation menu, navigate to **Account > API Settings**.
4. If you have not generated keys yet, click **Generate New API Keys**.
5. Copy your **API Key** and **API Secret**.
6. Enter them into the UI client login form. The default Base URL is `https://ssapi.shipstation.com/`.

> **Security Note:** Your credentials are stored strictly in the server-side encrypted Flask session cookie. They are never written to disk, never printed in application logs, never stored in browser `localStorage`, and never exposed in client HTML.

---

## How to Add a New Endpoint to the Registry

The sidebar, forms, parameters, and tables are **100% data-driven** from the registry in `endpoints.py`. To add or modify an endpoint, simply add an entry to the `ENDPOINTS_DATA` list in `endpoints.py`:

```python
{
    "id": "my_new_endpoint",                  # Unique identifier
    "group": "orders",                        # One of the 11 groups (e.g. orders, shipments, etc.)
    "group_title": "Orders",                  # Display title of group
    "name": "Custom Order Action",            # Human-readable title
    "method": "POST",                         # GET, POST, PUT, DELETE, PATCH
    "path": "/orders/customaction",           # Path with optional {params}
    "description": "Performs a custom action on an order.",
    "path_params": [                          # Path parameters (optional)
        {
            "name": "orderId",
            "type": "integer",
            "required": True,
            "description": "The ID of the order",
            "example": "123456",
            "enum": []
        }
    ],
    "query_params": [                         # Query parameters (optional)
        {
            "name": "notify",
            "type": "boolean",
            "required": False,
            "description": "Whether to notify the customer",
            "example": "true",
            "enum": ["true", "false"]
        }
    ],
    "sample_body": json.dumps({               # Sample JSON payload (for write operations)
        "action": "refresh",
        "priority": 1
    }, indent=2),
    "is_write": True,                         # True triggers safety confirmation modal
    "is_list": False,                         # True renders interactive sortable table
    "warning": None,                          # Optional approval/danger warning message
    "note": None                              # Optional informative note
}
```

Once added, the new endpoint will **automatically** appear in the left sidebar, group page, live search filter, and parameter form generator.

---

## Source of Truth

- Derived directly from the official **ShipStation V1 (Legacy) OpenAPI 3.1.0 Specification**:
  `https://docs.shipstation.com/apis/shipstation-v1/openapi`
- Base URL: `https://ssapi.shipstation.com`
