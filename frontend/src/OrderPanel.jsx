import { useState } from 'react'

function formatRupees(amount) {
  return `₹${Number(amount).toFixed(2)}`
}

async function readResponse(response) {
  const data = await response.json().catch(() => ({}))

  if (!response.ok) {
    const detail = data.detail
    const message =
      typeof detail === 'string'
        ? detail
        : detail?.message || detail?.code

    throw new Error(
      message || `Request failed (HTTP ${response.status}). Please try again.`,
    )
  }

  return data
}

function OrderPanel({ token, apiBaseUrl, onOrderPlaced }) {
  const [preview, setPreview] = useState(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [placing, setPlacing] = useState(false)
  const [highValueConfirmed, setHighValueConfirmed] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState(null)

  const authorizationHeaders = {
    Authorization: `Bearer ${token.trim()}`,
    'Content-Type': 'application/json',
  }

  const reviewOrder = async () => {
    if (!token.trim() || previewLoading || placing) return

    setError('')
    setSuccess(null)
    setPreview(null)
    setHighValueConfirmed(false)
    setPreviewLoading(true)

    try {
      const response = await fetch(`${apiBaseUrl}/api/orders/preview`, {
        method: 'POST',
        headers: authorizationHeaders,
        body: JSON.stringify({}),
      })

      const data = await readResponse(response)
      setPreview(data)
    } catch (err) {
      setError(err.message || 'Unable to create an order preview.')
    } finally {
      setPreviewLoading(false)
    }
  }

  const confirmOrder = async () => {
    if (
      !preview ||
      !token.trim() ||
      placing ||
      (preview.high_value && !highValueConfirmed)
    ) {
      return
    }

    setError('')
    setPlacing(true)

    try {
      const response = await fetch(`${apiBaseUrl}/api/orders`, {
        method: 'POST',
        headers: authorizationHeaders,
        body: JSON.stringify({
          confirmation_id: preview.confirmation_id,
          confirm_high_value: preview.high_value
            ? highValueConfirmed
            : false,
        }),
      })

      const data = await readResponse(response)

      setSuccess(data)
      setPreview(null)
      setHighValueConfirmed(false)

      if (onOrderPlaced) {
        onOrderPlaced(data)
      }
    } catch (err) {
      setError(err.message || 'Unable to place your order.')
    } finally {
      setPlacing(false)
    }
  }

  return (
    <section className="order-panel" aria-labelledby="order-panel-title">
      <div className="order-panel-heading">
        <div>
          <div className="eyebrow">SECURE CHECKOUT</div>
          <h3 id="order-panel-title">Review your order</h3>
        </div>

        <button
          className="order-review-button"
          type="button"
          onClick={reviewOrder}
          disabled={!token.trim() || previewLoading || placing}
        >
          {previewLoading
            ? 'Preparing...'
            : preview
              ? 'Refresh preview'
              : 'Review order'}
        </button>
      </div>

      {!token.trim() && (
        <p className="order-panel-hint">
          Enter your evaluation access token above to review your cart.
        </p>
      )}

      {error && (
        <div className="order-panel-error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="order-panel-success" role="status">
          <strong>Order placed successfully.</strong>
          <p>Order ID: {success.order_id}</p>
          <p>Status: {success.status}</p>
          <p>Total: {formatRupees(success.total_amount)}</p>
          <p>
            Estimated delivery: {success.estimated_delivery_minutes} minutes
          </p>
        </div>
      )}

      {preview && (
        <div className="order-preview">
          <div className="order-preview-heading">
            <strong>Order summary</strong>
            <span>
              {preview.items.length}{' '}
              {preview.items.length === 1 ? 'item' : 'items'}
            </span>
          </div>

          <div className="order-items">
            {preview.items.map((item, index) => (
              <div
                className="order-item"
                key={`${item.dish_id}-${index}`}
              >
                <div className="order-item-info">
                  <strong>{item.dish_name}</strong>
                  <span>
                    {formatRupees(item.unit_price)} × {item.quantity}
                  </span>
                </div>
                <strong>{formatRupees(item.line_total)}</strong>
              </div>
            ))}
          </div>

          <div className="order-total">
            <span>Total amount</span>
            <strong>{formatRupees(preview.total_amount)}</strong>
          </div>

          <div className="order-delivery-details">
            <div>
              <span>Delivery address</span>
              <strong>{preview.delivery_address}</strong>
            </div>
            <div>
              <span>Estimated delivery</span>
              <strong>
                {preview.estimated_delivery_minutes} minutes
              </strong>
            </div>
            <div>
              <span>Preparation time</span>
              <strong>{preview.prep_minutes} minutes</strong>
            </div>
            <div>
              <span>Travel time</span>
              <strong>{preview.travel_minutes} minutes</strong>
            </div>
          </div>

          <p className="order-expiry">
            This preview expires at {new Date(preview.expires_at).toLocaleString()}.
            Refresh it if it expires or your cart changes.
          </p>

          {preview.high_value && (
            <label className="high-value-confirmation">
              <input
                type="checkbox"
                checked={highValueConfirmed}
                onChange={(event) =>
                  setHighValueConfirmed(event.target.checked)
                }
                disabled={placing}
              />
              <span>
                I explicitly approve this order total of{' '}
                <strong>{formatRupees(preview.total_amount)}</strong>.
              </span>
            </label>
          )}

          <button
            className="order-confirm-button"
            type="button"
            onClick={confirmOrder}
            disabled={
              placing ||
              previewLoading ||
              (preview.high_value && !highValueConfirmed)
            }
          >
            {placing ? 'Placing order...' : 'Confirm and place order'}
          </button>

          <p className="order-confirmation-note">
            Your order is placed only after you press this button.
          </p>
        </div>
      )}
    </section>
  )
}

export default OrderPanel
