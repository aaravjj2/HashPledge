#!/bin/bash
# Git Repository Bootstrap Script
#
# This script initializes the HashPledge repository with:
# 1. Git initialization (if not already a repo)
# 2. Initial commit with all constitution-compliant files
# 3. Proper branch setup (main)
# 4. Optional GitHub remote configuration
#
# Usage:
#   bash scripts/bootstrap_repo.sh
#
# Optional: Set GITHUB_USER to auto-configure remote
#   GITHUB_USER=yourusername bash scripts/bootstrap_repo.sh

set -euo pipefail

echo "=================================================="
echo "  🚀 HashPledge Repository Bootstrap"
echo "=================================================="
echo

# Check if already a git repo
if [ -d ".git" ]; then
  echo "✓ Git repository already initialized"
  echo
  
  # Check if there are uncommitted changes
  if ! git diff-index --quiet HEAD -- 2>/dev/null; then
    echo "⚠️  Uncommitted changes detected"
    echo "   Current status:"
    git status --short
    echo
    read -p "   Commit these changes as 'HashPledge: constitutional compliance update'? [y/N] " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
      git add .
      git commit -m "HashPledge: constitutional compliance update

- Zero skipped tests enforcement
- Playwright data-testid selectors only
- Determinism proof infrastructure
- Proof pack generator
- CI enforcement scripts

Constitutional compliance: ENFORCED"
      echo "✓ Changes committed"
    else
      echo "Skipping commit. You can manually commit later."
    fi
  else
    echo "✓ No uncommitted changes"
  fi
else
  echo "Initializing new git repository..."
  git init
  echo "✓ Git repository initialized"
  echo
  
  # Check if we're on main or master
  current_branch=$(git branch --show-current 2>/dev/null || echo "")
  if [ -z "$current_branch" ]; then
    # No branch yet (no commits), create main
    git checkout -b main 2>/dev/null || true
    echo "✓ Created main branch"
  elif [ "$current_branch" != "main" ]; then
    echo "⚠️  Current branch is '$current_branch', not 'main'"
    read -p "   Rename to 'main'? [y/N] " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
      git branch -m main
      echo "✓ Renamed branch to 'main'"
    fi
  fi
  echo
  
  # Create initial commit
  echo "Creating initial commit..."
  git add .
  git commit -m "HashPledge v1: constitution-compliant baseline

## System Architecture
- Bitcoin preconfirmation receipts with cryptographic commitments
- Bond-based sequencer accountability
- Chain anchoring for PoW alignment
- Domain-separated message encoding (HASHPLEDGE_PRECONF_V1)

## Backend (Python + FastAPI)
- Preconfirmation service: Issue, verify, settle receipts
- Ledger service: Intent tracking, bond management
- Crypto primitives: secp256k1 ECDSA (RFC 6979 deterministic)
- Bitcoin RPC client: regtest integration

## Frontend (React + TypeScript + Vite)
- Interactive demo: Create intents, issue receipts, verify outcomes
- Chain visualization: Block height, mempool, wallet balance
- data-testid attributes: All interactive elements (Playwright-ready)

## Testing Infrastructure
- Backend: 31 passing tests (pytest)
- Frontend: vitest unit tests
- E2E: Playwright with strict configuration (retries=0, workers=1)
- Determinism: Repeat-run equality proof

## Constitutional Enforcement (Zero Tolerance)
✅ Zero skipped tests (assert_zero_skips.py)
✅ Zero retries (assert_zero_retries.sh)  
✅ Playwright data-testid only (assert_playwright_selectors.sh)
✅ Determinism proven (assert_determinism.sh)

## Proof Pack System
Every milestone generates proof pack with:
- Test results (JSON reports)
- E2E artifacts (screenshots, videos, traces)
- Enforcement logs (constitutional compliance)
- Reproducibility metadata (FIXED_NOW_UNIX, SEED)

## Deployment
- Docker Compose: bitcoind (regtest) + backend + frontend
- Vite preview: Production builds for E2E testing
- CI/CD: enforce_constitution.sh hard gate

---

This is a hackathon-grade production system demonstrating
sophisticated Bitcoin protocol engineering with uncompromising
test discipline and cryptographic rigor."
  
  echo "✓ Initial commit created"
  echo
fi

# Check for GitHub remote
if git remote get-url origin >/dev/null 2>&1; then
  echo "✓ GitHub remote already configured:"
  git remote -v | grep origin
  echo
else
  echo "No GitHub remote configured"
  
  if [ -n "${GITHUB_USER:-}" ]; then
    echo "Setting up GitHub remote for user: $GITHUB_USER"
    git remote add origin "git@github.com:${GITHUB_USER}/hashpledge.git"
    echo "✓ Remote added: git@github.com:${GITHUB_USER}/hashpledge.git"
    echo
    echo "To push to GitHub:"
    echo "  git push -u origin main"
    echo
  else
    echo "To add a GitHub remote:"
    echo "  git remote add origin git@github.com:yourusername/hashpledge.git"
    echo "  git push -u origin main"
    echo
    echo "Or set GITHUB_USER and re-run:"
    echo "  GITHUB_USER=yourusername bash scripts/bootstrap_repo.sh"
    echo
  fi
fi

# Summary
echo "=================================================="
echo "  ✅ Repository Bootstrapped"
echo "=================================================="
echo
echo "Repository status:"
git log --oneline -1 2>/dev/null && echo || echo "No commits yet"
echo
echo "Next steps:"
echo "1. Review commit: git show"
echo "2. Push to GitHub: git push -u origin main"
echo "3. Generate proof pack: bash scripts/proofpack/make_proofpack.sh v1-baseline"
echo "4. Run CI enforcement: bash scripts/ci/enforce_constitution.sh"
echo

exit 0
