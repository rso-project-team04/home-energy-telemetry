# telemetry-service

Sprejema meritve in spremembe stanja naprav iz NATS JetStream, jih shrani v PostgreSQL in jih prek REST vrača za grafe in porabo v kWh. Oblika dogodkov in odgovorov je v [pogodbe.md](https://github.com/rso-project-team04/project-docs/blob/main/docs/pogodbe.md).

## Lokalni zagon

Potrebuješ Python 3.14, Docker in lokalno gručo z NATS iz [home-energy-infra](https://github.com/rso-project-team04/home-energy-infra).

1. Okolje in paketi:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements-dev.txt
   ```
2. Baza:
   ```bash
   docker run -d --name telemetry-db -e POSTGRES_USER=app -e POSTGRES_PASSWORD=app \
     -e POSTGRES_DB=telemetry -p 5433:5432 postgres:17
   ```
3. NATS iz gruče (v svojem terminalu):
   ```bash
   kubectl port-forward -n dev svc/nats 4222:4222
   ```
4. Storitev:
   ```bash
   NATS_URL=nats://localhost:4222 \
   DATABASE_URL=postgresql://app:app@localhost:5433/telemetry \
     uvicorn main:app --port 8001
   ```

Dokumentacija API je na http://localhost:8001/docs.

## Konfiguracija

| spremenljivka | pomen | privzeto |
| --- | --- | --- |
| `DATABASE_URL` | povezava na PostgreSQL; tabele se ustvarijo ob zagonu | brez: podatki v pomnilniku, izgubijo se ob ponovnem zagonu |
| `NATS_URL` | povezava na NATS JetStream | brez: storitev dogodkov ne sprejema |

## Testni dogodki

Dokler device-service ne pošilja dogodkov, jih objavi skripta. Simulira grelnik, ki je izmenično 15 min vklopljen (2000 W) in 15 min izklopljen:

```bash
python -m scripts.publish_test_events --device 2 --hours 2          # zadnji 2 uri
python -m scripts.publish_test_events --device 2 --hours 0 --live   # sproti, Ctrl+C za konec
python -m scripts.publish_test_events --broken                      # neveljavno sporočilo gre v DLQ
```

Preverjanje:

```bash
S=$(date -u -d '-2 hours' +%Y-%m-%dT%H:%M:%SZ); E=$(date -u +%Y-%m-%dT%H:%M:%SZ)
curl "localhost:8001/api/telemetry/devices/2/metrics/power?start=$S&end=$E&interval=5m"
curl "localhost:8001/api/telemetry/devices/2/state/on?start=$S&end=$E"
curl "localhost:8001/api/telemetry/energy?start=$S&end=$E&interval=1h"
```

## Testi

```bash
pytest
```

Testi shrambe se poženejo tudi nad PostgreSQL, če je nastavljen `TEST_DATABASE_URL`:

```bash
TEST_DATABASE_URL=postgresql://app:app@localhost:5433/telemetry pytest
```

## Zgradba

- `domain/` – entitete in pravila (veljavni dogodki, meje obdobij, stopnice), brez knjižnic
- `usecases/` – shranjevanje dogodka, grafi in poraba
- `adapters/` – PostgreSQL, pomnilniška shramba, NATS in CloudEvents
- `web/` – REST, preverjanje zdravja (`/health/live`, `/health/ready`) in napake v obliki Problem Details
- `main.py` – sestavi vse skupaj glede na konfiguracijo
