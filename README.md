# Customer Segmentation & Profiling

## Project Goal
To combine duplicate customer records into unified profiles and create
customer segments for targeted marketing while respecting consent.

## Key Functionalities
- Customer data ingestion and normalization
- Duplicate customer matching
- Golden profile generation
- Merge and unmerge
- Consent management
- Customer segmentation
- Segment refresh and export

## Working Logic
1. Load customer data from POS, E-commerce and Loyalty.
2. Normalize customer names, emails and mobile numbers.
3. Identify duplicate records using matching rules.
4. Merge matched records into a golden profile.
5. Filter customers based on consent and segment rules.
6. Refresh segments and export eligible customers.

## Matching Rules
- Deterministic: Match verified email or mobile number.
- Probabilistic: Match using name, address and purchase patterns.

| Match Score | Decision |
|-------------|----------|
| >= 0.90 | Auto Merge |
| 0.70 - 0.89 | Manual Review |
| < 0.70 | No Match |

## Segmentation Logic
Customers are grouped based on:
- Total spending
- Purchase visits
- Favourite category
- Marketing consent

Customers under 18 and those without required marketing consent
are excluded from marketing segments.

## Technology Used
- Python
- Flask
- MySQL
- Pytest

## Expected Outcome
Unified customer profiles, reusable segments and consent-based
marketing exports.

###### Pod 10- Capstone project
