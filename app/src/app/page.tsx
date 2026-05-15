import { listTargets } from "@/lib/fuzzer-targets";

const baseUrl = "https://apigriffer.nsouthern.com";
const scanCommand = `python3 api_fuzzer.py -u ${baseUrl} -b wordlists/endpoints.txt -a wordlists/actions.txt --depth 1`;

export default function Home() {
  const endpoints = listTargets();

  return (
    <main className="shell">
      <section className="hero">
        <p className="eyebrow">API Griffer sample target</p>
        <h1>A small sample site with fuzzable API endpoints.</h1>
        <p className="lede">
          Deploy this app at <strong>{baseUrl}</strong>, then point API Griffer
          at it to confirm route discovery, method handling, and clear
          responses.
        </p>
        <pre>
          <code>{scanCommand}</code>
        </pre>
      </section>

      <section className="panel">
        <div>
          <h2>Sample endpoints</h2>
          <p>
            These paths are intentionally aligned with the bundled endpoint and
            action wordlists.
          </p>
        </div>
        <ul className="endpointGrid">
          {endpoints.map((endpoint) => (
            <li key={endpoint}>
              <code>{endpoint}</code>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
