# Lab 2 measurements

All latencies are in milliseconds, measured by the client against the front-end
(`measurements/measure.py`), with all five services running in Docker Compose.

## 1. Response time with and without the cache

| Request | n | Average | Median | p95 |
|---|---|---|---|---|
| Query, cache on | 140 | 15.24 | 10.48 | 30.09 |
| Query, cache off | 140 | 21.18 | 21.01 | 36.78 |
| Buy, cache on | 30 | 83.05 | 72.17 | 96.61 |
| Buy, cache off | 30 | 59.33 | 56.27 | 72.47 |

Cache hits with the cache on: 133 of 140 queries.
The cache makes queries **1.4x faster** on average (21.18 ms -> 15.24 ms). Buys are not cached, so their time stays similar (59.33 ms vs 83.05 ms).

## 2. Cache consistency

Each round: read book 2 from the cache, buy it (the catalog replicas invalidate the
cached entry before writing), then read it again.

| Operation | n | Average | Median | p95 |
|---|---|---|---|---|
| Read, cache hit | 20 | 13.60 | 7.10 | 26.43 |
| Buy (includes invalidation) | 20 | 66.87 | 64.43 | 85.52 |
| First read after the buy (miss) | 20 | 17.08 | 14.77 | 28.22 |
| One invalidate request | 20 | 16.88 | 20.71 | 27.80 |

- Reads after a buy that were a cache miss: 20 of 20.
- Reads after a buy that returned an old quantity: 0.
- A read right after an invalidation costs about 1.3x a cache hit.

![Query latency](query_latency.png)
![Buy latency](buy_latency.png)
![Consistency](consistency.png)
