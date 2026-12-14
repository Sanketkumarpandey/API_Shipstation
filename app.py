"""
app.py - Flask web application for ShipStation V1 (Legacy) API UI Client.
Single-time authentication, auto-generated forms, table/detail visualizers,
safety confirmation modals, and rate-limit tracking.
"""

import os
import json
from typing import Optional, Dict, Any
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify,
)

import endpoints
from shipstation_client import ShipStationClient

app = Flask(__name__)
# Secret key for server-side cookie session encryption
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "shipstation-v1-client-secret-key-39f82d1a0e")


def get_client() -> Optional[ShipStationClient]:
    """Retrieve an authenticated ShipStationClient from session, if credentials exist."""
    api_key = session.get("api_key")
    api_secret = session.get("api_secret")
    base_url = session.get("base_url")
    if api_key and api_secret:
        return ShipStationClient(api_key=api_key, api_secret=api_secret, base_url=base_url)
    return None


@app.context_processor
def inject_globals() -> Dict[str, Any]:
    """Provide common context data to all Jinja templates."""
    client = get_client()
    return {
        "groups": endpoints.get_groups_list(),
        "all_endpoints": endpoints.ALL_ENDPOINTS,
        "is_authenticated": client is not None,
        "masked_api_key": client.masked_key if client else None,
        "connected_base_url": session.get("base_url", ShipStationClient.DEFAULT_BASE_URL),
        "webhook_events": endpoints.WEBHOOK_EVENTS,
    }


@app.before_request
def require_authentication():
    """Redirect unauthenticated users to the login / authentication page."""
    allowed_routes = ["login", "static"]
    if request.endpoint in allowed_routes:
        return None

    if not get_client():
        return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authentication page: verify credentials once and save in session."""
    if request.method == "POST":
        api_key = request.form.get("api_key", "").strip()
        api_secret = request.form.get("api_secret", "").strip()
        base_url = request.form.get("base_url", "").strip() or ShipStationClient.DEFAULT_BASE_URL

        if not api_key or not api_secret:
            flash("Please enter both API Key and API Secret.", "danger")
            return render_template("login.html", prefill_base_url=base_url, prefill_api_key=api_key)

        # Verify credentials against ShipStation API
        temp_client = ShipStationClient(api_key, api_secret, base_url)
        success, message, _ = temp_client.verify_credentials()

        if success:
            session["api_key"] = api_key
            session["api_secret"] = api_secret
            session["base_url"] = base_url
            flash(message, "success")
            return redirect(url_for("dashboard"))
        else:
            flash(message, "danger")
            return render_template(
                "login.html",
                prefill_base_url=base_url,
                prefill_api_key=api_key,
            )

    # If already logged in, redirect to dashboard
    if get_client():
        return redirect(url_for("dashboard"))

    return render_template("login.html", prefill_base_url=ShipStationClient.DEFAULT_BASE_URL)


@app.route("/logout")
def logout():
    """Clear session credentials and return to login."""
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("login"))


@app.route("/")
def index():
    """Redirect home to dashboard if authenticated, or login."""
    return redirect(url_for("dashboard"))


@app.route("/dashboard")
def dashboard():
    """Overview dashboard showing all 11 API groups and quick links."""
    client = get_client()
    return render_template("dashboard.html", client=client)


@app.route("/group/<group_key>")
def group_view(group_key: str):
    """View all operations belonging to a specific API group."""
    groups_list = endpoints.get_groups_list()
    current_group = next((g for g in groups_list if g["key"] == group_key), None)
    if not current_group:
        flash(f"API Group '{group_key}' not found.", "warning")
        return redirect(url_for("dashboard"))

    return render_template("group.html", group=current_group)


@app.route("/endpoint/<endpoint_id>", methods=["GET", "POST"])
def endpoint_view(endpoint_id: str):
    """View and execute a specific ShipStation V1 endpoint."""
    endpoint_def = endpoints.get_endpoint_by_id(endpoint_id)
    if not endpoint_def:
        flash(f"Endpoint '{endpoint_id}' was not found.", "warning")
        return redirect(url_for("dashboard"))

    client = get_client()
    result = None
    submitted_path_params = {}
    submitted_query_params = {}
    submitted_body = endpoint_def.sample_body or ""

    if request.method == "POST":
        # Extract path parameters
        for p in endpoint_def.path_params:
            val = request.form.get(f"path_{p.name}", "").strip()
            submitted_path_params[p.name] = val

        # Extract query parameters
        for q in endpoint_def.query_params:
            val = request.form.get(f"query_{q.name}", "").strip()
            if val != "":
                submitted_query_params[q.name] = val

        # Extract JSON request body if applicable
        if endpoint_def.is_write:
            submitted_body = request.form.get("json_body", "").strip()

        # Execute API call via ShipStationClient
        result = client.execute_request(
            method=endpoint_def.method,
            path=endpoint_def.path,
            path_params=submitted_path_params,
            query_params=submitted_query_params,
            json_body=submitted_body if submitted_body else None,
        )

    # Generate initial cURL command for preview
    curl_preview = client.generate_curl_command(
        method=endpoint_def.method,
        path=endpoint_def.path,
        path_params=submitted_path_params,
        query_params=submitted_query_params,
        json_body=submitted_body if endpoint_def.is_write and submitted_body else None,
        mask_secret=True,
    )

    # Determine if response data contains a list for table rendering
    table_items = None
    table_pagination = None
    detail_item = None

    if result and result.get("data") is not None:
        data = result["data"]
        if isinstance(data, list):
            table_items = data
        elif isinstance(data, dict):
            # Check for paginated lists: { "orders": [...], "total": ..., "page": ... }
            list_keys = ["orders", "shipments", "customers", "products", "fulfillments", "stores", "warehouses", "webhooks", "users"]
            found_list = None
            for lk in list_keys:
                if lk in data and isinstance(data[lk], list):
                    found_list = data[lk]
                    break
            
            if found_list is not None:
                table_items = found_list
                table_pagination = {
                    "total": data.get("total"),
                    "page": data.get("page"),
                    "pages": data.get("pages"),
                }
            else:
                detail_item = data

    return render_template(
        "endpoint.html",
        endpoint=endpoint_def,
        result=result,
        curl_preview=curl_preview,
        submitted_path_params=submitted_path_params,
        submitted_query_params=submitted_query_params,
        submitted_body=submitted_body,
        table_items=table_items,
        table_pagination=table_pagination,
        detail_item=detail_item,
    )


@app.route("/api/generate-curl", methods=["POST"])
def generate_curl_api():
    """AJAX helper to dynamically generate cURL commands for form inputs."""
    client = get_client()
    if not client:
        return jsonify({"error": "Unauthorized"}), 401

    payload = request.get_json() or {}
    method = payload.get("method", "GET")
    path = payload.get("path", "")
    path_params = payload.get("path_params", {})
    query_params = payload.get("query_params", {})
    json_body = payload.get("json_body")

    curl = client.generate_curl_command(
        method=method,
        path=path,
        path_params=path_params,
        query_params=query_params,
        json_body=json_body,
        mask_secret=True,
    )
    return jsonify({"curl": curl})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
