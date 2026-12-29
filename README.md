# competition-format-service

Backend service to administrate competition formats.

Supported [competition formats](https://assets.fis-ski.com/image/upload/v1624284540/fis-prod/assets/ICR_CrossCountry_2022_clean.pdf):

in this version:

- Interval Start competition,
- Individual sprint competition without a qualification round.

In future versions:

- Mass start competition,
- Skiathlon competition,
- Pursuit,
- Individual sprint competition with a qualification round,
- Team sprint competition, and
- Relay competitions.

## Usage example

```Shell
% curl -H "Content-Type: application/json" \
  -X POST \
  --data '{"username":"admin","password":"password"}' \
  http://localhost:8081/login
% export ACCESS="" #token from response
% curl -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ACCESS" \
  -X POST \
  --data @tests/files/competition_format_individual_sprint.json \
  http://localhost:8080/competition-formats
% curl http://localhost:8080/competition-formats # list all competition formats
% curl "http://localhost:8080/competition-formats?name=Individual%20Sprint" # search competition format by name
% curl http://localhost:8080/competition-formats/<the_id> # get competition format by id
% % curl \
  -H "Authorization: Bearer $ACCESS" \
  -X DELETE \
  http://localhost:8080/competition-formats/<the_id>
```

Individual sprint formats can specify `time_between_heats_non_ranked` for non-ranked
classes in whole seconds from `"00:00:01"` to `"23:59:59"`. For example, set it to
`"00:01:00"` to allow one minute between heats while
keeping `time_between_heats` at `"00:02:30"` for ranked classes. Clients should use
`time_between_heats` if the override is absent. On PUT, omitting the override
preserves it and sending `null` clears it.

Look to the [openAPI specification](./specification.yaml) for the details.

## Running the API locally

Start the server locally:

```Shell
% uv run --env-file=.env fastapi dev
```

## Running the API in a wsgi-server (gunicorn)

```Shell
% uv run --env-file=.env uvicorn app:api --host 0.0.0.0 --port 8000 --reload --log-config=logging.yaml
```

## Running the wsgi-server in Docker

To build and run the api in a Docker container:

```Shell
% docker build -t ghcr.io/langrenn-sprint/competition-format-service:latest .
% docker run --env-file .env -p 8080:8080 -d ghcr.io/langrenn-sprint/competition-format-service:latest
```

The easier way would be with docker compose:

```Shell
% docker compose up --build
```

## Running tests

We use [pytest](https://docs.pytest.org/en/latest/) for contract testing.

To run linters, checkers and tests:

```Shell
% uv run poe release
```

To run specific test:

```Shell
% uv run poe integration-test --no-cov -- tests/integration/test_competition_formats.py::test_create_competition_format_interval_start
```

To run tests with logging, do:

```Shell
% uv run poe integration-test  --log-cli-level=DEBUG
```

## Environment variables

An example .env file for local development:

```Shell
JWT_SECRET=secret
JWT_EXP_DELTA_SECONDS=3600
ADMIN_USERNAME=admin
ADMIN_PASSWORD=password
USERS_HOST_SERVER=localhost
USERS_HOST_PORT=8081
DB_USER=competition-format-service
DB_PASSWORD=password
LOGGING_LEVEL=DEBUG
```

## Clean __pycache__ files

```Shell
% py3clean .
```
