import { db } from '../src/db.js';

const rows = db.prepare('SELECT id, role, kind, text FROM events ORDER BY id DESC LIMIT 8').all();
for (const r of rows.reverse()) {
  console.log(r.id, r.role, r.kind, JSON.stringify(r.text));
}

const led = db.prepare('SELECT model, in_tok, out_tok, ROUND(cost,5) cost FROM ledger').all();
console.log('ledger', JSON.stringify(led));
console.log('state', JSON.stringify(db.prepare('SELECT name, mood FROM state').get()));
console.log('memories', db.prepare('SELECT COUNT(*) n FROM memories').get().n);
