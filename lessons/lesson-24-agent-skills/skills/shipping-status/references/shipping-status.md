# Shipment status reference

- `in_transit` means the carrier has the parcel and it is moving through the delivery network.
- `delivered` means the shipment tool reports delivery; use its reported date when present.
- Use `estimated_delivery` only as an estimate. Do not describe an estimate as a confirmed delivery.
- The order and shipment tools are the source of truth for IDs, status, and dates.