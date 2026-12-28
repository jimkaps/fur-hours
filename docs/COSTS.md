# Operating cost and margin (first draft, 2026-12-28; prices to re-check before the Writeup)

| Part | How it runs | Cost per 1,000 active users / month |
|---|---|---|
| Web app | static files (GitHub Pages / Cloudflare Pages free tier) | $0 |
| Listing-value model | ~25 weights, runs in the browser (`app/js/value.js`) | $0 |
| Contribution checker | rules in the browser; the same check re-run on the server before paying | $0 in browser; server below |
| Ledger + review queue (production) | small serverless function + database on a free tier (for example Cloudflare Workers + D1, 100k requests/day free) | $0 up to free-tier limits, then ~$5/month |
| Payment collection from sponsors | payment processor fees on pledges (Malaysian processors charge roughly 2–3%; to check) | ~2–3% of money raised |
| Human review | shelter volunteers review only flagged items (target: under 10% of submissions) | volunteer time, not money |

Money in (to be grounded in the Writeup; all assumptions are mine, not data):
- 1,000 active volunteers × 2 accepted tasks/month × RM 5 per task = RM 10,000/month pledged by sponsors,
  if sponsor pools cover that many tasks. Sponsors are the real limit: the model of who pays is corporate CSR /
  matched-volunteering budgets and individual pledgers. This needs a sanity check against public data on
  corporate volunteering budgets.
- Cost ≈ processor fees (~RM 250) + ~$5 hosting, so margin is ~97% of pledges reaching shelters.

Security notes for production: the browser check is advisory; the server re-runs it and holds the ledger.
Rate limits per account, one task per pet per volunteer, and copy detection across all submissions.
