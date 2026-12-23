---
{
  "name": "shipping-status",
  "description": "Use when the user asks where an order or shipment is and provides an order ID.",
  "references": ["references/shipping-status.md"]
}
---
# Shipping status workflow

1. Use `lookup_order` with the order ID supplied by the current user.
2. If the order is not found or has no `tracking_number`, do not query a shipment.
3. Otherwise use `lookup_shipment` with the tracking number returned by `lookup_order`.
4. Explain the latest status and estimated delivery using only the tool results and the reference.
5. Cite each tool that actually succeeded in the final response.