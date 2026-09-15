# Documents to PDF Converter

I built this project to turn common office files into PDFs reliably, without sending documents to an external conversion SaaS. It combines **ONLYOFFICE Document Server**, a small **FastAPI** API, and **Nginx** in one container image, with a Kubernetes deployment that is ready to run alongside Redis.

The project started as a straightforward Office-to-PDF endpoint, but the main focus became reliability in real container and cluster environments: larger uploads, internal service-to-service communication, document preparation before conversion, proxying, and predictable download behaviour.

> This is currently an internal/QA-oriented deployment template. It is not meant to be exposed to the public internet unchanged; see [Security and production notes](#security-and-production-notes).

## What it does

- Converts supported Office and text documents to PDF through ONLYOFFICE.
- Accepts uploads through a simple HTTP API and immediately returns the generated PDF as a download.
- Streams uploads to disk in 1 MB chunks instead of reading the entire file into memory.
- Normalizes `.docx` and `.xlsx` files before conversion to make their PDF layout more consistent.
- Keeps the application API, ONLYOFFICE, and the internal Nginx route close together, avoiding fragile cross-service URLs for the conversion engine.
- Includes an example Kubernetes deployment, a Redis sidecar, resource requests/limits, services, ingress, and ONLYOFFICE configuration overrides.
- Includes a minimal browser upload page and a sample DOCX for manual testing.

## Supported input formats

The API validates the extension before accepting the upload. These are the formats currently allowed by the application:

| Family | Extensions |
| --- | --- |
| Microsoft Word | `.docx`, `.doc` |
| Microsoft Excel | `.xlsx`, `.xls` |
| Microsoft PowerPoint | `.pptx`, `.ppt` |
| OpenDocument | `.odt`, `.ods`, `.odp` |
| Rich/plain text and data | `.rtf`, `.txt`, `.csv` |

The response is always a PDF. Files outside this list receive `400 Unsupported file type`.

## Architecture

```mermaid
flowchart LR
    C["Client / calling system"] -->|multipart upload| I["Ingress or port 9000"]
    I --> A["FastAPI API<br/>Uvicorn :9000"]
    A -->|streams file to disk| U["/app/files/uploads"]
    A -->|normalizes DOCX/XLSX| U
    A -->|sync ConvertService request<br/>127.0.0.1:8000| O["ONLYOFFICE Document Server"]
    O -->|fetches source file<br/>/files/uploads/...| N["Nginx :80"]
    N -->|proxies /files/| A
    O -->|generated PDF URL| A
    A -->|PDF response + local copy| C
    R[("Redis sidecar")] --- O
```

The important detail here is the internal conversion path. FastAPI writes the uploaded file under `/app/files/uploads` and gives ONLYOFFICE a loopback URL such as:

```text
http://127.0.0.1/files/uploads/<uuid>_<original-name>
```

Inside the container/pod, ONLYOFFICE's Nginx forwards `/files/` requests to the FastAPI process on port `9000`. That gives ONLYOFFICE a stable URL it can retrieve without depending on an external ingress, DNS, or a second Kubernetes Service.

## Conversion flow

1. The caller submits `multipart/form-data` to `POST /office` with a field named `files`.
2. FastAPI checks the extension and streams the upload into `/app/files/uploads` under a UUID-prefixed filename.
3. `.docx` files are adjusted to use 10 pt paragraph spacing after paragraphs and 0.5-inch margins on all sides.
4. `.xlsx` workbooks are set to landscape orientation, scaled to one page wide, horizontally centered, and given a print area covering the populated cells.
5. The API calls ONLYOFFICE's `ConvertService.ashx` synchronously and asks for a PDF.
6. ONLYOFFICE downloads the source document via the internal Nginx/FastAPI route, converts it, and returns a generated PDF URL in its XML response.
7. FastAPI downloads the PDF, writes a copy to `/app/files/output/<original-name>.pdf`, and returns the PDF bytes with a download header.

## Tech stack

| Layer | Technology | Role |
| --- | --- | --- |
| Conversion engine | ONLYOFFICE Document Server 8.0 | Renders Office documents as PDFs |
| API | Python + FastAPI | Upload validation, preprocessing, conversion orchestration, download response |
| ASGI server | Uvicorn | Runs four FastAPI worker processes on port `9000` |
| Reverse proxy | Nginx bundled with ONLYOFFICE | Serves the document server and forwards the internal `/files/` route |
| Document preparation | `python-docx`, `openpyxl` | DOCX and XLSX layout normalization |
| Runtime supervision | Supervisor | Starts and restarts the API alongside the base ONLYOFFICE services |
| Deployment | Docker, Kubernetes, Nginx Ingress | Container build and cluster deployment |
| Cache / state dependency | Redis 7 | Runs as a sidecar in the supplied Kubernetes pod |

## Run with Docker

The Docker image extends `onlyoffice/documentserver:8.0`, installs Python and the API dependencies, copies the application, and registers FastAPI with Supervisor.

```bash
git clone https://github.com/patashev/documents-to-pdf-converter.git
cd documents-to-pdf-converter

docker build -t pdfconverter:latest .

docker run --rm --name pdfconverter \
  -p 8080:80 \
  -p 9000:9000 \
  pdfconverter:latest
```

Useful local URLs:

| URL | Purpose |
| --- | --- |
| `http://localhost:9000/health` | FastAPI health check |
| `http://localhost:9000/docs` | Interactive FastAPI/OpenAPI documentation |
| `http://localhost:9000/office` | Conversion API endpoint (`POST`) |
| `http://localhost:8080` | ONLYOFFICE/Nginx endpoint exposed by the container |

To persist uploads and generated files between container runs, mount volumes for `/app/files/uploads` and `/app/files/output`.

```bash
docker run --rm --name pdfconverter \
  -p 8080:80 \
  -p 9000:9000 \
  -v converter-uploads:/app/files/uploads \
  -v converter-output:/app/files/output \
  pdfconverter:latest
```

## API usage

### Health check

```bash
curl --fail http://localhost:9000/health
```

```json
{"status":"ok"}
```

### Convert a file

`/office` is the primary endpoint. `/forms/libreoffice/convert` is routed to the same handler.

```bash
curl --fail --request POST http://localhost:9000/office \
  --form "files=@./document.docx" \
  --output document.pdf
```

The multipart field must be named **`files`**. A successful request returns:

- `200 OK`
- `Content-Type: application/pdf`
- `Content-Disposition: attachment; filename="<source-name>.pdf"`

### Errors

| Status | Meaning |
| --- | --- |
| `400` | The file extension is not in the supported allow-list. |
| `500` | ONLYOFFICE or the PDF retrieval step failed. The underlying conversion error is returned in the response detail and logged by the API. |

## Configuration

The following environment variables are read by `api/config.py`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `ONLYOFFICE_URL` | `http://127.0.0.1:8000` | Internal ONLYOFFICE conversion-service URL |
| `UPLOAD_DIR` | `/app/files/uploads` | Directory used for source uploads |
| `OUTPUT_DIR` | `/app/files/output` | Directory used for generated PDFs |
| `TEMP_DIR` | `/app/temp` | Directory exposed by FastAPI under `/files` |
| `MAX_UPLOAD_SIZE_MB` | `200` | Intended application upload limit |
| `CONVERT_TIMEOUT_CONNECT` | `60` | Intended connection-timeout setting |
| `CONVERT_TIMEOUT_READ` | `1800` | Intended conversion/read-timeout setting |
| `CONVERT_TIMEOUT_WRITE` | `1800` | Intended write-timeout setting |
| `CONVERT_TIMEOUT_POOL` | `1800` | Intended connection-pool-timeout setting |
| `ENABLE_DOCX_NORMALIZATION` | `true` | Intended toggle for DOCX normalization |
| `ENABLE_XLSX_NORMALIZATION` | `true` | Intended toggle for XLSX normalization |

The directories are created automatically when the API starts.

### A note about the current configuration code

The values in the last six rows are already defined centrally, but the current conversion route does not yet use them to enforce upload sizes, set `urllib` timeouts, or conditionally disable normalization. DOCX/XLSX normalization is therefore performed whenever those extensions are uploaded. I have documented them here because they are part of the codebase and are the natural knobs to wire into the next iteration.

## Kubernetes deployment

[`kubernetes.yaml`](kubernetes.yaml) contains all cluster resources in one file:

- a `pdf-converter` Deployment in the `qa` namespace;
- one `pdfconverter` container and one Redis 7 sidecar in the same pod;
- a ConfigMap with ONLYOFFICE, Nginx, and `/files/` proxy overrides;
- a ClusterIP Service exposing port `80` for ONLYOFFICE and port `9000` for the API;
- an Nginx Ingress for `api.local` that forwards requests to the API port;
- four CPU / 7 GiB memory limits and two CPU / 4 GiB requests for the converter container;
- 30-minute ingress proxy timeouts and a 200 MB ingress body-size limit.

The manifest expects the `qa` namespace to exist and uses `imagePullPolicy: Never` for `pdfconverter:latest`, which is useful for a local cluster where the image has already been loaded. For a normal registry-based deployment, update the image reference and pull policy before applying it.

```bash
kubectl apply -f kubernetes.yaml

# Local access to the API through the Kubernetes Service
kubectl -n qa port-forward service/onlyoffice-service 9000:9000
```

Then use the same API call:

```bash
curl --fail --request POST http://localhost:9000/office \
  --form "files=@./document.xlsx" \
  --output document.pdf
```

For ingress access, map `api.local` to the ingress controller or replace the host with a real DNS name. TLS is not configured in the supplied manifest.

## Storage and lifecycle

The current storage model intentionally stays simple:

| Data | Location | Filename behaviour |
| --- | --- | --- |
| Uploaded source | `/app/files/uploads` | UUID prefix + original filename |
| Generated PDF | `/app/files/output` | Original stem + `.pdf` |
| Temporary/static mount | `/app/temp` | Mounted by FastAPI at `/files` |

Files remain on disk after a request. The application does not yet include a background cleanup job, external object storage, or retention policy. Without mounted volumes or persistent Kubernetes volumes, these files are ephemeral and disappear when the container/pod is replaced.

## Included browser page

`web/index.html` is a deliberately small upload interface served at `GET /`. It provides file selection, a status message, and automatic PDF download after a successful response.

At the moment it is best treated as a UI prototype: it submits to `/convert` using the multipart field `file`, while the API exposes `/office` (or `/forms/libreoffice/convert`) and expects `files`. The `curl` examples above are the authoritative way to call the API until the page and route contract are aligned.

## Repository layout

```text
.
├── api/
│   ├── config.py                 # Environment-based paths and conversion settings
│   ├── main.py                   # FastAPI app, health endpoint, static files, router
│   ├── routes/convert.py         # Upload handler and DOCX/XLSX normalization
│   └── services/onlyoffice.py    # ONLYOFFICE ConvertService client
├── compose/config/               # Alternative ONLYOFFICE/Nginx config snippets
├── files/                        # Upload/output directories used by the container
├── test-files/                   # Sample DOCX for manual conversion testing
├── web/index.html                # Minimal browser UI
├── Dockerfile                    # ONLYOFFICE-based application image
├── supervisord.conf              # Uvicorn process definition
├── kubernetes.yaml               # Deployment, ConfigMap, Services, and Ingress
└── requirements.txt              # Python runtime dependencies
```

## Security and production notes

The Kubernetes manifest is configured for a trusted QA/internal environment. It explicitly disables ONLYOFFICE JWT protection and enables access to private and metadata IP ranges so the components in the same pod can communicate easily. Those defaults are practical for testing, but they are not safe for an internet-facing service.

Before production use, I would at minimum:

1. Enable JWT and configure unique secrets outside source control.
2. Remove permissive private/metadata-IP options unless there is a clear, restricted need for them.
3. Put authentication and authorization in front of the API.
4. Enforce request-size limits in FastAPI as well as Nginx/Ingress.
5. Use TLS, a real DNS name, and restrictive network policies.
6. Move uploads and output to persistent or object storage and add an explicit retention policy.
7. Replace sample/default ONLYOFFICE secrets and review every mounted Document Server setting.
8. Pin and regularly update the base image and Python dependencies.

## Current limitations and trade-offs

This repository represents a working foundation, not a finished document-processing platform. The main limitations are deliberately visible in the code:

- Conversion is synchronous: one HTTP request waits for the final PDF instead of being placed on a background queue.
- The ONLYOFFICE client uses synchronous `urllib.request` calls inside an async route. With four Uvicorn workers, long conversions tie up worker capacity.
- The ONLYOFFICE request currently declares `documentType: "word"` for every allowed extension; spreadsheet and presentation-specific handling has not been added to that payload.
- Generated PDFs use the original filename rather than a UUID, so two concurrent uploads with the same base name can overwrite the saved copy in `OUTPUT_DIR`.
- There is no API authentication, rate limit, malware scanning, cleanup worker, metrics, tracing, retry policy, or conversion job status endpoint.
- The interface in `web/index.html` is not yet aligned with the current API contract.
- A license file is not currently included in the repository. Do not assume a reuse license until one is added.

## Next steps

The next improvements I have in mind are:

- asynchronous conversion jobs backed by a queue and dedicated workers;
- autoscaling based on queue depth and conversion latency;
- job status, retries, cancellation, and idempotency keys;
- Prometheus-style metrics, structured logs, and tracing;
- configurable conversion profiles for page layout, orientation, and PDF quality;
- file retention/cleanup and object-storage support;
- a production security baseline with authentication, JWT, rate limiting, and tighter network rules;
- a polished UI that uses the same public API contract as external clients.

## Contributing

If you want to contribute, open an issue first for larger changes so we can agree on the API and deployment direction. Small, focused pull requests are welcome—especially around supported formats, test coverage, security hardening, cleanup, observability, and Kubernetes ergonomics.

When testing a change, verify both the API response and the generated PDF visually. Document conversion is sensitive to fonts, layout, image sizes, and the exact ONLYOFFICE version, so a `200` response alone is not enough.

---

Built with FastAPI, ONLYOFFICE Document Server, Docker, Kubernetes, Nginx, Redis, `python-docx`, and `openpyxl`.
