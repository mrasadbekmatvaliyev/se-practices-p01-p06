# P01 — Concert Ticket App Baseline

## 1. Personal Learning Goal

**Core Question:** How do we turn an informal small-venue concert ticketing idea into an unambiguous, testable v1 baseline—capturing scope, business rules, data changes, quality targets, and system boundaries—before writing a single line of application code?

---

## 2. People, Needs & v1 Scope

### Stakeholders & Needs

| Role | Who they are | Core need in v1 |
| --- | --- | --- |
| **Customer** | Concertgoer attending a small live show | See whether unnumbered seats remain, reserve at most 1 ticket for a concert, and verify their booking status. |
| **Organiser** | Independent event host / venue coordinator | Publish concerts with a fixed 20-seat capacity, track confirmed bookings, and avoid overselling the venue. |
| **Support** | Front-desk / attendee help contact | Look up a customer's booking status using their booking reference or email to resolve entry questions. |

### v1 Scope Boundary

- **In-scope (v1):**
  - Listing concerts with remaining unnumbered seat count (out of 20).
  - Booking 1 unnumbered ticket per customer per concert.
  - Preventing bookings once 20 confirmed seats are reached or if the customer already holds a ticket for that concert.
  - Checking booking status (confirmed / not found) by booking ID or customer email + concert ID.
  - Sending a booking confirmation message via an external email provider.
- **Out-of-scope (explicitly deferred from v1):**
  - Online payments, invoicing, or refunds.
  - Self-service cancellations or seat transfers.
  - Waitlists when a concert is sold out.
  - Numbered seating charts or multi-ticket group bookings.
  - User accounts, passwords, or loyalty tiers.

---

## 3. Unresolved Policies

| # | Open Question | Impact if Unresolved | Decision Owner |
| --- | --- | --- | --- |
| **OQ-1** | How should customer identity be deduplicated for the "max 1 ticket per customer per concert" rule when there are no user accounts (e.g., normalized lowercase email address vs. email + full name)? | Customers could bypass the 1-ticket limit using capitalization variants or aliases, or two household members sharing an email could be blocked. | **Organiser** (Product Owner for event policy) |

---

## 4. Three Functional Needs (4-Part Format)

### FN-1: View Availability
- **Initial state:** Concert `C-01` exists with capacity `20` and `14` confirmed bookings stored.
- **Action:** Customer requests availability for concert `C-01`.
- **Visible result:** System displays Concert `C-01`, `6` unnumbered seats remaining, and status `Available` (or `Sold Out` when `0` remain).
- **Stored data change:** None (read-only query).

### FN-2: Book Ticket
- **Initial state:** Concert `C-01` has `19` confirmed bookings (`1` seat remaining), and customer `ada@example.com` has `0` bookings for `C-01`.
- **Action:** Customer submits a booking request for `C-01` with `ada@example.com`.
- **Visible result:** System displays a `Confirmed` booking with a generated booking ID (e.g., `B-020`), concert `C-01`, and a note that confirmation was dispatched.
- **Stored data change:** A new `ConfirmedBooking` record `(B-020, C-01, ada@example.com)` is persisted, increasing confirmed count for `C-01` from `19` to `20` (remaining seats becomes `0`, status becomes `Sold Out`).

### FN-3: Check Status
- **Initial state:** Confirmed booking `B-020` exists for concert `C-01` and customer `ada@example.com`.
- **Action:** Customer or Support queries booking status using booking ID `B-020` (or `C-01` + `ada@example.com`).
- **Visible result:** System displays status `Confirmed`, booking ID `B-020`, concert `C-01`, and customer `ada@example.com` (or `Not Found` if no matching record exists).
- **Stored data change:** None (read-only query).

---

## 5. Booking Rules & Sold-Out Example

### Core Business Rules

1. **BR-1 (Venue Capacity Limit):** For any concert, the total number of confirmed bookings must never exceed `20` (`confirmed_count <= 20`).
2. **BR-2 (One Ticket per Customer per Concert):** A customer (identified by normalized email) may hold at most `1` confirmed booking per concert (`count_for(concert, customer) <= 1`).
3. **BR-3 (Fixed v1 Booking Type):** Each booking reserves exactly `1` unnumbered seat; no payment, cancellation, or waitlist entry is created in v1.

### Sold-Out Example

1. Concert `C-01` currently has `20` confirmed bookings (`remaining_seats = 0`, state = **Sold Out**).
2. Customer `bob@example.com` (who has `0` tickets for `C-01`) attempts to book a ticket for `C-01`.
3. Rule **BR-1** rejects the request before creating any record:
   - **Visible result:** Booking rejected with clear message `Sold Out — 0 seats remaining for C-01`.
   - **Stored data change:** None (`confirmed_count` remains `20`; no booking or waitlist record is stored).

---

## 6. Three Quality Concerns

| ID | Quality Attribute | Condition | Required Result | Verification Method |
| --- | --- | --- | --- | --- |
| **QC-1** | **Correctness / Concurrency** | Two customers simultaneously submit booking requests when only `1` seat remains (confirmed count = `19`). | Exactly `1` booking succeeds (`Confirmed`) and `1` is rejected (`Sold Out`); total confirmed bookings never exceeds `20`. | Automated concurrency test spawning parallel booking requests against the `19/20` state and asserting `confirmed == 20`. |
| **QC-2** | **Performance / Responsiveness** | Customer checks concert availability or booking status under normal single-venue load (up to 50 concurrent read requests). | Read operations return accurate availability/status in `<= 200 ms` at the 95th percentile. | Timed integration/load check measuring p95 response latency across 50 concurrent read calls. |
| **QC-3** | **Reliability / Graceful Degradation** | External Email Provider is unreachable or times out when a valid booking is submitted. | Booking state remains consistent (either confirmed with queued/logged delivery warning, without corrupting seat count or losing the booking record). | Fault-injection test using a failing Email Provider stub and verifying seat count and booking state invariants. |

---

## 7. Context Sketch

```
+------------+        browse / book / check        +------------------+
|  Customer  | ----------------------------------> |                  |
+------------+                                     |                  |
                                                   |    Ticket App    |        send confirmation
+------------+     publish concert / view counts   |  (v1 Monolith /  | ----------------------------> +----------------+
| Organiser  | ----------------------------------> |   Core Domain)   |                               | Email Provider |
+------------+                                     |                  | <---------------------------- +----------------+
                                                   |                  |        delivery status/ack
+------------+       lookup booking status         |                  |
|  Support   | ----------------------------------> |                  |
+------------+                                     +------------------+
```

**External Actors & Systems:**
- **Customer:** Views seat availability, books 1 ticket, checks booking status.
- **Organiser:** Configures concerts (with 20-seat cap) and monitors attendance counts.
- **Support:** Queries booking status on behalf of customers at the door or by email.
- **Email Provider:** External notification service invoked by the Ticket App to deliver booking confirmations.
- **Ticket App:** System under design; enforces capacity and per-customer rules and stores concert/booking state.

---

## 8. Five Business Terms (Glossary)

| Term | Definition |
| --- | --- |
| **capacity** | The fixed maximum number of unnumbered seats available for a concert; in v1 this is always `20`. |
| **concert** | A single scheduled live event managed in the app, identified by a concert ID, having a fixed capacity of `20` unnumbered seats. |
| **confirmed booking** | A persisted reservation tying one customer to one unnumbered seat for one concert, counting toward the concert's `20`-seat capacity. |
| **sold out** | The state of a concert when the count of confirmed bookings equals its capacity (`20`), meaning `0` seats remain and no further bookings can be accepted. |
| **cancellation** | Releasing a previously confirmed booking back into available capacity; explicitly **out of scope** in v1. |

---

## 9. Team Responsibilities, Tool-Access Checklist & Reflection Templates

### Team Responsibilities (Example Solo / Small-Team Mapping)

| Area | Primary Owner | Responsibilities |
| --- | --- | --- |
| **Domain & Policies** | Product / Organiser Lead | Owns v1 scope boundaries, resolves open questions (`OQ-1`), and signs off on glossary terms. |
| **Application & Rules** | Backend Developer | Implements `BR-1..BR-3`, persistence invariants, and Email Provider integration. |
| **Verification & Quality** | QA / Reviewer | Writes functional and concurrency tests verifying `FN-1..FN-3` and `QC-1..QC-3`. |
| **Operations & Support** | Support Lead | Tests status-lookup workflows and maintains runbooks for email delivery failures. |

### Tool-Access Checklist

- [ ] Git repository cloned and `main` branch accessible
- [ ] Local runtime installed (Python 3.x / .NET SDK) and test runner verified
- [ ] Diagram viewer/editor (e.g., draw.io / VS Code Draw.io extension) available
- [ ] Markdown previewer / linter configured
- [ ] Email sandbox / stub credentials documented (not committed to git)

### Reflection Templates

#### Pre-Implementation Baseline Check
- **What became clearer by writing this baseline first?**
  - _Template answer:_ `[Identify which rule, edge case, or scope boundary was ambiguous until written in 4-part format.]`
- **Which out-of-scope item is most tempting to add prematurely, and why are we deferring it?**
  - _Template answer:_ `[e.g., Cancellations or waitlists — deferred so v1 capacity invariants stay simple and verifiable.]`

#### Post-Practice Retrospective
- **Did any requirement or glossary term change during design/coding?**
  - _Template answer:_ `[Record drift between initial assumptions and verified behavior.]`
- **Which quality concern was hardest to verify, and what evidence proved it?**
  - _Template answer:_ `[Cite test name, scenario, or measurement.]`
