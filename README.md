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