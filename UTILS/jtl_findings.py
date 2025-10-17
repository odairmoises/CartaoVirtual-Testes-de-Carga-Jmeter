#!/usr/bin/env python3
import sys, csv, math, statistics, collections, pathlib

def read_jtl(path):
    with open(path, newline='', encoding='utf-8', errors='ignore') as f:
        r = csv.DictReader(f)
        rows = []
        for row in r:
            # Campos comuns do JTL: elapsed,label,responseCode,responseMessage,success,url,threadName...
            # Dependemos de: elapsed, label, success, responseCode, responseMessage
            try:
                row['elapsed'] = int(row.get('elapsed') or row.get('time') or 0)
            except:
                row['elapsed'] = 0
            row['label'] = row.get('label','')
            row['success'] = (row.get('success','true').lower() == 'true')
            row['responseCode'] = row.get('responseCode','')
            row['responseMessage'] = row.get('responseMessage','')
            rows.append(row)
        return rows

def pct(values, p):
    if not values: return math.nan
    values = sorted(values)
    k = (len(values)-1)*p
    f = math.floor(k); c = math.ceil(k)
    if f==c: return values[int(k)]
    return values[f] + (values[c]-values[f])*(k-f)

def main():
    if len(sys.argv) < 2:
        print("uso: python jtl_findings.py results.jtl [errors.jtl]")
        sys.exit(1)
    results = read_jtl(sys.argv[1])
    errors = read_jtl(sys.argv[2]) if len(sys.argv) > 2 else []

    total = len(results)
    fails = sum(1 for r in results if not r['success'])
    err_rate = (fails/total*100) if total else 0.0

    # métricas por label
    by_label = collections.defaultdict(list)
    for r in results:
        by_label[r['label']].append(r)

    lines = []
    lines.append(f"# Findings – {pathlib.Path(sys.argv[1]).name}\n")
    lines.append(f"**Amostras**: {total}  |  **Erros**: {fails} ({err_rate:.2f}%)\n")

    lines.append("## Latência por label (ms)\n")
    lines.append("| Label | N | Média | p90 | p95 | p99 | Erro% |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for lbl, rows in sorted(by_label.items()):
        elaps = [r['elapsed'] for r in rows]
        n = len(rows)
        avg = statistics.mean(elaps) if elaps else 0
        p90 = pct(elaps,0.90); p95 = pct(elaps,0.95); p99 = pct(elaps,0.99)
        fe = sum(1 for r in rows if not r['success'])
        er = (fe/n*100) if n else 0
        lines.append(f"| {lbl} | {n} | {avg:.0f} | {p90:.0f} | {p95:.0f} | {p99:.0f} | {er:.2f}% |")

    # top mensagens de erro
    err_msgs = collections.Counter()
    for r in results:
        if not r['success']:
            msg = (r['responseCode'] or "ERR") + " – " + (r['responseMessage'][:200] if r['responseMessage'] else "")
            err_msgs[msg] += 1
    if err_msgs:
        lines.append("\n## Top mensagens de erro\n")
        lines.append("| Mensagem | Ocorrências |")
        lines.append("|---|---:|")
        for msg, cnt in err_msgs.most_common(10):
            lines.append(f"| {msg} | {cnt} |")

    # top labels por erro
    label_err = []
    for lbl, rows in by_label.items():
        n = len(rows); fe = sum(1 for r in rows if not r['success'])
        if n>0: label_err.append((fe/n, lbl, fe, n))
    if label_err:
        lines.append("\n## Labels com maior erro%\n")
        lines.append("| Label | Erro% | Falhas | Amostras |")
        lines.append("|---|---:|---:|---:|")
        for ratio, lbl, fe, n in sorted(label_err, reverse=True)[:10]:
            lines.append(f"| {lbl} | {ratio*100:.2f}% | {fe} | {n} |")

    out = "findings.md"
    with open(out,"w",encoding="utf-8") as f: f.write("\n".join(lines))
    print(f"Gerado: {out}")

if __name__ == "__main__":
    main()
