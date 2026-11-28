import { performance } from 'node:perf_hooks';

const target = new URL(
  process.env.LOAD_TEST_URL || 'http://127.0.0.1:8000/api/challenges/',
);
const concurrency = Number(process.env.LOAD_TEST_CONCURRENCY || 50);
const totalRequests = Number(process.env.LOAD_TEST_REQUESTS || 50);
const p95LimitMs = Number(process.env.LOAD_TEST_P95_MS || 1000);

if (target.hostname !== 'localhost' && target.hostname !== '127.0.0.1') {
  throw new Error('O teste de carga só pode ser executado contra localhost.');
}
if (!Number.isInteger(concurrency) || concurrency < 1 || concurrency > 50) {
  throw new Error('LOAD_TEST_CONCURRENCY deve estar entre 1 e 50.');
}
if (!Number.isInteger(totalRequests) || totalRequests < concurrency) {
  throw new Error('LOAD_TEST_REQUESTS deve ser pelo menos igual à concorrência.');
}
if (!Number.isFinite(p95LimitMs) || p95LimitMs <= 0) {
  throw new Error('LOAD_TEST_P95_MS deve ser um valor positivo em milissegundos.');
}

const durations = [];
const failedStatuses = new Map();
let failures = 0;
const startedAt = performance.now();

for (let sent = 0; sent < totalRequests; sent += concurrency) {
  const batchSize = Math.min(concurrency, totalRequests - sent);
  await Promise.all(Array.from({ length: batchSize }, async () => {
    const requestStartedAt = performance.now();
    try {
      const response = await fetch(target, { signal: AbortSignal.timeout(10000) });
      await response.arrayBuffer();
      if (!response.ok || !response.headers.get('content-type')?.includes('application/json')) {
        failures += 1;
        const status = String(response.status);
        failedStatuses.set(status, (failedStatuses.get(status) || 0) + 1);
      }
    } catch (error) {
      failures += 1;
      failedStatuses.set('conexão/timeout', (failedStatuses.get('conexão/timeout') || 0) + 1);
      console.error(`Falha na requisição: ${error.message}`);
    } finally {
      durations.push(performance.now() - requestStartedAt);
    }
  }));
}

durations.sort((left, right) => left - right);
const p95 = durations[Math.ceil(durations.length * 0.95) - 1];
const elapsed = (performance.now() - startedAt) / 1000;
console.log(
  `Requisições: ${durations.length}; concorrência máxima: ${concurrency}; ` +
  `falhas: ${failures}${failedStatuses.size ? ` (${[...failedStatuses].map(([status, count]) => `${status}: ${count}`).join(', ')})` : ''}; ` +
  `p95: ${p95.toFixed(1)} ms; duração: ${elapsed.toFixed(1)} s.`,
);

if (failures > 0 || p95 > p95LimitMs) {
  console.error(`Meta não atendida: p95 deve ser <= ${p95LimitMs} ms e sem falhas.`);
  process.exitCode = 1;
} else {
  console.log(`Meta de desempenho aprovada: p95 <= ${p95LimitMs} ms.`);
}
