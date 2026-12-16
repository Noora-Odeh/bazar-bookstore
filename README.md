# Bazar.com - Multi-tier Online Book Store

DOS Lab 1. Three Flask microservices: front-end, catalog, and order.

## Services

| Service  | Name in docker compose | Port |
|----------|------------------------|------|
| Front-end | frontend | 5000 |
| Catalog   | catalog  | 5001 |
| Order     | order    | 5002 |

## Environment variables

- `CATALOG_URL`: `http://localhost:5001` locally, `http://catalog:5001` in Docker
- `ORDER_URL`: `http://localhost:5002` locally, `http://order:5002` in Docker

## API contract

### Catalog
```
GET /query/subject/<topic>
  200 -> [{"id": 1, "title": "..."}, ...]

GET /query/item/<id>
  200 -> {"id": 2, "title": "...", "topic": "...", "quantity": 5, "price": 50}
  404 -> {"error": "item not found"}

PUT /update/<id>
  body: {"price": 60}  or  {"quantity_change": -1}
  200 -> {"id": 2, "title": "...", "quantity": 4, "price": 50}
  400 -> {"error": "out of stock"}
  404 -> {"error": "item not found"}
```

### Order
```
POST /purchase/<id>
  200 -> {"message": "bought book <title>", "order_id": 7}
  400 -> {"error": "out of stock"}
  404 -> {"error": "item not found"}
```

### Front-end
```
GET  /search/<topic>  -> same as catalog /query/subject/<topic>
GET  /info/<id>       -> {"title": "...", "quantity": 5, "price": 50}
POST /purchase/<id>   -> forwards the order service response and status code
```

## Project structure
```
catalog/    catalog service (Flask) + catalog.csv
order/      order service (Flask) + orders.csv
frontend/   front-end service (Flask)
client/     interactive command line client
docs/       sample output and design document
docker-compose.yml
```

## Running with Docker (recommended)

Requirements: Docker Desktop.

1. Build and start the three services:
   ```bash
   docker compose up --build
   ```
   The logs of all three containers appear in the same terminal.

2. In a second terminal, start the client:
   ```bash
   pip install -r client/requirements.txt
   python client/client.py
   ```

3. To stop everything:
   ```bash
   docker compose down
   ```

`catalog/catalog.csv` and `order/orders.csv` are mounted as volumes, so stock
changes and orders are kept after the containers stop. To reset the data:
```bash
git restore catalog/catalog.csv order/orders.csv
```

## Running locally (without Docker)

Install the dependencies:
```bash
pip install flask requests
```

Start each service in its own terminal:
```bash
python catalog/app.py
python order/app.py
python frontend/app.py
```

Then run the client:
```bash
python client/client.py
```

## Client usage

```
=== Bazar.com ===
1. Search by topic
2. Get book info
3. Purchase a book
4. Exit
```

Available topics: `distributed systems`, `undergraduate school`.

## Lab 2: Replication, Caching and Consistency

### Design decisions
- The cache lives inside the front-end process (in-memory, LRU, max 5 items).
- Two catalog replicas and two order replicas.
- Primary-backup for the catalog: all writes go to `catalog1`, which forwards
  the final values to `catalog2`. Reads are load-balanced across both.
- Before any write, a catalog replica asks the front-end to invalidate that item.
- The front-end uses round-robin for catalog reads and for purchases.
- Order ids include the replica id (e.g. `1-7`, `2-3`) so they never collide.

### Services

| Service   | Name in docker compose | Port |
|-----------|------------------------|------|
| Front-end | frontend | 5000 |
| Catalog 1 (primary) | catalog1 | 5001 |
| Catalog 2 (backup)  | catalog2 | 5011 |
| Order 1   | order1 | 5002 |
| Order 2   | order2 | 5012 |

### Environment variables

| Variable | Used by | Example |
|---|---|---|
| `REPLICA_ID` | catalog, order | `1` |
| `PEER_URL` | catalog, order | `http://catalog2:5011` |
| `FRONTEND_URL` | catalog | `http://frontend:5000` |
| `CATALOG_PRIMARY_URL` | order | `http://catalog1:5001` |
| `CATALOG_URLS` | front-end | `http://catalog1:5001,http://catalog2:5011` |
| `ORDER_URLS` | front-end | `http://order1:5002,http://order2:5012` |
| `CACHE_ENABLED` | front-end | `true` or `false` |

### New endpoints

#### Front-end
```
POST /invalidate/<id>   -> {"invalidated": <id>}   (called by catalog replicas)
GET  /cache/stats       -> {"hits": n, "misses": n, "size": n}
GET  /info/<id>         -> same body as Lab 1, plus header X-Cache: HIT or MISS
```

#### Catalog
```
PUT /internal/replicate/<id>
  body: {"quantity": 4, "price": 50.0}   (final values, not a delta)
  200 -> the updated book
  Sent only from primary to backup. The backup does not forward it again.
```

#### Order
```
POST /internal/replicate_order
  body: {"order_id": "1-7", "book_id": 4, "timestamp": "2026-12-10 21:40:00"}
  200 -> {"replicated": "1-7"}
```

## Reports and results

| Lab | Report | Other results |
|-----|--------|---------------|
| Lab 1 | `docs/design.pdf` | `docs/output.txt`, `docs/service-logs.txt`, `docs/concurrency-test.txt` |
| Lab 2 | `docs/design-lab2.pdf` | `docs/measurements/results.md`, `docs/consistency-test.txt`, `docs/consistency-test-backup.txt` |

The final Lab 1 code is tagged `lab1-final`.