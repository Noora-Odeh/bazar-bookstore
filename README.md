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
catalog/   order/   frontend/   client/   docs/
docker-compose.yml
```