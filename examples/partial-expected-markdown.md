# Service Readiness Scorecard

Overall score: **2/6**

## docs
Score: 1/1
- pass

## health
Score: 0/1
- no health/readiness indicator found
  - Fix: Expose a health or readiness check (for example a /health or /ready endpoint) and name it with one of the health policy terms.

## logging
Score: 0/1
- no logging indicator found
  - Fix: Configure a logger (for example Python's logging module or structlog) and log startup, requests, and errors.

## config
Score: 0/1
- no config example artifact found
  - Fix: Commit a config example such as .env.example listing every setting the service reads, with safe placeholder values.

## release
Score: 1/2
- missing CI workflow
  - Fix: Add a CI workflow under .github/workflows that runs the tests on every push.
