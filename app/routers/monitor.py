"""
Monitoring Router
Provides a web interface to monitor all incoming events/requests
"""

from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import HTMLResponse
from app.services.event_logger import get_event_logger
from app.services.transaction_log_db import get_transaction_log_db
import httpx
import json

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def monitor_page():
    """
    Monitoring dashboard - shows all incoming events in real-time
    """
    html_content = """
    <!DOCTYPE html>
    <html lang="nl">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Claudine Server Monitor</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            body {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: #333;
                padding: 20px;
                min-height: 100vh;
            }
            .container {
                max-width: 1400px;
                margin: 0 auto;
            }
            header {
                background: white;
                padding: 20px 30px;
                border-radius: 10px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                margin-bottom: 20px;
                display: flex;
                justify-content: space-between;
                align-items: center;
            }
            h1 {
                color: #667eea;
                font-size: 28px;
            }
            .stats {
                display: flex;
                gap: 20px;
                font-size: 14px;
            }
            .stat {
                text-align: center;
            }
            .stat-value {
                font-size: 24px;
                font-weight: bold;
                color: #667eea;
            }
            .stat-label {
                color: #666;
                font-size: 12px;
            }
            .controls {
                background: white;
                padding: 15px 30px;
                border-radius: 10px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                margin-bottom: 20px;
                display: flex;
                gap: 10px;
                align-items: center;
            }
            button {
                background: #667eea;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 5px;
                cursor: pointer;
                font-size: 14px;
                font-weight: 600;
                transition: background 0.2s;
            }
            button:hover {
                background: #5568d3;
            }
            button:active {
                transform: scale(0.98);
            }
            button:disabled {
                opacity: 0.5;
                cursor: not-allowed;
            }
            .retry-button {
                background: #f59e0b;
                padding: 6px 12px;
                font-size: 12px;
                margin-left: 10px;
            }
            .retry-button:hover {
                background: #d97706;
            }
            .retry-status-badge {
                padding: 4px 12px;
                border-radius: 12px;
                font-size: 11px;
                font-weight: 600;
                margin-left: 10px;
            }
            .retry-status-success {
                background: #d1fae5;
                color: #065f46;
            }
            .retry-status-failed {
                background: #fef3c7;
                color: #92400e;
            }
            .retry-status-not-recoverable {
                background: #fee2e2;
                color: #991b1b;
            }
            .auto-refresh {
                display: flex;
                align-items: center;
                gap: 8px;
                margin-left: auto;
                color: #666;
                font-size: 14px;
            }
            .auto-refresh.active {
                color: #4ade80;
                font-weight: 600;
            }
            .events-container {
                background: white;
                border-radius: 10px;
                box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                overflow: hidden;
            }
            .event {
                padding: 20px 30px;
                border-bottom: 1px solid #e5e7eb;
                transition: background 0.2s;
            }
            .event:hover {
                background: #f9fafb;
            }
            .event:last-child {
                border-bottom: none;
            }
            .event-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 10px;
            }
            .event-type {
                font-weight: 600;
                font-size: 16px;
            }
            .event-time {
                color: #6b7280;
                font-size: 14px;
            }
            .event-meta {
                display: flex;
                gap: 15px;
                margin-bottom: 10px;
                flex-wrap: wrap;
            }
            .meta-item {
                display: flex;
                align-items: center;
                gap: 5px;
                font-size: 13px;
                color: #6b7280;
            }
            .status-badge {
                padding: 4px 12px;
                border-radius: 12px;
                font-size: 12px;
                font-weight: 600;
            }
            .status-success {
                background: #d1fae5;
                color: #065f46;
            }
            .status-error {
                background: #fee2e2;
                color: #991b1b;
            }
            .method-badge {
                padding: 4px 8px;
                border-radius: 4px;
                font-size: 11px;
                font-weight: 700;
                color: white;
            }
            .method-POST { background: #3b82f6; }
            .method-GET { background: #10b981; }
            .method-PUT { background: #f59e0b; }
            .method-DELETE { background: #ef4444; }
            .event-details {
                margin-top: 10px;
            }
            .detail-section {
                margin-bottom: 10px;
            }
            .detail-title {
                font-weight: 600;
                color: #374151;
                font-size: 13px;
                margin-bottom: 5px;
            }
            .detail-content {
                background: #f3f4f6;
                padding: 10px;
                border-radius: 5px;
                font-family: 'Courier New', monospace;
                font-size: 12px;
                overflow-x: auto;
                max-height: 200px;
                overflow-y: auto;
            }
            .empty-state {
                padding: 60px 20px;
                text-align: center;
                color: #9ca3af;
            }
            .empty-state-icon {
                font-size: 64px;
                margin-bottom: 20px;
            }
            @keyframes pulse {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.5; }
            }
            .pulse {
                animation: pulse 2s ease-in-out infinite;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <header>
                <h1>📊 Claudine Server Monitor</h1>
                <div class="stats">
                    <div class="stat">
                        <div class="stat-value" id="total-events">0</div>
                        <div class="stat-label">Total Events</div>
                    </div>
                    <div class="stat">
                        <div class="stat-value" id="success-count" style="color: #10b981;">0</div>
                        <div class="stat-label">Success</div>
                    </div>
                    <div class="stat">
                        <div class="stat-value" id="error-count" style="color: #ef4444;">0</div>
                        <div class="stat-label">Errors</div>
                    </div>
                </div>
            </header>

            <div class="controls">
                <button onclick="refreshNow()">🔄 Refresh Nu</button>
                <button onclick="clearEvents()">🗑️ Clear All</button>
                <button onclick="clearNotRecoverable()" style="background: #ef4444;">🧹 Clear Not Recoverable</button>
                <button onclick="retryAllFailed()" style="background: #f59e0b;">🔁 Retry All Failed</button>
                <div class="auto-refresh active" id="auto-refresh-indicator">
                    <span class="pulse">●</span>
                    <span>Auto-refresh: ON (5s)</span>
                </div>
            </div>

            <div class="events-container" id="events-container">
                <div class="empty-state">
                    <div class="empty-state-icon">📭</div>
                    <p>Geen events gevonden. Wachten op requests...</p>
                </div>
            </div>
        </div>

        <script>
            let autoRefreshInterval;

            // Start auto-refresh
            function startAutoRefresh() {
                autoRefreshInterval = setInterval(refreshEvents, 5000);
            }

            // Refresh events from API
            async function refreshEvents() {
                try {
                    const response = await fetch('/monitor/events');
                    const events = await response.json();

                    displayEvents(events);
                    updateStats(events);
                } catch (error) {
                    console.error('Failed to fetch events:', error);
                }
            }

            // Refresh now (manual)
            function refreshNow() {
                refreshEvents();
            }

            // Display events in the UI
            function displayEvents(events) {
                const container = document.getElementById('events-container');

                if (!events || events.length === 0) {
                    container.innerHTML = `
                        <div class="empty-state">
                            <div class="empty-state-icon">📭</div>
                            <p>Geen events gevonden. Wachten op requests...</p>
                        </div>
                    `;
                    return;
                }

                container.innerHTML = events.map(event => `
                    <div class="event">
                        <div class="event-header">
                            <div class="event-type">${event.event_type}</div>
                            <div style="display: flex; align-items: center; gap: 10px;">
                                <div class="event-time">${event.date} ${event.time}</div>
                                ${event.event_type.startsWith('🔁 Retry:') ? `
                                    <span class="retry-status-badge" style="background: #e0e7ff; color: #3730a3;">📋 Retry Attempt</span>
                                ` : event.retry_status === 'retried_successfully' ? `
                                    <span class="retry-status-badge retry-status-success">✅ Successfully Retried</span>
                                ` : event.retry_status === 'not_recoverable' ? `
                                    <span class="retry-status-badge retry-status-not-recoverable">🚫 Not Recoverable</span>
                                ` : event.retry_status === 'retried_failed' ? `
                                    <span class="retry-status-badge retry-status-failed">⚠️ Retry Failed</span>
                                    <button class="retry-button" onclick="retryRequest(${event.id})">🔁 Retry Again</button>
                                ` : (!event.success || (event.status_code && event.status_code >= 400)) ? `
                                    <button class="retry-button" onclick="retryRequest(${event.id})">🔁 Retry</button>
                                ` : ''}
                            </div>
                        </div>
                        <div class="event-meta">
                            <div class="meta-item">
                                <span class="method-badge method-${event.method}">${event.method}</span>
                            </div>
                            <div class="meta-item">
                                <strong>Path:</strong> ${event.path}
                            </div>
                            <div class="meta-item">
                                <span class="status-badge ${event.success ? 'status-success' : 'status-error'}">
                                    ${event.status_code ? `${event.status_code} ${event.success ? 'Success' : 'Error'}` : 'Pending'}
                                </span>
                            </div>
                        </div>
                        ${event.payload && Object.keys(event.payload).length > 0 ? `
                            <div class="event-details">
                                <div class="detail-section">
                                    <div class="detail-title">📤 Request Payload:</div>
                                    <div class="detail-content">${JSON.stringify(event.payload, null, 2)}</div>
                                </div>
                            </div>
                        ` : ''}
                        ${event.response_body ? `
                            <div class="event-details">
                                <div class="detail-section">
                                    <div class="detail-title">📥 Response Body:</div>
                                    <div class="detail-content">${JSON.stringify(event.response_body, null, 2)}</div>
                                </div>
                            </div>
                        ` : ''}
                        ${event.error ? `
                            <div class="event-details">
                                <div class="detail-section">
                                    <div class="detail-title">❌ Error:</div>
                                    <div class="detail-content" style="color: #dc2626;">${event.error}</div>
                                </div>
                            </div>
                        ` : ''}
                    </div>
                `).join('');
            }

            // Update statistics
            function updateStats(events) {
                const total = events.length;
                const success = events.filter(e => e.success).length;
                const errors = events.filter(e => !e.success && e.status_code).length;

                document.getElementById('total-events').textContent = total;
                document.getElementById('success-count').textContent = success;
                document.getElementById('error-count').textContent = errors;
            }

            // Clear all events
            async function clearEvents() {
                if (!confirm('Weet je zeker dat je alle events wilt verwijderen?')) {
                    return;
                }

                try {
                    await fetch('/monitor/events', { method: 'DELETE' });
                    refreshEvents();
                } catch (error) {
                    console.error('Failed to clear events:', error);
                    alert('Fout bij het verwijderen van events');
                }
            }

            // Retry a single request
            async function retryRequest(logId) {
                if (!confirm(`Wil je request ${logId} opnieuw uitvoeren?`)) {
                    return;
                }

                try {
                    const response = await fetch(`/monitor/retry/${logId}`, { method: 'POST' });
                    const result = await response.json();

                    if (result.success) {
                        alert(`✅ Request succesvol opnieuw uitgevoerd!\n\nStatus: ${result.result.status_code}\nSucces: ${result.result.success}`);
                        refreshEvents();
                    } else {
                        alert(`❌ Retry mislukt: ${result.message}`);
                    }
                } catch (error) {
                    console.error('Failed to retry request:', error);
                    alert('Fout bij het opnieuw uitvoeren van de request');
                }
            }

            // Retry all failed requests
            async function retryAllFailed() {
                if (!confirm('Wil je alle mislukte requests opnieuw uitvoeren?')) {
                    return;
                }

                try {
                    const response = await fetch('/monitor/retry-all', { method: 'POST' });
                    const result = await response.json();

                    if (result.success) {
                        if (result.retried === 0) {
                            alert('ℹ️ Geen mislukte requests gevonden om opnieuw uit te voeren.');
                        } else {
                            alert(`✅ Retry compleet!\n\nTotaal geprobeerd: ${result.retried}\nSuccesvol: ${result.succeeded}\nMislukt: ${result.retried - result.succeeded}`);
                        }
                        refreshEvents();
                    } else {
                        alert(`❌ Retry mislukt: ${result.message}`);
                    }
                } catch (error) {
                    console.error('Failed to retry all requests:', error);
                    alert('Fout bij het opnieuw uitvoeren van alle requests');
                }
            }

            // Clear all not recoverable entries
            async function clearNotRecoverable() {
                if (!confirm('Wil je alle niet-herstelbare entries en hun retry pogingen verwijderen?\\n\\nDit verwijdert:\\n• Not recoverable entries (404, 400, etc.)\\n• Hun retry attempts\\n• Cascading retries')) {
                    return;
                }

                try {
                    const response = await fetch('/monitor/events/not-recoverable', { method: 'DELETE' });
                    const result = await response.json();

                    if (result.success) {
                        if (result.deleted === 0) {
                            alert('ℹ️ Geen niet-herstelbare entries gevonden om te verwijderen.');
                        } else {
                            const breakdown = result.breakdown;
                            alert(`✅ Cleanup compleet!\n\nVerwijderd: ${result.deleted} entries\n\n` +
                                  `📊 Details:\n` +
                                  `• Not recoverable: ${breakdown.not_recoverable}\n` +
                                  `• Retry attempts: ${breakdown.retry_attempts}\n` +
                                  `• Cascading retries: ${breakdown.cascading_retries}`);
                        }
                        refreshEvents();
                    } else {
                        alert(`❌ Cleanup mislukt: ${result.message}`);
                    }
                } catch (error) {
                    console.error('Failed to clear not recoverable entries:', error);
                    alert('Fout bij het verwijderen van niet-herstelbare entries');
                }
            }

            // Initialize
            refreshEvents();
            startAutoRefresh();
        </script>
    </body>
    </html>
    """
    return html_content


@router.get("/events")
async def get_events():
    """
    Get all logged events as JSON (from database with IDs for retry functionality)
    """
    db = get_transaction_log_db()
    return db.get_logs(limit=100)


@router.delete("/events")
async def clear_events():
    """
    Clear all logged events
    """
    logger = get_event_logger()
    logger.clear_events()
    return {"success": True, "message": "Events cleared"}


@router.delete("/events/not-recoverable")
async def clear_not_recoverable():
    """
    Clear all not_recoverable entries and their associated retry attempts
    This cleans up entries that have been retried multiple times but won't succeed
    """
    db = get_transaction_log_db()

    # Get all logs
    all_logs = db.get_logs(limit=1000)

    # Find all not_recoverable entries
    not_recoverable_ids = [
        log['id'] for log in all_logs
        if log.get('retry_status') == 'not_recoverable'
    ]

    # Find all retry attempts linked to not_recoverable entries
    retry_attempt_ids = [
        log['id'] for log in all_logs
        if log.get('event_type', '').startswith('🔁 Retry:')
        and any(f"Original ID: {nr_id}" in log['event_type'] for nr_id in not_recoverable_ids)
    ]

    # Also find cascading retry attempts (nested retries)
    cascading_retry_ids = [
        log['id'] for log in all_logs
        if '🔁 Retry: 🔁 Retry:' in log.get('event_type', '')
    ]

    # Combine all IDs to delete
    ids_to_delete = list(set(not_recoverable_ids + retry_attempt_ids + cascading_retry_ids))

    if not ids_to_delete:
        return {
            "success": True,
            "message": "No not_recoverable entries to clear",
            "deleted": 0
        }

    # Delete all identified entries
    deleted_count = db.delete_logs_by_ids(ids_to_delete)

    return {
        "success": True,
        "message": f"Cleared {deleted_count} not_recoverable entries and their retry attempts",
        "deleted": deleted_count,
        "breakdown": {
            "not_recoverable": len(not_recoverable_ids),
            "retry_attempts": len(retry_attempt_ids),
            "cascading_retries": len(cascading_retry_ids)
        }
    }


@router.post("/retry/{log_id}")
async def retry_request(log_id: int):
    """
    Retry a single failed request by log ID
    """
    db = get_transaction_log_db()

    # Get the log entry
    logs = db.get_logs(limit=1000)  # Get enough logs to find the one we need
    log_entry = None
    for log in logs:
        if log.get('id') == log_id:
            log_entry = log
            break

    if not log_entry:
        raise HTTPException(status_code=404, detail="Log entry not found")

    # Prevent retrying retry entries - should only retry original requests
    if log_entry.get('event_type', '').startswith('🔁 Retry:'):
        raise HTTPException(
            status_code=400,
            detail="Cannot retry a retry entry. Please retry the original request instead."
        )

    # Execute the retry
    try:
        result = await execute_retry(log_entry)
        return {
            "success": True,
            "message": f"Request retried successfully",
            "log_id": log_id,
            "result": result
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"Retry failed: {str(e)}",
            "log_id": log_id,
            "error": str(e)
        }


@router.post("/retry-all")
async def retry_all_failed():
    """
    Retry all failed requests (success = False or status_code >= 400)
    Skips requests that are marked as not_recoverable or already successfully retried
    """
    db = get_transaction_log_db()

    # Get all failed requests that are worth retrying
    all_logs = db.get_logs(limit=1000)
    failed_logs = [
        log for log in all_logs
        if (not log.get('success') or (log.get('status_code') and log.get('status_code') >= 400))
        and log.get('retry_status') not in ['retried_successfully', 'not_recoverable']
        and not log.get('event_type', '').startswith('🔁 Retry:')  # Don't retry retry entries
    ]

    if not failed_logs:
        return {
            "success": True,
            "message": "No failed requests to retry",
            "retried": 0,
            "results": []
        }

    # Retry all failed requests
    results = []
    success_count = 0

    for log_entry in failed_logs:
        try:
            result = await execute_retry(log_entry)
            results.append({
                "log_id": log_entry.get('id'),
                "success": True,
                "result": result
            })
            success_count += 1
        except Exception as e:
            results.append({
                "log_id": log_entry.get('id'),
                "success": False,
                "error": str(e)
            })

    return {
        "success": True,
        "message": f"Retried {len(failed_logs)} requests, {success_count} succeeded",
        "retried": len(failed_logs),
        "succeeded": success_count,
        "results": results
    }


def is_error_recoverable(status_code: int, error_msg: str = None, retry_count: int = 0) -> bool:
    """
    Determine if an error is potentially recoverable and worth retrying

    Args:
        status_code: HTTP status code from the failed request
        error_msg: Error message (optional)
        retry_count: Number of times already retried (0 = first attempt)

    Returns:
        True if retry might help, False if error is permanent
    """
    # After 1 failed retry, most errors are not worth retrying again
    if retry_count >= 1:
        # Only retry again if it's a temporary server issue
        return status_code in [502, 503, 504, 429]  # Bad Gateway, Service Unavailable, Gateway Timeout, Rate Limited

    # Recoverable errors (potentially temporary)
    recoverable_codes = {
        401,  # Unauthorized - might be fixed by re-authentication
        403,  # Forbidden - permissions might have been updated
        408,  # Request Timeout - temporary network issue
        429,  # Too Many Requests - rate limiting, wait and retry
        500,  # Internal Server Error - temporary server issue
        502,  # Bad Gateway - upstream server issue
        503,  # Service Unavailable - server temporarily down
        504,  # Gateway Timeout - upstream timeout
    }

    # Non-recoverable errors (permanent/client issues)
    non_recoverable_codes = {
        400,  # Bad Request - payload is wrong
        404,  # Not Found - endpoint doesn't exist
        405,  # Method Not Allowed - wrong HTTP method
        406,  # Not Acceptable
        409,  # Conflict - resource already exists
        410,  # Gone - resource permanently deleted
        415,  # Unsupported Media Type
        422,  # Unprocessable Entity - validation error
    }

    # Check if explicitly non-recoverable
    if status_code in non_recoverable_codes:
        return False

    # Check if potentially recoverable
    if status_code in recoverable_codes:
        return True

    # Unknown status codes - be conservative, allow one retry
    return True


async def execute_retry(log_entry: dict):
    """
    Execute a retry of a logged request

    Args:
        log_entry: The log entry containing request details

    Returns:
        Response from the retried request
    """
    from datetime import datetime

    method = log_entry.get('method', 'GET')
    path = log_entry.get('path', '')
    payload = log_entry.get('payload', {})
    original_log_id = log_entry.get('id')
    original_event_type = log_entry.get('event_type', 'Unknown')

    # Build the full URL (use localhost:8000 since we're retrying on same server)
    base_url = "http://localhost:8000"
    url = f"{base_url}{path}"

    # Execute the request
    response_body = None
    error_msg = None
    status_code = None

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            if method == 'POST':
                response = await client.post(url, json=payload)
            elif method == 'GET':
                response = await client.get(url, params=payload)
            elif method == 'PUT':
                response = await client.put(url, json=payload)
            elif method == 'DELETE':
                response = await client.delete(url, json=payload)
            elif method == 'PATCH':
                response = await client.patch(url, json=payload)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

            status_code = response.status_code
            response_body = response.json() if response.text else {}

    except Exception as e:
        error_msg = str(e)
        status_code = 500

    # Log the retry attempt as a new transaction
    db = get_transaction_log_db()
    retry_log_id = db.insert_log(
        timestamp=datetime.now(),
        event_type=f"🔁 Retry: {original_event_type} (Original ID: {original_log_id})",
        method=method,
        path=path,
        payload=payload,
        status_code=status_code,
        response_body=response_body,
        error=error_msg
    )

    # Update the original log entry with retry status
    if 200 <= status_code < 300:
        # Successful retry
        db.update_retry_status(
            log_id=original_log_id,
            retry_status='retried_successfully',
            retried_by_log_id=retry_log_id
        )
    else:
        # Failed retry - check if worth retrying again
        original_retry_status = log_entry.get('retry_status')
        retry_count = 1 if original_retry_status == 'retried_failed' else 0

        if is_error_recoverable(status_code, error_msg, retry_count):
            # Still potentially recoverable
            db.update_retry_status(
                log_id=original_log_id,
                retry_status='retried_failed',
                retried_by_log_id=retry_log_id
            )
        else:
            # Not recoverable - don't bother retrying again
            db.update_retry_status(
                log_id=original_log_id,
                retry_status='not_recoverable',
                retried_by_log_id=retry_log_id
            )

    if error_msg:
        raise Exception(error_msg)

    # Return response details
    return {
        "status_code": status_code,
        "body": response_body,
        "success": 200 <= status_code < 300
    }
