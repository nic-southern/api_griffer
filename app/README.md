# API Griffer Sample Target

This is a basic Next.js app that can be deployed to Vercel as a live target for
API Griffer scans.

Planned host:

```text
https://apigriffer.nsouthern.com
```

## Local Development

```bash
npm install
npm run dev
```

Open `http://localhost:3000`.

## Fuzzing Command

From the repository root, run:

```bash
python3 api_fuzzer.py \
  -u https://apigriffer.nsouthern.com \
  -b wordlists/endpoints.txt \
  -a wordlists/actions.txt \
  --depth 1
```

The sample API is intentionally aligned with entries in `wordlists/endpoints.txt`
and `wordlists/actions.txt`.

## API Routes

- `GET /api`
- `GET /api/health`
- `GET /api/status`
- `GET /api/version`
- `POST /api/auth/login`
- `POST /api/auth/logout`
- `POST /api/auth/token`
- `POST /api/auth/refresh-token`
- `GET, POST /api/users`
- `POST /api/users/invite`
- `GET /api/users/list`
- `POST /api/users/reset`
- `POST, PUT /api/files/upload`
- `POST /api/files/import`
- `GET /api/files/download`
- `GET /api/render/status`
- `POST /api/render/preview`
- `GET, PATCH /api/admin/config`
- `POST /api/reports/export`
- `POST /api/webhooks/test`
- `GET, POST /api/search/query`
- `GET /api/projects/list`
- `POST /api/tokens/refresh`

Each configured route also handles `OPTIONS`.
