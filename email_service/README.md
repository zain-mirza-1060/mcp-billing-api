# Email System Integration

This directory contains the SendGrid email integration system for the MCP Subscription Backend.

## Architecture

The email system follows a layered architecture:

```
EmailManager (Public API)
    ↓
UserVerificationEmailService / InvoiceEmailService (Business Logic - in /app/services)
    ↓
EmailClient (SendGrid Wrapper)
    ↓
EmailConfig (Configuration Management)
```

## Files Overview

- `email_config.py` - Configuration management using repository patterns
- `email_client.py` - SendGrid API wrapper with PDF attachment support
- `email_manager.py` - High-level interface with background task execution
- `/app/services/user_verification_email_service.py` - User verification and welcome emails
- `/app/services/invoice_email_service.py` - Invoice, payment confirmation, and renewal emails

## Configuration

### Environment Variables

```bash
# SendGrid Configuration
SENDGRID_API_KEY=SG.your_actual_api_key_here

# Email Settings
SENDER_EMAIL=noreply@cuddlynest.com
SENDER_NAME=CuddlyNest
MONITORING_EMAIL=monitoring@cuddlynest.com

# Template IDs (from SendGrid dashboard)
TEMPLATE_ID_USER_VERIFICATION=d-xxxxxxxxxxxxxxxxxxxxxx
TEMPLATE_ID_INVOICE=d-yyyyyyyyyyyyyyyyyyyy
```

### Parameter Store Integration

- `SENDGRID_API_KEY` - Fetched from Parameter Store in non-local environments
- Template IDs will be added to Parameter Store configuration

## Usage Examples

### User Verification Emails

```python
from email_service.email_manager import EmailManager

email_manager = EmailManager()

# Send verification email (background)
email_manager.send_verification_email(
    user_email="user@example.com",
    user_name="John Doe",
    verification_token="abc123",
    verification_url="https://cuddlynest.com/verify?token=abc123"
)

# Send welcome email (background)
email_manager.send_welcome_email(
    user_email="user@example.com",
    user_name="John Doe"
)
```

### Invoice Emails

```python
# Send invoice email with PDF attachment
invoice_data = {
    "invoice_number": "INV-2024-001",
    "amount": 2999,  # $29.99 in cents
    "currency": "USD",
    "plan_name": "Pro Plan",
    "billing_period": "Monthly"
}

email_manager.send_invoice_email(
    user_email="customer@example.com",
    user_name="Customer Name",
    invoice_data=invoice_data,
    invoice_html="<html><body>Invoice content</body></html>"
)

# Send payment confirmation
payment_data = {
    "amount": 2999,
    "transaction_id": "txn_123456789",
    "payment_method": "Credit Card"
}

email_manager.send_payment_confirmation_email(
    user_email="customer@example.com",
    user_name="Customer Name",
    payment_data=payment_data
)
```

### Synchronous Usage (for testing)

```python
# For testing or when you need immediate results
result = await email_manager.send_verification_email_sync(
    user_email="test@example.com",
    user_name="Test User",
    verification_token="test123"
)

print(f"Email sent: {result['success']}")
```

## Integration with Existing Services

### User Registration Integration

```python
from email_service.email_manager import EmailManager

email_manager = EmailManager()

def handle_user_registration(user_data):
    # ... existing user registration logic ...
    
    # Send verification email
    email_manager.send_verification_email(
        user_email=user_data["email"],
        user_name=user_data["name"],
        verification_token=user_data["verification_token"]
    )
    
    return {"success": True, "message": "User registered. Check email for verification."}
```

### Subscription Integration

```python
def handle_subscription_start(subscription_data):
    # ... existing subscription logic ...
    
    # Send invoice email
    email_manager.send_invoice_email(
        user_email=subscription_data["user_email"],
        user_name=subscription_data["user_name"],
        invoice_data=subscription_data["invoice_data"],
        invoice_html=subscription_data.get("invoice_html")
    )
    
    return {"success": True, "message": "Subscription started. Invoice sent."}
```

### Payment Webhook Integration

```python
def handle_payment_webhook(webhook_data):
    # ... existing payment processing logic ...
    
    # Send payment confirmation email
    email_manager.send_payment_confirmation_email(
        user_email=webhook_data["user_email"],
        user_name=webhook_data["user_name"],
        payment_data=webhook_data
    )
    
    return {"success": True, "message": "Payment processed. Confirmation sent."}
```

## Testing

### Basic Configuration Test

```python
from email_service.email_manager import EmailManager

email_manager = EmailManager()

# Check configuration status
config_status = email_manager.get_config_status()
print(f"Email configuration: {config_status}")

# Check if system is ready
is_ready = email_manager.is_configured()
print(f"Email system ready: {is_ready}")
```

### Send Test Email

```python
import asyncio

async def test_email():
    email_manager = EmailManager()
    
    result = await email_manager.send_verification_email_sync(
        user_email="test@example.com",
        user_name="Test User",
        verification_token="test123"
    )
    
    print(f"Test email result: {result}")

# Run test
asyncio.run(test_email())
```

## Features

- Async email sending
- Background task execution (non-blocking)
- PDF attachments (from URL or HTML)
- Monitoring email copies (production only)
- Environment-based configuration
- Parameter Store integration
- Retry logic and error handling
- Structured logging
- Template-based emails with dynamic data

## SendGrid Template Setup

1. Login to SendGrid Dashboard: https://app.sendgrid.com/
2. Navigate to: Email API → Dynamic Templates
3. Create New Template: Click "Create a Dynamic Template"
4. Add Version: Design your email using the drag-and-drop editor
5. Use Variables: Reference your template data with `{{variable_name}}`
6. Copy Template ID: Format: `d-xxxxxxxxxxxxxxxxxxxxxx`
7. Update Parameter Store: Add template ID to your configuration

### Template Variables

#### User Verification Template
- `{{user_name}}` - User's display name
- `{{user_email}}` - User's email address
- `{{verification_token}}` - Verification token
- `{{verification_url}}` - Complete verification URL
- `{{company_name}}` - Company name (CuddlyNest)
- `{{support_email}}` - Support email address

#### Invoice Template
- `{{user_name}}` - Customer name
- `{{invoice_number}}` - Invoice number
- `{{invoice_date}}` - Invoice date
- `{{amount}}` - Invoice amount
- `{{currency}}` - Currency code
- `{{plan_name}}` - Subscription plan name
- `{{billing_period}}` - Billing period
- `{{payment_method}}` - Payment method used
- `{{dashboard_url}}` - Link to customer dashboard

## Error Handling

The email system includes comprehensive error handling:

- Configuration validation
- SendGrid API error handling
- PDF generation error handling
- Background task error logging
- Graceful degradation (emails don't break main application flow)

## Monitoring

- All email operations are logged with structured logging
- Monitoring copies are sent in production environments
- Configuration status can be checked via `get_config_status()`
- Service status available via `get_service_status()`

## Dependencies

The email system requires:

- `sendgrid` - SendGrid Python SDK
- `playwright` - For PDF generation (optional)

Add to requirements.txt:
```
sendgrid>=6.12.3
playwright>=1.40.0
```
