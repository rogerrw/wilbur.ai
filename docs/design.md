# Wilbur design

Status: draft, 2026-12-30. Sign-in, saved chats and plain conversation with the model are built. Tools, flight search and booking are not.

Wilbur is an AI agent that searches for flights and books them from a chat. This document covers the MVP: what it does, how it is built, and the order we build it in.

## 1. Scope

**In the MVP**

- Free-text chat, with past chats in a side navigation
- Flight search by origin, destination and dates
- Comparison tables showing airline, flight number, fare tiers, features, times, duration and layovers
- A saved, encrypted traveler profile
- Booking in Duffel **test mode**, with a confirmation step

**Limits**

- One adult per booking, one-way or round trip
- Personal use, but secured as if it had real users
- No real money moves

**Not in the MVP**

- Live bookings and saved payment cards (see [section 7](#7-security))
- Multi-city trips, groups, children
- Changes and cancellations inside the app
- Flight status tracking (AviationStack is a candidate later; it does not list fares or booking)

## 2. Principles

1. **The LLM never sees saved PII.** It works with IDs and statuses. Backend code handles the real values.
2. **The LLM cannot buy anything.** It can prepare a booking. Only a user's click on Confirm submits one.
3. **The LLM does not write prices or flight facts into tables.** The UI renders them from stored provider data.
4. **Never retry a booking when the outcome is unclear.** An unresolved booking is better than two tickets.

## 3. Architecture

```mermaid
flowchart LR
    B[Browser] --> W[Next.js + shadcn/ui]
    W -->|/api proxy, SSE| A[FastAPI]
    A --> G[LangGraph agent]
    A --> K[Booking service]
    G --> L[Ollama or hosted model]
    G --> F[Flight provider interface]
    G -->|prepare only| K
    F --> D[Duffel]
    F -.later.-> R[RouteStack]
    K --> D
    A --> P[(Postgres)]
    A --> M[(MongoDB)]
```

| Part | Choice | Notes |
|---|---|---|
| Web | Next.js, shadcn/ui | Proxies `/api` so the browser sees one origin |
| API | Python, FastAPI | Owns auth, data access, bookings and the agent |
| Agent | LangGraph | Runs inside the API process for the MVP |
| Model | Ollama, with an optional hosted fallback | Selected by config |
| Relational data | Postgres | Users, profiles, bookings, chat ownership |
| Documents | MongoDB | Messages, search results, agent state |

Postgres and MongoDB run in Docker Compose. Ollama runs directly on the Mac so it can use the GPU.

## 4. Agent

### Graph

```mermaid
flowchart LR
    S([User message]) --> R[Redact] --> M[Model]
    M -->|tool call| T[Run tool] --> C{Limit reached?}
    C -->|no| M
    C -->|yes| E[Summarize what was found]
    M -->|answer or question| X([End turn])
    E --> X
```

The model decides whether results are good enough, whether to look up baggage or refund rules, or whether to ask the user a question. Code enforces the limits.

### Tools

| Tool | Input | Returns to the model |
|---|---|---|
| `find_places` | City or airport text | Matching airports and city codes |
| `search_flights` | Origin, destination, dates, cabin, filters | A result-set ID and a short summary of top options |
| `get_offer_details` | Offer ID | Baggage, change and refund conditions |
| `prepare_booking` | Offer ID | `ready` with price, `missing` with field names, or `unavailable` |
| `get_booking_status` | Booking ID | Status and airline reference |

- Tools take the user's identity from the server session, never from model arguments.
- Offer and booking IDs are ours, and each lookup checks that the ID belongs to the current user.
- The prompt includes today's date and the next two weeks with weekdays, because small models get weekdays wrong. It uses the server's time zone for now; the browser needs to send the user's before Wilbur is hosted elsewhere.
- If origin, destination or departure date is missing, the agent asks. For a round trip it also needs a return date.

### When a turn ends

- The model answers or asks a question.
- A limit is hit. Starting values, to be tuned: 8 model calls, 4 flight searches, 2 retries for temporary search errors.
- Nothing matches. The agent says so and suggests a specific change, such as a nearby airport or another date.

### Replies

- The user's message is redacted and saved before the model is called. The model is only given saved messages.
- One reply at a time per chat, and one model request at a time overall. Both are tracked in the API's memory, so the API runs as a single process and a restart clears them.
- No Postgres connection is held while the model writes.
- The stream is marked `no-transform`. Otherwise Next.js compresses it and delivers the whole reply at the end.
- The web app creates a chat only when its first message is sent.
- If the browser disconnects or the API shuts down normally, the model stops and the text so far is saved as `incomplete`. The same mark is used when a reply reaches its length limit.
- If the model fails, returns nothing or takes longer than 3 minutes, the user sees an error. Their message is kept, and so is any text already written, marked `incomplete`.
- The oldest messages are left out when a chat outgrows the model's context.

### Models

The development machine is an M1 Pro with 16 GB of RAM, so we start with a Qwen model of about 8-9B parameters. The exact model is chosen by running the evaluation set in [section 9](#9-testing).

The hosted fallback is **off by default**. Turning it on sends chat text and flight results to a third party, though never the saved profile.

## 5. Flight providers

Each provider implements one interface:

```python
class FlightProvider(Protocol):
    async def search(self, query: FlightQuery) -> list[Offer]: ...
    async def refresh(self, offer: Offer) -> Offer: ...  # current price and availability

class BookableProvider(FlightProvider, Protocol):
    async def book(self, offer: Offer, traveler: Traveler, booking_id: UUID) -> BookingResult: ...
```

- An `Offer` is one fare for one itinerary, with an expiry time and a `booking_mode` of `in_app` or `external`.
- Offers for the same flights are grouped into one table row, with a button per fare tier. Grouping uses the airline, flight number and departure date of every segment.
- When two providers return the same fare, both are kept internally and the cheapest is shown. In-app booking wins a tie.

| Provider | When | Booking |
|---|---|---|
| **Duffel** | MVP | In the app |
| **RouteStack** | After the full Duffel flow works | Link to its checkout, labeled "Book on partner site" |

RouteStack's sandbox uses cached data, so judging its added coverage needs live searches.

## 6. Booking

### Flow

```mermaid
sequenceDiagram
    actor U as User
    participant W as Web
    participant G as Agent
    participant K as Booking service
    participant D as Duffel
    U->>W: Click Book on a fare
    W->>G: New turn with offer ID
    G->>K: prepare_booking(offer ID)
    K->>K: Check profile is complete
    K->>D: Refresh offer
    K-->>G: ready + price (no PII)
    W->>K: Load confirmation card
    K-->>W: Flight, total, traveler details
    U->>W: Click Confirm
    W->>K: Confirm with the total shown
    K->>D: Create order
    D-->>K: Order
    K-->>W: Booked + airline reference
    K->>G: Booking event added to chat
```

If profile fields are missing, the UI shows a form for just those fields. The airline's own site is offered as a fallback. A link to the exact fare may not be available.

### States

| Status | Meaning | Next |
|---|---|---|
| `needs_info` | Profile is incomplete | `awaiting_confirmation`, `expired` |
| `awaiting_confirmation` | Price shown, waiting for the user | `submitting`, `expired`, `cancelled` |
| `submitting` | Order request may have been sent | `confirmed`, `failed`, `unknown` |
| `unknown` | Outcome unclear | `confirmed`, `failed` |
| `confirmed`, `failed`, `expired`, `cancelled` | Final | None |

`cancelled` means the user backed out before submitting, not that a ticket was cancelled.

### Preventing double bookings

- Confirm moves the row from `awaiting_confirmation` to `submitting` in one conditional update. A second click finds nothing to update.
- The new status is committed **before** Duffel is called.
- The order runs as a background task, because Duffel advises a client timeout of at least 130 seconds. The UI follows the booking's status.
- After a restart, any row left in `submitting` becomes `unknown`. It is never resubmitted automatically.
- Our booking ID goes in Duffel's order metadata, so an order can be matched to its booking. Metadata never contains PII.

### Handling Duffel responses

Based on Duffel's [response handling guide](https://duffel.com/docs/api/overview/response-handling):

| Response | Action |
|---|---|
| 201 | `confirmed` |
| 200 | Booked, but full details come later. `confirmed`, then fetch them |
| 202, 500, 502, 504 or our own timeout | `unknown`. Do not resubmit; reconcile |
| 503 | No booking was made. `failed`; the user can start again |
| `price_changed` | `failed`. Show the new price and require a new confirmation |
| `offer_expired`, `offer_no_longer_available` | `failed`. Offer a new search |

Duffel's guide allows a later retry after a 504. We treat it as `unknown` to be cautious.

Reconciling means checking Duffel for an order with our booking ID, and handling its `order.created` and `order.creation_failed` webhooks. Webhooks need a public URL, so local development uses the lookup or a tunnel. While a booking is `unknown`, the UI says so plainly and blocks rebooking the same itinerary.

## 7. Security

### Sign-in

- Email and password, hashed with Argon2id. Login attempts are rate limited.
- Random session tokens in `HttpOnly`, `Secure`, `SameSite=Lax` cookies. Only a hash of the token is stored.
- State-changing requests also check the `Origin` header.
- Registration is limited to an allowlist of email addresses. The MVP does not verify that the person registering owns the address, so verification is needed before Wilbur is reachable from the internet.

### Saved PII

- Profile fields are encrypted in the application with AES-256-GCM before reaching Postgres.
- Each user has their own data key, which is encrypted by a master key kept outside the database and the repo.
- The user ID and field name are bound to each encrypted value, so values cannot be swapped between rows.
- Values are decrypted in only two places: the profile and confirmation endpoints for their owner, and the booking service.
- KTN and loyalty numbers are masked in the UI until revealed.

### Payment cards

Wilbur never stores card numbers. Test-mode bookings use Duffel's test balance, so the MVP has no card form. Live bookings would use [Duffel's card component](https://duffel.com/docs/guides/card-form-component-with-3dsecure), which keeps card details off our servers.

### Chat and the model

- Messages pass through a redactor before they are stored or sent to a model. It catches recognizable patterns such as card numbers. It will miss some things, so the UI also directs users to the profile form.
- Airline and provider text is treated as untrusted data. If it manipulates the model, the worst result is a prepared booking the user still has to confirm.
- Logs record IDs and statuses, not request bodies or PII.

## 8. Data

### Postgres

| Table | Key contents |
|---|---|
| `users` | Email, password hash, encrypted data key |
| `sessions` | Token hash, user, expiry |
| `login_attempts` | Email and time of recent failed logins, for rate limiting |
| `profiles` | Encrypted name, date of birth, gender, phone, contact email, address, KTN |
| `loyalty_accounts` | Airline code, encrypted account number |
| `chats` | ID, owner, title, timestamps |
| `bookings` | Owner, chat, status, provider, offer snapshot, quoted total and currency, provider order ID, airline reference |
| `booking_events` | Append-only history: booking, old and new status, provider request ID, time |

### MongoDB

| Collection | Key contents |
|---|---|
| `messages` | Chat ID, role, content parts (text, result-set reference, booking reference), whether it is incomplete |
| `search_results` | Chat ID, query, normalized offers, fetch time |
| Agent checkpoints | Not used yet: saved messages are all that plain conversation needs. Planned with tools, using [`langgraph-checkpoint-mongodb`](https://pypi.org/project/langgraph-checkpoint-mongodb/). Deleting a chat must then delete these too |

### Rules across both

- A chat uses the same ID in both databases. Postgres decides who owns it, and every read checks there first.
- The Postgres row is created first. Deleting a chat removes the MongoDB data first, so a failure can be retried.
- Bookings live only in Postgres. The offer is copied into the booking, so booking history survives deleting the chat.
- Reopened chats show old results marked as out of date, with an option to search again.

### API

| Endpoint | Purpose |
|---|---|
| `POST /auth/register`, `/auth/login`, `/auth/logout`; `GET /auth/me` | Sessions |
| `GET, POST /chats`; `GET, DELETE /chats/{id}` | Chat list and history |
| `POST /chats/{id}/messages` | Send a message; streams the reply over SSE as `delta` events, then `done` or `error` |
| `GET, PATCH /profile` | Traveler details |
| `GET /bookings`, `GET /bookings/{id}` | History, status and confirmation card |
| `POST /bookings/{id}/confirm` | Submit; includes the total the user saw |
| `POST /bookings/{id}/cancel` | Back out before submitting |
| `POST /webhooks/duffel` | Order updates, signature checked |

## 9. Testing

- **Booking:** double clicks, timeouts, restarts mid-order, price changes and every row in the response table, using a fake provider.
- **PII leaks:** a profile filled with marker values runs through a full booking. The test fails if a marker appears in a model request, MongoDB or the logs.
- **Access:** one user cannot read another's chats, offers, bookings or profile.
- **Agent evaluation:** a fixed set of prompts checks tool choice, dates and airports, and whether the agent asks when details are missing. We use it to compare models.
- **Provider:** a small suite against Duffel's test mode, run on demand.

## 10. Build order

Each milestone ends in something usable.

1. **Foundation:** repo layout, Docker Compose, sign-in, CI
2. **Chat:** streaming replies, saved history, side navigation
3. **Search:** Duffel search, agent tools, comparison table, evaluation set
4. **Profile:** encrypted storage and form
5. **Booking:** prepare, confirm, status, reconciliation. **This completes the MVP.**
6. **RouteStack:** second provider, merged results

Planned layout:

```text
web/     Next.js app
api/     FastAPI app, agent, providers, booking service
docs/    Design documents
```

## 11. To verify

| Question | Needed by |
|---|---|
| Which local model is reliable enough at tool calls? | Milestone 3 |
| Does the MongoDB checkpointer work well with async graphs? A quick test passed with version 0.5.1. It runs a synchronous MongoDB client in threads, so it needs its own client next to ours | Milestone 3 |
| Can Duffel orders be looked up reliably by our metadata? | Milestone 5 |
| How are KTNs passed to Duffel, and for which airlines? | Milestone 5 |
| Which airlines can our Duffel account book, especially Delta and Southwest? | Before live use |
| Who handles refunds and chargebacks on live Duffel orders? | Before live use |
| Does RouteStack add useful coverage beyond Duffel? | Milestone 6 |
