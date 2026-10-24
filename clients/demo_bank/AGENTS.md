# Client: demo_bank

Read-only memory for the Spec Drafter. Changes to this file happen only through a recorded human approval (Stage 2).

## Conventions
- Table and column names are lowercase snake_case and case-sensitive; copy them from the profile.
- Country codes are ISO 3166-1 alpha-2 in upper case (AE, GB, SA). "UAE" in a rule means `AE`.
- Currency codes are ISO 4217 in upper case.
- Monetary amounts are in major units with two decimals; "greater than zero" means at least 0.01.
- Dates are ISO `YYYY-MM-DD`. "today" means the run date.
- English names are in `*_en` columns, Arabic names in `*_ar` columns.
- Optional identifiers (national ID, counterparty country) are checked only where present.

## Severity scale
- critical: regulatory breach on its own (sanctions, a missing customer identifier in a filing).
- high: completeness, uniqueness and reference-list checks on customers, accounts and transactions.
- medium: range, type, format and script checks.
- low: cosmetic issues with no downstream effect.

## Rule owners
- customers table: Customer Data Steward
- accounts table: Account Operations
- transactions table: Financial Crime Compliance
- ref_countries table: Reference Data Office

## Approved reference lists
- Countries: the `ref_countries` table (`country_code`) is the approved country list.
- Account currencies: AED, USD, EUR, GBP, SAR. Use this list (`allowed_values`) for any rule that checks
  which currency an account has. Never check currencies against `ref_countries`: it holds country codes.

## Earlier approval edits (rule_id, what changed, why)
- R03 (2026-10-24, approved by priyanka): run 8027de7ac4e6 checked `accounts.currency` against
  `ref_countries.country_code`, so 1490 of 1500 accounts failed. "Every account must have a currency" is a
  completeness rule: dimension `no_data` with `treat_blank_as_null: true`. Whether the code is valid is
  R13's job (the approved currency list above).
