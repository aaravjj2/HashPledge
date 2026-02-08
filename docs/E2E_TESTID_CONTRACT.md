# E2E TestID Contract

This document defines the canonical contract between Playwright tests and UI components. All testids listed here MUST exist in the UI at all times (even if showing empty/loading states).

## Core Application Structure

### App Root
- `app-root` - Main application container (always visible)
- `e2e-debug-banner` - Debug banner (visible only when `VITE_E2E_MODE=1`)

## Panel Components

### Chain Panel
- `chain-panel` - Panel container (always visible)
- `chain-blockcount` - Current block height (always present, shows "0" in loading state)
- `mine-blocks-btn` - Button to mine blocks
- `mine-blocks-input` - Input for number of blocks to mine
- `refresh-chain-btn` - Button to refresh chain status

### Intent Panel
- `intent-panel` - Panel container (always visible)
- `intent-recipient-input` - Input for recipient address
- `intent-amount-input` - Input for amount in sats
- `create-intent-btn` - Button to create intent
- `load-intents-btn` - Button to load all intents
- `intent-list` - Container for intent list (always present, shows "No intents" when empty)
- `intent-item-{intent_id}` - Individual intent row
- `intent-txid-{intent_id}` - Transaction ID display for intent
- `issue-receipt-btn-{intent_id}` - Button to issue receipt for specific intent

### Preconfirm Panel (Receipt Management)
- `preconfirm-panel` - Panel container (always visible)
- `load-receipts-btn` - Button to load all receipts
- `receipt-list` - Container for receipt list (always present, shows "No receipts" when empty)
- `receipt-item-{receipt_id}` - Individual receipt row
- `receipt-row-{receipt_id}` - Alternate name for receipt row (same element)
- `{receipt_id}-status` - Status badge for receipt (PENDING/FULFILLED/VIOLATED/EQUIVOCATED/ANCHOR_REORGED)
- `verify-receipt-btn-{receipt_id}` - Button to verify specific receipt
- `issue-forge-checkbox` - Checkbox to enable "forge" mode (intentional mismatch for testing violations)

#### Selected Receipt Details
- `selected-receipt-details` - Details panel for selected receipt (always present, shows "Select a receipt" when none selected)
- `verification-status` - Verification result status text (always present)
- `verification-result` - Verification result details panel (visible after verification)
- `utxo-fingerprint` - UTXO fingerprint display
- `status-reason` - Status reason text (why receipt is in current state)
- `conflict-receipts` - List of conflicting receipt IDs (for equivocation)
- `receipt-economic` - Economic details section (bond amounts)
- `bond-released` - Bond released amount
- `bond-slashed` - Bond slashed amount
- `receipt-proofs` - Proofs and evidence section
- `reorg-evidence` - Reorg evidence details (when applicable)
- `capacity-refusal` - Capacity refusal error details (when applicable)

### Miner Panel
- `miner-panel` - Panel container (always visible)
- `load-miners-btn` - Button to load miner list
- `miner-capacity` - Total bond capacity
- `miner-reserved` - Currently reserved bond
- `miner-available` - Available bond
- `miner-reputation` - Miner reputation score
- `miner-topup-amount` - Input for bond top-up amount
- `miner-topup-btn` - Button to top up bond
- `miner-topup-result` - Top-up result message

### Log Panel
- `log-panel` - Panel container (always visible)
- `log-list` - Activity log message list (always present)
- `log-empty` - Empty state message ("No activity yet")
- `clear-log-btn` - Button to clear activity log

## Demo Buttons
- `demo-success-btn` - Run success scenario
- `demo-failure-btn` - Run failure scenario  
- `demo-equivocation-btn` - Run equivocation scenario
- `demo-reorg-btn` - Run reorg scenario
- `demo-capacity-btn` - Run capacity exhaustion scenario

## Implementation Requirements

1. **Always Render Containers**: All list containers (`intent-list`, `receipt-list`) must render even when empty
2. **Loading States**: Elements with data must show loading state with testid present (e.g., `chain-blockcount` shows "0" while loading)
3. **Empty States**: Lists must show empty state message when no data (e.g., "No intents created")
4. **Conditional Details**: Detail panels (`selected-receipt-details`) must always render container, showing "Select an item" when nothing selected
5. **Dynamic IDs**: Elements with `{id}` placeholders must render with actual IDs from API data
6. **Status Indicators**: All status-dependent elements must have clear, deterministic visibility rules

## Selector Pattern
All Playwright tests must use ONLY:
- `page.getByTestId('testid-name')` for direct selection
- `page.locator('[data-testid="testid-name"]')` for complex queries
- `page.locator('[data-testid^="prefix-"]')` for dynamic ID prefixes

NO exceptions for getByText, getByRole, or other selectors.
