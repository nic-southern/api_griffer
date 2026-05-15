````markdown
# API Route Fuzzer

A lightweight Python tool for fuzzing REST-style API endpoints across multiple
HTTP methods and multi-level paths.

This script is designed for authorized API testing, OSWE-style methodology,
microservice route discovery, and endpoint expansion where interesting
functionality may only appear with specific HTTP verbs such as `POST`, `PUT`,
`PATCH`, or `DELETE`.

It is especially useful when you have discovered a small set of route families
like:

```text
/files
/users
/render
/auth
/admin
```
````

and want to test action-style paths such as:

```text
/files/import
/users/invite
/auth/login
/admin/config
/render/status
```

---

## Features

- Fuzzes base endpoints and nested action paths
- Supports multi-level path generation
- Tests multiple HTTP methods per path
- Supports custom headers
- Supports query strings
- Supports JSON request bodies
- Supports Burp Suite or other HTTP proxies
- Supports TLS verification disablement for lab targets
- Uses concurrent workers for faster scans
- Builds random-path baselines to help identify non-standard responses
- Filters noisy status codes
- Prints interesting API-like responses
- Optionally writes structured JSONL findings
- Useful for discovering verb-specific API behavior

---

## Sample Target App

This repository includes a basic deployable target app in [`app/`](app/). It is
set up for `https://api-fuzz.labs.nsouthern.com` and exposes sample API endpoints
that align with the bundled endpoint and action wordlists.

Live lab: [https://api-fuzz.labs.nsouthern.com](https://api-fuzz.labs.nsouthern.com)

Example scan:

```bash
python3 api_fuzzer.py -u https://api-fuzz.labs.nsouthern.com/api -b wordlists/endpoints.txt -a wordlists/actions.txt --depth 1 -X GET -o findings.jsonl
```

---

## Installation

Clone the repository:

```bash
git clone https://github.com/nic-southern/api_griffer.git
cd api_griffer
```

Install dependencies:

```bash
python3 -m pip install requests
```

Make the script executable:

```bash
chmod +x api_fuzzer.py
```

---

## Basic Usage

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt
```

This tests generated paths using the default HTTP methods:

```text
GET, POST, PUT, PATCH, DELETE, OPTIONS
```

Example generated paths:

```text
/files
/files/import
/files/upload
/users
/users/invite
/users/reset
/auth
/auth/login
/auth/token
```

---

## Wordlist Format

The script uses two wordlists:

- A base endpoint wordlist
- An action/path-component wordlist

### `endpoints.txt`

```text
files
users
auth
admin
render
api
webhooks
```

### `actions.txt`

```text
import
upload
download
invite
login
logout
token
status
config
debug
```

Do not include leading or trailing slashes.

Good:

```text
files
import
reset-password
```

Avoid:

```text
/files/
/import/
```

Comments and blank lines are ignored:

```text
# Authentication endpoints
auth
login
token
```

---

## Multi-Level Path Generation

The `-d` or `--depth` option controls how many action components are appended
after each base endpoint.

### Depth 1

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -d 1
```

Generates:

```text
/files
/files/import
/files/upload
/users
/users/invite
/auth
/auth/login
```

### Depth 2

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -d 2
```

Generates:

```text
/files
/files/import
/files/import/status
/files/import/config
/users
/users/invite
/users/invite/token
/auth
/auth/login
/auth/login/status
```

Depth 2 and above can grow quickly. Start shallow, then increase depth only
after identifying interesting route families.

---

## HTTP Method Fuzzing

By default, the script tests:

```text
GET,POST,PUT,PATCH,DELETE,OPTIONS
```

Specify your own methods with `-X`:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -X GET,POST
```

For state-changing API discovery:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -X POST,PUT,PATCH,DELETE
```

Interesting patterns often look like:

```text
GET  /files/import   -> 403
POST /files/import   -> 400
```

This can indicate that the route exists but requires a request body.

---

## Filtering Status Codes

By default, the script suppresses `404` responses.

Override ignored status codes:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    --ignore-codes 404,429
```

Print everything:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    --all
```

Customize status codes considered interesting:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    --interesting-codes 200,201,204,400,401,403,405,415,422,500
```

Recommended API discovery status codes:

```text
200,201,202,204,301,302,307,308,400,401,403,405,409,415,422,429,500
```

---

## Why Non-200 Responses Matter

APIs often reveal valid routes through error responses.

| Status                       | Meaning During API Fuzzing                    |
| ---------------------------- | --------------------------------------------- |
| `200 OK`                     | Route returned successfully                   |
| `201 Created`                | Object creation may have occurred             |
| `202 Accepted`               | Async action may have started                 |
| `204 No Content`             | Valid action with empty response              |
| `301/302/307/308`            | Route exists and redirects                    |
| `400 Bad Request`            | Valid endpoint but malformed or missing input |
| `401 Unauthorized`           | Authentication required                       |
| `403 Forbidden`              | Route exists but access is denied             |
| `405 Method Not Allowed`     | Route exists but requires a different method  |
| `409 Conflict`               | Valid state-changing route                    |
| `415 Unsupported Media Type` | Endpoint expects a specific content type      |
| `422 Unprocessable Entity`   | Validation logic reached                      |
| `429 Too Many Requests`      | Rate limiting detected                        |
| `500 Internal Server Error`  | Backend behavior exposed                      |

---

## Sending Headers

Add custom headers with `-H`.

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -H "Authorization: Bearer eyJhbGciOi..." \
    -H "X-API-Key: test-key" \
    -H "Accept: application/json"
```

Multiple `-H` options are supported.

---

## Sending Query Parameters

Use `-q` or `--query` to append query parameters to every request.

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -q "debug=true&format=json"
```

Example requested URL:

```text
http://target.local/files/import?debug=true&format=json
```

---

## Sending JSON Bodies

JSON bodies are sent only with non-`GET`, non-`HEAD`, and non-`OPTIONS` methods.

Inline JSON:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -X POST,PUT,PATCH \
    -H "Content-Type: application/json" \
    --json '{"url":"http://127.0.0.1/test","email":"test@example.com"}'
```

JSON from a file:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -X POST,PUT,PATCH \
    -H "Content-Type: application/json" \
    --json-file body.json
```

Example `body.json`:

```json
{
    "url": "http://127.0.0.1/test",
    "email": "test@example.com",
    "name": "test"
}
```

This is useful for identifying endpoints that require parameters before
revealing more detailed validation errors.

---

## Proxying Through Burp Suite

Start Burp Suite and configure the proxy listener on `127.0.0.1:8080`.

Then run:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    --proxy http://127.0.0.1:8080
```

For HTTPS targets with Burp and untrusted certificates:

```bash
python3 api_fuzzer.py \
    -u https://target.local \
    -b endpoints.txt \
    -a actions.txt \
    --proxy http://127.0.0.1:8080 \
    -k
```

The `-k` option disables TLS certificate verification.

---

## Output to JSONL

Write findings to a JSONL file:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -o findings.jsonl
```

Each line is a JSON object:

```json
{
    "method": "POST",
    "url": "http://target.local/files/import",
    "path": "/files/import",
    "status": 400,
    "length": 86,
    "words": 4,
    "lines": 1,
    "elapsed_ms": 35,
    "content_type": "application/json; charset=utf-8",
    "title": "",
    "body_hash": "7c70f6d2c8b9a1ef",
    "location": "",
    "server": "nginx",
    "interesting_reason": "interesting-status-400",
    "sample": "{\"errors\":[{\"message\":\"\\\"url\\\" is required\"}]}"
}
```

This makes it easy to process results later with tools like `jq`.

Example:

```bash
jq 'select(.status == 400)' findings.jsonl
```

Show unique discovered paths:

```bash
jq -r '.path' findings.jsonl | sort -u
```

Show interesting method/path/status combinations:

```bash
jq -r '"\(.method) \(.status) \(.path)"' findings.jsonl | sort -u
```

Show unique response body hashes:

```bash
jq -r '.body_hash' findings.jsonl | sort -u
```

Count findings by response body hash:

```bash
jq -r '.body_hash' findings.jsonl | sort | uniq -c | sort -nr
```

Show one example for each response body hash:

```bash
jq -r '"\(.body_hash) \(.method) \(.status) \(.path) \(.sample)"' findings.jsonl \
    | sort -u -k1,1
```

Print the stored response body sample for a specific hash:

```bash
jq -r 'select(.body_hash == "8efef00176248e8d") | .sample' findings.jsonl
```

The `sample` field stores the first 300 characters of the response body.

---

## Random-Path Baselines

By default, the script sends random requests to generate baseline responses for
each method and depth.

This helps identify applications that return custom `200 OK` or generic JSON
errors for nonexistent routes.

Disable baseline checks:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    --no-baseline
```

Baseline checks are useful when an API behaves like this:

```text
GET /not-real-path -> 200 {"error":"route not found"}
```

In that case, status code alone is not enough. Body length and body hash
differences can help identify real routes.

---

## Performance Tuning

Control concurrency with `-t`:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -t 50
```

Control request timeout:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    --timeout 5
```

Recommended approach:

- Use fewer threads when proxying through Burp.
- Use fewer threads against fragile lab targets.
- Increase timeout when testing slow internal services.
- Start with `-d 1` before trying deeper path generation.

---

## Example Workflows

### 1. Initial API Route Discovery

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -d 1 \
    -X GET,POST
```

Look for:

```text
POST /files/import -> 400
POST /users/invite -> 400
GET  /admin/config -> 401
```

---

### 2. Verb Tampering Scan

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -d 1 \
    -X GET,POST,PUT,PATCH,DELETE,OPTIONS
```

Look for method-specific differences:

```text
GET    /auth/login -> 404
POST   /auth/login -> 401
OPTIONS /auth/login -> 204
```

---

### 3. API Gateway Testing

```bash
python3 api_fuzzer.py \
    -u http://apigateway:8000 \
    -b endpoints.txt \
    -a actions.txt \
    -d 1 \
    -X GET,POST \
    --interesting-codes 200,201,204,400,401,403,405,415,422,500
```

Useful for finding routes hidden behind an API gateway where responses like
`401`, `403`, or `405` indicate valid backend mappings.

---

### 4. Testing JSON-Expecting Endpoints

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -X POST \
    -H "Content-Type: application/json" \
    --json '{}'
```

Then retry promising routes with guessed fields:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    -a actions.txt \
    -X POST \
    -H "Content-Type: application/json" \
    --json '{"url":"http://127.0.0.1/test"}'
```

---

### 5. Smaller Focused Scan

If you know a base route already exists:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    --base files \
    -a actions.txt \
    -d 1 \
    -X GET,POST
```

Multiple bases can be provided:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    --base files \
    --base users \
    --base auth \
    -a actions.txt
```

Single actions can also be provided:

```bash
python3 api_fuzzer.py \
    -u http://target.local \
    -b endpoints.txt \
    --action import \
    --action invite \
    --action login
```

---

## Interpreting Results

Example output:

```text
[interesting-status-400] POST    400 len=86   words=4 time=35ms /files/import ct=application/json sample='{"errors":[{"message":"\"url\" is required"...'
```

Interpretation:

- `POST /files/import` exists.
- It expects a request body.
- The missing field is likely `url`.
- This route deserves manual testing.

Example:

```text
[interesting-status-401] GET     401 len=45 words=6 time=12ms /render sample='{"message":"No API key found in request"}'
```

Interpretation:

- `/render` exists.
- It is protected by API key authentication.
- Investigate gateway authentication or internal routing.

Example:

```text
[interesting-status-415] POST    415 len=70 words=8 time=22ms /users/import
```

Interpretation:

- Route likely exists.
- Retry with `Content-Type: application/json`.
- Retry with a valid JSON body.

---

## Suggested Investigation Checklist

When you find an interesting route, manually test:

- Does the status code change by method?
- Does adding `Content-Type: application/json` change the response?
- Does `{}` reveal missing fields?
- Do guessed fields produce different errors?
- Does the response leak framework, service, or collection names?
- Does the route require authentication?
- Does the route behave differently through a proxy or gateway?
- Are there URL-like parameters such as `url`, `uri`, `target`, or `callback`?
- Are there file-related parameters such as `path`, `file`, `filename`, or
  `upload`?
- Are there admin or plugin-related routes?
- Are there endpoints that trigger outbound requests?

---

## Safety Notes

This tool can send many requests quickly and may trigger state-changing behavior
on live APIs.

Use caution with methods such as:

- `POST`
- `PUT`
- `PATCH`
- `DELETE`

Recommendations:

- Use only against systems you own or are explicitly authorized to test.
- Prefer lab or staging environments when possible.
- Start with safe methods like `GET` and `OPTIONS`.
- Use low thread counts against fragile targets.
- Avoid destructive wordlists unless you understand the application.
- Review logs and clean up test data after engagements.

---

## Legal Disclaimer

This project is for educational and authorized security testing only.

Do not use this tool against systems without explicit permission. The author and
contributors are not responsible for misuse, damage, or unauthorized activity.

---

## Help Output

```bash
python3 api_fuzzer.py -h
```

Example options:

```text
-u, --url                 Base URL
-b, --base-wordlist       Wordlist for base endpoints
-a, --action-wordlist     Wordlist for actions or nested path components
-d, --depth               Maximum action nesting depth
-X, --methods             Comma-separated HTTP methods
-H, --header              Custom HTTP header
-q, --query               Query string to append
--json                    Inline JSON body
--json-file               JSON body file
--timeout                 Request timeout
-t, --threads             Number of concurrent workers
--proxy                   HTTP proxy URL
-k, --insecure            Disable TLS verification
--ignore-codes            Status codes to suppress
--interesting-codes       Status codes to always print
--all                     Print all responses
--no-baseline             Disable random-path baseline comparison
-o, --output              Write findings as JSONL
```

---

## License

This project is licensed under the [MIT License](license.md).
