# ADR-0007: Initial Vertical — Supply-Chain Disruption Intelligence

- **Status:** Accepted
- **Date:** 2026-12-24

## Context
`prd.md` lists several candidate B2B verticals pending commercial validation.

## Decision
- Focus TradeShock v1 on **supply-chain disruption intelligence**: a critical supplier disruption affecting inventory availability, procurement commitments, and operations.
- Use clearly labelled synthetic supplier/PO/inventory/shipment records and scenarios alongside appropriately licensed public event data.
- Never claim real-world predictive performance from synthetic data.
- Build the domain around: Supplier, Product, SKU, Purchase Order, Inventory Position, Shipment, External Event, Risk Assessment, Investigation, Recommendation, Approval, Execution, Verification.

## Consequences
- Narrow, coherent end-to-end delivery scope aligned with the product promise.
