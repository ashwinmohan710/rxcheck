import { useCallback, useEffect, useState } from "react";
import { canSign, labelUrl, STAMP, type Bottle, type Evaluation, type Logged, type Order, type Scan } from "./bench.ts";

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : "That did not work. Try again.");
  }
  return response.json();
}

const post = (body: unknown): RequestInit => ({ method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });

export function App() {
  const [orders, setOrders] = useState<Order[]>([]);
  const [log, setLog] = useState<Logged[]>([]);
  const [tested, setTested] = useState<Evaluation | null>(null);
  const [current, setCurrent] = useState(1);
  const [scan, setScan] = useState<Scan | null>(null);
  const [holding, setHolding] = useState<Bottle | null>(null);
  const [busy, setBusy] = useState(false);
  const [initials, setInitials] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    const [o, h] = await Promise.all([call<Order[]>("/api/orders"), call<Logged[]>("/api/history")]);
    setOrders(o);
    setLog(h);
  }, []);

  useEffect(() => {
    refresh().catch((e: Error) => setError(e.message));
    call<Evaluation>("/api/evaluation").then(setTested).catch(() => {});
  }, [refresh]);

  const order = orders.find((o) => o.id === current);

  const clear = () => {
    setScan(null);
    setHolding(null);
    setNote("");
    setError("");
  };

  const run = async (request: () => Promise<Scan>) => {
    setBusy(true);
    setScan(null);
    setNote("");
    setError("");
    try {
      const [result] = await Promise.all([request(), new Promise((r) => setTimeout(r, 700))]);
      setScan(result);
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const pick = (bottle: Bottle) => {
    if (busy) return;
    setHolding(bottle);
    run(() => call<Scan>(`/api/orders/${current}/scan`, post({ ndc: bottle.ndc, damage: bottle.damage })));
  };

  const photo = (file: File | undefined) => {
    if (!file || busy) return;
    setHolding(null);
    const body = new FormData();
    body.append("photo", file);
    run(() => call<Scan>(`/api/orders/${current}/photo`, { method: "POST", body }));
  };

  const sign = async () => {
    if (!scan) return;
    try {
      await call(`/api/scans/${scan.scan_id}/sign`, post({ initials, note }));
      setError("");
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const reset = async () => {
    await call("/api/reset", { method: "POST" });
    clear();
    await refresh();
  };

  if (!order) return <p className="loading">{error || "Opening the pharmacy."}</p>;

  return (
    <main>
      <header>
        <h1>Rx<span>Check</span></h1>
        <p>Pick the bottle for each prescription. The counter reads the label before it leaves your hand.</p>
        <p className="warning">Portfolio demo with made-up patients. Not for clinical use.</p>
      </header>

      <nav aria-label="Prescription queue">
        {orders.map((o) => (
          <button key={o.id} className={`slip ${o.id === current ? "on" : ""}`} onClick={() => { setCurrent(o.id); clear(); }}>
            <b>{o.patient}</b>
            <span><i>{o.drug.split(" ")[0]}</i> {o.strength}</span>
            {o.signed_by && <em>Filled, {o.signed_by}</em>}
          </button>
        ))}
      </nav>

      <section className="order" aria-label="Prescription">
        <p className="rx">Rx #{String(1040 + order.id)}</p>
        <h2>{order.drug}</h2>
        <p className="dose">{order.strength} {order.form}</p>
        <dl>
          <dt>For</dt><dd>{order.patient}</dd>
          <dt>Quantity</dt><dd>{order.quantity}</dd>
          <dt>Sig</dt><dd>{order.directions}</dd>
          <dt>NDC</dt><dd>{order.ndc}</dd>
        </dl>
      </section>

      <section className="counter" aria-live="polite">
        <div className={`window ${busy ? "reading" : ""} ${scan?.verdict ?? ""}`}>
          {scan ? (
            <div className="shot">
              <img src={scan.photo} alt="The label as photographed" />
              {scan.reading.boxes.map((b, i) => (
                <i key={i} className="found" style={{ left: `${b.x * 100}%`, top: `${b.y * 100}%`, width: `${b.w * 100}%`, height: `${b.h * 100}%` }} />
              ))}
              <strong className="stamp">{STAMP[scan.verdict]}</strong>
            </div>
          ) : holding ? (
            <div className="shot"><img src={labelUrl(holding)} alt="Label being read" /></div>
          ) : (
            <p>Take a bottle off the shelf below, or photograph a label.</p>
          )}
          {busy && <span className="laser" />}
        </div>
        <label className="camera">
          <input type="file" accept="image/*" capture="environment" onChange={(e) => { photo(e.target.files?.[0]); e.target.value = ""; }} />
          Use a photo or your camera
        </label>
        <a className="print" href={`/api/label/${order.shelf[0].ndc}`} target="_blank" rel="noreferrer">Open a test label to photograph</a>
        {error && <p className="error" role="alert">{error}</p>}
        {scan && (
          <div className="result">
            <p className="reason">{scan.reason}</p>
            {scan.fields.length > 0 && (
              <table>
                <thead><tr><th></th><th>Ordered</th><th>In your hand</th></tr></thead>
                <tbody>
                  {scan.fields.map((f) => (
                    <tr key={f.label} className={f.same ? "" : "differs"}><th>{f.label}</th><td>{f.ordered}</td><td>{f.bottle}</td></tr>
                  ))}
                </tbody>
              </table>
            )}
            {order.signed_by ? (
              <p className="done">Signed off by {order.signed_by}.</p>
            ) : scan.verdict === "stop" ? (
              <p className="done">Put it back. This cannot be signed.</p>
            ) : (
              <div className="sign">
                <input value={initials} maxLength={4} placeholder="Initials" aria-label="Pharmacist initials" onChange={(e) => setInitials(e.target.value)} />
                {scan.verdict === "check" && <input className="note" value={note} maxLength={200} placeholder="What did you check by hand?" aria-label="Hand check note" onChange={(e) => setNote(e.target.value)} />}
                <button disabled={!canSign(scan.verdict, initials, note)} onClick={sign}>Sign off</button>
              </div>
            )}
          </div>
        )}
      </section>

      <section className="shelf" aria-label="Shelf">
        {order.shelf.map((b) => (
          <button key={b.ndc + b.damage} className={`bottle ${holding === b ? "held" : ""}`} onClick={() => pick(b)} disabled={busy}>
            <span className="cap" />
            <span className="body">
              <span className="tag">
                <b>{b.name.split(" ")[0]}</b>
                <big>{b.strength}</big>
                <small>{b.form}</small>
                <span className={`code ${b.damage ? "hurt" : ""}`} />
              </span>
            </span>
          </button>
        ))}
      </section>

      <section className="log">
        <div className="loghead">
          <h2>Dispensing log</h2>
          <button onClick={reset}>Clear the log</button>
        </div>
        {log.length === 0 ? <p>Nothing scanned yet.</p> : (
          <ul>
            {log.map((row) => (
              <li key={row.id} className={row.verdict}>
                <time>{new Date(row.scanned_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}</time>
                <b>{STAMP[row.verdict]}</b>
                <span>{row.patient}. {row.reason}</span>
                <em>{row.signed_by ? `Signed ${row.signed_by}${row.note ? `: ${row.note}` : ""}` : ""}</em>
              </li>
            ))}
          </ul>
        )}
        {tested && (
          <p className="tested">
            Tested on {tested.trials} deliberately bad photos of generated labels: {tested.wrong_passed} of {tested.wrong_bottles} wrong bottles were passed as a match, and {tested.right_passed} of {tested.right_bottles} right bottles went through without a hand check.
          </p>
        )}
      </section>
    </main>
  );
}
