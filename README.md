# DataPulse

DataPulse is a Business Intelligence and Predictive Analytics platform. Its planned
capabilities include data preparation, interactive reporting, and predictive
modeling. The initial project foundation establishes Python packaging, configuration,
logging, and automated tests; database and data-ingestion behavior will be added in
later milestones.

## Requirements

- Python 3.11 or newer
- Git (optional, for version control)

## Windows setup

Open PowerShell in the project directory:

```powershell
cd D:\DataPulse
py -3.11 -m venv .venv
```

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation because of the execution policy, use a permitted
policy for your environment or activate from Command Prompt instead:

```bat
.venv\Scripts\activate.bat
```

Install the package in editable mode with development tools:

```powershell
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Editable installation makes changes under `src\datapulse` available without
reinstalling the project.

## Configuration

Copy `.env.example` to `.env` and set local configuration values as needed. Settings
can also be supplied through environment variables using the `DATAPULSE_` prefix:

- `DATAPULSE_APP_NAME`
- `DATAPULSE_ENVIRONMENT` (`development`, `testing`, `staging`, or `production`)
- `DATAPULSE_LOG_LEVEL` (`DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`)

Never commit `.env` files or place credentials in `.env.example`.

## Tests and linting

Run the test suite:

```powershell
python -m pytest
```

Run Ruff checks:

```powershell
python -m ruff check .
```

## Docker

Build and run the minimal Python image from the project root:

```powershell
docker build -t datapulse .
docker run --rm -it datapulse
```

The Dockerfile copies only the project metadata and source package; it does not
include local environment files or datasets.
