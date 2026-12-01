# ShopEasy – running with Docker (local only)

Run every command from the `ShopEasy` folder. Docker must be running
(Docker Desktop, or `colima start`).

Your `.env` file needs `GOOGLE_API_KEY` (and optionally `GEMINI_MODEL`), written
as `NAME=value` with no quotes: Docker would keep the quotes as part of the value.
`.env` is passed in when the container runs and is never copied into the image.

## Build
    docker build -t shopeasy-agent .

## Run
    docker run -d --name shopeasy --env-file .env \
      -p 127.0.0.1:8501:8501 -v shopeasy-data:/app/data shopeasy-agent

Open http://localhost:8501. The first page load creates the databases and the demo
accounts, so open the page once before using the command-line tools below. `127.0.0.1:` keeps the app reachable from your computer only.
The `shopeasy-data` volume holds all databases.

## Status and logs
    docker ps                      # STATUS shows "healthy" after the first health check
    docker logs shopeasy
    docker logs -f shopeasy        # follow; Ctrl+C stops following, not the app

## Stop and start
    docker stop shopeasy
    docker start shopeasy

## Rebuild after changing code
    docker build -t shopeasy-agent .
    docker rm -f shopeasy
    # then use the "Run" command again; the data volume is kept

## Command-line tools inside the running container
    docker exec -it shopeasy python cli_customer.py --customer C001
    docker exec -it shopeasy python cli_manager.py
    docker exec -it shopeasy python -m eval.run_eval   # WARNING: resets shop.db

## Cleanup
    docker rm -f shopeasy          # remove the container
    docker rmi shopeasy-agent      # remove the image
    docker volume rm shopeasy-data # DELETES all accounts, orders, refunds and chats
